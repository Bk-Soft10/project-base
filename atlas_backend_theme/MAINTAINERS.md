# Atlas Backend Theme — maintainer map

Behavior-oriented layout for **Odoo 20.0** and **Owl 3**: find the **Odoo core class / plugin** you need to adjust, then open the matching **file** below.

## Architecture Notes (Odoo 20 & Owl 3)

- **Component Props:** All components declare instance props using `useProps` with `t` schemas instead of static `props` / `defaultProps`.
- **Reactivity & Refs:** State is held via reactive `proxy` or `signal`. DOM references use `signal.ref()`.
- **Plugins:** Responsive width checks use `usePlugin(UIPlugin)` or `env.services.ui.isSmall`. Debug mode toggles use `DebugModePlugin` or `odoo.debug`.
- **ICP Settings:** Parameter access uses typed methods `get_str` / `set_str` and `user_writeable=True` for self-service fields.

## tokens — design system (SCSS + config)

| Concern | Files |
|--------|--------|
| Primary variables, app bar tokens | `static/src/tokens/scss/colors.scss`, `static/src/tokens/scss/colors_light.scss`, `static/src/tokens/scss/variables.scss`, `static/src/tokens/scss/appsbar.variables.scss`, `static/src/tokens/scss/appsbar.mixins.scss` |
| Runtime CSS variables from DB | `templates/webclient_runtime_variables.xml`, `templates/webclient_colors.xml` (`ir.config_parameter` keys `atlas_backend_theme.color_*`) |
| Settings fields / asset sync | `models/res_config_settings.py`, `models/res_config_settings_colors.py` |

## shell — web client chrome & navigation

| Odoo / OWL target | Patch or component | Files |
|-------------------|-------------------|--------|
| `services` registry `app_menu` | Service | `static/src/shell/menus/app_menu_service.js` |
| `AppsBar` (custom OWL 3 `Component`) | Component + template | `static/src/shell/appsbar/appsbar.js`, `static/src/shell/appsbar/appsbar.xml` |
| `AppsMenu` extends `Dropdown` | Component | `static/src/shell/appsmenu/appsmenu.js`, `static/src/shell/appsmenu/appsmenu.scss` |
| `WebClient` | `patch()` adds `AppsBar` | `static/src/shell/patch_webclient.js` |
| `web.WebClient` template | Injects `<AppsBar/>` | `static/src/shell/webclient.xml` (`t-name`: `atlas_backend_theme.shell.WebClient`) |
| `NavBar` | `patch()` prototype + components | `static/src/shell/navbar/patch_navbar.js` |
| `web.NavBar`, `web.NavBar.AppsMenu` | QWeb inherit | `static/src/shell/navbar/navbar.xml` (`atlas_backend_theme.shell.NavBar`*) |
| `UserMenu` | `patch()` + template | `static/src/shell/user_menu/patch_user_menu.js`, `static/src/shell/user_menu/user_menu.xml` |
| `AtlasWorkspace` (Dashboard) | Owl 3 Component | `static/src/shell/workspace/workspace.js`, `static/src/shell/workspace/workspace.xml`, `workspace.scss` |
| Form View Create Button | `web.FormView.Buttons` inherit | `static/src/shell/control_panel.scss`, `static/src/shell/form_view.scss` |
| Global layout & responsive SCSS | — | `static/src/shell/shell.scss`, `static/src/shell/navbar/navbar.scss`, `static/src/shell/appsbar/appsbar.scss`, `static/src/shell/appsmenu/appsmenu.scss`, `static/src/shell/views_compact.scss` |

## views & forms

| Concern | Details | Files |
|---------|---------|-------|
| Top-level List / Kanban cards | Standalone view controllers wrapped in card containers | `static/src/shell/shell.scss`, `static/src/shell/views_compact.scss` |
| Embedded x2many sub-lists | Border, shadow, and radius resets inside form views / notebooks | `static/src/shell/form_view.scss`, `static/src/shell/views_compact.scss` |
| Notebook tab headers | Modern underline tabs with `--atlas-primary` active indicator | `static/src/shell/form_view.scss` |
| Tax mode switcher | Segmented control styling for `document_tax_mode_selector` and `o_selection_badge` | `static/src/shell/form_view.scss` |
| Smart Buttons | 38px elevated cards with min-width and crisp borders | `static/src/shell/shell.scss` |
| Breadcrumbs & CogMenu | Single-level breadcrumb row alignment | `static/src/shell/control_panel.scss` |

## dialog — modals

| Odoo target | Patch | Files |
|-------------|-------|--------|
| `Dialog` | `patch()` | `static/src/dialog/patch_dialog.js` |
| `web.Dialog`, `web.Dialog.header` | QWeb inherit | `static/src/dialog/dialog.xml` |
| `SelectCreateDialog` | `patch()` | `static/src/dialog/patch_select_create_dialog.js` |
| Styles | — | `static/src/dialog/dialog.scss` |

## mail / form_chatter — discuss & forms

| Odoo target | Patch | Files |
|-------------|-------|--------|
| `Chatter` (`@mail/...`) | `patch()` | `static/src/mail/patch_chatter.js` |
| `mail.Chatter` template | QWeb inherit | `static/src/mail/chatter.xml` |
| `Thread` | `patch()` + props | `static/src/mail/patch_thread.js` |
| `mail.Thread` template | QWeb inherit | `static/src/mail/thread.xml` |
| `FormCompiler` | `patch()` | `static/src/mail/form/patch_form_compiler.js` |
| `FormRenderer` | `patch()` | `static/src/mail/form/patch_form_renderer.js` |
| Styles | — | `static/src/mail/chatter.scss`, `static/src/mail/form/form.scss` |

**localStorage keys:** `atlas_backend_theme.chatter.notifications`, `atlas_backend_theme.chatter.width`

## auth — login & signup branding

| Concern | Details | Files |
|---------|---------|-------|
| Branded Auth Layout | Royal blue button tokens, autofill reset, theme icon fallback | `templates/auth_layout.xml`, `static/src/auth/auth_layout.scss` |

## dark mode

| Concern | Bundle | Files |
|---------|--------|-------|
| Odoo Community dark theme | `web.assets_web_dark` | `static/src/dark/dark_mode.scss` |

## legacy

| Purpose | File |
|---------|------|
| Legacy `web.FormController` alias | `static/src/legacy/form_controller_alias.js` |

## Asset load order (`web.assets_web`)

Defined in `__manifest__.py`: Font Awesome 4.7 bundle → history patch → legacy shim → `app_menu` service → `AppsBar` / `AppsMenu` → shell patches → dialog patches → mail patches → form patches → then `**/*.xml` / `**/*.scss` per folder.
