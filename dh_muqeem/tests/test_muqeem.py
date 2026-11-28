# Copyright 2026 Digital Harbor (https://digitalharbor.com.sa)
# License OPL-1 (https://www.odoo.com/documentation/master/legal/licenses.html).
"""Offline tests: the gateway HTTP layer is mocked, no network access needed."""
import base64
import hashlib
import hmac
import json
from unittest.mock import patch

import requests

from odoo.exceptions import UserError, ValidationError
from odoo.tests import TransactionCase, tagged

from ..models.muqeem_api import GATEWAY_URL, parse_muqeem_error
from .common import activate_for_tests
from ..models.odoo_compat import get_param, set_param

PDF = b"%PDF-1.5\n%fake\n"
KEY_ID, SECRET = "abcd1234abcd1234", "s3cret-value"
REQ = "odoo.addons.dh_muqeem.models.muqeem_api.requests.request"


def fake_response(status=200, body=None, content_type="application/json", content=None, headers=None,
                  environment="production"):
    r = requests.Response()
    r.status_code = status
    if content is None:
        content = json.dumps(body).encode() if body is not None else b""
    r._content = content
    r.headers.update({"Content-Type": content_type, **(headers or {})})
    if environment:
        r.headers["X-DH-Environment"] = environment
    r.reason = "OK" if status < 400 else "Error"
    return r


