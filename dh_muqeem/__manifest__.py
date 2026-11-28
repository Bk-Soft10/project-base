# Copyright 2026 Digital Harbor (https://digitalharbor.com.sa)
# License OPL-1 (https://www.odoo.com/documentation/master/legal/licenses.html).
{
    "name": "Muqeem Integration by Digital Harbor",
    "version": "20.0.2.3.3",
    "summary": "Exit re-entry, final exit, iqama, passport and Muqeem reports from Odoo HR",
    "description": """
Run Muqeem (Saudi Jawazat) interactive services and reports directly from Odoo HR.

Requires an annual Digital Harbor subscription, paid and activated from the app's
Activation screen, and a dedicated Muqeem user created by your establishment for the
integration. Questions: https://digitalharbor.com.sa
""",
    "author": "Digital Harbor",
    "maintainer": "Digital Harbor",
    "website": "https://digitalharbor.com.sa",
    "category": "Human Resources",
    "license": "OPL-1",
    "depends": ["hr", "mail"],
    "external_dependencies": {"python": ["requests"]},
    "data": [
        "security/muqeem_security.xml",
        "security/ir.access.csv",
        "data/ir_sequence_data.xml",
        "data/ir_cron_data.xml",
        "views/muqeem_request_views.xml",
        "views/muqeem_activation_views.xml",
        "views/muqeem_lookup_views.xml",
        "views/hr_employee_views.xml",
        "views/res_config_settings_views.xml",
        "views/muqeem_menus.xml",
    ],
    "images": ["static/description/banner.png", "static/description/feature_02.png", "static/description/feature_03.png",
               "static/description/feature_08.png", "static/description/feature_10.png", "static/description/feature_11.png"],
    "installable": True,
    "application": True,
}
