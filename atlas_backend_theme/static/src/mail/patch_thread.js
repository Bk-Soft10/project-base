/** @odoo-module **/

import { patch } from "@web/core/utils/patch";
import { Thread } from '@mail/core/common/thread';

patch(Thread.prototype, {
    get orderedMessages() {
        let messages = super.orderedMessages;
        if (this.env.inChatter && this.env.inChatter.showNotificationMessages === false) {
            messages = messages.filter(
                (msg) => !['user_notification', 'notification'].includes(msg.message_type)
            );
        }
        return messages;
    },
});
