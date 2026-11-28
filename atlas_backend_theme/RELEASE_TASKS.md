# Atlas Backend Theme — Release Tasks

Target release: **20.0.1.0.0**  
Supported platform: **Odoo 20 Community and Enterprise Editions**  
Target initial price: **$79.50 USD**

Each stage must be implemented, tested, and committed separately. Do not publish
the module until every release-gate task is complete.

## Stage 1 — Upgrade and data safety

Suggested commit: `Migrate removed Atlas features safely`

- [x] Add `migrations/19.0.1.1.0/`.
- [x] Remove obsolete Atlas AI configuration parameters, including stored API keys.
- [x] Remove the obsolete `atlas_ai_log` table.
- [x] Remove the obsolete `atlas_app_usage` table.
- [x] Clean obsolete access records and their external IDs.
- [x] Preserve all current branding and valid theme configuration.
- [x] Test an upgrade from `19.0.1.0.4`.
- [x] Bump the manifest version to `19.0.1.1.0`.

Acceptance criteria:

- A clean installation succeeds.
- An upgrade from `19.0.1.0.4` succeeds.
- Removed secrets, parameters, tables, and metadata do not remain.
- Current branding and valid theme settings survive the upgrade.

## Stage 2 — Configuration and security hardening

Suggested commit: `Validate Atlas theme configuration`

- [x] Define a strict schema for imported preset JSON.
- [x] Validate hexadecimal, RGB, RGBA, and other supported color formats.
- [x] Validate booleans and selection values.
- [x] Set safe numeric ranges for sidebar dimensions, chatter width, radii, and font sizes.
- [x] Add a preset upload size limit.
- [x] Reject unknown or invalid values with clear `UserError` messages.
- [x] Parse configuration parameters safely in `session_info`.
- [x] Prevent imported values from injecting arbitrary CSS declarations.
- [x] Change the workspace route from `type='json'` to `type='jsonrpc'`.
- [x] Do not calculate or return finance data when `show_finance` is false.
- [x] Isolate optional dashboard sections so one failure does not break the full dashboard.

Acceptance criteria:

- Malformed presets cannot break login or web-client startup.
- Invalid presets do not partially update configuration.
- Low-privilege users receive no hidden financial payload.
- Atlas produces no Odoo 19 JSON-route deprecation warning.

## Stage 3 — Correct settings behavior

Suggested commit: `Correct Atlas theme defaults and preferences`

- [x] Make the global density setting act as a real default.
- [x] Add a per-user `Use system default` density option.
- [x] Separate the global chatter default from each user's explicit preference.
- [x] Allow users to keep chatter expanded when the global default is collapsed.
- [x] Rename dialog choices from `Minimize`/`Maximize` to `Default`/`Fullscreen`.
- [x] Verify reset restores every documented Atlas token.
- [x] Include status colors in preset import/export, or document their exclusion clearly.
- [x] Remove nonfunctional dark-mode settings from the initial release.
- [x] Rename `Dashboard Tile` to describe its actual Purchase-dashboard scope, or apply it consistently.

Acceptance criteria:

- Global defaults affect users without explicit preferences.
- Per-user overrides survive reload and logout.
- Reset, import, and export operate on the same documented settings.
- The settings screen contains no controls that have no visible effect.

## Stage 4 — Remove unused implementation

Suggested commit: `Remove obsolete Atlas implementation`

- [x] Delete `_get_pipeline` from the workspace controller.
- [x] Delete `_get_quick_overview` from the workspace controller.
- [x] Delete `_get_alerts` from the workspace controller.
- [x] Delete `_get_inventory` from the workspace controller.
- [x] Remove unused JavaScript getters such as `inflowWidth` and `outflowWidth`.
- [x] Remove confirmed orphaned workspace SCSS selectors.
- [x] Remove unused `static/src/img/background.png`.
- [x] Remove unused `static/description/theme_screenshot1.png`.
- [x] Remove the empty access CSV from the manifest.
- [x] Remove the unused `_setup_module()` function.
- [x] Remove redundant asset declarations.
- [x] Correct stale paths in `MAINTAINERS.md`.
- [x] Search for and remove all remaining runtime AI and app-usage references (migration history retained).

Acceptance criteria:

