/** @odoo-module **/

import { patch } from "@web/core/utils/patch";
import { _t } from "@web/core/l10n/translation";
import { user } from "@web/core/user";
import { UserMenu } from "@web/webclient/user_menu/user_menu";

patch(UserMenu.prototype, {
    setup() {
        super.setup();
        this.userRole = user.isAdmin ? _t("Administrator") : user.isSystem ? _t("System") : _t("User");
    },
});
