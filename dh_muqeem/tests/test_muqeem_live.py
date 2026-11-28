# Copyright 2026 Digital Harbor (https://digitalharbor.com.sa)
# License OPL-1 (https://www.odoo.com/documentation/master/legal/licenses.html).
"""Live end-to-end tests: Odoo -> Digital Harbor gateway -> Muqeem sandbox.

Not part of the standard test run. Execute with:

    DH_GATEWAY_URL=https://... DH_ACTIVATION_KEY=DHMQ-... \
    odoo-bin ... -u dh_muqeem --test-tags muqeem_live/dh_muqeem

The gateway tenant must be on the sandbox environment. The sandbox data comes from
the official Postman collection (iqama 2123123123, border 3123123123 / 4123123123).
"""
import os
from datetime import date, timedelta
from unittest import SkipTest

from odoo.tests import TransactionCase, tagged

from .common import activate_for_tests
from ..models.odoo_compat import set_param


@tagged("-standard", "post_install", "-at_install", "muqeem_live")
class TestMuqeemLive(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        if not os.environ.get("DH_ACTIVATION_KEY"):
            raise SkipTest("DH_ACTIVATION_KEY environment variable not set")
        activate_for_tests(cls)
        if os.environ.get("DH_GATEWAY_URL"):
            set_param(cls.env, "dh_muqeem.gateway_url", os.environ["DH_GATEWAY_URL"])
        cls.env.company.write({
            "muqeem_activation_key": os.environ["DH_ACTIVATION_KEY"],
            "muqeem_moi_number": "7100097737",
        })
        status = cls.env["muqeem.api"]._muqeem_test_connection()
        assert status["environment"] == "sandbox", "live tests must run against a sandbox tenant"
        cls.env["muqeem.lookup"]._muqeem_sync()
        cls.employee = cls.env["hr.employee"].create({
            "name": "NASSERAZIZ AZIZNASSER", "muqeem_iqama_number": "2123123123", "passport_id": "F45646567",
            "muqeem_sandbox_employee": True,
        })
        L = cls.env["muqeem.lookup"]
        cls.city = L.search([("lookup_type", "=", "city"), ("name_ar", "=", "أمستردام")], limit=1)
        cls.country = L.search([("lookup_type", "=", "country"), ("code", "=", "519")], limit=1)
        cls.single = L.search([("lookup_type", "=", "marital"), ("code", "=", "1")], limit=1)
        cls.married = L.search([("lookup_type", "=", "marital"), ("code", "=", "2")], limit=1)
        cls.tunisia = L.search([("lookup_type", "=", "country"), ("code", "=", "201")], limit=1)
        cls.loc321 = L.search([("lookup_type", "=", "city"), ("code", "=", "321")], limit=1)

    def _send(self, **vals):
        if "border_number" not in vals and "employee_id" not in vals:
            vals["employee_id"] = self.employee.id
        req = self.env["muqeem.request"].create(vals)
        req._onchange_employee_id()
        req.action_send()
        print("LIVE %-16s state=%-6s visa=%s ref=%s pdf=%s err=%s" % (
            req.service, req.state, req.result_visa_number, req.result_reference,
            bool(req.attachment_id), req.error_message))
        return req

    def assertDone(self, req):
        self.assertEqual(req.state, "done", req.error_message)

    def test_00_lookups(self):
        L = self.env["muqeem.lookup"]
        self.assertGreater(L.search_count([("lookup_type", "=", "city")]), 1000)
        self.assertGreater(L.search_count([("lookup_type", "=", "country")]), 200)
        self.assertTrue(self.city and self.country and self.single)

    def test_er(self):
        r = self._send(service="er_issue", visa_type="1", visa_duration=7)
        self.assertDone(r)
        self.assertTrue(r.result_visa_number)
        self.assertTrue(r.attachment_id, "ER visa PDF should be attached")
        self.assertDone(self._send(service="er_issue", visa_type="1", duration_mode="return_before", return_before="1449-12-12"))
        self.assertDone(self._send(service="er_extend", visa_number="25174945", visa_type="1", visa_duration=7))
        self.assertDone(self._send(service="er_extend", visa_number="25174945", visa_type="1",
                                   duration_mode="return_before", return_before="1449-12-12"))
        self.assertDone(self._send(service="er_cancel", visa_number="25174945"))
        r = self._send(service="er_reprint", visa_number="25174945")
        self.assertDone(r)

    def test_er_business_error(self):
        r = self._send(service="er_issue", employee_id=False, iqama_number="2999999999", visa_duration=7)
        self.assertEqual(r.state, "failed")
        self.assertTrue(r.error_message.startswith("[MQM-"), r.error_message)

    def test_fe(self):
        r = self._send(service="fe_issue")
        self.assertDone(r)
        self.assertTrue(r.result_visa_number)
        self.assertDone(self._send(service="fe_cancel", visa_number="25174946"))
        self.assertDone(self._send(
            service="fe_probation", border_number="4123123124", birth_country_id=self.tunisia.id,
            marital_status_id=self.married.id, passport_issue_city_id=self.city.id,
            tr_first_name="Salem", tr_father_name="Ali", tr_family_name="Khaled",
        ))

    def test_occupation(self):
        self.assertDone(self._send(service="occ_check"))
        self.assertDone(self._send(service="occ_change"))

    def test_iqama(self):
        self.assertDone(self._send(
            service="iqama_issue", border_number="3123123123", iqama_duration="12",
            birth_country_id=self.country.id, marital_status_id=self.single.id, passport_issue_city_id=self.city.id,
            tr_first_name="ayoub", tr_father_name="ahmed", tr_grandfather_name="saad", tr_family_name="alfawzan",
        ))
        r = self._send(service="iqama_renew", iqama_duration="12")
        self.assertDone(r)
        self.assertTrue(self.employee.muqeem_iqama_expiry_date)
        self.assertDone(self._send(service="iqama_transfer", new_sponsor_id="7100097737"))
        self.assertDone(self._send(service="iqama_missing", missing_city_id=self.city.id,
                                   missing_country_id=self.country.id, missing_date="2024-12-05"))
        self.assertDone(self._send(service="iqama_replace"))
        self.assertDone(self._send(service="iqama_drop"))

    def test_name_visit_passport(self):
        self.assertDone(self._send(service="name_update", tr_first_name="First", tr_father_name="Second",
                                   tr_grandfather_name="Third", tr_family_name="Last"))
        self.assertDone(self._send(service="visit_extend", border_number="4123123123"))
        future = date.today() + timedelta(days=730)
        self.assertDone(self._send(service="passport_extend", new_passport_expiry_date=future))
        self.assertDone(self._send(
            service="passport_renew", new_passport_number="A123456", new_passport_issue_date="2021-01-01",
            new_passport_expiry_date=future, new_passport_issue_location_id=self.loc321.id,
        ))

    def test_reports(self):
        for vals in (
            dict(service="rpt_muqeem", language="en"),
            dict(service="rpt_visitor", border_number="4123123123", language="en"),
            dict(service="rpt_active", moi_number="7100097737"),
            dict(service="rpt_travel", id_type="1", date_from="2019-03-02", date_to="2019-04-26"),
        ):
            r = self._send(**vals)
            self.assertDone(r)
            self.assertTrue(r.attachment_id, "%s should return a PDF" % vals["service"])
        r = self._send(service="rpt_services", page_size=5, date_from="2026-01-01")
        self.assertDone(r)
        self.assertTrue(r.result_summary)
