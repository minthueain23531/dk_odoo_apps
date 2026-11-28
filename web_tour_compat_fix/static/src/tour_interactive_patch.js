import { patch } from "@web/core/utils/patch";
import { TourInteractive } from "@web_tour/tour_interactive/tour_interactive";

patch(TourInteractive.prototype, {
    play() {
        // The upstream method finishes only when both values are strictly
        // equal. Normalize an overflow so it follows that normal finish path.
        if (this.currentActionIndex > this.actions.length) {
            this.currentActionIndex = this.actions.length;
        }
        return super.play(...arguments);
    },
});
