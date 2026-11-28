/** @odoo-module **/

import { session } from '@web/session';
import { patch } from '@web/core/utils/patch';
import { append, createElement, setAttributes } from '@web/core/utils/xml';
import { FormCompiler } from '@web/views/form/form_compiler';

patch(FormCompiler.prototype, {
    compile(node, params) {
        const res = super.compile(node, params);

        const chatterContainerHookXml = res.querySelector(
            '.o_form_renderer > .o-mail-Form-chatter'
        );
        if (!chatterContainerHookXml) {
            return res;
        }

        setAttributes(chatterContainerHookXml, {
            't-ref': '__comp__.chatterContainer',
        });

        if (session.chatter_position === 'bottom') {
            const formSheetBgXml = res.querySelector('.o_form_sheet_bg');
            if (!chatterContainerHookXml || !formSheetBgXml?.parentNode) {
            	return res;
            }
            const webClientViewAttachmentViewHookXml = res.querySelector(
            	'.o_attachment_preview'
            );
            const chatterContainerXml = chatterContainerHookXml.querySelector(
                "t[t-component='__comp__.mailComponents.Chatter']"
            );

            const sheetBgChatterContainerHookXml = chatterContainerHookXml.cloneNode(true);
            const sheetBgChatterContainerXml = sheetBgChatterContainerHookXml.querySelector(
                "t[t-component='__comp__.mailComponents.Chatter']"
            );

            sheetBgChatterContainerHookXml.classList.add('o-isInFormSheetBg', 'w-auto');
            sheetBgChatterContainerHookXml.removeAttribute('t-attf-class');
            sheetBgChatterContainerHookXml.classList.remove('o-aside');
            append(formSheetBgXml, sheetBgChatterContainerHookXml);

            setAttributes(sheetBgChatterContainerXml, {
                isInFormSheetBg: 'true',
                isChatterAside: 'false',
            });
            setAttributes(chatterContainerXml, {
                isInFormSheetBg: 'true',
                isChatterAside: 'false',
            });

            setAttributes(chatterContainerHookXml, {
                't-if': 'false',
            });

            if (webClientViewAttachmentViewHookXml) {
                setAttributes(webClientViewAttachmentViewHookXml, {
                    't-if': 'false',
                });
            }
        } else {
            setAttributes(chatterContainerHookXml, {
                't-att-style': '__comp__.chatterInlineStyle',
                't-att-class': "{'o_atlas_chatter_collapsed': __comp__.chatterState.collapsed}",
            });

            const toolbarXml = createElement('div');
            toolbarXml.classList.add('o_atlas_chatter_toolbar');

            const widthCycleButton = createElement('button');
            widthCycleButton.classList.add('o_atlas_chatter_width');
            setAttributes(widthCycleButton, {
                type: 'button',
                title: 'Cycle chatter width',
                'aria-label': 'Cycle chatter width',
                't-on-click.stop.prevent': '__comp__.cycleChatterSizing.bind(__comp__)',
            });
            const widthIcon = createElement('i');
            widthIcon.setAttribute('class', 'fa fa-arrows-h');
            widthIcon.setAttribute('aria-hidden', 'true');
            append(widthCycleButton, widthIcon);
            append(toolbarXml, widthCycleButton);

            const chatterContainerCollapseButton = createElement('button');
            chatterContainerCollapseButton.classList.add('o_atlas_chatter_collapse');
            setAttributes(chatterContainerCollapseButton, {
                type: 'button',
                title: 'Collapse or expand chatter',
                't-on-click.stop.prevent': '__comp__.toggleChatterCollapse.bind(__comp__)',
                't-att-aria-label': "__comp__.chatterState.collapsed ? 'Expand chatter' : 'Collapse chatter'",
                't-att-class': "{'o_atlas_chatter_collapse': true, 'o_collapsed': __comp__.chatterState.collapsed}",
            });
            const collapseIcon = createElement('i');
            setAttributes(collapseIcon, {
                't-att-class': "__comp__.chatterState.collapsed ? 'fa fa-chevron-left' : 'fa fa-chevron-right'",
                'aria-hidden': 'true',
            });
            append(chatterContainerCollapseButton, collapseIcon);
            append(toolbarXml, chatterContainerCollapseButton);

            chatterContainerHookXml.insertBefore(toolbarXml, chatterContainerHookXml.firstChild);

            const chatterContainerResizeHookXml = createElement('span');
            chatterContainerResizeHookXml.classList.add('tt_chatter_resize');
            setAttributes(chatterContainerResizeHookXml, {
                't-if': '!__comp__.isSmall',
                't-on-mousedown.stop.prevent': '__comp__.onStartChatterResize.bind(__comp__)',
                't-on-dblclick.stop.prevent': '__comp__.onDoubleClickChatterResize.bind(__comp__)',
            });

            append(chatterContainerHookXml, chatterContainerResizeHookXml);
        }
        return res;
    },
});
