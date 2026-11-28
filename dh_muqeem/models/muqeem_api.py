# Copyright 2026 Digital Harbor (https://digitalharbor.com.sa)
# License OPL-1 (https://www.odoo.com/documentation/master/legal/licenses.html).
"""Client for the Digital Harbor Muqeem gateway.

This add-on never talks to Muqeem directly: every call goes to the Digital Harbor
gateway, which holds the Muqeem integrator credentials and forwards validated
requests from its Elm-whitelisted Saudi server. Requests are signed with the
company's activation key and bound to this database.
"""
import hashlib
import hmac
import json
import logging
import secrets
import time
from urllib.parse import quote, urlencode

import requests
from urllib3.exceptions import ConnectTimeoutError, NewConnectionError

from odoo import _, api, models
from odoo.exceptions import UserError

from .odoo_compat import get_param

_logger = logging.getLogger(__name__)

GATEWAY_URL = "https://muqeem.digital-harbor.net"
GATEWAY_URL_PARAM = "dh_muqeem.gateway_url"
KEY_PREFIX = "DHMQ-"
DEFAULT_TIMEOUT = 90  # the gateway itself waits up to 60s for Muqeem
# Retries for failures where the request provably never reached the gateway
# (DNS failure, connection refused, connect timeout).
CONNECT_RETRIES = 3
CONNECT_RETRY_DELAY = 2  # seconds, multiplied by the attempt number


def _never_reached_server(exc):
    """True when the request could not have been received by the gateway.

    Only those failures are safe to retry: retrying after a read timeout or a
    dropped connection could issue the same visa twice.
    """
    if isinstance(exc, requests.exceptions.ConnectTimeout):
        return True
    if not isinstance(exc, requests.exceptions.ConnectionError):
        return False
    seen = set()
    stack = [exc]
    while stack:
        e = stack.pop()
        if e is None or id(e) in seen:
            continue
        seen.add(id(e))
        if isinstance(e, (NewConnectionError, ConnectTimeoutError)):  # includes NameResolutionError
            return True
        stack.extend([getattr(e, "reason", None), e.__cause__, e.__context__, *[a for a in e.args if isinstance(a, BaseException)]])
    return False


def _send_with_retry(send, *args, **kwargs):
    """Call `send` (requests.post / requests.request), retrying safe connection failures."""
    for attempt in range(CONNECT_RETRIES + 1):
        try:
            return send(*args, **kwargs)
        except requests.RequestException as e:
            if attempt < CONNECT_RETRIES and _never_reached_server(e):
                _logger.warning("Muqeem gateway unreachable (%s), retry %s/%s", e.__class__.__name__, attempt + 1, CONNECT_RETRIES)
                time.sleep(CONNECT_RETRY_DELAY * (attempt + 1))
                continue
            if isinstance(e, requests.exceptions.Timeout) and not _never_reached_server(e):
                raise MuqeemError(
                    "No answer from the Digital Harbor gateway in time. The transaction may have been processed: "
                    "check the Interactive Services report before sending it again."
                ) from e
            raise MuqeemError("Could not reach the Digital Harbor Muqeem gateway: %s" % e.__class__.__name__) from e


class MuqeemError(Exception):
    """Raised when Muqeem returns an error. Carries a human readable message."""

    def __init__(self, message, status=None, code=None, payload=None, environment=None):
        super().__init__(message)
        self.message = message
        self.status = status
        self.code = code
        self.payload = payload
        self.environment = environment


def parse_muqeem_error(response):
    """Build a readable message from a Muqeem / gateway error response.

    Muqeem (relayed as-is by the gateway) and the gateway use these shapes:
      * business: {"code": "MQM-B-0104", "message": {"ar": ..., "en": ...}}
      * validation: {"message": "error.validation", "fieldErrors": [{field, code, message}]}
    """
    status = response.status_code
    environment = response.headers.get("X-DH-Environment")
    try:
        body = response.json()
    except ValueError:
        text = (response.text or "").strip()[:500]
        return MuqeemError(
            "Muqeem returned HTTP %s: %s" % (status, text or response.reason),
            status=status,
        )
    if not isinstance(body, dict):
        return MuqeemError("Muqeem returned HTTP %s: %s" % (status, body), status=status)

    code = body.get("code")
    message = body.get("message")
    parts = []
    if isinstance(message, dict):
        en, ar = (message.get("en") or "").strip(), (message.get("ar") or "").strip()
        parts.append(" / ".join(p for p in (en, ar) if p))
    elif message and message != "error.validation":
        parts.append(str(message))
    for fe in body.get("fieldErrors") or []:
        parts.append("%s: %s" % (fe.get("field"), fe.get("message") or fe.get("code")))
    if not parts:
        parts.append(body.get("detail") or body.get("title") or response.reason or "")
    text = "; ".join(p for p in parts if p)
    if code:
        text = "[%s] %s" % (code, text)
    return MuqeemError(text, status=status, code=code, payload=body, environment=environment)


