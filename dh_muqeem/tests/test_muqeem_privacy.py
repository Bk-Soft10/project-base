# Copyright 2026 Digital Harbor (https://digitalharbor.com.sa)
# License OPL-1 (https://www.odoo.com/documentation/master/legal/licenses.html).
"""Personal data protection: retention period and erasure requests."""
from odoo.exceptions import UserError
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user

from .common import activate_for_tests


@tagged("post_install", "-at_install", "muqeem")
class TestMuqeemPrivacy(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        activate_for_tests(cls)
        cls.emp = cls.env["hr.employee"].create({"name": "Privacy Employee", "muqeem_iqama_number": "2123123123",
                                                 "muqeem_translated_name": "PRIVACY EMPLOYEE"})

    def _request(self, state, **vals):
        req = self.env["muqeem.request"].create(dict({
            "service": "er_issue", "employee_id": self.emp.id, "iqama_number": "2123123123",
            "passport_number": "A1234567", "visa_duration": 10}, **vals))
        att = self.env["ir.attachment"].create({"name": "visa.pdf", "res_model": req._name, "res_id": req.id,
                                                "raw": b"%PDF-1.4 test"})
        req.write({"state": state, "request_json": '{"iqamaNumber": "2123123123"}', "response_json": "{}",
                   "result_visa_number": "9001", "attachment_id": att.id})
        return req

    def _age(self, req, days):
        self.env.cr.execute("UPDATE muqeem_request SET create_date = now() - make_interval(days => %s) WHERE id = %s",
                            (days, req.id))
        req.invalidate_recordset() if hasattr(req, "invalidate_recordset") else req.invalidate_cache()

    def test_retention_clears_old_finished_requests(self):
        self.env.company.write({"muqeem_retention_days": 30, "muqeem_retention_documents": False})
        old, recent, pending = self._request("done"), self._request("done"), self._request("to_approve")
        self._age(old, 31)
        self._age(pending, 31)
        self.env["muqeem.request"]._cron_muqeem_retention()
        self.assertTrue(old.personal_data_purged)
        self.assertEqual((old.iqama_number, old.passport_number, old.request_json, old.result_visa_number),
                         (False, False, False, False))
        self.assertEqual((old.state, old.employee_id, old.service), ("done", self.emp, "er_issue"))  # audit trail
        self.assertTrue(old.attachment_id)  # documents kept unless asked
        self.assertEqual(recent.iqama_number, "2123123123")
        self.assertEqual(pending.iqama_number, "2123123123")  # still being processed
        if "mail.tracking.value" in self.env:
            tracked = self.env["mail.tracking.value"].sudo().search_count([
                ("mail_message_id.model", "=", old._name), ("mail_message_id.res_id", "=", old.id),
                ("new_value_char", "=", "2123123123")])
            self.assertFalse(tracked)
        # 0 keeps everything
        self.env.company.muqeem_retention_days = 0
        self._age(recent, 400)
        self.env["muqeem.request"]._cron_muqeem_retention()
        self.assertFalse(recent.personal_data_purged)

    def test_erasure_request(self):
        done, draft = self._request("done"), self._request("draft")
        user = new_test_user(self.env, "mq_plain", groups="base.group_user,hr.group_hr_user")
        with self.assertRaises(UserError):
            self.emp.with_user(user).action_muqeem_erase_personal_data()
        self.emp.action_muqeem_erase_personal_data()
        self.assertFalse(draft.exists())
        self.assertTrue(done.personal_data_purged)
        self.assertFalse(done.attachment_id)
        self.assertFalse(self.env["ir.attachment"].search_count([("res_model", "=", done._name), ("res_id", "=", done.id)]))
        self.assertEqual((self.emp.muqeem_iqama_number, self.emp.muqeem_translated_name), (False, False))
