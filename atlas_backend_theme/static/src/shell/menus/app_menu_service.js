/** @odoo-module **/

import { registry } from "@web/core/registry";
import { user } from "@web/core/user";
import { computeAppsAndMenuItems, reorderApps } from "@web/webclient/menus/menu_helpers";
import { getAtlasAppIcon } from "@atlas_backend_theme/shell/menus/app_icons";

/**
 * app_menu service — app list and selection helpers for shell UI (sidebar, apps menu).
 */
export const appMenuService = {
    dependencies: ["menu"],
    start(_env, { menu }) {
        return {
            getCurrentApp() {
                return menu.getCurrentApp();
            },

            getAppsMenuItems() {
                const menuItems = computeAppsAndMenuItems(
                    menu.getMenuAsTree('root')
                );
                const apps = menuItems.apps;
                let menuConfig = null;
                try {
                    menuConfig = JSON.parse(
                        user.settings?.homemenu_config || 'null'
                    );
                } catch {
                    // Ignore a stale or malformed preference instead of breaking navigation.
                }
                if (menuConfig) {
                    reorderApps(apps, menuConfig);
                }
                return apps.map((app) => ({
                    ...app,
                    atlasIcon: getAtlasAppIcon(app),
                }));
            },

            async selectApp(app) {
                menu.selectMenu(app);
            },
        };
    },
};

registry.category("services").add("app_menu", appMenuService, { force: true });
