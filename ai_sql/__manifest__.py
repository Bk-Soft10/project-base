# -*- coding: utf-8 -*-
{
    'name': 'Odoo AI SQL Generator',
    'summary': 'Turn plain-English questions into Odoo-compatible SQL. The AI reads your Odoo schema (including custom models and fields), generates the exact SQL query, runs it, and shows results in a table you can export to Excel. Bring your own OpenAI, Gemini, or Claude key. Useful for Odoo developers, analysts, and admins who want fast answers from sales, inventory, CRM, accounting, and custom data without writing SQL by hand.',
    'description': """
      Odoo AI SQL Generator uses ChatGPT tech for AI data analytics. Ask questions, get Odoo SQL queries. Real-time SQL assistant; see results, export data. Like AI dashboard  for your Odoo database. Chat GPT AI agent for Odoo AI. Your direct OpenAI key enables SQL exploration. No data sync, instant insights. Get Odoo AI for SQL
    """,
    'author': "Niyu Labs",
    'website': "https://niyulabs.com", # Replace with actual
    'category': 'Productivity',
    'version': '20.0.1.0.0',
    'support': "info@niyulabs.com",
    'live_test_url': 'https://youtu.be/b7Z63-2Xh4U',
    'price': 0,
    'currency': 'USD',
    'images': ['static/description/banner.gif'],
    'external_dependencies': {
    'python': ['openai','requests','xlsxwriter']
    },
    'license': 'OPL-1',
    'depends': ['base', 'web'],
    'data': [
        'views/res_config_settings_views.xml',
        'views/sql_generator_menu.xml',
    ],
    'assets': {
        'web.assets_backend': [
            # Core OWL libraries are usually included by default if Owl component is used correctly
            'ai_sql/static/src/owl_components/sql_generator_view/sql_generator_view.js',
            'ai_sql/static/src/owl_components/sql_generator_view/sql_generator_view.xml',
            # 'ai_sql/static/src/sql_generator_view.scss',
        ],
    },
    'external_dependencies': {
        'python': ['openai', 'requests', 'xlsxwriter'],
    },
    'application': True,
    'installable': True,
}
