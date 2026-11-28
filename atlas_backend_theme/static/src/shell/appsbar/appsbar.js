/** @odoo-module **/

import { imageUrl } from '@web/core/utils/urls';
import { user } from '@web/core/user';
import { useService } from '@web/core/utils/hooks';
import { _t } from '@web/core/l10n/translation';
import { Component, onWillUnmount, useProps } from '@odoo/owl';
import { render } from '@web/owl2/utils';

/**
 * Vertical apps sidebar (shell navigation).
 */
export class AppsBar extends Component {
    static template = 'atlas_backend_theme.shell.AppsBar';
    props = useProps({});

    setup() {
        this.user = user;
        this.appMenuService = useService('app_menu');
        this.actionService = useService('action');

        const renderAfterMenuChange = () => {
            render(this);
        };
        this.env.bus.addEventListener(
            'MENUS:APP-CHANGED', renderAfterMenuChange
        );

        onWillUnmount(() => {
            this.env.bus.removeEventListener(
                'MENUS:APP-CHANGED', renderAfterMenuChange
            );
        });
    }

    _onAppClick(app) {
        this.env.bus.trigger('ATLAS_SIDEBAR:CLOSE');
        return this.appMenuService.selectApp(app);
    }

    get workspaceBrandTitle() {
        return _t('Workspace');
    }

    /** Path-style `/web/image/...` URL (matches Odoo helpers); updates with current company. */
    get companyLogoUrl() {
        const cid = this.user.activeCompany?.id;
        return cid ? imageUrl('res.company', cid, 'logo') : '';
    }

    /** Logo / company row — open Atlas Workspace (same as Workspace menu). */
    openWorkspaceFromBrand() {
        this.closeSidebar();
        this.actionService.doAction('atlas_backend_theme.action_atlas_workspace', {
            clearBreadcrumbs: true,
        });
    }

    closeSidebar() {
        this.env.bus.trigger('ATLAS_SIDEBAR:CLOSE');
    }

    onSidebarKeydown(ev) {
        if (ev.key === 'Escape') {
            this.closeSidebar();
        }
    }

    onUtilityClick() {
        this.closeSidebar();
    }
}
