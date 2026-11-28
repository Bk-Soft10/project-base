/** @odoo-module **/

import { useEffect } from "@odoo/owl";
import { useBus, useService } from "@web/core/utils/hooks";
import { Dropdown } from "@web/core/dropdown/dropdown";

/**
 * Full-screen / styled app launcher (mobile shell).
 */
export class AppsMenu extends Dropdown {
    setup() {
        super.setup();
        this.commandPaletteOpen = false;
        this.commandService = useService("command");

        useEffect(
            (isOpen) => {
                if (isOpen) {
                    const openMainPalette = (ev) => {
                        if (
                            !this.commandPaletteOpen &&
                            ev.key.length === 1 &&
                            !ev.ctrlKey &&
                            !ev.altKey &&
                            !ev.metaKey
                        ) {
                            this.commandService.openMainPalette(
                                { searchValue: `/${ev.key}` },
                                () => { this.commandPaletteOpen = false; }
                            );
                            this.commandPaletteOpen = true;
                        }
                    };
                    window.addEventListener("keydown", openMainPalette);
                    return () => {
                        window.removeEventListener("keydown", openMainPalette);
                        this.commandPaletteOpen = false;
                    };
                }
            },
            () => [this.state.isOpen]
        );

        useBus(this.env.bus, "ACTION_MANAGER:UI-UPDATED", this.state.close);
    }

    onOpened() {
        super.onOpened();
    }
}
