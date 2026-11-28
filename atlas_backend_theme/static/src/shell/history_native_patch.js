/** @odoo-module **/

/**
 * Re-attach pushState/replaceState to the native History prototype methods.
 *
 * Some injected scripts (commonly browser extensions) replace window.history.pushState
 * and throw when the SPA updates the URL (e.g. TypeError: Cannot read properties of null
 * (reading 'dispatchEvent')). Odoo's router relies on pushState for normal navigation.
 *
 * Binding through History.prototype avoids those wrappers. A microtask re-run covers
 * scripts that inject immediately after the main bundle.
 */
function bindNativeHistoryMethods() {
    const proto = History.prototype;
    const nativePush = proto.pushState;
    const nativeReplace = proto.replaceState;
    if (typeof nativePush !== "function" || typeof nativeReplace !== "function") {
        return;
    }
    const { history } = window;
    history.pushState = function pushState(state, title, url) {
        return nativePush.call(history, state, title, url);
    };
    history.replaceState = function replaceState(state, title, url) {
        return nativeReplace.call(history, state, title, url);
    };
}

bindNativeHistoryMethods();
queueMicrotask(bindNativeHistoryMethods);
