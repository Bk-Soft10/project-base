/** @odoo-module **/

import { session } from '@web/session';
import { patch } from '@web/core/utils/patch';
import { Dialog } from '@web/core/dialog/dialog';

patch(Dialog.prototype, {
    setup() {
        super.setup();
        this.initialDialogSize = this.props?.size || 'lg';
        if (session.dialog_size === 'maximize') {
            this.dialogSize.set('fs');
        }
    },

    onClickDialogSizeToggle() {
        const currentSize = this.size;
        const nextSize = currentSize === 'fs' ? this.initialDialogSize : 'fs';
        this.dialogSize.set(nextSize);
    },
});
