# Copyright 2026 Digital Harbor (https://digitalharbor.com.sa)
# License OPL-1 (https://www.odoo.com/documentation/master/legal/licenses.html).
import base64
import json
import re
import uuid

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError

from .muqeem_api import MuqeemError
from .odoo_compat import ODOO_MAJOR, reload_after

IQAMA_RE = re.compile(r"^2[0-9]{9}$")
BORDER_RE = re.compile(r"^(3|4|5)[0-9]{9}$")
ID_RE = re.compile(r"^(2|3|4|5)[0-9]{9}$")
MOI_RE = re.compile(r"^(1|2|7)[0-9]{9}$")
HIJRI_RE = re.compile(r"^1[34][0-9]{2}-[01][0-9]-[0-3][0-9]$")
PASSPORT_RE = re.compile(r"^[A-Za-z0-9]{1,15}$")
VISA_RE = re.compile(r"^[0-9]{1,250}$")

# service key -> label. Muqeem endpoint paths are known only to the Digital Harbor gateway.
SERVICES = {
    "er_issue": "Exit Re-Entry: Issue",
    "er_extend": "Exit Re-Entry: Extend",
    "er_cancel": "Exit Re-Entry: Cancel",
    "er_reprint": "Exit Re-Entry: Reprint",
    "fe_issue": "Final Exit: Issue",
    "fe_probation": "Final Exit: Issue in Probation Period",
    "fe_cancel": "Final Exit: Cancel",
    "occ_check": "Occupation: Check MoL Approval",
    "occ_change": "Occupation: Change",
    "iqama_issue": "Iqama: Issue",
    "iqama_renew": "Iqama: Renew",
    "iqama_transfer": "Iqama: Transfer",
    "iqama_missing": "Iqama: Report Missing",
    "iqama_replace": "Iqama: Issue Replacement",
    "iqama_drop": "Iqama: Drop Resident (left & not returned)",
    "name_update": "Update Translated Name",
    "visit_extend": "Visit Visa: Extend",
    "passport_extend": "Passport: Extend Validity",
    "passport_renew": "Passport: Renew",
    "rpt_muqeem": "Report: Muqeem Report (PDF)",
    "rpt_visitor": "Report: Visitor Report (PDF)",
    "rpt_active": "Report: Active Residents (PDF)",
    "rpt_travel": "Report: Travel Records (PDF)",
    "rpt_services": "Report: Interactive Services",
}

# services keyed by the identifier they need
BORDER_SERVICES = {"fe_probation", "iqama_issue", "visit_extend", "rpt_visitor"}
NO_PERSON_SERVICES = {"rpt_active", "rpt_services"}
IQAMA_SERVICES = set(SERVICES) - BORDER_SERVICES - NO_PERSON_SERVICES - {"rpt_travel"}


def _date(value):
    return fields.Date.to_string(value) if value else None