- Dashboard appearance and behavior remain unchanged.
- No template, asset, or module-loading errors are introduced.
- A clean installation still succeeds.
- Removed features leave no source-code or documentation remnants.

## Stage 5 — Workspace performance

Suggested commit: `Optimize Atlas workspace loading`

- [x] Batch Discuss message retrieval instead of searching for each channel separately.
- [x] Replace Python aggregation with `_read_group` where appropriate.
- [x] Consolidate repeated activity queries.
- [x] Add explicit limits to every dashboard query.
- [x] Load Chart.js and workspace data concurrently.
- [x] Avoid loading Chart.js when no charts are displayed (the workspace always renders its activity charts; the bundle is scoped to this action).
- [x] Return dashboard sections independently when optional modules fail.
- [x] Benchmark the dashboard using a representative seeded database.

Performance targets:

- Fewer than 40 ORM queries for a normal dashboard load.
- Less than 500 ms server response time on the reference development database.
- No unbounded recordset loading.
- No N+1 message-query pattern.

Measured locally on the full 84-module test stack with 40 sales orders, 25
purchase orders, 30 tasks, 24 activities, 16 Discuss channels, and 80 messages:
39 warm ORM queries across the two parallel initial data requests and about
110 ms wall time for the slower request. Team activities load on demand in a
separate 8-query request.

## Stage 6 — Self-contained frontend assets

Suggested commit: `Make Atlas frontend assets self-contained`

- [x] Replace Material Symbols with Font Awesome, Odoo icons, or bundled SVG icons.
- [x] Use a system font stack or bundle Inter locally with its license.
- [x] Remove requests to Google Fonts and `fonts.gstatic.com`.
- [x] Avoid modifying global `web.layout` when a narrower template can be used.
- [x] Prevent Atlas backend assets from leaking into public website pages.
- [x] Verify login, navigation, and dashboard icons without internet access.

Acceptance criteria:

- Atlas makes zero external font or icon requests.
- Icons render correctly when external network access is blocked.
- Public website pages do not load Atlas backend-only resources.
- All bundled third-party assets include compatible license notices.

Verified on a clean Odoo 19 database by compiling `web.assets_web` and the
auth-only Atlas bundle with no external assets. The ordinary
`web.assets_frontend` bundle contains no Atlas files; navigation and workspace
icons use Odoo's bundled Font Awesome distribution.

## Stage 7 — Translation and accessibility

Suggested commit: `Complete Atlas localization and accessibility`

- [x] Regenerate `i18n/atlas_backend_theme.pot` from the final source.
- [x] Update the German translation or remove the misleading incomplete file.
- [x] Make login headings and descriptions extractable for translation.
- [x] Translate JavaScript errors, roles, labels, tooltips, and empty states.
- [x] Replace clickable `div` and `span` elements with semantic buttons where possible.
- [x] Add keyboard behavior when a semantic element cannot be used.
- [x] Add textual chart summaries for screen readers.
- [x] Correct sidebar and menu ARIA structure.
- [x] Add missing image alternative text.
- [x] Add `prefers-reduced-motion` support.
- [x] Verify visible keyboard focus indicators.
- [x] Test all primary workflows using only a keyboard.

Acceptance criteria:

- The POT file matches the current source and contains all Atlas messages.
- The shipped German file, if retained, is complete enough to advertise.
- Sidebar, dashboard, dialogs, chatter, settings, and login are keyboard accessible.
- Charts communicate their values without relying only on canvas or color.

Verified on a clean Odoo 19 database with compiled backend and authentication
bundles. A source-level keyboard audit confirms that primary Atlas actions and
filters use native controls, navigation has coherent ARIA roles, all images have
alternatives, chart canvases have text summaries, Escape closes the mobile
sidebar, and visible focus styles cover the shell and workspace. The incomplete
German catalog was removed until a reviewed translation is available.

## Stage 8 — Automated regression tests

Suggested commit: `Add Atlas release regression tests`

### Backend and migration tests

- [ ] Clean installation.
- [ ] Upgrade from `19.0.1.0.4`.
- [ ] AI and app-usage migration cleanup.
- [ ] Uninstall cleanup.
- [ ] Preset validation and atomic import.
- [ ] Theme reset behavior.
- [ ] Global and per-user preference fallback.
- [ ] Workspace access control.
- [ ] Finance payload restriction.
- [ ] Optional-module failure isolation.
- [ ] Multi-company branding.

