from odoo import fields, models

from .res_config_settings import _normalize_css_color


class ResConfigSettings(models.TransientModel):

    _inherit = 'res.config.settings'

    @property
    def COLOR_FIELDS(self):
        return [
            'color_success',
            'color_info',
            'color_warning',
            'color_danger',
        ]

    @property
    def COLOR_ASSET_LIGHT_URL(self):
        return 'atlas_backend_theme/static/src/tokens/scss/colors_light.scss'

    @property
    def COLOR_BUNDLE_LIGHT_NAME(self):
        return 'web._assets_backend_helpers'

    color_success_light = fields.Char(
        string='Success Light Color'
    )

    color_info_light = fields.Char(
        string='Info Light Color'
    )

    color_warning_light = fields.Char(
        string='Warning Light Color'
    )

    color_danger_light = fields.Char(
        string='Danger Light Color'
    )

    def _get_light_color_values(self):
        return self.env['atlas.theme.assets'].get_color_variables_values(
            self.COLOR_ASSET_LIGHT_URL,
            self.COLOR_BUNDLE_LIGHT_NAME,
            self.COLOR_FIELDS,
        )

    def _set_light_color_values(self, values):
        colors = self._get_light_color_values()
        for var, value in colors.items():
            values[f'{var}_light'] = value
        return values

    def _detect_light_color_change(self):
        colors = self._get_light_color_values()
        return any(
            self[f'{var}_light'] != val
            for var, val in colors.items()
        )

    def _replace_light_color_values(self):
        variables = [
            {
                'name': field,
                'value': self[f'{field}_light'],
            }
            for field in self.COLOR_FIELDS
        ]
        return self.env['atlas.theme.assets'].replace_color_variables_values(
            self.COLOR_ASSET_LIGHT_URL,
            self.COLOR_BUNDLE_LIGHT_NAME,
            variables,
        )

    def _reset_light_color_assets(self):
        self.env['atlas.theme.assets'].reset_color_asset(
            self.COLOR_ASSET_LIGHT_URL,
            self.COLOR_BUNDLE_LIGHT_NAME,
        )

    def action_reset_light_color_assets(self):
        self._reset_light_color_assets()
        return {
            'type': 'ir.actions.client',
            'tag': 'reload',
        }

    def get_values(self):
        res = super().get_values()
        res = self._set_light_color_values(res)
        return res

    def set_values(self):
        self.ensure_one()
        for field in self.COLOR_FIELDS:
            field_name = f'{field}_light'
            if self[field_name]:
                self[field_name] = _normalize_css_color(
                    self[field_name],
                    f'atlas_backend_theme.{field_name}',
                )
        res = super().set_values()
        if self._detect_light_color_change():
            self._replace_light_color_values()
        return res
