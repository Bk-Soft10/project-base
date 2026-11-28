import base64
import binascii
import json
import re

from odoo import _, fields, models
from odoo.exceptions import UserError
from odoo.tools import BinaryBytes


_HEX_COLOR_RE = re.compile(r'^#[0-9a-fA-F]{3}(?:[0-9a-fA-F]{1}|[0-9a-fA-F]{3}|[0-9a-fA-F]{5})?$')
_RGB_COLOR_RE = re.compile(r'^rgba?\((.*)\)$', re.IGNORECASE)
_MAX_PRESET_SIZE = 64 * 1024


def _normalize_css_color(value, key):
    value = str(value).strip()
    if not value or len(value) > 64 or any(token in value for token in (';', '{', '}', '<', '>')):
        raise UserError(_('Preset value for %s is not a supported color.', key))
    if _HEX_COLOR_RE.fullmatch(value):
        return value

    match = _RGB_COLOR_RE.fullmatch(value)
    if not match:
        raise UserError(_('Preset value for %s must be a hexadecimal, rgb(), or rgba() color.', key))
    parts = [part.strip() for part in match.group(1).split(',')]
    expected_parts = 4 if value.lower().startswith('rgba(') else 3
    if len(parts) != expected_parts:
        raise UserError(_('Preset value for %s is not a valid RGB color.', key))
    try:
        channels = [int(part) for part in parts[:3]]
        alpha = float(parts[3]) if expected_parts == 4 else 1.0
    except ValueError as err:
        raise UserError(_('Preset value for %s is not a valid RGB color.', key)) from err
    if any(channel < 0 or channel > 255 for channel in channels) or alpha < 0 or alpha > 1:
        raise UserError(_('Preset value for %s has a color component outside its allowed range.', key))
    function = 'rgba' if expected_parts == 4 else 'rgb'
    components = [*(str(channel) for channel in channels)]
    if expected_parts == 4:
        components.append(str(alpha).rstrip('0').rstrip('.') if alpha not in (0.0, 1.0) else str(int(alpha)))
    return '%s(%s)' % (function, ', '.join(components))


