from odoo import _, fields, models


class ResCompany(models.Model):
    
    _inherit = 'res.company'
    
    #----------------------------------------------------------
    # Fields
    #----------------------------------------------------------
    
    favicon = fields.Binary(
        string="Company Favicon", 
        attachment=True
    )
    
    auth_background_image = fields.Binary(
        string='Authentication Background Image',
        attachment=True
    )

    atlas_brand_subtitle = fields.Char(
        string='Atlas Brand Subtitle',
    )

    atlas_shell_badge = fields.Char(
        string='Atlas Shell Badge',
        help='Short label shown near the company name in Atlas topbar.',
    )

    def _atlas_auth_copy(self, path):
        """Return translated login copy without exposing translation logic in QWeb."""
        self.ensure_one()
        if path == '/web/signup':
            return (
                _('Create your account'),
                _('Join %(company)s and start working with your team.', company=self.name),
            )
        if path == '/web/reset_password':
            return (
                _('Reset your password'),
                _('Recover access to %(company)s securely.', company=self.name),
            )
        return (
            _('Welcome back'),
            _('Sign in to continue to %(company)s.', company=self.name),
        )
