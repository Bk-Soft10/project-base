from odoo import models, fields


class ResUsers(models.Model):

    _inherit = 'res.users'

    sidebar_type = fields.Selection(
        selection=[
            ('invisible', 'Invisible'),
            ('small', 'Small'),
            ('large', 'Large'),
        ],
        string="Sidebar Type",
        default='large',
        required=True,
        user_writeable=True,
    )

    chatter_position = fields.Selection(
        selection=[
            ('side', 'Side'),
            ('bottom', 'Bottom'),
        ],
        string="Chatter Position",
        default='side',
        required=True,
        user_writeable=True,
    )

    dialog_size = fields.Selection(
        selection=[
            ('minimize', 'Default'),
            ('maximize', 'Fullscreen'),
        ],
        string="Dialog Size",
        default='minimize',
        required=True,
        user_writeable=True,
    )

    atlas_density_mode = fields.Selection(
        selection=[
            ('system', 'Use System Default'),
            ('comfortable', 'Comfortable'),
            ('compact', 'Compact'),
        ],
        string='Density Mode',
        default='system',
        required=True,
        user_writeable=True,
    )

    atlas_chatter_state = fields.Selection(
        selection=[
            ('system', 'Use System Default'),
            ('expanded', 'Expanded'),
            ('collapsed', 'Collapsed'),
        ],
        string='Chatter Initial State',
        default='system',
        required=True,
        user_writeable=True,
    )
