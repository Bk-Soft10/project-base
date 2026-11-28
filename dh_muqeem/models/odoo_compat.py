# Copyright 2026 Digital Harbor (https://digitalharbor.com.sa)
# License OPL-1 (https://www.odoo.com/documentation/master/legal/licenses.html).
"""Small helpers so the same Python code runs on Odoo 15 to 20."""
from odoo.release import version_info

ODOO_MAJOR = version_info[0]

# Client action that reloads the current view after a notification (16+), else a full reload.
RELOAD_TAG = "soft_reload" if ODOO_MAJOR >= 16 else "reload"


def count_by(model, domain, field):
    """Return {record_id: count} of `model` records matching `domain`, grouped by the many2one `field`."""
    if ODOO_MAJOR >= 17:
        return {rec.id: count for rec, count in model._read_group(domain, [field], ["__count"])}
    rows = model.read_group(domain, [field], [field])
    return {row[field][0]: row["%s_count" % field] for row in rows if row[field]}


def reload_after(params):
    """Add the reload-after-notification action to display_notification params."""
    params["next"] = {"type": "ir.actions.client", "tag": RELOAD_TAG}
    return params


def get_param(env, key, default=False):
    """Read a system parameter (get_param up to Odoo 19, get_str from Odoo 20)."""
    icp = env["ir.config_parameter"].sudo()
    if hasattr(icp, "get_str"):
        return icp.get_str(key) or default
    return icp.get_param(key, default)


def set_param(env, key, value):
    """Write a system parameter; a False value clears it."""
    icp = env["ir.config_parameter"].sudo()
    if hasattr(icp, "set_str"):
        return icp.set_str(key, value)
    return icp.set_param(key, value)
