# Copyright 2026 Digital Harbor (https://digitalharbor.com.sa)
# License OPL-1 (https://www.odoo.com/documentation/master/legal/licenses.html).
"""Paid activation of the add-on.

The customer pays on digitalharbor.com.sa (Paymob), receives an activation code by email and enters it
here. Digital Harbor returns a token signed with its Ed25519 key, bound to this database. This module only
talks to digitalharbor.com.sa: it holds no payment keys and makes no payment calls.
"""
import base64
import json
import logging
import re
import time
from datetime import date, timedelta

import requests

from odoo import _, api, fields, models, release
from odoo.exceptions import RedirectWarning, UserError

from .odoo_compat import get_param, set_param

_logger = logging.getLogger(__name__)

LICENSE_URL = "https://digitalharbor.com.sa"
# Digital Harbor's token signing key (public half). The private half never leaves digitalharbor.com.sa.
PUBLIC_KEY_PEM = b"""-----BEGIN PUBLIC KEY-----
MCowBQYDK2VwAyEA0OphfO/nNdfwMqUWJlLqSG2o5F1sCrWMY/a3WPtQBAs=
-----END PUBLIC KEY-----
"""
GRACE_DAYS = 14  # keep working this long when digitalharbor.com.sa cannot be reached
RENEW_NOTICE_DAYS = 30  # the subscription is annual; renewal opens this many days before the end date
REFRESH_EVERY = 3600  # when expired, ask Digital Harbor for a renewal at most once an hour per database
_last_refresh = {}  # dbname -> time of the last automatic refresh
PRICE_TTL = 3600
_price_cache = {}  # licence url -> (expires, text)
TIMEOUT = 15
P = "dh_muqeem.license_"  # ir.config_parameter prefix
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _b64d(value):
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def normalize_mobile(value):
    """Return +9665XXXXXXXX or False."""
    digits = re.sub(r"[^0-9]", "", value or "")
    for prefix in ("00966", "966", "0"):
        if digits.startswith(prefix):
            digits = digits[len(prefix):]
            break
    return "+966" + digits if re.match(r"^5[0-9]{8}$", digits) else False


