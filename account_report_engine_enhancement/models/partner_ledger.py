from collections import defaultdict

from odoo import _, models
from odoo.exceptions import UserError


_THRESHOLD_PARAMETER = 'account_report_engine_enhancement.partner_ledger_prefix_threshold'
_PREFIX_MARKUP = 'groupby_engine_partner_prefix:'
_EXPAND_PREFIX = '_report_expand_unfoldable_line_engine_partner_prefix'
_AMOUNTS = ('debit', 'credit', 'balance')
_PAGE_SIZE = 80


class PartnerLedgerHandler(models.AbstractModel):
    _inherit = 'account.partner.ledger.report.handler'

    def _custom_options_initializer(self, report, options, previous_options=None):
        super()._custom_options_initializer(report, options, previous_options=previous_options)
        threshold = self.env['ir.config_parameter'].sudo().get_param(_THRESHOLD_PARAMETER, '500')
        try:
            options['engine_partner_prefix_threshold'] = max(0, int(threshold))
        except ValueError:
            options['engine_partner_prefix_threshold'] = 500
        search = (previous_options or {}).get('engine_partner_search')
        options['engine_partner_search'] = search.strip() if isinstance(search, str) else ''

    def _engine_partner_label(self, partner):
        return ((partner.name or '')[:128] if partner else '') or _('Unknown Partner')

    def _engine_partner_prefix(self, partner):
        # Preserve one Unicode code point even if lowercasing expands it.
        return (self._engine_partner_label(partner).lstrip() or '#')[0].lower()[0]

    def _engine_partner_amounts(self, options, entries):
        totals = {key: dict.fromkeys(_AMOUNTS, 0.0) for key in options['column_groups']}
        for _partner, values in entries:
            for key, amounts in totals.items():
                partner_amounts = values.get(key, {})
                for label in _AMOUNTS:
                    amounts[label] += partner_amounts.get(label, 0.0)
        return totals

    def _engine_partner_line(self, options, partner, values):
        amounts = {
            key: {label: values.get(key, {}).get(label, 0.0) for label in _AMOUNTS}
            for key in options['column_groups']
        }
        return self._get_report_line_partners(options, partner, amounts)

    def _engine_partner_entries(self, options):
        entries = self._query_partners(options)
        query = options.get('engine_partner_search', '').casefold()
        if query:
            return [(partner, values) for partner, values in entries
                    if query in self._engine_partner_label(partner).casefold()]
        return entries

    def _dynamic_lines_generator(self, report, options, all_column_groups_expression_totals):
        threshold = options.get('engine_partner_prefix_threshold', 0)
        if self.env.context.get('print_mode') or not threshold or (
            options.get('unfold_all') and not options.get('engine_partner_search')
        ):
            # Exports and explicit Unfold All use the standard flat partner IDs.
            options['unfolded_lines'] = [line_id for line_id in options.get('unfolded_lines', [])
                                         if not line_id.startswith(_PREFIX_MARKUP)]
            if self.env.context.get('print_mode') and options.get('engine_partner_search'):
                options['filter_search_bar'] = options['engine_partner_search']
            return super()._dynamic_lines_generator(report, options, all_column_groups_expression_totals)

        entries = self._engine_partner_entries(options)
        if len(entries) < threshold or options.get('unfold_all'):
            lines = [self._engine_partner_line(options, partner, values) for partner, values in entries]
        else:
            by_prefix = defaultdict(list)
            for partner, values in entries:
                by_prefix[self._engine_partner_prefix(partner)].append((partner, values))
            lines = [self._engine_prefix_line(report, options, prefix, by_prefix[prefix])
                     for prefix in sorted(by_prefix)]

        totals = self._engine_partner_amounts(options, entries)
        return [(0, line) for line in lines] + [(0, self._get_report_line_total(options, totals))]

    def _engine_prefix_line(self, report, options, prefix, entries):
        line_id = report._get_generic_line_id(None, None, markup=f'{_PREFIX_MARKUP}{ord(prefix):x}')
        totals = self._engine_partner_amounts(options, entries)
        columns = []
        for column in options['columns']:
            label = column['expression_label']
            if label not in _AMOUNTS:
                columns.append({})
                continue
            value = totals[column['column_group_key']][label]
            columns.append({
                'name': report.format_value(value, figure_type=column['figure_type'],
                                            blank_if_zero=column['blank_if_zero']),
                'no_format': value,
                'class': 'number',
            })

        name = _('%s (1 line)', prefix.upper()) if len(entries) == 1 else _('%s (%s lines)', prefix.upper(), len(entries))
        return {
            'id': line_id,
            'name': name,
            'columns': columns,
            'level': 1,
            'unfoldable': True,
            'unfolded': line_id in options.get('unfolded_lines', []),
            'expand_function': _EXPAND_PREFIX,
        }

    def _report_expand_unfoldable_line_engine_partner_prefix(
        self, line_dict_id, groupby, options, progress, offset, unfold_all_batch_data=None,
    ):
        report = self.env['account.report'].browse(options['report_id'])
        try:
            [(markup, model, record_id)] = report._parse_line_id(line_dict_id)
            if (model is not None or record_id is not None or not markup.startswith(_PREFIX_MARKUP)
                    or type(offset) is not int or offset < 0):
                raise ValueError('Invalid group or offset')
            prefix = chr(int(markup[len(_PREFIX_MARKUP):], 16))
        except ValueError as error:
            raise UserError(_('Invalid Partner Ledger group.')) from error

        # Keep the native reconciliation and Unknown Partner computations intact.
        # The query returns filtered ledger balances; only this group's page becomes report rows.
        matches = [(partner, values) for partner, values in self._engine_partner_entries(options)
                   if self._engine_partner_prefix(partner) == prefix]
        batch = matches[offset:offset + _PAGE_SIZE]
        lines = []
        for partner, values in batch:
            line = self._engine_partner_line(options, partner, values)
            line['parent_id'] = line_dict_id
            lines.append(line)
        return {
            'lines': lines,
            'offset_increment': len(batch),
            'has_more': offset + len(batch) < len(matches),
        }