class MuqeemApi(models.AbstractModel):
    """Signed client for the Digital Harbor Muqeem gateway."""

    _name = "muqeem.api"
    _description = "Muqeem Gateway Client"

    @api.model
    def _muqeem_gateway_url(self):
        return (get_param(self.env, GATEWAY_URL_PARAM) or GATEWAY_URL).rstrip("/")

    @api.model
    def _muqeem_credentials(self, company=None):
        company = (company or self.env.company).sudo()
        key = (company.muqeem_activation_key or "").strip()
        if not key.startswith(KEY_PREFIX) or "." not in key:
            raise UserError(_(
                "Muqeem is not activated for %(company)s. Enter the activation key provided by Digital Harbor "
                "in Settings > Muqeem.", company=company.name))
        key_id, secret = key[len(KEY_PREFIX):].split(".", 1)
        return company, key_id, secret

    @api.model
    def _muqeem_signed_headers(self, key_id, secret, method, path, body):
        database = get_param(self.env, "database.uuid") or ""
        timestamp, nonce = str(int(time.time())), secrets.token_hex(16)
        canonical = "\n".join([method, path, timestamp, nonce, database, hashlib.sha256(body).hexdigest()])
        signature = hmac.new(secret.encode(), canonical.encode(), hashlib.sha256).hexdigest()
        return {
            "Content-Type": "application/json",
            "Accept": "application/json, application/pdf, application/problem+json",
            "User-Agent": "dh_muqeem/odoo",
            "X-DH-Key": key_id,
            "X-DH-Timestamp": timestamp,
            "X-DH-Nonce": nonce,
            "X-DH-Database": database,
            "X-DH-Signature": signature,
        }

    @api.model
    def _muqeem_request(self, method, path, payload=None, params=None, company=None, request_id=None):
        """Send one signed request to the gateway.

        Returns {"status", "content_type", "json", "pdf", "environment"}; raises MuqeemError.
        """
        self.env["muqeem.license"]._dh_muqeem_check_activation()
        company, key_id, secret = self._muqeem_credentials(company)
        if params:
            path = "%s?%s" % (path, urlencode(params, quote_via=quote))
        body = json.dumps(payload, ensure_ascii=False).encode() if payload is not None else b""
        headers = self._muqeem_signed_headers(key_id, secret, method, path, body)
        if request_id:
            headers["X-DH-Request-Id"] = request_id
        # The signature is single use (nonce): retries re-sign through `send`.
        url = self._muqeem_gateway_url() + path

        def send(*args, **kwargs):
            kwargs["headers"] = dict(self._muqeem_signed_headers(key_id, secret, method, path, body),
                                     **({"X-DH-Request-Id": request_id} if request_id else {}))
            return requests.request(*args, **kwargs)

        response = _send_with_retry(send, method, url, data=body or None, headers=headers, timeout=DEFAULT_TIMEOUT)
        _logger.info("Muqeem gateway %s %s -> %s", method, path.split("?")[0], response.status_code)
        environment = response.headers.get("X-DH-Environment")
        if environment in ("sandbox", "production") and company.muqeem_environment != environment:
            company.muqeem_environment = environment
        if not response.ok:
            raise parse_muqeem_error(response)

        content_type = (response.headers.get("Content-Type") or "").split(";")[0].strip()
        result = {"status": response.status_code, "content_type": content_type, "json": None, "pdf": None,
                  "environment": environment}
        if content_type == "application/pdf" or response.content[:5] == b"%PDF-":
            result["pdf"] = response.content
        elif response.content:
            try:
                result["json"] = response.json()
            except ValueError:
                result["json"] = response.text
        return result

    @api.model
    def _muqeem_call(self, service, payload=None, params=None, company=None, request_id=None):
        """Run a Muqeem service through the gateway."""
        return self._muqeem_request("POST", "/v1/services/%s" % service, payload or {}, params, company, request_id)

    @api.model
    def _muqeem_lookup(self, lookup_type, company=None):
        return self._muqeem_request("GET", "/v1/lookups/%s" % lookup_type, company=company)["json"] or []

    @api.model
    def _muqeem_test_connection(self, company=None):
        """Check the subscription. Returns the gateway status dict."""
        data = self._muqeem_request("GET", "/v1/status", company=company)["json"] or {}
        company = (company or self.env.company).sudo()
        vals = {"muqeem_login_user": data.get("muqeem_user") or False} if "muqeem_user" in data else {}
        if vals and not data.get("onboarded"):
            vals["muqeem_login_date"] = False
        company.write(dict(vals, **{
            "muqeem_environment": data.get("environment") or False,
            "muqeem_subscription": data.get("tenant") or False,
            "muqeem_subscription_expiry": time.strftime("%Y-%m-%d", time.gmtime(data["expires_at"]))
            if data.get("expires_at") else False,
        }))
        return data