class MuqeemLicense(models.AbstractModel):
    _name = "muqeem.license"
    _description = "Muqeem Activation"

    # ------------------------------------------------------------------ storage
    @api.model
    def _get(self, key):
        return get_param(self.env, P + key) or False

    @api.model
    def _set(self, key, value):
        set_param(self.env, P + key, value or False)

    @api.model
    def _db_uuid(self):
        return get_param(self.env, "database.uuid") or ""

    @api.model
    def _license_url(self):
        return (get_param(self.env, P + "url") or LICENSE_URL).rstrip("/")

    # ------------------------------------------------------------------ token
    @api.model
    def _decode_token(self, token):
        """Return the payload of a token correctly signed by Digital Harbor, else None (any database)."""
        from cryptography.exceptions import InvalidSignature
        from cryptography.hazmat.primitives.serialization import load_pem_public_key
        try:
            body, sig = (token or "").split(".", 1)
            load_pem_public_key(PUBLIC_KEY_PEM).verify(_b64d(sig), body.encode())
            payload = json.loads(_b64d(body))
        except (ValueError, InvalidSignature, TypeError):
            return None
        return payload if isinstance(payload, dict) and payload.get("product") == "muqeem" else None

    @api.model
    def _expiry(self, payload):
        """(end date, last working day) from the token, or (None, None) for tokens without an end date."""
        try:
            end = date.fromisoformat((payload or {}).get("expires_at") or "")
        except (TypeError, ValueError):
            return None, None
        return end, end + timedelta(days=int((payload or {}).get("grace_days") or 0))

    @api.model
    def _license_status(self):
        """(state, payload): state is active | missing | other_database | revoked | expired | offline."""
        payload = self._decode_token(self._get("token"))
        if not payload:
            return "missing", None
        if payload.get("db_uuid") != self._db_uuid():
            return "other_database", payload
        if self._get("locked") == "revoked":
            return "revoked", payload
        _end, last_day = self._expiry(payload)
        if last_day and fields.Date.today() > last_day:
            return "expired", payload
        checked = float(self._get("checked_at") or 0)
        if checked and time.time() - checked > GRACE_DAYS * 86400:
            return "offline", payload
        return "active", payload

    @api.model
    def _dh_muqeem_check_activation(self):
        """Raise (with a button to the Activation screen) unless this database is activated."""
        state, payload = self._license_status()
        if state == "expired" and time.time() - _last_refresh.get(self.env.cr.dbname, 0) > REFRESH_EVERY:
            # Renewed on digitalharbor.com.sa? Pick it up without any action from the customer.
            _last_refresh[self.env.cr.dbname] = time.time()
            try:
                self._refresh()
            except UserError:
                pass
            state, payload = self._license_status()
        if state == "active":
            return True
        messages = {
            "missing": _("Muqeem is not activated on this database yet."),
            "other_database": _("Not activated: this database is a copy of an activated one (for example staging). "
                                "Contact Digital Harbor to move the activation."),
            "revoked": _("The Muqeem activation of this database was cancelled. Contact Digital Harbor."),
            "expired": _("The annual Muqeem subscription ended on %s. Renew it from the Activation screen.",
                         self._expiry(payload)[0]),
            "offline": _("Digital Harbor could not be reached for %s days to confirm the Muqeem activation. "
                         "Check this server's internet access, then open the Activation screen.", GRACE_DAYS),
        }
        action = self.env.ref("dh_muqeem.action_muqeem_activation")
        raise RedirectWarning(messages[state], action.id, _("Open Activation"))

    # ------------------------------------------------------------------ licence server
    @api.model
    def _license_post(self, path, data):
        url = self._license_url() + path
        try:
            resp = requests.post(url, json=data, timeout=TIMEOUT, headers={"User-Agent": "dh_muqeem/odoo"})
        except requests.exceptions.RequestException as e:
            _logger.warning("Digital Harbor licence server unreachable (%s)", type(e).__name__)
            raise UserError(_("Digital Harbor could not be reached. Check this server's internet access and try "
                              "again.")) from None
        try:
            result = resp.json()
        except ValueError:
            result = {}
        if resp.status_code >= 400 or result.get("error"):
            raise UserError(result.get("error") or _("Digital Harbor returned an error (HTTP %s).", resp.status_code))
        return result

    @api.model
    def _price_text(self):
        """Current price set by Digital Harbor, e.g. "1,500 SAR" (cached an hour); False when unreachable."""
        url = self._license_url()
        cached = _price_cache.get(url)
        if cached and cached[0] > time.time():
            return cached[1]
        try:
            resp = requests.post(url + "/dh_license/muqeem/price", json={}, timeout=5,
                                 headers={"User-Agent": "dh_muqeem/odoo"})
            data = resp.json() if resp.status_code == 200 else {}
            amount = float(data.get("price") or 0)
        except (requests.exceptions.RequestException, ValueError, TypeError):
            amount = 0
            data = {}
        text = False
        if amount > 0:
            text = "%s %s" % ("{:,.2f}".format(amount).replace(".00", ""), str(data.get("currency") or "SAR")[:5])
        _price_cache[url] = (time.time() + (PRICE_TTL if text else 300), text)
        return text

    @api.model
    def _base_url(self):
        return get_param(self.env, "web.base.url") or ""

    @api.model
    def _start_checkout(self, email, mobile, company_name):
        module = self.env["ir.module.module"].sudo().search([("name", "=", "dh_muqeem")], limit=1)
        return self._license_post("/dh_license/muqeem/checkout", {
            "email": email, "mobile": mobile, "company_name": company_name, "db_uuid": self._db_uuid(),
            "base_url": self._base_url(), "addon_version": module.latest_version or "",
            "odoo_version": release.version,
        })

    @api.model
    def _activate(self, code, email):
        result = self._license_post("/dh_license/muqeem/activate", {
            "code": code, "email": email, "db_uuid": self._db_uuid(), "base_url": self._base_url(),
        })
        payload = self._decode_token(result.get("token"))
        if not payload or payload.get("db_uuid") != self._db_uuid():
            raise UserError(_("Digital Harbor returned an invalid activation. Contact Digital Harbor."))
        self._set("token", result["token"])
        self._set("code", code)
        self._set("email", email)
        self._set("checked_at", str(int(time.time())))
        self._set("locked", False)
        if result.get("gateway_key"):
            self.env.company.sudo().muqeem_activation_key = result["gateway_key"]
        _logger.info("Muqeem activated on this database")
        return payload

    @api.model
    def _refresh(self):
        """Ask Digital Harbor for the current state of the subscription and store the renewed token."""
        result = self._license_post("/dh_license/muqeem/validate", {
            "code": self._get("code"), "db_uuid": self._db_uuid(), "email": self._get("email") or ""})
        payload = self._decode_token(result.get("token"))
        if payload and payload.get("db_uuid") == self._db_uuid():
            self._set("token", result["token"])
        self._set("checked_at", str(int(time.time())))
        if result.get("valid") or result.get("state") == "expired":
            self._set("locked", False)  # an ended subscription is handled by the end date in the token
        else:
            self._set("locked", "revoked")
            _logger.warning("Muqeem activation is no longer valid (%s)", result.get("state"))
        return result

    @api.model
    def _cron_validate(self):
        """Weekly: ask Digital Harbor whether the activation is still valid and pick up renewals."""
        state, _payload = self._license_status()
        if state in ("missing", "other_database"):
            return
        try:
            self._refresh()
        except UserError:
            return  # offline: the grace period in _license_status applies


