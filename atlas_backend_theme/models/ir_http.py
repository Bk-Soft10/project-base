from odoo import models
from odoo.http import request


def _safe_integer_parameter(icp, key, default, minimum, maximum):
    try:
        value = icp.get_int(key, default)
    except (TypeError, ValueError):
        return default
    return min(maximum, max(minimum, value))


class IrHttp(models.AbstractModel):

    _inherit = "ir.http"

    #----------------------------------------------------------
    # Functions
    #----------------------------------------------------------

    def color_scheme(self):
        color_scheme = super().color_scheme()
        if color_scheme == 'dark':
            return color_scheme
        if request.httprequest.cookies.get('color_scheme') == 'dark':
            return 'dark'
        return color_scheme
    
    def session_info(self):
        result = super(IrHttp, self).session_info()
        icp = self.env['ir.config_parameter'].sudo()
        result['chatter_position'] = self.env.user.chatter_position
        result['dialog_size'] = self.env.user.dialog_size
        user_density = self.env.user.atlas_density_mode
        result['atlas_density_mode'] = (
            user_density
            if user_density in ('comfortable', 'compact')
            else icp.get_str('atlas_backend_theme.ui_density', 'compact')
        )
        result['atlas_chatter_default_width'] = _safe_integer_parameter(
            icp,
            'atlas_backend_theme.chatter_default_width',
            360,
            280,
            720,
        )
        chatter_state = self.env.user.atlas_chatter_state or 'system'
        global_chatter_collapsed = icp.get_bool('atlas_backend_theme.chatter_collapsed_default', False)
        result['atlas_chatter_collapsed_default'] = (
            chatter_state == 'collapsed'
            or (chatter_state == 'system' and global_chatter_collapsed)
        )
        if request.env.user._is_internal():
            for company in request.env.user.company_ids.with_context(bin_size=True):
                result['user_companies']['allowed_companies'][company.id].update({
                    'atlas_brand_subtitle': company.atlas_brand_subtitle,
                    'atlas_shell_badge': company.atlas_shell_badge,
                })
        return result
