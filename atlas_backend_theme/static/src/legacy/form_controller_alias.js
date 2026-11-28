// Atlas Backend Theme — legacy compatibility shim.
/** @odoo-module **/

// Provides a legacy alias for FormController for older modules using odoo.define.
odoo.define("web.FormController", ["@web/views/form/form_controller"], function (formController) {
    "use strict";

    return formController.FormController;
});
