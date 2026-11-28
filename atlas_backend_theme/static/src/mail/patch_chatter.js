/** @odoo-module **/

import { patch } from "@web/core/utils/patch";
import { browser } from "@web/core/browser/browser";
import { Chatter } from "@mail/chatter/web_portal_project/chatter";

const LS_NOTIFICATIONS = 'atlas_backend_theme.chatter.notifications';

patch(Chatter.prototype, {
    setup() {
        super.setup();
        const showNotificationMessages = browser.localStorage.getItem(
            LS_NOTIFICATIONS
        );
        // Treat only the explicit stored false value as disabled. This keeps a stale or
        // manually edited localStorage value from breaking Chatter during setup.
        this.state.showNotificationMessages = showNotificationMessages !== 'false';
    },

    onClickNotificationsToggle() {
        const showNotificationMessages = !this.state.showNotificationMessages;
        browser.localStorage.setItem(
            LS_NOTIFICATIONS, showNotificationMessages
        );
        this.state.showNotificationMessages = showNotificationMessages;
    },
});
