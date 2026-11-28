`20.0.1.0.0`
------------

- **Odoo 20 & Owl 3 Migration:**
  - Upgraded Owl components from Owl 2 to Owl 3. Replaced deprecated static
    ``props`` and ``defaultProps`` with instance schemas using ``useProps``.
  - Replaced ``useState`` and mutable state assumptions with reactive ``proxy``
    and ``signal``.
  - Migrated DOM refs from ``useRef`` to ``signal.ref()``.
  - Adapted to Odoo 20's ``UIPlugin`` for reactive ``isSmall`` signals and
    ``DebugModePlugin`` for debug mode toggling (replacing removed ``env.isSmall``
    and ``env.debug``).
  - Switched action props to ``@web/webclient/actions/action_plugin``.
- **Server ORM & Typed Settings:**
  - Migrated ``ir.config_parameter`` access to Odoo 20 typed helpers (``get_str``,
    ``set_str``).
  - Adapted binary fields and branding logo payloads to ``BinaryBytes``.
  - Marked user preference fields with ``user_writeable=True`` for self-service
    preference persistence.
- **Frontend Assets & Icon Stability:**
  - Embedded Font Awesome 4.7 webfonts and CSS directly within the theme bundle
    to ensure resilient app icon rendering across custom and standard modules.
  - Set default theme mode to Light mode with seamless Dark mode support.
- **Form View & UX Polish:**
  - Added standalone Create button (``+``) extension in form view control panels.
  - Elevated smart buttons (``.oe_stat_button``) as 38px rounded cards with clear borders.
  - Aligned single-level breadcrumbs and CogMenu actions button on a clean single row.
  - Scoped standalone list view card containers strictly to top-level view controllers,
    and explicitly reset embedded x2many sub-lists inside ``.o_form_view`` / ``.o_notebook``
    to ensure seamless integration without awkward nested card boxes.
  - Upgraded notebook tabs with sleek modern underline styling.
  - Branded the ``document_tax_mode`` selector ("Tax Excl." / "Tax Incl.") and
    active selection badges to use theme brand tokens (``var(--atlas-primary)``)
    instead of default Odoo purple.
- **Branded Authentication:**
  - Redesigned ``/web/login`` with royal blue submit buttons, input autofill
    resets, and automatic theme icon fallback.

`19.0.1.1.0`
------------

- Upgrade safety: remove configuration parameters and database tables left by
  the retired Atlas AI assistant and application-usage tracker, and update the
  legacy chatter preference view before Odoo validates inherited user views.
- Hardening: validate presets and settings values, clamp runtime dimensions,
  isolate optional workspace sections, and avoid returning hidden finance data.
- Odoo 19 compatibility: use the supported JSON-RPC route type.
- Preferences: make density and chatter follow global defaults until a user
  explicitly overrides them, and persist both expanded and collapsed chatter.
- Settings: rename dialog and Purchase-dashboard choices accurately, document
  status colors as separate from JSON presets, and remove unsupported dark-mode
  controls and their generated overrides.
- Reset: restore all documented runtime tokens and compiled status colors.
- Cleanup: remove retired workspace controller branches, unused cash-flow data,
  dead JavaScript helpers and SCSS selectors, obsolete dark tokens, duplicate
  asset declarations, and unreferenced image files.
- Performance: batch Discuss previews, aggregate revenue in SQL, reuse a bounded
  activity snapshot, lazy-load team activity, and fetch dashboard data alongside
  Chart.js. The seeded full-app benchmark stays below 40 warm ORM queries.
- Frontend assets: replace externally hosted Material Symbols with Odoo's bundled
  Font Awesome icons, use the system font stack, remove the global layout font
  injection, and isolate login styling from public website bundles.
- Accessibility and localization: regenerate the complete translation template,
  translate runtime copy, make dashboard filters and rows keyboard-operable,
  add chart summaries and image alternatives, correct shell ARIA roles, expose
  focus indicators, and respect reduced-motion preferences.

`19.0.1.0.3`
------------

- Apps listing: add a UI-first store banner, clearer compatibility/support copy,
  and an expanded screenshot carousel; remove obsolete promotional assets.
- Shell: preserve editing shortcuts, prevent duplicate command-palette opens, and
  make user/menu preferences resilient to malformed browser data.
- Theme: use Odoo's unprefixed Bootstrap variables for dashboard buttons, badges,
  and settings gutters; add translatable navbar greetings.

`19.0.1.0.1`
------------

- **Odoo 19:** remove dependency on removed ``web_editor`` module; add
  ``atlas.theme.assets`` abstract model with SCSS customization helpers (replaces
  inheritance from ``web_editor.assets``).

`19.0.1.0.0`
------------

- Branch ``19.0`` aligned for **Odoo 19.0** (manifest version, docs, Apps description).
- Parity baseline: same feature set as ``18.0.1.0.2``; validate on Odoo 19 before release.

`18.0.1.0.2`
------------

- License: distribute under **Odoo Proprietary License v1.0 (OPL-1)** per Odoo Apps guidelines; add ``COPYRIGHT`` and replace ``LICENSE`` text accordingly.
- Copyright and manifest author: **Kuma Telila**.

`18.0.1.0.1`
------------

- Workspace: discuss/activities row, Chart.js status charts, layout and activity-group cap.
- Theme: form primary buttons, statusbar, and notebook tabs follow ``--atlas-primary``.
- Shell: sidebar brand opens Workspace; ignore local ``conf/`` and addon zip in repo.
- Apps listing: manifest copy and version bump for Odoo Apps / 19.0 branch packaging.

`18.0.1.0.0`
------------

- Rename module to ``atlas_backend_theme``; reorganize ``static/src`` by behavior
  (tokens, shell, dialog, mail, legacy); add ``MAINTAINERS.md``.

`1.2.0`
-------

- Add Dialog Module

`1.1.0`
-------

- Add Chatter Module

`1.0.0`
-------

- Initial Release
