/** @odoo-module **/

import { patch } from '@web/core/utils/patch';
import { browser } from '@web/core/browser/browser';
import { useBus, useService } from '@web/core/utils/hooks';
import { session } from '@web/session';
import { onMounted, onWillUnmount, proxy } from '@odoo/owl';
import { WebClient } from '@web/webclient/webclient';
import { AppsBar } from '@atlas_backend_theme/shell/appsbar/appsbar';

const SIDEBAR_STORAGE_KEY = 'atlas_backend_theme.sidebar.state';

function registerAtlasWebClientComponents(WebClientClass) {
    if (!WebClientClass) {
        return;
    }
    WebClientClass.components = {
        ...WebClientClass.components,
        AppsBar,
    };
}

registerAtlasWebClientComponents(WebClient);

const enterpriseWebClientModule = odoo.loader?.modules?.get('@web_enterprise/webclient/webclient');
registerAtlasWebClientComponents(enterpriseWebClientModule?.WebClientEnterprise);

patch(WebClient.prototype, {
    setup() {
        super.setup();
        this.orm = useService('orm');
        const userSidebarInvisible = document.body.classList.contains('tt_sidebar_type_invisible');
        const initialSidebar = browser.localStorage.getItem(SIDEBAR_STORAGE_KEY)
            || (document.body.classList.contains('tt_sidebar_type_small') ? 'collapsed' : 'expanded');
        this.atlasShellState = proxy({
            sidebar: userSidebarInvisible ? 'invisible' : initialSidebar,
            mobileOpen: false,
        });

        useBus(this.env.bus, 'ATLAS_SIDEBAR:TOGGLE', () => this.toggleAtlasSidebar());
        useBus(this.env.bus, 'ATLAS_SIDEBAR:CLOSE', () => {
            this.atlasShellState.mobileOpen = false;
            this._applyAtlasSidebarClasses();
        });

        this._atlasResizeListener = () => {
            if (window.matchMedia('(max-width: 991.98px)').matches) {
                this.atlasShellState.mobileOpen = false;
                this._applyAtlasSidebarClasses();
            }
        };
        this._atlasKeydownListener = (ev) => {
            if ((ev.ctrlKey || ev.metaKey) && ev.key.toLowerCase() === 'b') {
                const target = ev.target;
                const isEditableTarget = target instanceof HTMLElement && (
                    target.isContentEditable ||
                    ['INPUT', 'TEXTAREA', 'SELECT'].includes(target.tagName)
                );
                if (isEditableTarget) {
                    return;
                }
                ev.preventDefault();
                this.toggleAtlasSidebar();
            }
        };
        onMounted(() => {
            this._applyAtlasSidebarClasses();
            window.addEventListener('resize', this._atlasResizeListener);
            window.addEventListener('keydown', this._atlasKeydownListener);
        });
        onWillUnmount(() => {
            window.removeEventListener('resize', this._atlasResizeListener);
            window.removeEventListener('keydown', this._atlasKeydownListener);
        });
    },

    toggleAtlasSidebar() {
        if (this.atlasShellState.sidebar === 'invisible') {
            return;
        }
        if (window.matchMedia('(max-width: 991.98px)').matches) {
            this.atlasShellState.mobileOpen = !this.atlasShellState.mobileOpen;
        } else {
            this.atlasShellState.sidebar = this.atlasShellState.sidebar === 'expanded' ? 'collapsed' : 'expanded';
            browser.localStorage.setItem(SIDEBAR_STORAGE_KEY, this.atlasShellState.sidebar);
            this._syncSidebarPreference(this.atlasShellState.sidebar);
        }
        this._applyAtlasSidebarClasses();
    },

    async _syncSidebarPreference(state) {
        const sidebarType = state === 'collapsed' ? 'small' : 'large';
        try {
            if (session.uid) {
                await this.orm.write('res.users', [session.uid], { sidebar_type: sidebarType });
            }
        } catch {
            // Keep UX responsive even if preference sync fails.
        }
    },

    _applyAtlasSidebarClasses() {
        const bodyClasses = document.body.classList;
        bodyClasses.toggle('o_atlas_sidebar_collapsed', this.atlasShellState.sidebar === 'collapsed');
        bodyClasses.toggle('o_atlas_sidebar_expanded', this.atlasShellState.sidebar === 'expanded');
        bodyClasses.toggle('o_atlas_sidebar_mobile_open', this.atlasShellState.mobileOpen);
        bodyClasses.toggle('tt_sidebar_type_small', this.atlasShellState.sidebar === 'collapsed');
        bodyClasses.toggle('tt_sidebar_type_large', this.atlasShellState.sidebar === 'expanded');
    },
});
