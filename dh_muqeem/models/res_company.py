# Copyright 2026 Digital Harbor (https://digitalharbor.com.sa)
# License OPL-1 (https://www.odoo.com/documentation/master/legal/licenses.html).
from odoo import fields, models


class ResCompany(models.Model):
    _inherit = "res.company"

    muqeem_activation_key = fields.Char(
        "Muqeem Activation Key", groups="base.group_system", copy=False,
        help="Provided by Digital Harbor when your establishment is onboarded (DHMQ-...).",
    )
    muqeem_environment = fields.Selection(
        [("sandbox", "Sandbox (test)"), ("production", "Production")],
        "Muqeem Environment", readonly=True, copy=False,
        help="Reported by the Digital Harbor gateway on every call.",
    )
    muqeem_subscription = fields.Char("Muqeem Subscription", readonly=True, copy=False)
    muqeem_login_user = fields.Char("Muqeem Integration User", readonly=True, copy=False,
                                    help="Username of the dedicated Muqeem user this company connected. The password "
                                         "is kept encrypted by Digital Harbor and never stored here.")
    muqeem_login_date = fields.Date("Connected On", readonly=True, copy=False)
    muqeem_subscription_expiry = fields.Date("Subscription Expiry", readonly=True, copy=False)
    muqeem_moi_number = fields.Char(
        "Establishment MOI Number",
        help="Unified MOI number (700…) used by default in the Active Residents report.",
    )

    def _muqeem_is_sandbox(self):
        self.ensure_one()
        return self.sudo().muqeem_environment != "production"