class ResConfigSettings(models.TransientModel):

    _inherit = 'res.config.settings'

    @property
    def COLOR_ASSET_THEME_URL(self):
        return 'atlas_backend_theme/static/src/tokens/scss/colors.scss'

    @property
    def COLOR_BUNDLE_THEME_NAME(self):
        return 'web._assets_backend_helpers'

    #----------------------------------------------------------
    # Fields
    #----------------------------------------------------------

    theme_favicon = fields.Binary(
        related='company_id.favicon',
        readonly=False
    )

    theme_auth_background_image = fields.Binary(
        related='company_id.auth_background_image',
        readonly=False
    )

    theme_color_appsmenu_text = fields.Char(
        string='Apps Menu Text Color',
        config_parameter='atlas_backend_theme.color_appsmenu_text',
        default='#E5EAFF',
    )

    theme_color_appbar_text = fields.Char(
        string='AppsBar Text Color',
        config_parameter='atlas_backend_theme.color_appbar_text',
        default='#E5EAFF',
    )

    theme_color_appbar_active = fields.Char(
        string='AppsBar Active Color',
        config_parameter='atlas_backend_theme.color_appbar_active',
        default='#FFFFFF',
    )

    theme_color_appbar_background = fields.Char(
        string='AppsBar Background Color',
        config_parameter='atlas_backend_theme.color_appbar_background',
        default='#071B83',
    )

    theme_color_theme_primary = fields.Char(
        string='Theme Primary Color',
        config_parameter='atlas_backend_theme.color_theme_primary',
        default='#1D4ED8',
    )

    theme_color_theme_background = fields.Char(
        string='Theme Background Color',
        config_parameter='atlas_backend_theme.color_theme_background',
        default='#F3F5FB',
    )

    theme_color_theme_text = fields.Char(
        string='Theme Text Color',
        config_parameter='atlas_backend_theme.color_theme_text',
        default='#0F172A',
    )

    theme_color_theme_text_muted = fields.Char(
        string='Theme Muted Text Color',
        config_parameter='atlas_backend_theme.color_theme_text_muted',
        default='#6F7D95',
    )

    theme_color_theme_button_text = fields.Char(
        string='Theme Button Text Color',
        config_parameter='atlas_backend_theme.color_theme_button_text',
        default='#F8FAFC',
    )

    theme_color_topbar_text = fields.Char(
        string='Top Bar Text Color',
        config_parameter='atlas_backend_theme.color_topbar_text',
        default='#6F7D95',
    )
    theme_color_topbar_search_surface = fields.Char(
        string='Top Bar Search Surface',
        config_parameter='atlas_backend_theme.color_topbar_search_surface',
        default='#F7F9FD',
    )
    theme_color_topbar_search_border = fields.Char(
        string='Top Bar Search Border',
        config_parameter='atlas_backend_theme.color_topbar_search_border',
        default='#E3E8F3',
    )
    theme_color_topbar_search_text = fields.Char(
        string='Top Bar Search Text',
        config_parameter='atlas_backend_theme.color_topbar_search_text',
        default='#0F172A',
    )
    theme_color_topbar_search_placeholder = fields.Char(
        string='Top Bar Search Placeholder',
        config_parameter='atlas_backend_theme.color_topbar_search_placeholder',
        default='#6F7D95',
    )

    theme_density_mode = fields.Selection(
        selection=[('comfortable', 'Comfortable'), ('compact', 'Compact')],
        string='Default Density',
        config_parameter='atlas_backend_theme.ui_density',
        default='compact',
    )
    theme_sidebar_expanded_width = fields.Integer(
        string='Sidebar Expanded Width',
        config_parameter='atlas_backend_theme.shell_sidebar_expanded',
        default=224,
    )
    theme_sidebar_collapsed_width = fields.Integer(
        string='Sidebar Collapsed Width',
        config_parameter='atlas_backend_theme.shell_sidebar_collapsed',
        default=68,
    )
    theme_topbar_height = fields.Integer(
        string='Topbar Height',
        config_parameter='atlas_backend_theme.shell_topbar_height',
        default=52,
    )
    theme_chatter_default_width = fields.Integer(
        string='Default Chatter Width',
        config_parameter='atlas_backend_theme.chatter_default_width',
        default=360,
    )
    theme_chatter_collapsed_by_default = fields.Boolean(
        string='Collapse Chatter by Default',
        config_parameter='atlas_backend_theme.chatter_collapsed_default',
        default=False,
    )
    theme_radius_4 = fields.Integer(
        string='Radius Small',
        config_parameter='atlas_backend_theme.radius_4',
        default=4,
    )
    theme_radius_8 = fields.Integer(
        string='Radius Medium',
        config_parameter='atlas_backend_theme.radius_8',
        default=8,
    )
    theme_font_size_xs = fields.Integer(
        string='Font Size XS',
        config_parameter='atlas_backend_theme.font_size_xs',
        default=12,
    )
    theme_font_size_sm = fields.Integer(
        string='Font Size SM',
        config_parameter='atlas_backend_theme.font_size_sm',
        default=13,
    )
    theme_font_size_md = fields.Integer(
        string='Font Size MD',
        config_parameter='atlas_backend_theme.font_size_md',
        default=14,
    )
    theme_focus_ring = fields.Char(
        string='Focus Ring Color',
        config_parameter='atlas_backend_theme.focus_ring',
        default='rgba(29, 78, 216, 0.26)',
    )
    theme_hover_bg = fields.Char(
        string='Hover Surface',
        config_parameter='atlas_backend_theme.hover_bg',
        default='#EDF3FF',
    )
    theme_border_color = fields.Char(
        string='Border Color',
        config_parameter='atlas_backend_theme.border_color',
        default='#E3E8F3',
    )
    theme_surface_raised = fields.Char(
        string='Raised Surface',
        config_parameter='atlas_backend_theme.surface_raised',
        default='#FFFFFF',
    )
    theme_surface_topbar = fields.Char(
        string='Top Bar Surface',
        config_parameter='atlas_backend_theme.surface_topbar',
        default='#FFFFFF',
    )
    theme_color_systray_badge = fields.Char(
        string='Systray Badge',
        config_parameter='atlas_backend_theme.color_systray_badge',
        default='#1D4ED8',
    )
    theme_color_systray_badge_text = fields.Char(
        string='Systray Badge Text',
        config_parameter='atlas_backend_theme.color_systray_badge_text',
        default='#FFFFFF',
    )
    theme_color_dashboard_tile = fields.Char(
        string='Purchase Dashboard Tile',
        config_parameter='atlas_backend_theme.color_dashboard_tile',
        default='#1D4ED8',
    )
    theme_color_dashboard_tile_text = fields.Char(
        string='Purchase Dashboard Text',
        config_parameter='atlas_backend_theme.color_dashboard_tile_text',
        default='#FFFFFF',
    )

    atlas_brand_subtitle = fields.Char(
        related='company_id.atlas_brand_subtitle',
        readonly=False,
    )
    atlas_shell_badge = fields.Char(
        related='company_id.atlas_shell_badge',
        readonly=False,
    )

    theme_preset_import_file = fields.Binary(string='Import Preset File')
    theme_preset_import_filename = fields.Char(string='Import Filename')
    theme_preset_export_file = fields.Binary(string='Export Preset File', readonly=True)
    theme_preset_export_filename = fields.Char(string='Export Filename', readonly=True)

    #----------------------------------------------------------
    # Helper
    #----------------------------------------------------------

    def _reset_theme_color_assets(self):
        self.env['atlas.theme.assets'].reset_asset(
            self.COLOR_ASSET_THEME_URL,
            self.COLOR_BUNDLE_THEME_NAME,
        )

    #----------------------------------------------------------
    # Action
    #----------------------------------------------------------

    def action_reset_theme_color_assets(self):
        self._reset_light_color_assets()
        self._reset_theme_color_assets()
        return {
            'type': 'ir.actions.client',
            'tag': 'reload',
        }

    def action_reset_theme_settings(self):
        """Restore Atlas theme parameters and compiled status colors to defaults."""
        self.ensure_one()
        self.env['ir.config_parameter'].sudo().search([
            ('key', 'in', self._atlas_preset_keys()),
        ]).unlink()
        self._reset_light_color_assets()
        self._reset_theme_color_assets()
        return {
            'type': 'ir.actions.client',
            'tag': 'reload',
        }

    #----------------------------------------------------------
    # Functions
    #----------------------------------------------------------

    def _atlas_preset_keys(self):
        return [
            'atlas_backend_theme.color_appsmenu_text',
            'atlas_backend_theme.color_appbar_text',
            'atlas_backend_theme.color_appbar_active',
            'atlas_backend_theme.color_appbar_background',
            'atlas_backend_theme.color_topbar_text',
            'atlas_backend_theme.color_topbar_search_surface',
            'atlas_backend_theme.color_topbar_search_border',
            'atlas_backend_theme.color_topbar_search_text',
            'atlas_backend_theme.color_topbar_search_placeholder',
            'atlas_backend_theme.color_theme_primary',
            'atlas_backend_theme.color_theme_background',
            'atlas_backend_theme.color_theme_text',
            'atlas_backend_theme.color_theme_text_muted',
            'atlas_backend_theme.color_theme_button_text',
            'atlas_backend_theme.ui_density',
            'atlas_backend_theme.shell_sidebar_expanded',
            'atlas_backend_theme.shell_sidebar_collapsed',
            'atlas_backend_theme.shell_topbar_height',
            'atlas_backend_theme.chatter_default_width',
            'atlas_backend_theme.chatter_collapsed_default',
            'atlas_backend_theme.radius_4',
            'atlas_backend_theme.radius_8',
            'atlas_backend_theme.font_size_xs',
            'atlas_backend_theme.font_size_sm',
            'atlas_backend_theme.font_size_md',
            'atlas_backend_theme.focus_ring',
            'atlas_backend_theme.hover_bg',
            'atlas_backend_theme.border_color',
            'atlas_backend_theme.surface_raised',
            'atlas_backend_theme.surface_topbar',
            'atlas_backend_theme.color_systray_badge',
            'atlas_backend_theme.color_systray_badge_text',
            'atlas_backend_theme.color_dashboard_tile',
            'atlas_backend_theme.color_dashboard_tile_text',
        ]

    def _atlas_color_preset_keys(self):
        return {
            'atlas_backend_theme.color_appsmenu_text',
            'atlas_backend_theme.color_appbar_text',
            'atlas_backend_theme.color_appbar_active',
            'atlas_backend_theme.color_appbar_background',
            'atlas_backend_theme.color_topbar_text',
            'atlas_backend_theme.color_topbar_search_surface',
            'atlas_backend_theme.color_topbar_search_border',
            'atlas_backend_theme.color_topbar_search_text',
            'atlas_backend_theme.color_topbar_search_placeholder',
            'atlas_backend_theme.color_theme_primary',
            'atlas_backend_theme.color_theme_background',
            'atlas_backend_theme.color_theme_text',
            'atlas_backend_theme.color_theme_text_muted',
            'atlas_backend_theme.color_theme_button_text',
            'atlas_backend_theme.focus_ring',
            'atlas_backend_theme.hover_bg',
            'atlas_backend_theme.border_color',
            'atlas_backend_theme.surface_raised',
            'atlas_backend_theme.surface_topbar',
            'atlas_backend_theme.color_systray_badge',
            'atlas_backend_theme.color_systray_badge_text',
            'atlas_backend_theme.color_dashboard_tile',
            'atlas_backend_theme.color_dashboard_tile_text',
        }

    def _atlas_integer_preset_ranges(self):
        return {
            'atlas_backend_theme.shell_sidebar_expanded': (160, 420),
            'atlas_backend_theme.shell_sidebar_collapsed': (48, 120),
            'atlas_backend_theme.shell_topbar_height': (44, 96),
            'atlas_backend_theme.chatter_default_width': (280, 720),
            'atlas_backend_theme.radius_4': (0, 32),
            'atlas_backend_theme.radius_8': (0, 48),
            'atlas_backend_theme.font_size_xs': (10, 20),
            'atlas_backend_theme.font_size_sm': (10, 22),
            'atlas_backend_theme.font_size_md': (10, 24),
        }

    def _normalize_atlas_preset_value(self, key, value):
        if key in self._atlas_color_preset_keys():
            return _normalize_css_color(value, key)
        if key in self._atlas_integer_preset_ranges():
            if isinstance(value, bool):
                raise UserError(_('Preset value for %s must be an integer.', key))
            try:
                number = int(value)
            except (TypeError, ValueError) as err:
                raise UserError(_('Preset value for %s must be an integer.', key)) from err
            if isinstance(value, float) and not value.is_integer():
                raise UserError(_('Preset value for %s must be an integer.', key))
            if isinstance(value, str) and str(number) != value.strip():
                raise UserError(_('Preset value for %s must be an integer.', key))
            minimum, maximum = self._atlas_integer_preset_ranges()[key]
            if number < minimum or number > maximum:
                raise UserError(
                    _('Preset value for %s must be between %s and %s.', key, minimum, maximum)
                )
            return str(number)
        if key == 'atlas_backend_theme.chatter_collapsed_default':
            if isinstance(value, bool):
                return 'True' if value else 'False'
            normalized = str(value).strip().lower()
            if normalized not in ('true', 'false', '1', '0'):
                raise UserError(_('Preset value for %s must be a boolean.', key))
            return 'True' if normalized in ('true', '1') else 'False'
        if key == 'atlas_backend_theme.ui_density':
            normalized = str(value).strip().lower()
            if normalized not in ('comfortable', 'compact'):
                raise UserError(_('Preset value for %s must be comfortable or compact.', key))
            return normalized
        raise UserError(_('Preset key %s is not supported.', key))

    def _validate_atlas_preset(self, payload):
        allowed_keys = set(self._atlas_preset_keys())
        unknown_keys = sorted(set(payload) - allowed_keys)
        if unknown_keys:
            raise UserError(_('Preset contains unsupported key(s): %s', ', '.join(unknown_keys)))
        return {
            key: self._normalize_atlas_preset_value(key, value)
            for key, value in payload.items()
            if value is not None and value is not False and value != ''
        }

    def _validate_atlas_settings_values(self):
        color_fields = {
            'theme_color_appsmenu_text': 'atlas_backend_theme.color_appsmenu_text',
            'theme_color_appbar_text': 'atlas_backend_theme.color_appbar_text',
            'theme_color_appbar_active': 'atlas_backend_theme.color_appbar_active',
            'theme_color_appbar_background': 'atlas_backend_theme.color_appbar_background',
            'theme_color_topbar_text': 'atlas_backend_theme.color_topbar_text',
            'theme_color_topbar_search_surface': 'atlas_backend_theme.color_topbar_search_surface',
            'theme_color_topbar_search_border': 'atlas_backend_theme.color_topbar_search_border',
            'theme_color_topbar_search_text': 'atlas_backend_theme.color_topbar_search_text',
            'theme_color_topbar_search_placeholder': 'atlas_backend_theme.color_topbar_search_placeholder',
            'theme_color_theme_primary': 'atlas_backend_theme.color_theme_primary',
            'theme_color_theme_background': 'atlas_backend_theme.color_theme_background',
            'theme_color_theme_text': 'atlas_backend_theme.color_theme_text',
            'theme_color_theme_text_muted': 'atlas_backend_theme.color_theme_text_muted',
            'theme_color_theme_button_text': 'atlas_backend_theme.color_theme_button_text',
            'theme_focus_ring': 'atlas_backend_theme.focus_ring',
            'theme_hover_bg': 'atlas_backend_theme.hover_bg',
            'theme_border_color': 'atlas_backend_theme.border_color',
            'theme_surface_raised': 'atlas_backend_theme.surface_raised',
            'theme_surface_topbar': 'atlas_backend_theme.surface_topbar',
            'theme_color_systray_badge': 'atlas_backend_theme.color_systray_badge',
            'theme_color_systray_badge_text': 'atlas_backend_theme.color_systray_badge_text',
            'theme_color_dashboard_tile': 'atlas_backend_theme.color_dashboard_tile',
            'theme_color_dashboard_tile_text': 'atlas_backend_theme.color_dashboard_tile_text',
        }
        for field_name, key in color_fields.items():
            if self[field_name]:
                self[field_name] = _normalize_css_color(self[field_name], key)

        integer_fields = {
            'theme_sidebar_expanded_width': (160, 420),
            'theme_sidebar_collapsed_width': (48, 120),
            'theme_topbar_height': (44, 96),
            'theme_chatter_default_width': (280, 720),
            'theme_radius_4': (0, 32),
            'theme_radius_8': (0, 48),
            'theme_font_size_xs': (10, 20),
            'theme_font_size_sm': (10, 22),
            'theme_font_size_md': (10, 24),
        }
        for field_name, (minimum, maximum) in integer_fields.items():
            value = self[field_name]
            if value < minimum or value > maximum:
                raise UserError(
                    _(
                        '%s must be between %s and %s.',
                        self._fields[field_name].string,
                        minimum,
                        maximum,
                    )
                )

    def set_values(self):
        self.ensure_one()
        self._validate_atlas_settings_values()
        return super().set_values()

    def action_export_theme_preset(self):
        self.ensure_one()
        icp = self.env['ir.config_parameter'].sudo()
        payload = {
            key: icp.get_str(key, default=None)
            for key in self._atlas_preset_keys()
        }
        content = json.dumps(payload, indent=2, sort_keys=True).encode('utf-8')
        self.write({
            'theme_preset_export_file': BinaryBytes(content),
            'theme_preset_export_filename': 'atlas_theme_preset.json',
        })
        return {
            'type': 'ir.actions.act_url',
            'url': '/web/content/?model=res.config.settings&id=%s&field=theme_preset_export_file&filename_field=theme_preset_export_filename&download=true' % self.id,
            'target': 'self',
        }

    def action_import_theme_preset(self):
        self.ensure_one()
        if not self.theme_preset_import_file:
            raise UserError(_('Please upload a preset file before importing.'))
        val = self.theme_preset_import_file
        raw = bytes(val) if val else b""
        if not raw.strip().startswith(b'{'):
            try:
                raw = base64.b64decode(raw, validate=True)
            except (binascii.Error, ValueError) as err:
                raise UserError(_('Preset file is not valid base64 data.')) from err
        if len(raw) > _MAX_PRESET_SIZE:
            raise UserError(_('Preset file must be 64 KB or smaller.'))
        try:
            payload = json.loads(raw.decode('utf-8'))
        except (UnicodeDecodeError, json.JSONDecodeError) as err:
            raise UserError(_('Invalid JSON preset file.')) from err
        if not isinstance(payload, dict):
            raise UserError(_('Preset file must contain a JSON object.'))

        normalized_payload = self._validate_atlas_preset(payload)
        icp = self.env['ir.config_parameter'].sudo()
        for key, value in normalized_payload.items():
            icp.set_str(key, str(value))

        self.action_reset_theme_color_assets()
        return {
            'type': 'ir.actions.client',
            'tag': 'reload',
        }
