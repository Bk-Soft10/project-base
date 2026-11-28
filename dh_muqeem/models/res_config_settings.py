# Copyright 2026 Digital Harbor (https://digitalharbor.com.sa)
# License OPL-1 (https://www.odoo.com/documentation/master/legal/licenses.html).
from odoo import _, fields, models

from .muqeem_api import MuqeemError
from .odoo_compat import reload_after


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    muqeem_activation_key = fields.Char(related="company_id.muqeem_activation_key", readonly=False)
    muqeem_environment = fields.Selection(related="company_id.muqeem_environment")
    muqeem_subscription = fields.Char(related="company_id.muqeem_subscription")
    muqeem_subscription_expiry = fields.Date(related="company_id.muqeem_subscription_expiry")
    muqeem_moi_number = fields.Char(related="company_id.muqeem_moi_number", readonly=False)

    def action_muqeem_test_connection(self):
        self.ensure_one()
        self.execute()  # save pending changes first
        try:
            data = self.env["muqeem.api"]._muqeem_test_connection(self.company_id)
        except MuqeemError as e:
            return self._muqeem_notify(_("Muqeem connection failed"), e.message, "danger")
        if not data.get("onboarded"):
            return self._muqeem_notify(
                _("Muqeem"), _("Activation key accepted. Digital Harbor has not finished setting up your "
                               "establishment's Muqeem access yet."), "warning")
        return self._muqeem_notify(
            _("Muqeem"),
            _("Connected through Digital Harbor (%(env)s environment, subscription: %(tenant)s).",
              env=data.get("environment"), tenant=data.get("tenant")),
            "success")

    def action_muqeem_sync_lookups(self):
        self.ensure_one()
        self.execute()
        try:
            counts = self.env["muqeem.lookup"]._muqeem_sync(self.company_id)
        except MuqeemError as e:
            return self._muqeem_notify(_("Lookup sync failed"), e.message, "danger")
        msg = ", ".join("%s: %s" % (k, v) for k, v in counts.items())
        return self._muqeem_notify(_("Lookups synced"), msg, "success")

    def action_muqeem_purge_sandbox(self):
        self.ensure_one()
        counts = self.env["muqeem.request"]._muqeem_purge_sandbox()
        msg = _("Deleted %(requests)s sandbox request(s), %(attachments)s document(s), %(employees)s test employee(s).", **counts)
        return self._muqeem_notify(_("Sandbox data purged"), msg, "success")

    def _muqeem_notify(self, title, message, kind):
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": reload_after({"title": title, "message": message, "type": kind, "sticky": kind == "danger"}),
        }
