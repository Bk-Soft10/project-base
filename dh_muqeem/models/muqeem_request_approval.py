# Copyright 2026 Digital Harbor (https://digitalharbor.com.sa)
# License OPL-1 (https://www.odoo.com/documentation/master/legal/licenses.html).
"""Employee self-service: an employee asks for a Muqeem service for himself, his manager approves,
the approved request is sent to Muqeem and the result comes back to the employee."""
from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

# Services an employee may request for himself (anything else goes through HR).
SELF_SERVICES = ("er_issue", "er_extend", "er_cancel", "er_reprint",
                 "passport_extend", "passport_renew", "rpt_muqeem", "rpt_travel")
# Fields a plain employee never sets directly.
PROTECTED = {"state", "approver_id", "approved_by_id", "approval_date", "refuse_reason", "self_service",
             "result_visa_number", "result_reference", "result_summary", "attachment_id",
             "request_json", "response_json", "error_message", "http_status", "is_sandbox", "sent_date"}
TODO = "mail.mail_activity_data_todo"


def _group_users(group):
    users = group.user_ids if "user_ids" in group._fields else group.users
    return users.filtered(lambda u: u.active and not u.share)


class MuqeemRequest(models.Model):
    _inherit = "muqeem.request"

    self_service = fields.Boolean(
        "Employee Request", readonly=True, copy=False,
        help="Requested by the employee for himself: needs approval before it is sent to Muqeem.")
    employee_user_id = fields.Many2one(related="employee_id.user_id", store=True, string="Employee User")
    approver_id = fields.Many2one("res.users", "Approver", readonly=True, copy=False, tracking=True,
                                  help="The employee's manager. Empty: a Muqeem administrator approves.")
    approved_by_id = fields.Many2one("res.users", "Approved By", readonly=True, copy=False)
    approval_date = fields.Datetime(readonly=True, copy=False)
    refuse_reason = fields.Text(readonly=True, copy=False)
    can_approve = fields.Boolean(compute="_compute_can_approve")
    can_withdraw = fields.Boolean(compute="_compute_can_approve")

    # ------------------------------------------------------------------ helpers
    def _is_officer(self):
        return self.env.su or self.env.user.has_group("dh_muqeem.group_muqeem_user")

    def _check_muqeem_officer(self):
        if not self._is_officer():
            raise AccessError(_("Only Muqeem users can send requests directly. Submit it for approval instead."))

    def _is_owner(self):
        return self.employee_user_id == self.env.user

    @api.depends_context("uid")
    @api.depends("state", "approver_id")
    def _compute_can_approve(self):
        is_admin = self.env.su or self.env.user.has_group("dh_muqeem.group_muqeem_manager")
        officer = self._is_officer()
        for rec in self:
            rec.can_approve = rec.state == "to_approve" and (is_admin or rec.approver_id == self.env.user)
            rec.can_withdraw = rec.state == "to_approve" and (officer or rec._is_owner())

    @api.model
    def fields_get(self, *args, **kwargs):
        res = super().fields_get(*args, **kwargs)
        if "service" in res and "selection" in res["service"] and not self._is_officer():
            res["service"]["selection"] = [s for s in res["service"]["selection"] if s[0] in SELF_SERVICES]
        return res

    @api.model
    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        if res.get("self_service") and not res.get("employee_id"):
            res["employee_id"] = self.env.user.employee_id.id or False
        if res.get("employee_id"):
            self._fill_from_employee(res)
        return res

    def _fill_from_employee(self, vals):
        """Complete company and identifiers from the employee file where not given."""
        emp = self.env["hr.employee"].sudo().browse(vals["employee_id"])
        if not vals.get("company_id"):
            vals["company_id"] = emp.company_id.id or self.env.company.id
        if not vals.get("iqama_number"):
            iqama = emp.muqeem_iqama_number or emp.identification_id or ""
            vals["iqama_number"] = iqama if len(iqama) == 10 and iqama.startswith("2") and iqama.isdigit() else False
        if not vals.get("border_number"):
            vals["border_number"] = emp.muqeem_border_number or False
        if not vals.get("passport_number"):
            vals["passport_number"] = emp.passport_id or False
        return vals

    @api.model_create_multi
    def create(self, vals_list):
        if not self._is_officer():
            own = self.env.user.sudo().employee_ids
            for vals in vals_list:
                for key in PROTECTED:
                    vals.pop(key, None)
                vals["self_service"] = True
                if vals.get("employee_id") not in own.ids:
                    if not own:
                        raise UserError(_("Your user is not linked to an employee. Ask HR to link it first."))
                    vals["employee_id"] = own[:1].id
                self._fill_from_employee(vals)
                if vals.get("service", "er_issue") not in SELF_SERVICES:
                    raise UserError(_("You can request this service only through HR."))
            return super(MuqeemRequest, self.sudo()).create(vals_list).sudo(False)
        return super().create(vals_list)

    def write(self, vals):
        if not self._is_officer():
            business = {k for k in vals if not k.startswith(("message_", "activity_", "website_message"))}
            if business & PROTECTED or any(rec.state != "draft" or not rec._is_owner() for rec in self) and business:
                raise UserError(_("You can only change your own requests while they are in draft."))
            if vals.get("service") and vals["service"] not in SELF_SERVICES:
                raise UserError(_("You can request this service only through HR."))
        return super().write(vals)

    # ------------------------------------------------------------------ notifications
    def _employee_partner(self):
        return self.sudo().employee_id.user_id.partner_id

    def _notify_employee(self, body, attachments=None):
        partner = self._employee_partner()
        if not partner:
            return
        self.sudo().message_post(
            body=body, partner_ids=partner.ids, subtype_xmlid="mail.mt_comment",
            attachment_ids=attachments.ids if attachments else None,
        )

    def _approvers(self):
        """Users who get the approval to-do: the manager, else the Muqeem administrators."""
        if self.approver_id:
            return self.approver_id
        admins = _group_users(self.env.ref("dh_muqeem.group_muqeem_manager"))
        return admins.filtered(lambda u: self.company_id in u.company_ids and u.id != self.env.ref("base.user_root").id)

    def _close_todos(self, feedback):
        self.sudo().activity_feedback([TODO], feedback=feedback)

    # ------------------------------------------------------------------ workflow
    def action_submit(self):
        for rec in self:
            if rec.state != "draft":
                raise UserError(_("Only draft requests can be submitted."))
            if not (rec._is_owner() or rec._is_officer()):
                raise AccessError(_("You can only submit your own requests."))
            rec._build_payload()  # validate the fields now, not after approval
            emp = rec.sudo().employee_id
            manager = emp.parent_id.user_id
            approver = manager if manager and manager != emp.user_id else self.env["res.users"]
            rec.sudo().write({"state": "to_approve", "approver_id": approver.id, "refuse_reason": False})
            if emp.user_id:
                rec.sudo().message_subscribe(partner_ids=emp.user_id.partner_id.ids)
            for user in rec._approvers():
                rec.sudo().activity_schedule(
                    TODO, user_id=user.id,
                    summary=_("Approve Muqeem request: %s", dict(rec._fields["service"].selection)[rec.service]),
                    note=_("%s asks for this Muqeem service.", emp.name),
                )
            rec.sudo().message_post(body=_("Submitted for approval."))
        return True

    def action_approve(self):
        for rec in self:
            if not rec.can_approve:
                raise AccessError(_("Only the employee's manager or a Muqeem administrator can approve this request."))
            rec.sudo().write({
                "state": "approved",
                "approved_by_id": self.env.user.id,
                "approval_date": fields.Datetime.now(),
            })
            rec._close_todos(_("Approved by %s", self.env.user.name))
            rec._notify_employee(_("Your request was approved by %s and is being sent to Muqeem.", self.env.user.name))
            rec._send_approved()
        return True

    def _send_approved(self):
        """Send an approved request; if the data is incomplete, hand it to the Muqeem officers."""
        self.ensure_one()
        try:
            with self.env.cr.savepoint():
                self.sudo()._send()
        except (UserError, ValidationError) as e:
            msg = e.args[0] if e.args else str(e)
            self.sudo().write({"error_message": msg})
            self.sudo().message_post(body=_("Approved, but not sent automatically: %s", msg))
            for user in _group_users(self.env.ref("dh_muqeem.group_muqeem_user")).filtered(
                    lambda u: self.company_id in u.company_ids and u.id != self.env.ref("base.user_root").id)[:5]:
                self.sudo().activity_schedule(TODO, user_id=user.id, summary=_("Send approved Muqeem request"), note=msg)

    def _refuse(self, reason):
        for rec in self:
            if not rec.can_approve:
                raise AccessError(_("Only the employee's manager or a Muqeem administrator can refuse this request."))
            rec.sudo().write({"state": "refused", "refuse_reason": reason})
            rec._close_todos(_("Refused by %s", self.env.user.name))
            rec._notify_employee(_("Your request was refused by %s: %s", self.env.user.name, reason))

    def action_refuse(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Refuse Request"),
            "res_model": "muqeem.request.refuse",
            "view_mode": "form",
            "views": [(False, "form")],
            "target": "new",
            "context": {"default_request_id": self.id},
        }

    def action_reset_draft(self):
        for rec in self:
            if rec.state not in ("to_approve", "refused", "failed"):
                continue
            if not (rec._is_owner() or rec._is_officer()):
                raise AccessError(_("You can only change your own requests."))
            if rec.state == "to_approve":
                rec._close_todos(_("Withdrawn"))
            rec.sudo().write({"state": "draft"})
        return True

    def _send(self):
        res = super()._send()
        if self.self_service:
            if self.state == "done":
                ref = self.result_visa_number or self.result_reference
                body = _("Your Muqeem request is complete.") + (" " + _("Number: %s", ref) if ref else "")
                self._notify_employee(body, self.attachment_id)
            elif self.state == "failed":
                self._notify_employee(_("Muqeem rejected your request: %s. HR will follow up.", self.error_message))
        return res


class MuqeemRequestRefuse(models.TransientModel):
    _name = "muqeem.request.refuse"
    _description = "Refuse Muqeem Request"

    request_id = fields.Many2one("muqeem.request", required=True)
    reason = fields.Text(required=True)

    def action_confirm(self):
        self.request_id._refuse(self.reason)
        return {"type": "ir.actions.act_window_close"}