class MuqeemRequest(models.Model):
    _name = "muqeem.request"
    _description = "Muqeem Service Request"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "id desc"

    name = fields.Char(default=lambda self: _("New"), readonly=True, copy=False, required=True)
    service = fields.Selection(
        list(SERVICES.items()), required=True, tracking=True, default="er_issue"
    )
    state = fields.Selection(
        [("draft", "Draft"), ("to_approve", "Waiting Approval"), ("approved", "Approved"),
         ("refused", "Refused"), ("done", "Done"), ("failed", "Failed")],
        default="draft", required=True, tracking=True, copy=False,
    )
    company_id = fields.Many2one("res.company", required=True, default=lambda self: self.env.company)
    employee_id = fields.Many2one("hr.employee", tracking=True, check_company=True)
    user_id = fields.Many2one("res.users", "Requested By", default=lambda self: self.env.user, readonly=True)
    sent_date = fields.Datetime(readonly=True, copy=False)
    gateway_request_id = fields.Char(
        default=lambda self: uuid.uuid4().hex, readonly=True, copy=False, required=True,
        help="Sent to the gateway so the same request can never be executed twice.",
    )
    is_sandbox = fields.Boolean(
        "Sandbox", readonly=True, copy=False, index=True,
        help="Sent to a Muqeem test environment. Removed by 'Purge Sandbox Data'.",
    )

    # ---- identifiers
    iqama_number = fields.Char(tracking=True)
    border_number = fields.Char(tracking=True)

    # ---- exit re-entry
    visa_type = fields.Selection([("1", "Single"), ("2", "Multiple")], default="1")
    duration_mode = fields.Selection(
        [("duration", "Duration (days)"), ("return_before", "Return Before (Hijri date)")],
        default="duration",
    )
    visa_duration = fields.Integer("Duration (days)", default=7)
    return_before = fields.Char("Return Before (Hijri)", help="Hijri date yyyy-MM-dd, e.g. 1449-12-12")
    visa_number = fields.Char("Visa Number", help="ER / FE visa number to extend, cancel or reprint.")

    # ---- iqama
    iqama_duration = fields.Selection(
        [("3", "3 months"), ("6", "6 months"), ("9", "9 months"), ("12", "12 months")], default="12"
    )
    new_sponsor_id = fields.Char("New Sponsor MOI Number")
    birth_country_id = fields.Many2one("muqeem.lookup", domain=[("lookup_type", "=", "country")])
    marital_status_id = fields.Many2one("muqeem.lookup", domain=[("lookup_type", "=", "marital")])
    passport_issue_city_id = fields.Many2one(
        "muqeem.lookup", "Passport Issue City", domain=[("lookup_type", "=", "city")]
    )
    tr_first_name = fields.Char("Translated First Name")
    tr_father_name = fields.Char("Translated Father Name")
    tr_grandfather_name = fields.Char("Translated Grandfather Name")
    tr_family_name = fields.Char("Translated Family Name")
    missing_city_id = fields.Many2one("muqeem.lookup", "Missing City", domain=[("lookup_type", "=", "city")])
    missing_country_id = fields.Many2one(
        "muqeem.lookup", "Missing Country", domain=[("lookup_type", "=", "country")]
    )
    missing_date = fields.Date()

    # ---- passport
    passport_number = fields.Char("Current Passport Number")
    new_passport_number = fields.Char()
    new_passport_issue_date = fields.Date()
    new_passport_expiry_date = fields.Date()
    new_passport_issue_location_id = fields.Many2one(
        "muqeem.lookup", "New Passport Issue City", domain=[("lookup_type", "=", "city")]
    )

    # ---- reports
    language = fields.Selection([("en", "English"), ("ar", "Arabic")], default="en")
    print_new = fields.Boolean("Print New Report", default=True, help="Untick to reprint the existing report.")
    moi_number = fields.Char("MOI Number", default=lambda self: self.env.company.muqeem_moi_number)
    with_dependents = fields.Boolean()
    id_type = fields.Selection([("1", "Resident"), ("2", "Visitor")], default="1")
    date_from = fields.Date()
    date_to = fields.Date()
    report_user = fields.Char("Filter by Muqeem User")
    operator_id = fields.Char("Filter by Operator ID")
    page_size = fields.Integer(default=50)

    # ---- results
    request_json = fields.Text(readonly=True, copy=False)
    response_json = fields.Text(readonly=True, copy=False)
    error_message = fields.Text(readonly=True, copy=False)
    http_status = fields.Integer(readonly=True, copy=False)
    result_visa_number = fields.Char("Result Visa Number", readonly=True, copy=False)
    result_reference = fields.Char("Result Reference", readonly=True, copy=False)
    result_summary = fields.Html(readonly=True, copy=False, sanitize=True)
    attachment_id = fields.Many2one("ir.attachment", "Document", readonly=True, copy=False)
    # ir.attachment.datas became ir.attachment.raw in Odoo 20
    attachment_datas = fields.Binary(related="attachment_id.%s" % ("raw" if ODOO_MAJOR >= 20 else "datas"), string="PDF")
    attachment_name = fields.Char(related="attachment_id.name", string="Document Name")

    # ---- UI helpers
    needs_iqama = fields.Boolean(compute="_compute_needs")
    needs_border = fields.Boolean(compute="_compute_needs")

    @api.depends("service", "id_type")
    def _compute_needs(self):
        for rec in self:
            rec.needs_iqama = rec.service in IQAMA_SERVICES or (rec.service == "rpt_travel" and rec.id_type == "1")
            rec.needs_border = rec.service in BORDER_SERVICES or (rec.service == "rpt_travel" and rec.id_type == "2")

    @api.onchange("employee_id")
    def _onchange_employee_id(self):
        emp = self.employee_id.sudo()
        if not emp:
            return
        self.iqama_number = emp.muqeem_iqama_number or emp.identification_id or self.iqama_number
        self.border_number = emp.muqeem_border_number or self.border_number
        self.passport_number = emp.passport_id or self.passport_number

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("name", _("New")) == _("New"):
                vals["name"] = self.env["ir.sequence"].next_by_code("muqeem.request") or _("New")
        return super().create(vals_list)

    @api.constrains("iqama_number", "border_number", "new_sponsor_id", "moi_number")
    def _check_identifiers(self):
        for rec in self:
            if rec.iqama_number and not IQAMA_RE.match(rec.iqama_number):
                raise ValidationError(_("Iqama number must be 10 digits starting with 2."))
            if rec.border_number and not BORDER_RE.match(rec.border_number):
                raise ValidationError(_("Border number must be 10 digits starting with 3, 4 or 5."))
            if rec.new_sponsor_id and not MOI_RE.match(rec.new_sponsor_id):
                raise ValidationError(_("New sponsor MOI number must be 10 digits starting with 1, 2 or 7."))
            if rec.moi_number and not MOI_RE.match(rec.moi_number):
                raise ValidationError(_("MOI number must be 10 digits starting with 1, 2 or 7."))

    # ------------------------------------------------------------------
    # payload builders
    # ------------------------------------------------------------------
    def _require(self, **values):
        missing = [label for label, value in values.items() if not value]
        if missing:
            raise UserError(_("Please fill in: %s", ", ".join(m.replace("_", " ") for m in missing)))

    def _tr_names(self, required=True):
        if required:
            self._require(Translated_First_Name=self.tr_first_name, Translated_Family_Name=self.tr_family_name)
            for value in (self.tr_first_name, self.tr_family_name):
                if len(value.strip()) < 2:
                    raise UserError(_("Translated first and family names must be at least 2 characters."))
        return {
            "trFirstName": self.tr_first_name,
            "trFatherName": self.tr_father_name or None,
            "trGrandFatherName": self.tr_grandfather_name or None,
            "trFamilyName": self.tr_family_name,
        }

    def _er_duration_part(self):
        if self.duration_mode == "return_before":
            self._require(Return_Before=self.return_before)
            if not HIJRI_RE.match(self.return_before):
                raise UserError(_("Return Before must be a Hijri date in the format yyyy-MM-dd (e.g. 1449-12-12)."))
            return {"returnBefore": self.return_before}
        if (self.visa_duration or 0) < 7:
            raise UserError(_("Visa duration must be at least 7 days."))
        return {"visaDuration": self.visa_duration}

    def _visa_number(self):
        self._require(Visa_Number=self.visa_number)
        if not VISA_RE.match(self.visa_number.strip()):
            raise UserError(_("Visa number must contain digits only."))
        return self.visa_number.strip()

    def _build_payload(self):
        """Return (payload, query params) for the selected service."""
        self.ensure_one()
        s = self.service
        if s in IQAMA_SERVICES or (s == "rpt_travel" and self.id_type == "1"):
            self._require(Iqama_Number=self.iqama_number)
        if s in BORDER_SERVICES or (s == "rpt_travel" and self.id_type == "2"):
            self._require(Border_Number=self.border_number)
        iq, bn = self.iqama_number, self.border_number

        if s == "er_issue":
            return dict({"iqamaNumber": iq, "visaType": int(self.visa_type)}, **self._er_duration_part()), None
        if s == "er_extend":
            return dict({"iqamaNumber": iq, "visaNumber": self._visa_number(), "visaType": int(self.visa_type)},
                        **self._er_duration_part()), None
        if s == "er_cancel":
            return {"iqamaNumber": iq, "erVisaNumber": self._visa_number()}, None
        if s == "er_reprint":
            return {"iqamaNumber": iq, "visaNumber": self._visa_number()}, None
        if s == "fe_issue":
            return {"iqamaNumber": iq}, None
        if s == "fe_cancel":
            return {"iqamaNumber": iq, "feVisaNumber": self._visa_number()}, None
        if s in ("fe_probation", "iqama_issue"):
            self._require(Birth_Country=self.birth_country_id, Marital_Status=self.marital_status_id,
                          Passport_Issue_City=self.passport_issue_city_id)
            payload = {
                "borderNumber": bn,
                "lkBirthCountry": self.birth_country_id.code,
                "maritalStatus": self.marital_status_id.code,
                # Muqeem expects the Arabic city *name* here, not the code.
                "passportIssueCity": self.passport_issue_city_id.name_ar or self.passport_issue_city_id.name_en,
                **self._tr_names(),
            }
            if s == "iqama_issue":
                self._require(Iqama_Duration=self.iqama_duration)
                payload["iqamaDuration"] = self.iqama_duration
            return payload, None
        if s in ("occ_check", "occ_change", "iqama_replace", "iqama_drop"):
            return {"iqamaNumber": iq}, None
        if s == "iqama_renew":
            self._require(Iqama_Duration=self.iqama_duration)
            return {"iqamaNumber": iq, "iqamaDuration": self.iqama_duration}, None
        if s == "iqama_transfer":
            self._require(New_Sponsor_MOI_Number=self.new_sponsor_id)
            return {"iqamaNumber": iq, "newSponsorId": self.new_sponsor_id}, None
        if s == "iqama_missing":
            self._require(Missing_City=self.missing_city_id, Missing_Country=self.missing_country_id,
                          Missing_Date=self.missing_date)
            if self.missing_date > fields.Date.context_today(self):
                raise UserError(_("Missing date must be in the past."))
            return {
                "iqamaNumber": iq,
                "missingCity": self.missing_city_id.name_ar or self.missing_city_id.name_en,
                "missingCountryCode": self.missing_country_id.code,
                "missingDate": _date(self.missing_date),
            }, None
        if s == "name_update":
            return dict({"iqamaNumber": iq}, **self._tr_names()), None
        if s == "visit_extend":
            return {"borderNumber": bn}, None
        if s == "passport_extend":
            self._require(Current_Passport_Number=self.passport_number, New_Passport_Expiry_Date=self.new_passport_expiry_date)
            if not PASSPORT_RE.match(self.passport_number):
                raise UserError(_("Passport number must be 1-15 letters/digits."))
            return {
                "iqamaNumber": iq,
                "passportNumber": self.passport_number,
                "newPassportExpiryDate": _date(self.new_passport_expiry_date),
            }, None
        if s == "passport_renew":
            self._require(Current_Passport_Number=self.passport_number, New_Passport_Number=self.new_passport_number,
                          New_Passport_Issue_Date=self.new_passport_issue_date,
                          New_Passport_Expiry_Date=self.new_passport_expiry_date,
                          New_Passport_Issue_City=self.new_passport_issue_location_id)
            for value in (self.passport_number, self.new_passport_number):
                if not PASSPORT_RE.match(value):
                    raise UserError(_("Passport numbers must be 1-15 letters/digits."))
            return {
                "iqamaNumber": iq,
                "passportNumber": self.passport_number,
                "newPassportNumber": self.new_passport_number,
                "newPassportIssueDate": _date(self.new_passport_issue_date),
                "newPassportExpiryDate": _date(self.new_passport_expiry_date),
                "newPassportIssueLocation": self.new_passport_issue_location_id.code,
            }, None
        if s == "rpt_muqeem":
            return {"iqamaNumber": iq, "language": self.language, "print": self.print_new}, None
        if s == "rpt_visitor":
            return {"borderNumber": bn, "language": self.language, "print": self.print_new}, None
        if s == "rpt_active":
            self._require(MOI_Number=self.moi_number)
            return {"moiNumber": self.moi_number, "withDependents": self.with_dependents}, None
        if s == "rpt_travel":
            self._require(Date_From=self.date_from, Date_To=self.date_to)
            if self.date_from > self.date_to:
                raise UserError(_("Date From must be before Date To."))
            if (self.date_to - self.date_from).days > 366:
                raise UserError(_("Travel records period cannot exceed one year."))
            return {
                "idNumber": iq if self.id_type == "1" else bn,
                "idType": self.id_type,
                "fromDate": _date(self.date_from),
                "toDate": _date(self.date_to),
            }, None
        if s == "rpt_services":
            payload = {
                "fromDate": _date(self.date_from),
                "toDate": _date(self.date_to),
                "user": self.report_user or None,
                "operatorId": self.operator_id or None,
            }
            params = {"page": 0, "size": self.page_size or 50, "sort": "transactionDate,DESC"}
            return {k: v for k, v in payload.items() if v is not None}, params
        raise UserError(_("Unsupported Muqeem service: %s", s))

    # ------------------------------------------------------------------
    # execution
    # ------------------------------------------------------------------
    def action_send(self):
        self._check_muqeem_officer()
        for rec in self:
            if rec.state == "done":
                raise UserError(_("Request %s was already sent successfully. Duplicate it to send again.", rec.name))
            rec._send()
        if len(self) == 1:
            if self.state == "failed":
                return {
                    "type": "ir.actions.client",
                    "tag": "display_notification",
                    "params": reload_after({
                        "title": _("Muqeem rejected the request"),
                        "message": self.error_message,
                        "type": "danger",
                        "sticky": True,
                    }),
                }
        return True

    def _send(self):
        self.ensure_one()
        payload, params = self._build_payload()
        if not self.gateway_request_id:
            self.gateway_request_id = uuid.uuid4().hex
        self.write({
            "request_json": json.dumps({"service": self.service, "params": params, "body": payload},
                                       ensure_ascii=False, indent=2),
            "sent_date": fields.Datetime.now(),
            "error_message": False,
            "is_sandbox": self.company_id._muqeem_is_sandbox(),
        })
        try:
            result = self.env["muqeem.api"]._muqeem_call(
                self.service, payload, params=params, company=self.company_id, request_id=self.gateway_request_id)
        except MuqeemError as e:
            if e.environment:
                self.is_sandbox = e.environment != "production"
            self.write({
                "state": "failed",
                "error_message": e.message,
                "http_status": e.status or 0,
                "response_json": json.dumps(e.payload, ensure_ascii=False, indent=2) if e.payload else False,
            })
            self.message_post(body=_("Muqeem error: %s", e.message))
            return False
        self._process_result(result)
        return True

    def _attach_pdf(self, content, label):
        name = "%s - %s.pdf" % (self.name, label)
        attachment = self.env["ir.attachment"].create({
            "name": name,
            "raw": content,
            "res_model": self._name,
            "res_id": self.id,
            "mimetype": "application/pdf",
        })
        self.attachment_id = attachment
        return attachment

    def _process_result(self, result):
        data = result.get("json")
        vals = {"state": "done", "http_status": result.get("status")}
        if result.get("environment"):
            vals["is_sandbox"] = result["environment"] != "production"
        stored = data
        if isinstance(data, dict):
            stored = dict(data)
            pdf_b64 = stored.pop("ervisaPDF", None)
            if pdf_b64:
                stored["ervisaPDF"] = "<%s base64 chars, saved as attachment>" % len(pdf_b64)
                self._attach_pdf(base64.b64decode(pdf_b64), _("ER Visa"))
        if result.get("pdf"):
            self._attach_pdf(result["pdf"], SERVICES[self.service].split(": ")[-1])
        vals["response_json"] = json.dumps(stored, ensure_ascii=False, indent=2) if stored is not None else False
        vals.update(self._extract_result(data))
        self.write(vals)
        self._sync_employee(data)
        self.message_post(
            body=_("Muqeem request completed successfully."),
            attachment_ids=self.attachment_id.ids if self.attachment_id else None,
        )

    def _extract_result(self, data):
        """Pull the key business values out of a response."""
        vals = {}
        if isinstance(data, list):
            vals["result_summary"] = self._list_to_html(data)
            vals["result_reference"] = _("%s record(s)", len(data))
            return vals
        if not isinstance(data, dict):
            return vals
        main = data.get("mainResident") or {}
        visa = (
            data.get("visaNumber")
            or main.get("visaNumber")
            or (main.get("finalExitVisa") or {}).get("visaNumber")
        )
        if visa:
            vals["result_visa_number"] = visa
        ref = (
            data.get("reportNumber")
            or data.get("newIqamaVersionNumber")
            or data.get("iqamaVersionNumber")
            or data.get("versionNumber")
            or data.get("iqamaNumber")
        )
        if ref:
            vals["result_reference"] = str(ref)
        vals["result_summary"] = self._dict_to_html(data)
        return vals

    @staticmethod
    def _fmt(value):
        if isinstance(value, dict):
            return value.get("en") or value.get("ar") or value.get("code") or ""
        return "" if value is None else str(value)

    def _dict_to_html(self, data):
        from markupsafe import Markup, escape

        rows = []
        for key, value in data.items():
            if key == "ervisaPDF":
                continue
            if isinstance(value, dict) and not {"ar", "en"} & set(value):
                inner = self._dict_to_html(value)
                rows.append(Markup("<tr><th>%s</th><td>%s</td></tr>") % (key, inner))
            else:
                rows.append(Markup("<tr><th>%s</th><td>%s</td></tr>") % (key, escape(self._fmt(value))))
        return Markup('<table class="table table-sm o_muqeem_result">%s</table>') % Markup("").join(rows)

    def _list_to_html(self, rows):
        from markupsafe import Markup, escape

        if not rows:
            return Markup("<p>%s</p>") % _("No records.")
        keys = list(rows[0].keys())
        head = Markup("").join(Markup("<th>%s</th>") % k for k in keys)
        body = Markup("").join(
            Markup("<tr>%s</tr>") % Markup("").join(Markup("<td>%s</td>") % escape(self._fmt(r.get(k))) for k in keys)
            for r in rows
        )
        return Markup('<table class="table table-sm"><thead><tr>%s</tr></thead><tbody>%s</tbody></table>') % (head, body)

    def _sync_employee(self, data):
        """Reflect successful changes on the employee record."""
        emp = self.employee_id.sudo()
        if not emp:
            return
        # Sandbox answers are canned test data: never write them onto real employees.
        if self.is_sandbox and not emp.muqeem_sandbox_employee:
            return
        data = data if isinstance(data, dict) else {}
        vals = {}
        s = self.service
        if s == "iqama_issue" and data.get("iqamaNumber"):
            vals.update(
                muqeem_iqama_number=data["iqamaNumber"],
                muqeem_iqama_expiry_date=data.get("iqamaExpiryDateG") or False,
                muqeem_iqama_expiry_hijri=data.get("iqamaExpiryDateH") or False,
                muqeem_translated_name=data.get("translatedResidentName") or False,
                muqeem_occupation=self._fmt(data.get("occupation")) or False,
            )
        elif s == "iqama_renew" and data.get("newIqamaExpiryDateGre"):
            vals.update(
                muqeem_iqama_expiry_date=data["newIqamaExpiryDateGre"],
                muqeem_iqama_expiry_hijri=data.get("newIqamaExpiryDateHij") or False,
            )
        elif s in ("occ_change", "iqama_transfer") and data.get("iqamaExpiryDateG"):
            vals.update(
                muqeem_iqama_expiry_date=data["iqamaExpiryDateG"],
                muqeem_iqama_expiry_hijri=data.get("iqamaExpiryDateH") or False,
            )
            if data.get("newOccupationTitle"):
                vals["muqeem_occupation"] = data["newOccupationTitle"]
        elif s == "passport_extend":
            vals["passport_expiration_date"] = self.new_passport_expiry_date
        elif s == "passport_renew":
            vals.update(passport_id=self.new_passport_number, passport_expiration_date=self.new_passport_expiry_date)
        elif s == "visit_extend" and data.get("visaExpiryDateG"):
            vals["visa_expire"] = data["visaExpiryDateG"]
        elif s == "name_update":
            vals["muqeem_translated_name"] = " ".join(
                p for p in (data.get("trFirstNameAfter"), data.get("trFatherNameAfter"),
                            data.get("trGrandFatherNameAfter"), data.get("trFamilyNameAfter")) if p
            ) or False
        if not emp.muqeem_iqama_number and self.iqama_number:
            vals.setdefault("muqeem_iqama_number", self.iqama_number)
        # passport_expiration_date exists on employees only from Odoo 19
        vals = {k: v for k, v in vals.items() if k in emp._fields}
        if vals:
            emp.write(vals)

    def action_reset_draft(self):
        self.filtered(lambda r: r.state == "failed").write({"state": "draft"})

    def action_download(self):
        self.ensure_one()
        if not self.attachment_id:
            raise UserError(_("No document attached to this request."))
        return {
            "type": "ir.actions.act_url",
            "url": "/web/content/%s?download=true" % self.attachment_id.id,
            "target": "self",
        }

    @api.model
    def _muqeem_purge_sandbox(self):
        """Delete everything produced while testing against the Muqeem sandbox."""
        requests_ = self.sudo().search([("is_sandbox", "=", True)])
        attachments = self.env["ir.attachment"].sudo().search(
            [("res_model", "=", self._name), ("res_id", "in", requests_.ids)]
        )
        employees = self.env["hr.employee"].sudo().with_context(active_test=False).search(
            [("muqeem_sandbox_employee", "=", True)]
        )
        counts = {"requests": len(requests_), "attachments": len(attachments), "employees": len(employees)}
        attachments.unlink()
        requests_.unlink()  # mail.thread also removes chatter messages and followers
        for emp in employees:
            try:
                with self.env.cr.savepoint():
                    emp.unlink()
            except Exception:  # noqa: BLE001 - linked records elsewhere: archive instead
                emp.write({"active": False, "muqeem_iqama_number": False, "muqeem_border_number": False})
        if not self.sudo().search_count([]):
            seq = self.env.ref("dh_muqeem.seq_muqeem_request", raise_if_not_found=False)
            if seq:
                seq.sudo().number_next = 1
        return counts
