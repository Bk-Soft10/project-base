{
    'name': 'Atlas Backend Theme',
    'summary': 'Responsive Odoo 20 Community backend with sidebar, workspace, theme studio, branded login, and dark mode',
    'description': '''
Atlas Backend Theme gives Odoo 20 Community a focused, configurable working environment:
a responsive apps sidebar, global menu search, Workspace dashboard, branded login,
refined dialogs, integrated mail/form chatter, and a Community dark-mode switch.

**Configuration:** Settings → General Settings → Theme Settings (colors, surfaces,
density, branding, dialog behavior, and chatter width).

**Edition:** Odoo 20 Community.

**Technical layout:** see ``MAINTAINERS.md`` in the module root.

**Odoo versions:** this branch (``20.0``) targets **Odoo 20**; use the ``19.0`` branch for
**Odoo 19**. Odoo Apps listings are published per major version.
    ''',
    'version': '20.0.1.0.0',
    'category': 'Themes/Backend',
    # Odoo Apps proprietary modules: OPL-1 (see odoo.com documentation / Legal / Licenses).
    'license': 'OPL-1',
    'author': 'Kuma Telila',
    'price': 0.00,
    'currency': 'USD',
    'maintainer': 'Beineto',
    # Small module icon (Apps kanban, etc.) — not the Odoo.com store card image (see `images` below).
    'icon': '/atlas_backend_theme/static/description/icon.png',
    'website': 'https://www.linkedin.com/in/kumatelila/',
    'support': 'kumatelila26@gmail.com',
    'live_test_url': 'https://atlas.kumatelila.com/',
    'contributors': [],
    'uninstall_hook': '_uninstall_cleanup',
    'depends': [
        'base_setup',
        'mail',
        'web',
    ],
    'data': [
        'templates/webclient_runtime_variables.xml',
        'templates/webclient_colors.xml',
        'templates/webclient_appsbar.xml',
        'templates/auth_layout.xml',
        'views/workspace_menu.xml',
        'views/res_config_settings.xml',
        'views/res_users_appsbar.xml',
        'views/res_users_chatter.xml',
        'views/res_users_dialog.xml',
    ],
    'assets': {
        'web._assets_backend_helpers': [
            'atlas_backend_theme/static/src/tokens/scss/colors_light.scss',
            'atlas_backend_theme/static/src/tokens/scss/colors.scss',
            'atlas_backend_theme/static/src/tokens/scss/appsbar.variables.scss',
            'atlas_backend_theme/static/src/tokens/scss/variables.scss',
            'atlas_backend_theme/static/src/tokens/scss/appsbar.mixins.scss',
        ],
        'web.assets_web': [
            'atlas_backend_theme/static/src/libs/fontawesome/css/font-awesome.css',
            (
                'before',
                'web/static/src/core/browser/router.js',
                'atlas_backend_theme/static/src/shell/history_native_patch.js',
            ),
            'atlas_backend_theme/static/src/legacy/form_controller_alias.js',
            'atlas_backend_theme/static/src/shell/menus/app_icons.js',
            'atlas_backend_theme/static/src/shell/menus/app_menu_service.js',
            'atlas_backend_theme/static/src/shell/appsbar/appsbar.js',
            'atlas_backend_theme/static/src/shell/appsmenu/appsmenu.js',
            'atlas_backend_theme/static/src/shell/patch_webclient.js',
            'atlas_backend_theme/static/src/shell/navbar/patch_navbar.js',
            'atlas_backend_theme/static/src/shell/user_menu/patch_user_menu.js',
            'atlas_backend_theme/static/src/shell/workspace/workspace.js',
            'atlas_backend_theme/static/src/dialog/patch_dialog.js',
            'atlas_backend_theme/static/src/dialog/patch_select_create_dialog.js',
            'atlas_backend_theme/static/src/mail/patch_chatter.js',
            'atlas_backend_theme/static/src/mail/patch_thread.js',
            'atlas_backend_theme/static/src/mail/form/patch_form_compiler.js',
            'atlas_backend_theme/static/src/mail/form/patch_form_renderer.js',
            'atlas_backend_theme/static/src/shell/**/*.xml',
            'atlas_backend_theme/static/src/shell/**/*.scss',
            'atlas_backend_theme/static/src/dialog/**/*.xml',
            'atlas_backend_theme/static/src/dialog/**/*.scss',
            'atlas_backend_theme/static/src/mail/**/*.xml',
            'atlas_backend_theme/static/src/mail/**/*.scss',
            'atlas_backend_theme/static/src/settings/**/*.scss',
        ],
        'atlas_backend_theme.assets_auth': [
            'atlas_backend_theme/static/src/auth/auth_layout.scss',
        ],
        'web.assets_web_dark': [
            'atlas_backend_theme/static/src/dark/dark_mode.scss',
        ],
    },
    # Odoo Apps: first image is the store card and carousel lead.
    'images': [
        'static/description/banner.png',
        'static/description/new-workspace.png',
        'static/description/apps-gallery.png',
        'static/description/sales.png',
        'static/description/sales-form.png',
        'static/description/invoicing-dashboard.png',
        'static/description/new-login.png',
        'static/description/new-signup.png',
        'static/description/setting.png',
        'static/description/theme_screenshot.png',
    ],

}
