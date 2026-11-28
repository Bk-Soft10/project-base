# Copyright 2026 Digital Harbor (https://digitalharbor.com.sa)
# License OPL-1 (https://www.odoo.com/documentation/master/legal/licenses.html).
"""Employee self-service: request -> manager approval -> Muqeem -> result back to the employee."""
import base64
from unittest.mock import patch

from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user

from .common import activate_for_tests
from ..models.odoo_compat import set_param
from .test_muqeem import KEY_ID, PDF, REQ, SECRET, fake_response


@tagged("post_install", "-at_install", "muqeem")
class TestMuqeemApproval(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env.company.write({"muqeem_activation_key": "DHMQ-%s.%s" % (KEY_ID, SECRET), "muqeem_environment": "production"})
        set_param(cls.env, "dh_muqeem.gateway_url", False)
        activate_for_tests(cls)
        cls.u_emp = new_test_user(cls.env, "mq_emp", groups="base.group_user", name="Salim Employee")
        cls.u_mgr = new_test_user(cls.env, "mq_mgr", groups="base.group_user", name="Majed Manager")
        cls.u_other = new_test_user(cls.env, "mq_other", groups="base.group_user", name="Other Employee")
        Emp = cls.env["hr.employee"]
        cls.e_mgr = Emp.create({"name": "Majed Manager", "user_id": cls.u_mgr.id})
        cls.e_emp = Emp.create({"name": "Salim Employee", "user_id": cls.u_emp.id, "parent_id": cls.e_mgr.id,
                                "muqeem_iqama_number": "2123123123", "passport_id": "A1234567"})
        Emp.create({"name": "Other Employee", "user_id": cls.u_other.id})

    def _new(self, user=None, **vals):
        vals.setdefault("service", "er_issue")
        Req = self.env["muqeem.request"].with_user(user or self.u_emp).with_context(default_self_service=True)
        return Req.create(vals)

    def test_employee_request_prefilled(self):
        req = self._new(visa_duration=10)
        self.assertTrue(req.self_service)
        self.assertEqual(req.employee_id, self.e_emp)
        self.assertEqual((req.iqama_number, req.passport_number), ("2123123123", "A1234567"))
        self.assertEqual(req.state, "draft")

    def test_employee_limits(self):
        with self.assertRaises(UserError):
            self._new(service="iqama_transfer")
        # cannot file a request for somebody else
        req = self._new(employee_id=self.e_mgr.id)
        self.assertEqual(req.employee_id, self.e_emp)
        # cannot send directly nor fake the state
        with self.assertRaises(AccessError):
            req.action_send()
        with self.assertRaises(UserError):
            req.write({"state": "done"})
        # service list offered to employees is limited
        services = dict(self.env["muqeem.request"].with_user(self.u_emp).fields_get(["service"])["service"]["selection"])
        self.assertIn("er_issue", services)
        self.assertNotIn("iqama_transfer", services)

    def test_visibility(self):
        req = self._new()
        Req = self.env["muqeem.request"]
        self.assertEqual(Req.with_user(self.u_emp).search([("id", "=", req.id)]), req)
        self.assertFalse(Req.with_user(self.u_other).search([("id", "=", req.id)]))
        self.assertFalse(Req.with_user(self.u_mgr).search([("id", "=", req.id)]))  # not submitted yet
        req.action_submit()
        self.assertTrue(Req.with_user(self.u_mgr).search([("id", "=", req.id)]))
        self.assertEqual(req.with_user(self.u_mgr).employee_id.display_name, "Salim Employee")

    def test_submit_approve_send(self):
        req = self._new(visa_duration=10)
        req.action_submit()
        self.assertEqual((req.state, req.approver_id), ("to_approve", self.u_mgr))
        todo = req.sudo().activity_ids
        self.assertEqual(todo.user_id, self.u_mgr)
        self.assertFalse(req.can_approve)  # the employee cannot approve himself
        with self.assertRaises(AccessError):
            req.action_approve()
        with self.assertRaises(AccessError):
            req.with_user(self.u_other).action_approve()

        with patch(REQ, side_effect=[fake_response(200, {
            "iqamaNumber": "2123123123", "visaNumber": "25174945", "ervisaPDF": base64.b64encode(PDF).decode(),
        })]):
            req.with_user(self.u_mgr).action_approve()
        req.invalidate_recordset() if hasattr(req, "invalidate_recordset") else req.invalidate_cache()
        self.assertEqual(req.state, "done")
        self.assertEqual((req.approved_by_id, req.result_visa_number), (self.u_mgr, "25174945"))
        self.assertFalse(req.sudo().activity_ids)
        # the result goes back to the employee, PDF included
        msgs = req.sudo().message_ids.filtered(lambda m: self.u_emp.partner_id in m.partner_ids)
        self.assertTrue(any("25174945" in (m.body or "") and m.attachment_ids for m in msgs))
        self.assertEqual(bytes(req.with_user(self.u_emp).attachment_id.sudo().raw), PDF)

    def test_refuse_and_resubmit(self):
        req = self._new()
        req.action_submit()
        wiz = self.env["muqeem.request.refuse"].with_user(self.u_mgr).create({"request_id": req.id, "reason": "Busy season"})
        wiz.action_confirm()
        self.assertEqual((req.state, req.refuse_reason), ("refused", "Busy season"))
        self.assertTrue(req.sudo().message_ids.filtered(lambda m: self.u_emp.partner_id in m.partner_ids))
        req.action_reset_draft()
        req.write({"visa_duration": 14})
        req.action_submit()
        self.assertEqual((req.state, req.refuse_reason), ("to_approve", False))

    def test_no_manager_goes_to_muqeem_admin(self):
        self.e_emp.parent_id = False
        req = self._new()
        req.action_submit()
        self.assertFalse(req.approver_id)
        self.assertTrue(req.sudo().activity_ids)
        admin = self.env.ref("base.user_admin")
        with patch(REQ, side_effect=[fake_response(200, {"visaNumber": "1"})]):
            req.with_user(admin).action_approve()
        self.assertEqual(req.state, "done")

    def test_incomplete_after_approval_goes_to_officers(self):
        req = self._new(service="passport_extend", new_passport_expiry_date="2030-01-01")
        req.action_submit()
        req.sudo().write({"passport_number": False})  # data became incomplete
        req.with_user(self.u_mgr).action_approve()
        self.assertEqual(req.state, "approved")
        self.assertTrue(req.error_message)
