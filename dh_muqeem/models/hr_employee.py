from odoo import _, fields, models
from odoo.exceptions import UserError

from .muqeem_request import BORDER_RE, IQAMA_RE, SERVICES
from .odoo_compat import count_by

# Services that act on a visa issued earlier: prefill the employee's latest one.
VISA_SOURCE = {"er_extend": "er_issue", "er_cancel": "er_issue", "er_reprint": "er_issue", "fe_cancel": "fe_issue"}


class HrEmployee(models.Model):
    _inherit = "hr.employee"

    muqeem_iqama_number = fields.Char(
        "Iqama Number", groups="hr.group_hr_user", tracking=True, copy=False,
        help="10 digits, starting with 2.",
    )
    muqeem_border_number = fields.Char(
        "Border Number", groups="hr.group_hr_user", tracking=True, copy=False,
        help="10 digits, starting with 3, 4 or 5 (visitors, before iqama issuance).",
    )
    muqeem_iqama_expiry_date = fields.Date("Iqama Expiry Date", groups="hr.group_hr_user", tracking=True)
    muqeem_iqama_expiry_hijri = fields.Char("Iqama Expiry (Hijri)", groups="hr.group_hr_user")
    muqeem_translated_name = fields.Char("Translated Name (Muqeem)", groups="hr.group_hr_user")
    muqeem_occupation = fields.Char("Muqeem Occupation", groups="hr.group_hr_user")
    muqeem_sandbox_employee = fields.Boolean(
        "Muqeem Sandbox Test Employee", groups="hr.group_hr_user", copy=False,
        help="Test record for the Muqeem sandbox. Deleted by 'Purge Sandbox Data'. "
             "Only such employees are updated from sandbox responses.",
    )
    muqeem_request_ids = fields.One2many("muqeem.request", "employee_id", groups="hr.group_hr_user")
    muqeem_request_count = fields.Integer(compute="_compute_muqeem_request_count", groups="hr.group_hr_user")

    def _compute_muqeem_request_count(self):
        counts = count_by(self.env["muqeem.request"], [("employee_id", "in", self.ids)], "employee_id")
        for emp in self:
            emp.muqeem_request_count = counts.get(emp.id, 0)

    def action_view_muqeem_requests(self):
        self.ensure_one()
        action = self.env["ir.actions.act_window"]._for_xml_id("dh_muqeem.action_muqeem_request")
        action["domain"] = [("employee_id", "=", self.id)]
        action["context"] = {"default_employee_id": self.id}
        return action

    def action_new_muqeem_request(self):
        """Open a new Muqeem request for this employee, prefilled for the service in the button context."""
        self.ensure_one()
        service = self.env.context.get("muqeem_service")
        if service not in SERVICES:
            raise UserError(_("Unknown Muqeem service."))
        emp = self.sudo()
        iqama = emp.muqeem_iqama_number or emp.identification_id or ""
        border = emp.muqeem_border_number or ""
        ctx = {k: v for k, v in self.env.context.items() if not k.startswith("default_") and k != "muqeem_service"}
        ctx.update({
            "default_service": service,
            "default_employee_id": emp.id,
            "default_company_id": emp.company_id.id or self.env.company.id,
            "default_iqama_number": iqama if IQAMA_RE.match(iqama) else False,
            "default_border_number": border if BORDER_RE.match(border) else False,
            "default_passport_number": emp.passport_id or False,
        })
        if service in VISA_SOURCE:
            last = self.env["muqeem.request"].search([
                ("employee_id", "=", emp.id), ("service", "=", VISA_SOURCE[service]),
                ("state", "=", "done"), ("result_visa_number", "!=", False),
            ], limit=1)
            ctx["default_visa_number"] = last.result_visa_number or False
        return {
            "type": "ir.actions.act_window",
            "name": SERVICES[service],
            "res_model": "muqeem.request",
            "view_mode": "form",
            "views": [(False, "form")],
            "target": "current",
            "context": ctx,
        }
