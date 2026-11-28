# Atlas Backend Theme

Backend theme for **Odoo 20.0** (git branch **`20.0`**): shell (navbar, apps bar, apps menu),
dialog chrome, mail/form chatter integration, optional **Workspace** dashboard. Built for Owl 3. Configure colors in **Settings → General Settings → Theme Settings**.

For **Odoo 19.0**, use branch **`19.0`**; for **Odoo 18.0**, use branch **`18.0`**. When publishing to [Odoo Apps](https://apps.odoo.com/),
register the branch that matches the Odoo series.

Assets are grouped **by behavior** under `static/src/`.

## Layout

| Area | Path | Role |
|------|------|------|
| **tokens** | `static/src/tokens/scss/` | SCSS variables, light and dark color tokens |
| **shell** | `static/src/shell/` | Web client chrome, navigation, user menu |
| **dialog** | `static/src/dialog/` | Modal sizing and select/create dialog |
| **mail** | `static/src/mail/` | Chatter, thread, form compiler/renderer |
| **legacy** | `static/src/legacy/` | `odoo.define` shim for `FormController` |

See **MAINTAINERS.md** in this directory for Odoo core classes → patch file mapping.

## Customization

- Colors: `static/src/tokens/scss/` and Settings → Theme Settings (parameters `atlas_backend_theme.color_*`).
- Images: `static/description/` and company branding uploads.
- QWeb template names use the `atlas_backend_theme.<area>.*` prefix (e.g. `atlas_backend_theme.shell.NavBar`).

## Repository layout

When this module is cloned from GitHub, it usually sits under **`atlas_backend_theme/`**
at the repository root. Add the **parent** of this folder to `addons_path` (or symlink
this directory into your addons tree).

## License

Copyright © Kuma Telila. **OPL-1** — see `LICENSE` and `COPYRIGHT` in this directory, and
[Odoo legal: Licenses](https://www.odoo.com/documentation/20.0/legal/licenses.html).
