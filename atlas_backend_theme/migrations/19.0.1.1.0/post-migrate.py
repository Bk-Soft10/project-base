import logging

from odoo.tools import SQL, sql


_logger = logging.getLogger(__name__)


OBSOLETE_AI_PARAMETERS = (
    'atlas_backend_theme.ai_enabled',
    'atlas_backend_theme.ai_kill_switch',
    'atlas_backend_theme.ai_api_key',
    'atlas_backend_theme.ai_model',
    'atlas_backend_theme.ai_system_prompt',
    'atlas_backend_theme.ai_temperature',
    'atlas_backend_theme.ai_max_tokens',
    'atlas_backend_theme.ai_rate_limit_per_minute',
    'atlas_backend_theme.ai_token_cap_daily',
    'atlas_backend_theme.ai_allowed_group_xmlids',
)

OBSOLETE_ACCESS_XMLIDS = (
    'access_atlas_ai_log_admin',
    'access_atlas_app_usage_user',
)

OBSOLETE_TABLES = (
    'atlas_ai_log',
    'atlas_app_usage',
)

RETIRED_DARK_COLOR_ASSET = 'atlas_backend_theme/static/src/tokens/scss/colors_dark.scss'


def migrate(cr, version):
    """Remove data left by Atlas features retired before 19.0.1.1.0."""
    cr.execute(
        """
        DELETE FROM ir_config_parameter
        WHERE key IN %s
        """,
        [OBSOLETE_AI_PARAMETERS],
    )
    removed_parameters = cr.rowcount

    cr.execute(
        """
        DELETE FROM ir_model_access AS access
        USING ir_model_data AS data
        WHERE data.module = 'atlas_backend_theme'
          AND data.model = 'ir.model.access'
          AND data.name IN %s
          AND access.id = data.res_id
        """,
        [OBSOLETE_ACCESS_XMLIDS],
    )
    cr.execute(
        """
        DELETE FROM ir_model_data
        WHERE module = 'atlas_backend_theme'
          AND name IN %s
        """,
        [OBSOLETE_ACCESS_XMLIDS],
    )

    for table in OBSOLETE_TABLES:
        cr.execute(SQL('DROP TABLE IF EXISTS %s', SQL.identifier(table)))

    cr.execute(
        """
        UPDATE res_users
        SET atlas_density_mode = 'system'
        WHERE atlas_density_mode IS NULL OR atlas_density_mode = 'compact'
        """
    )
    if sql.column_exists(cr, 'res_users', 'atlas_chatter_collapsed'):
        cr.execute(
            """
            UPDATE res_users
            SET atlas_chatter_state = CASE
                WHEN atlas_chatter_collapsed THEN 'collapsed'
                ELSE 'system'
            END
            """
        )
        cr.execute('ALTER TABLE res_users DROP COLUMN atlas_chatter_collapsed')
    else:
        cr.execute(
            """
            UPDATE res_users
            SET atlas_chatter_state = 'system'
            WHERE atlas_chatter_state IS NULL
            """
        )

    # Dark-mode customization was never applied consistently by the Community
    # theme. Remove generated overrides now that the unsupported control and
    # bundle declaration have been retired.
    cr.execute(
        """
        DELETE FROM ir_asset
        WHERE path LIKE %s OR target LIKE %s
        """,
        [f'%{RETIRED_DARK_COLOR_ASSET}%', f'%{RETIRED_DARK_COLOR_ASSET}%'],
    )
    cr.execute(
        """
        DELETE FROM ir_attachment
        WHERE url LIKE %s
        """,
        [f'%{RETIRED_DARK_COLOR_ASSET}%'],
    )

    _logger.info(
        'Atlas 19.0.1.1.0 cleanup removed %s obsolete AI parameter(s) and retired tables: %s',
        removed_parameters,
        ', '.join(OBSOLETE_TABLES),
    )
