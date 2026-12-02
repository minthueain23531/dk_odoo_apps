odoo.define('account_report_engine_enhancement.partner_ledger_search', function (require) {
    'use strict';

    const AccountReport = require('account_reports.account_report');
    const { _t } = require('web.core');

    AccountReport.include({
        render_searchview_buttons: function () {
            const result = this._super.apply(this, arguments);
            if (this.report_options.engine_partner_prefix_threshold && this.$searchview) {
                this.$searchview.find('.o_searchview_input')
                    .val(this.report_options.engine_partner_search || '')
                    .attr('placeholder', _t('Search partners (press Enter)'));
            }
            return result;
        },

        events: Object.assign({}, AccountReport.prototype.events, {
            'keydown .o_searchview_input': '_engineSubmitPartnerSearch',
        }),

        filter_search_bar: function () {
            if (!this.report_options.engine_partner_prefix_threshold) {
                return this._super.apply(this, arguments);
            }
        },

        _engineSubmitPartnerSearch: function (event) {
            if (!this.report_options.engine_partner_prefix_threshold || event.key !== 'Enter') {
                return;
            }
            event.preventDefault();
            const input = event.currentTarget;
            const query = input.value.trim();
            if (query === this.report_options.engine_partner_search || input.disabled) {
                return;
            }
            input.disabled = true;
            this.report_options.engine_partner_search = query;
            this.report_options.unfolded_lines = [];
            return this.reload().finally(() => { input.disabled = false; });
        },
    });
});