### Frontend and tour tests

- [ ] Sidebar expand, collapse, hide, and mobile drawer behavior.
- [ ] Global menu search and command palette.
- [ ] Workspace quick actions.
- [ ] Activity and Discuss navigation.
- [ ] Chatter collapse, resize, and width reset.
- [ ] Dialog fullscreen behavior.
- [ ] Theme preset import, export, and reset.
- [ ] Login, signup, and password-reset rendering.

### Test matrix

- [ ] Minimal dependencies only: `base_setup`, `mail`, and `web`.
- [ ] Sales, CRM, Accounting, Purchase, Inventory, and Project installed.
- [ ] Administrator.
- [ ] Regular internal user.
- [ ] Salesperson and sales manager.
- [ ] Accounting user.
- [ ] Multi-company user.
- [ ] Responsive widths: 390, 768, 1024, and 1440 pixels.

## Stage 9 — Marketplace presentation

Suggested commit: `Prepare Atlas marketplace release`

- [ ] Rename the product to `Atlas Backend Theme`.
- [x] Document Community and Enterprise compatibility.
- [ ] Remove claims about frequent apps and usage tracking.
- [ ] Remove the LinkedIn link from the store description.
- [ ] Update README, changelog, maintainer documentation, and manifest copy.
- [ ] Document current limitations honestly.
- [ ] Replace the HTTP IP demo with a branded HTTPS domain.
- [ ] Provide safe demo credentials and periodic demo database reset.
- [ ] Recapture every screenshot from the final release candidate.
- [ ] Re-record short demonstrations of the final dashboard, settings, login, and chatter.
- [ ] Compress promotional media.
- [ ] Target a complete package size below 10 MB.
- [ ] Document support scope and expected response time.
- [ ] Set the price to `$59.00`.

Acceptance criteria:

- The app name complies with Odoo's 25-character limit.
- Every advertised feature exists in the package.
- Screenshots and videos match the shipped build.
- The description contains no prohibited external links.
- The live demo is available over HTTPS.

## Stage 10 — Release candidate and publication

Suggested commit: `Release Atlas Backend Theme 19.0.1.1.0`

- [ ] Run a final clean installation.
- [ ] Run the supported upgrade path.
- [ ] Run uninstall and reinstall validation.
- [ ] Test the packaged archive rather than only the working tree.
- [ ] Ensure development directories and caches are not included.
- [ ] Confirm zero Atlas console errors in Chrome and Firefox.
- [ ] Confirm zero Atlas server warnings.
- [ ] Verify mobile, tablet, and desktop layouts.
- [ ] Verify the module without external network access.
- [ ] Generate and record the final archive checksum.
- [ ] Create Git tag `19.0.1.1.0`.
- [ ] Keep a rollback archive of the exact published package.
- [ ] Upload the release to Odoo Apps.

## Release gate

The $59 release is ready only when all of the following are true:

- [ ] Clean install, upgrade, uninstall, and packaged-install tests pass.
- [ ] Removed AI/app-usage data is migrated safely.
- [ ] Preset imports cannot break the web client or inject CSS.
- [ ] Low-privilege users receive no hidden finance payload.
- [ ] Settings contain no ineffective controls.
- [ ] Workspace loading meets the agreed performance targets.
- [ ] Runtime fonts and icons are self-contained.
- [ ] Translation template is current.
- [ ] Primary workflows are keyboard accessible.
- [ ] Store metadata, media, demo, and changelog match the final build.
- [ ] The repository and release archive contain no development artifacts.

## Post-release premium backlog

Completing this section would support increasing the price toward **$79 USD**.

- [ ] Implement real Light, Dark, and Auto modes.
- [ ] Build and validate complete RTL behavior.
- [ ] Add a maintained Arabic translation.
- [ ] Add automated WCAG contrast tests.
- [x] Validate Odoo Enterprise Edition compatibility.
- [ ] Support per-company theme palettes.
- [ ] Add multiple curated theme presets.
- [ ] Add Safari-specific regression testing.
- [ ] Add configurable workspace widgets, favorites, or shortcuts.