@tagged("post_install", "-at_install", "muqeem")
class TestMuqeem(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.company.write({"muqeem_activation_key": "DHMQ-%s.%s" % (KEY_ID, SECRET), "muqeem_environment": "production"})
        set_param(cls.env, "dh_muqeem.gateway_url", False)
        activate_for_tests(cls)
        cls.employee = cls.env["hr.employee"].create({"name": "Nasser Test", "muqeem_iqama_number": "2123123123"})
        cls.Lookup = cls.env["muqeem.lookup"]
        cls.city = cls._lookup("city", "2", name_ar="أمستردام", name_en="Amsterdam")
        cls.country = cls._lookup("country", "519", name_en="Netherlands")
        cls.single = cls._lookup("marital", "1", name_en="Single")

    @classmethod
    def _lookup(cls, ltype, code, **vals):
        """Reuse lookups already synced in the database, create them otherwise."""
        rec = cls.Lookup.with_context(active_test=False).search([("lookup_type", "=", ltype), ("code", "=", code)])
        if rec:
            rec.write(dict(vals, active=True))
            return rec
        return cls.Lookup.create(dict(vals, lookup_type=ltype, code=code))

    def _req(self, **vals):
        vals.setdefault("employee_id", self.employee.id)
        req = self.env["muqeem.request"].create(vals)
        req._onchange_employee_id()
        return req

    # --------------------------------------------------------------- errors
    def test_parse_business_error(self):
        err = parse_muqeem_error(fake_response(400, {
            "status": 400, "code": "MQM-B-0104", "message": {"ar": "خطأ في البيانات المدخلة", "en": "Error in input data "},
        }, "application/problem+json"))
        self.assertEqual(err.code, "MQM-B-0104")
        self.assertIn("Error in input data", err.message)
        self.assertIn("خطأ", err.message)

    def test_parse_validation_error(self):
        err = parse_muqeem_error(fake_response(400, {
            "code": "MQM-I-0003", "message": "error.validation",
            "fieldErrors": [{"field": "iqamaNumber", "code": "Pattern", "message": "Iqama Number is a 10 digits number"}],
        }, "application/problem+json"))
        self.assertIn("iqamaNumber: Iqama Number is a 10 digits number", err.message)
        self.assertNotIn("error.validation", err.message)

    def test_parse_non_json_error(self):
        err = parse_muqeem_error(fake_response(404, content=b"No Mapping", content_type="text/plain"))
        self.assertIn("404", err.message)

    # ------------------------------------------------------------- payloads
    def test_payload_er_issue_duration(self):
        req = self._req(service="er_issue", visa_type="1", visa_duration=7)
        self.assertEqual(req._build_payload()[0], {"iqamaNumber": "2123123123", "visaType": 1, "visaDuration": 7})

    def test_payload_er_issue_return_before(self):
        req = self._req(service="er_issue", visa_type="2", duration_mode="return_before", return_before="1449-12-12")
        self.assertEqual(req._build_payload()[0], {"iqamaNumber": "2123123123", "visaType": 2, "returnBefore": "1449-12-12"})
        req.return_before = "2029-12-12"
        with self.assertRaises(UserError):
            req._build_payload()

    def test_payload_er_min_duration(self):
        req = self._req(service="er_issue", visa_duration=3)
        with self.assertRaises(UserError):
            req._build_payload()

    def test_payload_iqama_issue_uses_arabic_city_name(self):
        req = self._req(
            service="iqama_issue", employee_id=False, border_number="3123123123", iqama_duration="12",
            birth_country_id=self.country.id, marital_status_id=self.single.id, passport_issue_city_id=self.city.id,
            tr_first_name="ayoub", tr_family_name="alfawzan",
        )
        payload = req._build_payload()[0]
        self.assertEqual(payload["passportIssueCity"], "أمستردام")
        self.assertEqual(payload["lkBirthCountry"], "519")
        self.assertEqual(payload["iqamaDuration"], "12")
        self.assertNotIn("iqamaNumber", payload)

    def test_payload_services_report_params(self):
        req = self._req(service="rpt_services", employee_id=False, page_size=10)
        payload, params = req._build_payload()
        self.assertEqual(payload, {})
        self.assertEqual(params["size"], 10)

    def test_identifier_constraints(self):
        with self.assertRaises(ValidationError):
            self._req(service="fe_issue", employee_id=False, iqama_number="1234")
        with self.assertRaises(ValidationError):
            self._req(service="visit_extend", employee_id=False, border_number="2123123123")

    # ------------------------------------------------------------ execution
    def _patch(self, responses):
        return patch(REQ, side_effect=list(responses))

    def _assert_signed(self, call, method, path):
        args, kw = call
        self.assertEqual(args[0], method)
        self.assertEqual(args[1], GATEWAY_URL + path)
        h = kw["headers"]
        database = get_param(self.env, "database.uuid")
        self.assertEqual(h["X-DH-Key"], KEY_ID)
        self.assertEqual(h["X-DH-Database"], database)
        body = kw.get("data") or b""
        canonical = "\n".join([method, path, h["X-DH-Timestamp"], h["X-DH-Nonce"], database,
                               hashlib.sha256(body).hexdigest()])
        self.assertEqual(h["X-DH-Signature"], hmac.new(SECRET.encode(), canonical.encode(), hashlib.sha256).hexdigest())
        self.assertNotIn(SECRET, json.dumps(h))
        return json.loads(body) if body else None

    def test_employee_new_request_button(self):
        """Employee buttons open a request prefilled with the employee, service and identifiers."""
        emp = self.employee.with_context(muqeem_service="iqama_renew")
        action = emp.action_new_muqeem_request()
        ctx = action["context"]
        self.assertEqual((action["res_model"], ctx["default_service"]), ("muqeem.request", "iqama_renew"))
        self.assertEqual(ctx["default_employee_id"], self.employee.id)
        self.assertEqual(ctx["default_iqama_number"], "2123123123")
        self.assertNotIn("muqeem_service", ctx)
        req = self.env["muqeem.request"].with_context(**ctx).create({})
        self.assertEqual((req.service, req.employee_id, req.iqama_number), ("iqama_renew", self.employee, "2123123123"))
        # extend / cancel reuse the employee's latest issued visa number
        self.env["muqeem.request"].create({
            "service": "er_issue", "employee_id": self.employee.id, "iqama_number": "2123123123",
            "state": "done", "result_visa_number": "25174945",
        })
        ctx = self.employee.with_context(muqeem_service="er_extend").action_new_muqeem_request()["context"]
        self.assertEqual(ctx["default_visa_number"], "25174945")
        with self.assertRaises(UserError):
            self.employee.with_context(muqeem_service="nope").action_new_muqeem_request()

    def test_not_activated(self):
        self.company.muqeem_activation_key = False
        with self.assertRaises(UserError):
            self._req(service="fe_issue").action_send()

    def test_send_er_issue_success(self):
        req = self._req(service="er_issue", visa_duration=7)
        with self._patch([fake_response(200, {
            "residentName": "NASSER", "iqamaNumber": "2123123123", "visaNumber": "25174945",
            "visaType": "1", "visaDuration": 7, "ervisaPDF": base64.b64encode(PDF).decode(),
        })]) as m_req:
            req.action_send()
        self.assertEqual(req.state, "done")
        self.assertEqual(req.result_visa_number, "25174945")
        self.assertEqual(bytes(req.attachment_id.raw), PDF)
        self.assertNotIn("JVBER", req.response_json)  # base64 PDF is not duplicated in the log
        body = self._assert_signed(m_req.call_args, "POST", "/v1/services/er_issue")
        self.assertEqual(body, {"iqamaNumber": "2123123123", "visaType": 1, "visaDuration": 7})
        self.assertEqual(m_req.call_args.kwargs["headers"]["X-DH-Request-Id"], req.gateway_request_id)
        # nothing Muqeem-specific leaves Odoo
        sent = json.dumps(m_req.call_args.kwargs["headers"]) + m_req.call_args.args[1]
        for secret_word in ("INTEGRATOR", "app-key", "app-id", "/api/v1"):
            self.assertNotIn(secret_word, sent)

    def test_gateway_url_override(self):
        set_param(self.env, "dh_muqeem.gateway_url", "http://127.0.0.1:8480/")
        req = self._req(service="fe_issue")
        with self._patch([fake_response(200, {"mainResident": {"visaNumber": "1"}})]) as m_req:
            req.action_send()
        self.assertEqual(m_req.call_args.args[1], "http://127.0.0.1:8480/v1/services/fe_issue")

    def test_send_failure_is_recorded(self):
        req = self._req(service="fe_issue")
        with self._patch([fake_response(400, {
            "code": "MQM-B-0104", "message": {"ar": "خطأ", "en": "Error in input data"},
        }, "application/problem+json")]):
            action = req.action_send()
        self.assertEqual(req.state, "failed")
        self.assertIn("MQM-B-0104", req.error_message)
        self.assertEqual(action["params"]["type"], "danger")
        req.action_reset_draft()
        self.assertEqual(req.state, "draft")

    def test_license_errors_shown(self):
        req = self._req(service="fe_issue")
        with self._patch([fake_response(403, {"code": "DH-LICENSE-EXPIRED", "message": {
                "en": "This subscription has expired. Contact Digital Harbor.", "ar": "انتهى هذا الاشتراك"}},
                environment=None)]):
            req.action_send()
        self.assertEqual(req.state, "failed")
        self.assertIn("DH-LICENSE-EXPIRED", req.error_message)
        self.assertIn("Contact Digital Harbor", req.error_message)

    def test_report_params_signed_in_query(self):
        req = self._req(service="rpt_services", employee_id=False, page_size=10)
        with self._patch([fake_response(200, [{"requestNumber": "1", "type": "ER_ISSUE"}])]) as m_req:
            req.action_send()
        self.assertEqual(req.state, "done")
        self._assert_signed(m_req.call_args, "POST",
                            "/v1/services/rpt_services?page=0&size=10&sort=transactionDate%2CDESC")

    def test_pdf_report_attached(self):
        req = self._req(service="rpt_muqeem", language="en")
        with self._patch([fake_response(200, content=PDF, content_type="application/pdf")]):
            req.action_send()
        self.assertEqual(req.state, "done")
        self.assertEqual(req.attachment_id.mimetype, "application/pdf")

    def test_iqama_renew_updates_employee(self):
        req = self._req(service="iqama_renew", iqama_duration="12")
        with self._patch([fake_response(200, {
            "iqamaNumber": "2123123123", "versionNumber": "1",
            "newIqamaExpiryDateHij": "1442-04-04", "newIqamaExpiryDateGre": "2020-11-19",
        })]):
            req.action_send()
        self.assertEqual(str(self.employee.muqeem_iqama_expiry_date), "2020-11-19")
        self.assertEqual(self.employee.muqeem_iqama_expiry_hijri, "1442-04-04")

    def test_passport_renew_updates_employee(self):
        req = self._req(
            service="passport_renew", passport_number="F45646567", new_passport_number="A123456",
            new_passport_issue_date="2021-01-01", new_passport_expiry_date="2030-11-02",
            new_passport_issue_location_id=self.city.id,
        )
        with self._patch([fake_response(200, content=b"true")]):
            req.action_send()
        self.assertEqual(req.state, "done")
        self.assertEqual(self.employee.passport_id, "A123456")
        if "passport_expiration_date" in self.employee._fields:  # Odoo 19+
            self.assertEqual(str(self.employee.passport_expiration_date), "2030-11-02")

    def test_cannot_resend_done(self):
        req = self._req(service="fe_issue")
        req.state = "done"
        with self.assertRaises(UserError):
            req.action_send()

    def test_request_id_unique_and_not_copied(self):
        req = self._req(service="fe_issue")
        self.assertEqual(len(req.gateway_request_id), 32)
        self.assertNotEqual(req.copy().gateway_request_id, req.gateway_request_id)

    def test_status_updates_company(self):
        with self._patch([fake_response(200, {"tenant": "ACME", "environment": "sandbox", "expires_at": 1893456000,
                                              "services": ["fe_issue"], "onboarded": True}, environment="sandbox")]) as m_req:
            data = self.env["muqeem.api"]._muqeem_test_connection()
        self._assert_signed(m_req.call_args, "GET", "/v1/status")
        self.assertEqual(data["tenant"], "ACME")
        self.assertEqual(self.company.muqeem_environment, "sandbox")
        self.assertEqual(self.company.muqeem_subscription, "ACME")
        self.assertEqual(str(self.company.muqeem_subscription_expiry), "2030-01-01")

    def test_lookup_sync(self):
        rows = {
            "city": [{"code": "2", "nameAr": "أمستردام", "nameEn": "Amsterdam"},
                     {"code": "3", "nameAr": "روتردام", "nameEn": "Rotterdam"}],
            "country": [{"code": "519", "nameAr": "هولندا", "nameEn": "Netherlands"}],
            "marital": [{"code": "1", "nameAr": "أعزب", "nameEn": "Single"}],
        }

        def fake_request(method, url, **kw):
            return fake_response(200, rows[url.rsplit("/", 1)[1]])

        with patch(REQ, side_effect=fake_request):
            counts = self.Lookup._muqeem_sync()
        self.assertEqual(counts, {"city": 2, "country": 1, "marital": 1})
        # codes not returned anymore are archived, not deleted
        self.assertEqual(self.Lookup.search_count([("lookup_type", "=", "city")]), 2)
        self.assertEqual(self.country.name_ar, "هولندا")

    def test_sandbox_flag_guard_and_purge(self):
        renew = {"iqamaNumber": "2123123123", "newIqamaExpiryDateHij": "1442-04-04", "newIqamaExpiryDateGre": "2020-11-19"}
        # a real employee is NOT touched by sandbox answers
        req = self._req(service="iqama_renew", iqama_duration="12")
        with self._patch([fake_response(200, renew, environment="sandbox")]):
            req.action_send()
        self.assertTrue(req.is_sandbox)
        self.assertEqual(self.company.muqeem_environment, "sandbox")
        self.assertFalse(self.employee.muqeem_iqama_expiry_date)
        # the sandbox test employee IS updated
        tester = self.env["hr.employee"].create({"name": "Tester", "muqeem_iqama_number": "2123123123",
                                                 "muqeem_sandbox_employee": True})
        req2 = self._req(service="rpt_muqeem", employee_id=tester.id)
        req3 = self._req(service="iqama_renew", employee_id=tester.id)
        with self._patch([fake_response(200, content=PDF, content_type="application/pdf", environment="sandbox"),
                          fake_response(200, renew, environment="sandbox")]):
            (req2 | req3).action_send()
        self.assertEqual(str(tester.muqeem_iqama_expiry_date), "2020-11-19")
        # a production request survives the purge
        prod = self._req(service="fe_issue")
        with self._patch([fake_response(200, {"mainResident": {"visaNumber": "1"}}, environment="production")]):
            prod.action_send()
        self.assertFalse(prod.is_sandbox)
        att = req2.attachment_id
        counts = self.env["muqeem.request"]._muqeem_purge_sandbox()
        self.assertEqual(counts["requests"], 3)
        self.assertEqual(counts["employees"], 1)
        self.assertFalse((req | req2 | req3).exists())
        self.assertFalse(att.exists())
        self.assertFalse(tester.exists())
        self.assertTrue(prod.exists())
        self.assertTrue(self.employee.exists())

    def test_retry_only_when_request_never_reached_gateway(self):
        from urllib3.exceptions import MaxRetryError, ReadTimeoutError

        try:  # urllib3 >= 2
            from urllib3.exceptions import NameResolutionError

            def dns_reason():
                return NameResolutionError("muqeem.digital-harbor.net", None, OSError("Name or service not known"))
        except ImportError:  # urllib3 1.26 (Odoo 15-17 images): DNS failures are NewConnectionError
            from urllib3.exceptions import NewConnectionError

            def dns_reason():
                return NewConnectionError(None, "Failed to establish a new connection: Name or service not known")

        def dns_error():
            reason = dns_reason()
            return requests.exceptions.ConnectionError(MaxRetryError(None, "/v1/services/fe_issue", reason))

        ok = fake_response(200, {"mainResident": {"visaNumber": "25174946"}})
        sleep = "odoo.addons.dh_muqeem.models.muqeem_api.time.sleep"
        # DNS failures are retried, each attempt with a fresh one-time signature
        req = self._req(service="fe_issue")
        with patch(REQ, side_effect=[dns_error(), ok]) as m_req, patch(sleep):
            req.action_send()
        self.assertEqual(req.state, "done")
        self.assertEqual(m_req.call_count, 2)
        nonces = [c.kwargs["headers"]["X-DH-Nonce"] for c in m_req.call_args_list]
        self.assertNotEqual(nonces[0], nonces[1])
        # a read timeout (request may have been processed) is NOT retried
        req2 = self._req(service="fe_issue")
        timeout = requests.exceptions.ReadTimeout(ReadTimeoutError(None, "/", "read timed out"))
        with patch(REQ, side_effect=[timeout, ok]) as m_req, patch(sleep):
            req2.action_send()
        self.assertEqual(req2.state, "failed")
        self.assertIn("may have been processed", req2.error_message)
        self.assertEqual(m_req.call_count, 1)
        # persistent DNS failure gives up after the retries
        req3 = self._req(service="fe_issue")
        with patch(REQ, side_effect=[dns_error() for _ in range(4)]) as m_req, patch(sleep):
            req3.action_send()
        self.assertEqual(req3.state, "failed")
        self.assertIn("Could not reach the Digital Harbor", req3.error_message)
        self.assertEqual(m_req.call_count, 4)