class MuqeemActivationWizard(models.TransientModel):
    _name = "muqeem.activation.wizard"
    _description = "Muqeem Activation"

    state = fields.Selection([
        ("missing", "Not activated"), ("active", "Activated"), ("other_database", "Copied database"),
        ("revoked", "Cancelled"), ("expired", "Subscription ended"), ("offline", "Not confirmed"),
    ], compute="_compute_status")
    status_message = fields.Char(compute="_compute_status")
    activated_email = fields.Char(compute="_compute_status")
    activated_on = fields.Char(compute="_compute_status")
    gateway_ready = fields.Boolean(compute="_compute_status")
    expires_on = fields.Char("Valid Until", compute="_compute_status")
    price_text = fields.Char("Price per Year", compute="_compute_price_text")
    renew_due = fields.Boolean(compute="_compute_status")

    pay_email = fields.Char("Email", help="Your activation code is sent here; Digital Harbor uses it to contact you.",
                            default=lambda self: self.env["muqeem.license"]._get("email") or False)
    pay_mobile = fields.Char("Mobile", help="Saudi mobile number, e.g. 05XXXXXXXX")
    pay_company = fields.Char("Company", default=lambda self: self.env.company.name)
    code = fields.Char("Activation Code")
    code_email = fields.Char("Email Used for Payment")
    muqeem_username = fields.Char("Integration User's Username")
    muqeem_password = fields.Char("Integration User's Password")
    muqeem_login_user = fields.Char("Connected Muqeem User", compute="_compute_status")
    muqeem_login_date = fields.Char("Connected On", compute="_compute_status")

    @api.depends_context("uid")
    def _compute_status(self):
        lic = self.env["muqeem.license"]
        state, payload = lic._license_status()
        texts = {
            "missing": _("Not activated. Pay the annual subscription to activate Muqeem on this database, then enter "
                         "the code you receive."),
            "active": _("Activated."),
            "other_database": _("Not activated: this database is a copy of an activated database. Contact Digital Harbor."),
            "revoked": _("The activation was cancelled. Contact Digital Harbor."),
            "expired": _("The annual subscription has ended. Renew it below to continue using Muqeem."),
            "offline": _("Digital Harbor could not confirm the activation for %s days. Check the internet access of this "
                         "server.", GRACE_DAYS),
        }
        for rec in self:
            rec.state = state
            rec.status_message = texts[state]
            rec.activated_email = (payload or {}).get("email") or False
            activated = (payload or {}).get("activated_at")
            rec.activated_on = activated[:10] if activated else False
            company = self.env.company.sudo()
            rec.gateway_ready = bool(company.muqeem_activation_key)
            rec.muqeem_login_user = company.muqeem_login_user
            rec.muqeem_login_date = fields.Date.to_string(company.muqeem_login_date) if company.muqeem_login_date else False
            end, _last = lic._expiry(payload)
            rec.expires_on = fields.Date.to_string(end) if end else False
            rec.renew_due = bool(end) and state in ("active", "expired", "offline") and \
                (end - fields.Date.today()).days <= RENEW_NOTICE_DAYS

    def _compute_price_text(self):
        text = self.env["muqeem.license"]._price_text()
        for rec in self:
            rec.price_text = text

    def _check_admin(self):
        if not (self.env.su or self.env.user.has_group("dh_muqeem.group_muqeem_manager")):
            raise UserError(_("Only a Muqeem administrator can activate Muqeem."))

    def _reopen(self):
        return {"type": "ir.actions.act_window", "res_model": self._name, "view_mode": "form",
                "views": [(False, "form")], "target": "new", "name": _("Muqeem Activation")}

    def _notify(self, title, message, kind="success", sticky=False):
        return {"type": "ir.actions.client", "tag": "display_notification",
                "params": {"title": title, "message": message, "type": kind, "sticky": sticky,
                           "next": self._reopen()}}

    def action_pay(self):
        self.ensure_one()
        self._check_admin()
        email = (self.pay_email or "").strip().lower()
        mobile = normalize_mobile(self.pay_mobile)
        if not EMAIL_RE.match(email):
            raise UserError(_("Enter a valid email address."))
        if not mobile:
            raise UserError(_("Enter a Saudi mobile number, e.g. 05XXXXXXXX."))
        if not (self.pay_company or "").strip():
            raise UserError(_("Enter your company name."))
        result = self.env["muqeem.license"]._start_checkout(email, mobile, self.pay_company.strip())
        if result.get("already_activated"):
            if result.get("expires_at"):
                return self._notify(_("Already paid"), _(
                    "This database is activated until %s. Renewal opens %s days before that date.",
                    result["expires_at"], RENEW_NOTICE_DAYS), "info", True)
            return self._notify(_("Already paid"), _("This database is already activated. Enter your activation code "
                                                     "below, or contact Digital Harbor."), "warning", True)
        if result.get("code_resent"):
            return self._notify(_("Code sent again"), _("You already paid. Your activation code was sent again to %s.",
                                                        result.get("email_masked") or email), "info", True)
        url = result.get("checkout_url") or ""
        if not url.startswith("https://"):
            raise UserError(_("Digital Harbor did not return a payment page. Try again later."))
        return {"type": "ir.actions.act_url", "url": url, "target": "new"}

    def action_activate(self):
        self.ensure_one()
        self._check_admin()
        code = (self.code or "").strip().upper()
        email = (self.code_email or "").strip().lower()
        if not code or not EMAIL_RE.match(email):
            raise UserError(_("Enter the activation code and the email you used for the payment."))
        self.env["muqeem.license"]._activate(code, email)
        self.write({"code": False})
        return self._notify(_("Muqeem activated"), _("Now connect your dedicated Muqeem integration user below."))

    def action_refresh(self):
        self.ensure_one()
        self._check_admin()
        result = self.env["muqeem.license"]._refresh()
        if result.get("valid"):
            return self._notify(_("Subscription confirmed"), _("Valid until %s.", result.get("expires_at") or "-"))
        return self._notify(_("Not renewed yet"), _("Digital Harbor has no renewal for this database yet. If you just "
                                                    "paid, wait a minute and try again."), "warning", True)

    def action_save_credentials(self):
        self.ensure_one()
        self._check_admin()
        username, password = (self.muqeem_username or "").strip(), self.muqeem_password or ""
        self.write({"muqeem_password": False})
        if not (username and password):
            raise UserError(_("Enter the username and password of the Muqeem user you created for this integration."))
        from .muqeem_api import MuqeemError
        try:
            result = self.env["muqeem.api"]._muqeem_request("PUT", "/v1/credentials",
                                                            {"username": username, "password": password})
        except MuqeemError as e:
            raise UserError(e.message) from None
        self.env.company.sudo().write({"muqeem_login_user": (result.get("json") or {}).get("muqeem_user") or username,
                                       "muqeem_login_date": fields.Date.today()})
        self.write({"muqeem_username": False})
        return self._notify(_("Muqeem connected"), _("Muqeem accepted the user %s. You can now send Muqeem requests.",
                                                     username))

    def action_remove_credentials(self):
        """Delete the Muqeem login from Digital Harbor at once. Muqeem requests stop until a user is connected again."""
        self.ensure_one()
        self._check_admin()
        from .muqeem_api import MuqeemError
        try:
            self.env["muqeem.api"]._muqeem_request("DELETE", "/v1/credentials")
        except MuqeemError as e:
            raise UserError(e.message) from None
        self.env.company.sudo().write({"muqeem_login_user": False, "muqeem_login_date": False})
        return self._notify(_("Muqeem login removed"), _(
            "Digital Harbor deleted the Muqeem login. You can also disable that user in Muqeem."), "info")
