# Copyright 2026 Digital Harbor (https://digitalharbor.com.sa)
# License OPL-1 (https://www.odoo.com/documentation/master/legal/licenses.html).
"""Paid activation: lock, pay, activate, weekly validation, copied databases, offline grace."""
import time
from datetime import timedelta
from unittest.mock import patch

import requests

from odoo import fields
from odoo.exceptions import RedirectWarning, UserError
from odoo.tests import TransactionCase, tagged

from .common import activate_for_tests, make_token
from .test_muqeem import KEY_ID, REQ, SECRET, fake_response
from ..models import muqeem_license
from ..models.muqeem_license import normalize_mobile
from ..models.odoo_compat import get_param, set_param

POST = "odoo.addons.dh_muqeem.models.muqeem_license.requests.post"


@tagged("post_install", "-at_install", "muqeem")
class TestMuqeemLicense(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.key = activate_for_tests(cls)
        cls.lic = cls.env["muqeem.license"]
        cls.db_uuid = get_param(cls.env, "database.uuid")

    def _lock_state(self):
        return self.lic._license_status()[0]

    def test_mobile_normalization(self):
        self.assertEqual(normalize_mobile("0551234567"), "+966551234567")
        self.assertEqual(normalize_mobile("+966 55 123 4567"), "+966551234567")
        self.assertEqual(normalize_mobile("00966551234567"), "+966551234567")
        self.assertFalse(normalize_mobile("0112345678"))

    def test_locked_without_token(self):
        set_param(self.env, "dh_muqeem.license_token", False)
        self.assertEqual(self._lock_state(), "missing")
        with self.assertRaises(RedirectWarning):
            self.env["muqeem.api"]._muqeem_request("GET", "/v1/status")

    def test_forged_and_copied_tokens(self):
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        set_param(self.env, "dh_muqeem.license_token", make_token(Ed25519PrivateKey.generate(), self.db_uuid))
        self.assertEqual(self._lock_state(), "missing")  # not signed by Digital Harbor
        set_param(self.env, "dh_muqeem.license_token", make_token(self.key, "another-database"))
        self.assertEqual(self._lock_state(), "other_database")
        set_param(self.env, "dh_muqeem.license_token", make_token(self.key, self.db_uuid, product="other"))
        self.assertEqual(self._lock_state(), "missing")

    def test_pay_opens_checkout(self):
        set_param(self.env, "dh_muqeem.license_token", False)
        wiz = self.env["muqeem.activation.wizard"].create(
            {"pay_email": "IT@Acme.sa", "pay_mobile": "0551234567", "pay_company": "Acme"})
        with patch(POST, return_value=fake_response(200, {"reference": "MUQ-1", "checkout_url":
                                                          "https://ksa.paymob.com/unifiedcheckout/?x=1"})) as m:
            action = wiz.action_pay()
        self.assertEqual((action["type"], action["target"]), ("ir.actions.act_url", "new"))
        sent = m.call_args.kwargs["json"]
        self.assertEqual((sent["email"], sent["mobile"], sent["db_uuid"]), ("it@acme.sa", "+966551234567", self.db_uuid))
        self.assertTrue(m.call_args.args[0].endswith("/dh_license/muqeem/checkout"))
        self.assertNotIn("paymob", str(sent).lower())
        wiz.write({"pay_mobile": "123"})
        with self.assertRaises(UserError):
            wiz.action_pay()

    def test_activate_stores_token_and_gateway_key(self):
        set_param(self.env, "dh_muqeem.license_token", False)
        token = make_token(self.key, self.db_uuid, email="it@acme.sa")
        wiz = self.env["muqeem.activation.wizard"].create({"code": " muq-abcd-efgh-jkmn-pqrs ", "code_email": "IT@acme.sa"})
        with patch(POST, return_value=fake_response(200, {"token": token, "gateway_key": "DHMQ-%s.%s" % (KEY_ID, SECRET)})) as m:
            wiz.action_activate()
        self.assertEqual(m.call_args.kwargs["json"]["code"], "MUQ-ABCD-EFGH-JKMN-PQRS")
        self.assertEqual(self._lock_state(), "active")
        self.assertEqual(self.env.company.muqeem_activation_key, "DHMQ-%s.%s" % (KEY_ID, SECRET))
        # a token for another database is refused
        wiz2 = self.env["muqeem.activation.wizard"].create({"code": "MUQ-X", "code_email": "it@acme.sa"})
        with patch(POST, return_value=fake_response(200, {"token": make_token(self.key, "other")})):
            with self.assertRaises(UserError):
                wiz2.action_activate()
        # wrong code: the server's message is shown
        with patch(POST, return_value=fake_response(400, {"error": "Wrong code or email."})):
            with self.assertRaisesRegex(UserError, "Wrong code"):
                wiz2.action_activate()

    def test_weekly_validation_and_grace(self):
        with patch(POST, return_value=fake_response(200, {"valid": False, "state": "revoked"})):
            self.lic._cron_validate()
        self.assertEqual(self._lock_state(), "revoked")
        with patch(POST, return_value=fake_response(200, {"valid": True, "state": "paid"})):
            self.lic._cron_validate()
        self.assertEqual(self._lock_state(), "active")
        # offline: works for 14 days after the last confirmation, then locks
        with patch(POST, side_effect=requests.exceptions.ConnectionError("down")):
            set_param(self.env, "dh_muqeem.license_checked_at", str(int(time.time() - 13 * 86400)))
            self.lic._cron_validate()
            self.assertEqual(self._lock_state(), "active")
            set_param(self.env, "dh_muqeem.license_checked_at", str(int(time.time() - 15 * 86400)))
            self.lic._cron_validate()
            self.assertEqual(self._lock_state(), "offline")

    def _token_ending(self, days_from_today):
        end = fields.Date.to_string(fields.Date.today() + timedelta(days=days_from_today))
        return make_token(self.key, self.db_uuid, expires_at=end, grace_days=7)

    def test_annual_subscription_end(self):
        set_param(self.env, "dh_muqeem.license_email", "it@example.com")
        wiz = self.env["muqeem.activation.wizard"]
        set_param(self.env, "dh_muqeem.license_token", self._token_ending(60))
        self.assertEqual(self._lock_state(), "active")
        self.assertFalse(wiz.create({}).renew_due)
        set_param(self.env, "dh_muqeem.license_token", self._token_ending(10))
        w = wiz.create({})
        self.assertEqual((w.state, w.renew_due, w.pay_email), ("active", True, "it@example.com"))
        set_param(self.env, "dh_muqeem.license_token", self._token_ending(-5))  # inside the grace period
        self.assertEqual(self._lock_state(), "active")
        set_param(self.env, "dh_muqeem.license_token", self._token_ending(-8))
        self.assertEqual(self._lock_state(), "expired")
        muqeem_license._last_refresh.clear()
        # still not renewed: blocked with a link to the Activation screen
        expired = {"valid": False, "state": "expired", "token": self._token_ending(-8)}
        with patch(POST, return_value=fake_response(200, expired)) as m:
            with self.assertRaises(RedirectWarning):
                self.env["muqeem.api"]._muqeem_request("GET", "/v1/status")
        self.assertEqual(m.call_args.kwargs["json"]["email"], "it@example.com")
        self.assertEqual(self._lock_state(), "expired")  # not mistaken for a cancellation
        # renewed on digitalharbor.com.sa: the next check picks up the new token by itself
        muqeem_license._last_refresh.clear()
        renewed = {"valid": True, "state": "paid", "token": self._token_ending(357)}
        with patch(POST, return_value=fake_response(200, renewed)):
            self.assertTrue(self.lic._dh_muqeem_check_activation())
        self.assertEqual(self._lock_state(), "active")
        # the automatic check runs at most once an hour
        set_param(self.env, "dh_muqeem.license_token", self._token_ending(-8))
        with patch(POST) as m:
            with self.assertRaises(RedirectWarning):
                self.lic._dh_muqeem_check_activation()
            m.assert_not_called()

    def test_renewal_checkout_and_refresh_button(self):
        set_param(self.env, "dh_muqeem.license_token", self._token_ending(10))
        wiz = self.env["muqeem.activation.wizard"].create(
            {"pay_email": "it@acme.sa", "pay_mobile": "0551234567", "pay_company": "Acme"})
        with patch(POST, return_value=fake_response(200, {"reference": "MUQ-2", "renewal": True, "checkout_url":
                                                          "https://ksa.paymob.com/unifiedcheckout/?x=2"})):
            self.assertEqual(wiz.action_pay()["type"], "ir.actions.act_url")
        with patch(POST, return_value=fake_response(200, {"already_activated": True, "expires_at": "2027-11-16"})):
            self.assertIn("2027-11-16", wiz.action_pay()["params"]["message"])
        with patch(POST, return_value=fake_response(200, {"valid": True, "state": "paid", "expires_at": "2027-11-26",
                                                          "token": self._token_ending(375)})):
            self.assertEqual(wiz.action_refresh()["params"]["type"], "success")
        self.assertFalse(self.env["muqeem.activation.wizard"].create({}).renew_due)

    def test_price_follows_digital_harbor(self):
        muqeem_license._price_cache.clear()
        with patch(POST, return_value=fake_response(200, {"price": 1725.5, "currency": "SAR"})) as m:
            self.assertEqual(self.env["muqeem.activation.wizard"].create({}).price_text, "1,725.50 SAR")
            self.env["muqeem.activation.wizard"].create({}).price_text  # cached: no second call
        self.assertEqual(m.call_count, 1)
        self.assertTrue(m.call_args.args[0].endswith("/dh_license/muqeem/price"))
        muqeem_license._price_cache.clear()
        with patch(POST, side_effect=requests.exceptions.ConnectionError("down")):
            self.assertFalse(self.env["muqeem.activation.wizard"].create({}).price_text)
        muqeem_license._price_cache.clear()

    def test_connect_and_remove_integration_user(self):
        self.env.company.sudo().write({"muqeem_activation_key": "DHMQ-%s.%s" % (KEY_ID, SECRET)})
        Wizard = self.env["muqeem.activation.wizard"]
        wiz = Wizard.create({"muqeem_username": " odoo-integration ", "muqeem_password": "s3cret"})
        with patch(REQ, return_value=fake_response(200, {"ok": True, "onboarded": True,
                                                         "muqeem_user": "odoo-integration"})) as m:
            wiz.action_save_credentials()
        self.assertEqual(m.call_args.args[0], "PUT")
        self.assertFalse(wiz.muqeem_password)  # never kept in this database
        company = self.env.company.sudo()
        self.assertEqual((company.muqeem_login_user, company.muqeem_login_date),
                         ("odoo-integration", fields.Date.today()))
        connected = Wizard.create({})
        self.assertEqual((connected.muqeem_login_user, connected.muqeem_login_date),
                         ("odoo-integration", fields.Date.to_string(fields.Date.today())))
        # Muqeem refuses the login: nothing changes, the user sees why
        wiz2 = Wizard.create({"muqeem_username": "x", "muqeem_password": "y"})
        with patch(REQ, return_value=fake_response(400, {"code": "DH-MUQEEM-LOGIN",
                                                         "message": "Muqeem did not accept this username or password."})):
            with self.assertRaises(UserError):
                wiz2.action_save_credentials()
        self.assertEqual(company.muqeem_login_user, "odoo-integration")
        with patch(REQ, return_value=fake_response(200, {"ok": True, "onboarded": False})) as m:
            Wizard.create({}).action_remove_credentials()
        self.assertEqual(m.call_args.args[0], "DELETE")
        self.assertFalse(company.muqeem_login_user)
        # Test Connection picks up the user saved before this version
        with patch(REQ, return_value=fake_response(200, {"tenant": "Acme", "environment": "sandbox", "services": [],
                                                         "onboarded": True, "muqeem_user": "legacy-user"})):
            self.env["muqeem.api"]._muqeem_test_connection()
        self.assertEqual(company.muqeem_login_user, "legacy-user")
