/** @odoo-module **/

import { patch } from '@web/core/utils/patch';
import { SelectCreateDialog } from '@web/views/view_dialogs/select_create_dialog';

patch(SelectCreateDialog.prototype, {
    onClickDialogSizeToggle() {
        if (this.env.setDialogSize) {
            const currentSize = this.env.dialogSize?.() || this.props?.size || 'lg';
            const nextSize = currentSize === 'fs' ? (this.props?.size || 'lg') : 'fs';
            this.env.setDialogSize(nextSize);
        }
    },
});
