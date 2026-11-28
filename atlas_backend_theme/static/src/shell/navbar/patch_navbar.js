/** @odoo-module **/

import { user } from '@web/core/user';
import { browser } from '@web/core/browser/browser';
import { cookie } from '@web/core/browser/cookie';
import { _t } from '@web/core/l10n/translation';
import { patch } from '@web/core/utils/patch';
import { useService } from '@web/core/utils/hooks';
import { render } from '@web/owl2/utils';
import { NavBar } from '@web/webclient/navbar/navbar';
import { AppsMenu } from "@atlas_backend_theme/shell/appsmenu/appsmenu";

patch(NavBar.prototype, {
    setup() {
        super.setup();
        this.appMenuService = useService('app_menu');
        this.commandService = useService('command');
    },

    /**
     * Core adapt() hides overflowing app section tabs behind a compact "More"
     * control (~46px). With the persistent Atlas sidebar, measured width is often
     * too small so every tab is collapsed and only that control remains. Keep all
     * sections visible and scroll the subnav horizontally instead.
     */
    async adapt() {
        if (!this.root()) {
            return;
        }
        const sectionsMenu = this.appSubMenus();
        if (!sectionsMenu) {
            return;
        }
        const hadExtra = this.currentAppSectionsExtra.length > 0;
        const sections = [
            ...sectionsMenu.querySelectorAll(':scope > *:not(.o_menu_sections_more)'),
        ];
        for (const section of sections) {
            section.classList.remove('d-none');
        }
        this.currentAppSectionsExtra = [];
        if (hadExtra) {
            return render(this);
        }
    },

    get topbarSearchPlaceholder() {
        return _t('Search menus and commands…');
    },

    openCommandPalette() {
        if (this.commandService) {
            this.commandService.openMainPalette();
        }
    },

    toggleSidebar() {
        this.env.bus.trigger('ATLAS_SIDEBAR:TOGGLE');
    },

    toggleColorScheme() {
        cookie.set('color_scheme', this.isDarkColorScheme ? 'light' : 'dark');
        browser.location.reload();
    },

    get isDarkColorScheme() {
        return cookie.get('color_scheme') === 'dark';
    },

    get colorSchemeToggleLabel() {
        return this.isDarkColorScheme ? _t('Switch to light mode') : _t('Switch to dark mode');
    },

    get searchShortcutLabel() {
        return navigator.platform.toLowerCase().includes('mac') ? 'Cmd K' : 'Ctrl K';
    },

    get greetingLabel() {
        const hour = new Date().getHours();
        const greeting = hour < 12
            ? _t('Good Morning')
            : hour < 18
                ? _t('Good Afternoon')
                : _t('Good Evening');
        const userName = user.name;
        return userName ? `${greeting}, ${userName}!` : `${greeting}!`;
    },

    get contextSectionLabel() {
        const breadcrumbs = this.env.config?.breadcrumbs || [];
        const activeBreadcrumb = breadcrumbs[breadcrumbs.length - 1];
        return (
            activeBreadcrumb?.display_name ||
            this.menuService.getCurrentApp()?.label ||
            _t('Workspace')
        );
    },

    get showContextSectionLabel() {
        return this.contextSectionLabel && this.contextSectionLabel !== _t('Workspace');
    },
});

patch(NavBar, {
    components: {
        ...NavBar.components,
        AppsMenu,
    },
});
