from . import models
from . import controllers

def _uninstall_cleanup(env):
    settings = env['res.config.settings'].sudo()
    for method_name in (
        '_reset_light_color_assets',
        '_reset_theme_color_assets',
    ):
        method = getattr(settings, method_name, None)
        if method:
            method()

    # Safety net: remove any customized atlas token asset overrides/attachments.
    token_path = 'atlas_backend_theme/static/src/tokens/scss/'
    env['ir.asset'].sudo().search([
        '|',
        ('path', 'ilike', f'%{token_path}%'),
        ('target', 'ilike', f'%{token_path}%'),
    ]).unlink()
    env['ir.attachment'].sudo().search([
        ('url', 'ilike', f'%{token_path}%'),
    ]).unlink()
