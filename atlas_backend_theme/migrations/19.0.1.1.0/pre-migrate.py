import logging


_logger = logging.getLogger(__name__)


def migrate(cr, version):
    """Make legacy user views valid before Odoo starts loading Atlas XML.

    Odoo validates the full inherited user form while loading each view. An
    existing 19.0.1.0.x chatter view can therefore be validated while the
    appsbar view is loading, before the new chatter XML has replaced its retired
    boolean field. Updating the stored architecture here keeps that validation
    order safe; the post-migration still transfers the legacy column's values.
    """
    cr.execute(
        """
        UPDATE ir_ui_view AS view
        SET arch_db = replace(
            view.arch_db::text,
            'atlas_chatter_collapsed',
            'atlas_chatter_state'
        )::jsonb
        FROM ir_model_data AS data
        WHERE data.module = 'atlas_backend_theme'
          AND data.model = 'ir.ui.view'
          AND data.name = 'view_res_users_form_chatter'
          AND data.res_id = view.id
          AND view.arch_db::text LIKE '%%atlas_chatter_collapsed%%'
        """
    )
    if cr.rowcount:
        _logger.info('Updated the legacy Atlas chatter preference view before XML validation.')
