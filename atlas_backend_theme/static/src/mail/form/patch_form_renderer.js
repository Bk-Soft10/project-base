/** @odoo-module **/

import { proxy, signal } from '@odoo/owl';
import { patch } from '@web/core/utils/patch';
import { browser } from "@web/core/browser/browser";
import { session } from '@web/session';
import { useService } from '@web/core/utils/hooks';
import { FormRenderer } from '@web/views/form/form_renderer';

const LS_CHATTER_WIDTH = 'atlas_backend_theme.chatter.width';

patch(FormRenderer.prototype, {
    setup() {
        super.setup();
        this.orm = useService('orm');
        this.chatterState = proxy({
            width: Number(browser.localStorage.getItem(LS_CHATTER_WIDTH)) || session.atlas_chatter_default_width || 360,
            collapsed: !!session.atlas_chatter_collapsed_default,
        });
        this.chatterContainer = signal.ref();
    },

    get isSmall() {
        return Boolean(this.uiService?.isSmall);
    },

    _chatterMaxWidthPx() {
        const el = this.chatterContainer();
        const parentW = el?.parentElement?.offsetWidth || window.innerWidth;
        const aside = el?.classList.contains('o-aside');
        if (this.isSmall) {
            return Math.max(220, Math.min(Math.floor(window.innerWidth * 0.92), Math.floor(parentW * 0.95)));
        }
        if (aside) {
            return Math.max(260, Math.min(640, Math.floor(parentW * 0.55)));
        }
        return Math.max(280, Math.min(720, Math.floor(parentW * 0.95)));
    },

    cycleChatterSizing() {
        const maxW = this._chatterMaxWidthPx();
        const minW = this.isSmall ? 240 : 280;
        const base = session.atlas_chatter_default_width || 360;
        const clamp = (w) => Math.min(maxW, Math.max(minW, Math.round(w)));
        let steps;
        if (this.isSmall) {
            const mid = clamp(maxW * 0.68);
            steps = [clamp(maxW), mid, minW];
        } else {
            steps = [clamp(base), clamp(400), clamp(480), 320];
        }
        const sorted = [...new Set(steps.map(clamp))].sort((a, b) => a - b);
        const cur = Number(this.chatterState.width) || sorted[0];
        let idx = sorted.findIndex((w) => Math.abs(w - cur) <= 12);
        if (idx < 0) {
            idx = sorted.findIndex((w) => w >= cur);
        }
        if (idx < 0) {
            idx = 0;
        }
        const next = sorted[(idx + 1) % sorted.length];
        this.chatterState.width = next;
        this.chatterState.collapsed = false;
        browser.localStorage.setItem(LS_CHATTER_WIDTH, String(next));
        this._persistChatterState(false);
    },

    onStartChatterResize(ev) {
        if (this.isSmall) {
            return;
        }
        if (ev.button !== 0) {
            return;
        }
        const initialX = ev.pageX;
        const chatterElement = this.chatterContainer();
        const initialWidth = chatterElement.offsetWidth;
        const resizeStoppingEvents = [
            'keydown', 'mousedown', 'mouseup'
        ];

        const resizePanel = (ev) => {
            ev.preventDefault();
            ev.stopPropagation();
            const maxW = this._chatterMaxWidthPx();
            const minW = 250;
            const newWidth = Math.min(
                Math.max(minW, initialWidth - (ev.pageX - initialX)),
                maxW
            );
            browser.localStorage.setItem(LS_CHATTER_WIDTH, newWidth);
            this.chatterState.width = newWidth;
            this.chatterState.collapsed = false;
        };

        const stopResize = (ev) => {
            ev.preventDefault();
            ev.stopPropagation();
            if (ev.type === 'mousedown' && ev.button === 0) {
                return;
            }
            document.removeEventListener('mousemove', resizePanel, true);
            resizeStoppingEvents.forEach((stoppingEvent) => {
                document.removeEventListener(stoppingEvent, stopResize, true);
            });
            document.activeElement.blur();
            this._persistChatterState(false);
        };

        document.addEventListener('mousemove', resizePanel, true);
        resizeStoppingEvents.forEach((stoppingEvent) => {
            document.addEventListener(stoppingEvent, stopResize, true);
        });
    },

    onDoubleClickChatterResize(ev) {
        browser.localStorage.removeItem(LS_CHATTER_WIDTH);
        this.chatterState.width = session.atlas_chatter_default_width || 360;
    },

    async toggleChatterCollapse() {
        this.chatterState.collapsed = !this.chatterState.collapsed;
        if (!this.chatterState.collapsed && !this.chatterState.width) {
            this.chatterState.width = session.atlas_chatter_default_width || 360;
        }
        await this._persistChatterState(this.chatterState.collapsed);
    },

    async _persistChatterState(collapsed) {
        try {
            if (session.uid) {
                await this.orm.write('res.users', [session.uid], {
                    atlas_chatter_state: collapsed ? 'collapsed' : 'expanded',
                });
            }
        } catch {
            // Avoid blocking the UI if persisting the user preference fails.
        }
    },

    get chatterInlineStyle() {
        if (this.chatterState.collapsed) {
            return 'width: 52px;';
        }
        return this.chatterState.width ? `width: ${this.chatterState.width}px;` : '';
    },
});
