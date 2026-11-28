# Copyright 2026 Digital Harbor (https://digitalharbor.com.sa)
# License OPL-1 (https://www.odoo.com/documentation/master/legal/licenses.html).
import logging

from odoo import _, api, fields, models

from .odoo_compat import ODOO_MAJOR, reload_after

_logger = logging.getLogger(__name__)

LOOKUP_TYPES = ("city", "country", "marital")


class MuqeemLookup(models.Model):
    _name = "muqeem.lookup"
    _description = "Muqeem Lookup Value"
    _order = "lookup_type, name_en, code"
    _rec_names_search = ["name_en", "name_ar", "code"]

    lookup_type = fields.Selection(
        [("city", "International City"), ("country", "Country"), ("marital", "Marital Status")],
        required=True,
        index=True,
    )
    code = fields.Char(required=True, index=True)
    name_ar = fields.Char("Arabic Name")
    name_en = fields.Char("English Name")
    active = fields.Boolean(default=True)

    if ODOO_MAJOR >= 19:
        _type_code_uniq = models.Constraint(
            "UNIQUE(lookup_type, code)",
            "A Muqeem lookup code must be unique per lookup type.",
        )
    else:
        _sql_constraints = [
            ("type_code_uniq", "UNIQUE(lookup_type, code)", "A Muqeem lookup code must be unique per lookup type."),
        ]

    def _muqeem_label(self):
        name = self.name_en or self.name_ar or self.code
        if self.name_ar and self.name_en and self.name_ar != self.name_en:
            name = "%s - %s" % (self.name_en, self.name_ar)
        return name

    if ODOO_MAJOR >= 17:
        @api.depends("name_en", "name_ar", "code")
        def _compute_display_name(self):
            for rec in self:
                rec.display_name = rec._muqeem_label()
    else:
        def name_get(self):
            return [(rec.id, rec._muqeem_label()) for rec in self]

    if ODOO_MAJOR == 15:  # _rec_names_search exists from Odoo 16
        @api.model
        def _name_search(self, name, args=None, operator="ilike", limit=100, name_get_uid=None):
            from odoo.osv import expression  # removed in Odoo 20; only imported on 15

            args = list(args or [])
            if name:
                args = expression.AND([args, expression.OR([[(f, operator, name)] for f in self._rec_names_search])])
            return self._search(args, limit=limit, access_rights_uid=name_get_uid)

    @api.model
    def _muqeem_sync(self, company=None):
        """Fetch all lookups from Muqeem and upsert them. Returns counts per type."""
        api_model = self.env["muqeem.api"]
        counts = {}
        for ltype in LOOKUP_TYPES:
            rows = api_model._muqeem_lookup(ltype, company=company)
            existing = {
                r.code: r
                for r in self.with_context(active_test=False).search([("lookup_type", "=", ltype)])
            }
            seen = set()
            to_create = []
            for row in rows:
                code = str(row.get("code") or "").strip()
                if not code or code in seen:
                    continue
                seen.add(code)
                vals = {
                    "name_ar": (row.get("nameAr") or "").strip(),
                    "name_en": (row.get("nameEn") or "").strip(),
                    "active": True,
                }
                rec = existing.get(code)
                if rec:
                    if any(rec[k] != v for k, v in vals.items()):
                        rec.write(vals)
                else:
                    to_create.append(dict(vals, lookup_type=ltype, code=code))
            if to_create:
                self.create(to_create)
            stale = [r for c, r in existing.items() if c not in seen and r.active]
            if stale:
                self.browse([r.id for r in stale]).write({"active": False})
            counts[ltype] = len(seen)
        _logger.info("Muqeem lookups synced: %s", counts)
        return counts

    @api.model
    def _cron_muqeem_sync(self):
        if self.env["muqeem.license"]._license_status()[0] != "active":
            return
        companies = self.env["res.company"].sudo().search([("muqeem_activation_key", "!=", False)], limit=1)
        if companies:
            self._muqeem_sync(companies)

    @api.model
    def action_muqeem_sync(self):
        counts = self._muqeem_sync()
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": reload_after({
                "title": _("Lookups synced"),
                "message": ", ".join("%s: %s" % kv for kv in counts.items()),
                "type": "success",
            }),
        }
