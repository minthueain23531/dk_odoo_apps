from odoo import models
from odoo.tools import SQL


class ArDepositDetailHandler(models.AbstractModel):
    _name = 'account.ar.deposit.detail.report.handler'
    _inherit = 'account.report.custom.handler'
    _description = 'AR and Deposit Detail Report Handler'

    def _report_custom_engine_ar_deposit_detail(
        self, expressions, options, date_scope, current_groupby, next_groupby,
        offset=0, limit=None, warnings=None,
    ):
        report = self.env['account.report'].browse(options['report_id'])
        report._check_groupby_fields(
            (next_groupby.split(',') if next_groupby else [])
            + ([current_groupby] if current_groupby else [])
        )
        query = report._get_report_query(options, None, domain=[('partner_id', '!=', False)])
        partner_model = self.env['res.partner']
        account_fields = [partner_model._fields[name] for name in (
            'property_account_receivable_id', 'property_account_current_liabilities_id',
        )]
        defaults = []
        for company in self.env.companies:
            partners = partner_model.with_company(company)
            account_ids = [field.get_company_dependent_fallback(partners).id or None for field in account_fields]
            defaults.append(SQL('(%s, %s, %s)', company.id, *account_ids))
        company_defaults = SQL(', ').join(defaults) if defaults else SQL('(NULL, NULL, NULL)')
        date_from, date_to = options['date']['date_from'], options['date']['date_to']
        grouping = SQL('account_move_line.id') if current_groupby == 'id' else SQL('account_move_line.partner_id')
        tail = report._get_engine_query_tail(offset, limit)
        result_query = SQL('''
            WITH eligible_lines AS (
                SELECT account_move_line.id, account_move_line.partner_id,
                       account_move_line.date, account_move_line.balance,
                       account_move_line.move_id, account_move_line.account_id,
                       partner.code AS partner_code, partner.name AS partner_name,
                       CASE
                           WHEN account_move_line.date < %(date_from)s
                            AND account_move_line.account_id IN (
                                (COALESCE(partner.property_account_receivable_id -> account_move_line.company_id::text, to_jsonb(company_default.receivable_id::integer)) ->> 0)::integer,
                                (COALESCE(partner.property_account_current_liabilities_id -> account_move_line.company_id::text, to_jsonb(company_default.liability_id::integer)) ->> 0)::integer
                            ) THEN 'opening'
                           WHEN account_move_line.date >= %(date_from)s
                            AND account_move_line.account_id IN (company.income_currency_exchange_account_id, company.expense_currency_exchange_account_id)
                            AND (EXISTS (SELECT 1 FROM account_partial_reconcile partial WHERE partial.exchange_move_id = account_move_line.move_id)
                              OR EXISTS (SELECT 1 FROM account_full_reconcile full_rec WHERE full_rec.exchange_move_id = account_move_line.move_id))
                               THEN 'exchange'
                           WHEN account_move_line.date >= %(date_from)s AND account.is_discount THEN 'discount'
                           WHEN account_move_line.date >= %(date_from)s
                            AND account.account_type IN ('income', 'income_other')
                            AND account_move_line.account_id IS DISTINCT FROM company.income_currency_exchange_account_id
                            AND account_move_line.account_id IS DISTINCT FROM company.expense_currency_exchange_account_id
                            AND journal.name::text NOT ILIKE %(realized_pattern)s
                               THEN 'sale'
                           WHEN account_move_line.date >= %(date_from)s AND account.account_type = 'asset_cash' THEN 'receive'
                       END AS category
                  FROM %(from_clause)s
                  JOIN res_partner partner ON partner.id = account_move_line.partner_id
                  JOIN account_account account ON account.id = account_move_line.account_id
                  JOIN res_company company ON company.id = account_move_line.company_id
                  LEFT JOIN (VALUES %(company_defaults)s) AS company_default(company_id, receivable_id, liability_id)
                    ON company_default.company_id = account_move_line.company_id
                  JOIN account_journal journal ON journal.id = account_move_line.journal_id
                 WHERE %(where_clause)s
                   AND account_move_line.parent_state = 'posted'
                   AND account_move_line.date <= %(date_to)s
            )
            SELECT %(grouping)s AS grouping_key,
                   MAX(partner.code) AS partner_code, MAX(partner.name) AS partner_name,
                   COUNT(*) AS line_count,
                   COALESCE(SUM(CASE WHEN lines.category = 'opening' THEN lines.balance ELSE 0 END), 0) AS opening,
                   COALESCE(SUM(CASE WHEN lines.category = 'sale' THEN -lines.balance ELSE 0 END), 0) AS sale,
                   COALESCE(SUM(CASE WHEN lines.category = 'receive' THEN -lines.balance ELSE 0 END), 0) AS receive,
                   COALESCE(SUM(CASE WHEN lines.category = 'discount' THEN -lines.balance ELSE 0 END), 0) AS discount,
                   COALESCE(SUM(CASE WHEN lines.category = 'exchange' THEN -lines.balance ELSE 0 END), 0) AS exchange,
                   COALESCE(SUM(CASE WHEN lines.category = 'opening' THEN lines.balance ELSE -lines.balance END), 0) AS total
              FROM eligible_lines lines
              JOIN account_move_line ON account_move_line.id = lines.id
              JOIN res_partner partner ON partner.id = lines.partner_id
             WHERE lines.category IS NOT NULL
          GROUP BY %(grouping)s
          ORDER BY MAX(partner.code), MAX(partner.name), %(grouping)s
            %(tail)s
        ''', from_clause=query.from_clause, where_clause=query.where_clause, company_defaults=company_defaults,
            realized_pattern='%realized%',
            date_from=date_from, date_to=date_to, grouping=grouping, tail=tail)
        self.env.cr.execute(result_query)
        rows = self.env.cr.dictfetchall()
        if not current_groupby:
            values = {key: sum(row[key] for row in rows) for key in ('opening', 'sale', 'receive', 'discount', 'exchange', 'total')}
            values.update(partner_code=None, partner_name=None, has_sublines=bool(rows))
            return values
        for row in rows:
            row['has_sublines'] = current_groupby != 'id' and bool(row['line_count'])
        return [(row['grouping_key'], row) for row in rows]
