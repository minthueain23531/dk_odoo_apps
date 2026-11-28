import { patch } from "@web/core/utils/patch";
import { TourHelpers } from "@web_tour/tour_helpers/tour_helpers";

// The Clipboard API is unavailable in non-secure browser contexts, such as an
// Odoo instance opened through a LAN IP over plain HTTP. Create the minimal API
// expected by web_tour before reading or patching writeText.
if (!window.navigator.clipboard) {
    Object.defineProperty(window.navigator, "clipboard", {
        configurable: true,
        value: {
            writeText: () => Promise.resolve(),
        },
    });
}

const originalClipboardWriteText = window.navigator.clipboard.writeText;

patch(TourHelpers.prototype, {
    /**
     * Makes `navigator.clipboard.writeText` resolve without actually writing.
     */
    allowClipboardWrite() {
        window.navigator.clipboard.writeText = () => Promise.resolve();
    },

    /**
     * Restores `navigator.clipboard.writeText` after `allowClipboardWrite`.
     */
    restoreClipboardWrite() {
        window.navigator.clipboard.writeText = originalClipboardWriteText;
    },
});
