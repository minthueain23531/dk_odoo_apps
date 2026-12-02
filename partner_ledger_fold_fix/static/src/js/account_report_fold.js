odoo.define('partner_ledger_fold_fix.account_report_fold', function (require) {
    'use strict';

    const AccountReport = require('account_reports.account_report');

    AccountReport.include({
        batch_fold: function (lines) {
            const parentIds = new Map();
            lines.each((index, line) => {
                const $line = $(line);
                if ($line.find('> .dropdown').length) {
                    return;
                }

                $line.find('.fa-caret-down').toggleClass('fa-caret-right fa-caret-down');
                $line.toggleClass('folded');
                $line.parent('tr').removeClass('o_js_account_report_parent_row_unfolded');
                const lineId = $line.data('id');
                parentIds.set(lineId, $line);
                const unfoldedIndex = this.report_options.unfolded_lines.indexOf(lineId);
                if (unfoldedIndex > -1) {
                    this.report_options.unfolded_lines.splice(unfoldedIndex, 1);
                }
            });

            // Sizzle passes all tag matches to push.apply, which can overflow on large reports.
            const rows = $(this.el.querySelectorAll('tr'));
            const children = rows.map((index, row) => {
                const $row = $(row);
                const parent = parentIds.get($row.data('parent-id'));
                if (parent) {
                    parent[0].dataset.unfolded = 'False';
                    $row.find('.js_account_report_line_footnote').addClass('folded');
                    $row.hide();
                    return $row.find('[data-id]:first');
                }
            });
            if (children.length > 0) {
                this.batch_fold(children);
            }
        },
    });
});
