# Copyright 2026 Digital Harbor (https://digitalharbor.com.sa)
# License OPL-1 (https://www.odoo.com/documentation/master/legal/licenses.html).
"""Personal data protection (Saudi PDPL / GDPR): retention, erasure, minimal audit trail.

Finished requests keep who asked for what and when (the audit trail), but their identity numbers, names and raw
Muqeem payloads are cleared after the retention period set in Settings, or at once when an employee's Muqeem data is
erased on request.
"""
import logging
from datetime import timedelta

from odoo import _, api, fields, models
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)

# muqeem.request fields that hold personal data
PERSONAL_FIELDS = (
    "iqama_number", "border_number", "passport_number", "new_passport_number", "new_passport_issue_date",
    "new_passport_expiry_date", "tr_first_name", "tr_father_name", "tr_grandfather_name", "tr_family_name",
    "missing_date", "visa_number", "result_visa_number", "request_json", "response_json", "error_message",
    "result_summary",
)
EMPLOYEE_FIELDS = (
    "muqeem_iqama_number", "muqeem_border_number", "muqeem_iqama_expiry_date", "muqeem_iqama_expiry_hijri",
    "muqeem_translated_name", "muqeem_occupation",
)
FINAL_STATES = ("done", "failed", "refused")
OPEN_STATES = ("draft", "to_approve", "approved")
BATCH = 500


def _purge_tracking(env, model, ids, field_names):
    """Delete chatter tracking lines that still show old values of these fields."""
    if not ids or "mail.tracking.value" not in env:  # Odoo 20: only with the optional mail_tracking module
        return
    Tracking = env["mail.tracking.value"].sudo()
    fname = "field_id" if "field_id" in Tracking._fields else "field"
    Tracking.search([
        ("mail_message_id.model", "=", model), ("mail_message_id.res_id", "in", list(ids)),
        (fname + ".name", "in", list(field_names)),
    ]).unlink()


class ResCompany(models.Model):
    _inherit = "res.company"

    muqeem_retention_days = fields.Integer(
        "Keep Muqeem Personal Data (days)", default=730,
        help="After this many days, identity numbers, names and raw Muqeem data are cleared from finished requests. "
             "The request, its date, service, status and requester stay as an audit trail. 0 keeps them forever.")
    muqeem_retention_documents = fields.Boolean(
        "Also Delete Muqeem PDFs", default=False,
        help="Delete the documents returned by Muqeem (visas, reports) with the personal data.")


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    muqeem_retention_days = fields.Integer(related="company_id.muqeem_retention_days", readonly=False)
    muqeem_retention_documents = fields.Boolean(related="company_id.muqeem_retention_documents", readonly=False)


class MuqeemRequest(models.Model):
    _inherit = "muqeem.request"

    personal_data_purged = fields.Boolean(readonly=True, copy=False,
                                          help="Personal data was cleared (retention period or erasure request).")

    def _muqeem_anonymize(self, delete_documents=False):
        """Clear personal data, keep the audit trail. Works in batches, as superuser."""
        recs = self.sudo().with_context(tracking_disable=True, mail_notrack=True)
        if not recs:
            return 0
        vals = {f: False for f in PERSONAL_FIELDS if f in recs._fields}
        vals["personal_data_purged"] = True
        if delete_documents:
            attachments = self.env["ir.attachment"].sudo().search(
                [("res_model", "=", self._name), ("res_id", "in", recs.ids)])
            vals["attachment_id"] = False
            recs.write(vals)
            attachments.unlink()
        else:
            recs.write(vals)
        _purge_tracking(self.env, self._name, recs.ids, PERSONAL_FIELDS)
        return len(recs)

    @api.model
    def _cron_muqeem_retention(self):
        """Daily: apply each company's retention period to finished requests."""
        total = 0
        for company in self.env["res.company"].sudo().search([("muqeem_retention_days", ">", 0)]):
            limit = fields.Datetime.now() - timedelta(days=company.muqeem_retention_days)
            recs = self.sudo().search([
                ("company_id", "=", company.id), ("state", "in", FINAL_STATES),
                ("personal_data_purged", "=", False), ("create_date", "<", limit),
            ], limit=BATCH)
            total += recs._muqeem_anonymize(company.muqeem_retention_documents)
        if total:
            _logger.info("Muqeem retention: personal data cleared from %s requests", total)
        return total


class HrEmployee(models.Model):
    _inherit = "hr.employee"

    def action_muqeem_erase_personal_data(self):
        """Erasure request (PDPL art. 18 / GDPR art. 17): remove this employee's Muqeem personal data."""
        if not (self.env.su or self.env.user.has_group("dh_muqeem.group_muqeem_manager")):
            raise UserError(_("Only a Muqeem administrator can erase Muqeem personal data."))
        Request = self.env["muqeem.request"].sudo()
        for emp in self:
            requests_ = Request.search([("employee_id", "=", emp.id)])
            open_ = requests_.filtered(lambda r: r.state in OPEN_STATES)
            open_.unlink()
            done = (requests_ - open_).exists()
            done._muqeem_anonymize(delete_documents=True)
            emp_sudo = emp.sudo().with_context(tracking_disable=True, mail_notrack=True)
            emp_sudo.write({f: False for f in EMPLOYEE_FIELDS if f in emp_sudo._fields})
            _purge_tracking(self.env, emp._name, emp.ids, EMPLOYEE_FIELDS)
            emp.sudo().message_post(body=_(
                "Muqeem personal data erased by %(user)s: %(open)s open requests deleted, %(done)s requests "
                "anonymised.", user=self.env.user.name, open=len(open_), done=len(done)))
        return {"type": "ir.actions.client", "tag": "display_notification",
                "params": {"title": _("Muqeem data erased"), "type": "success", "sticky": False,
                           "message": _("Identity numbers, names, raw data and documents were removed. The audit "
                                        "trail (dates, services, requesters) is kept."),
                           "next": {"type": "ir.actions.client", "tag": "reload"}}}
