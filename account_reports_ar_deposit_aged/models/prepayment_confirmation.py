# -*- coding: utf-8 -*-
"""Prepayment confirmation report handler.

The calculation is deliberately kept in a dedicated custom handler so the
standard Partner Ledger and Aged Receivable reports remain unchanged.
"""

import json
from datetime import timedelta

from odoo import fields, models
from odoo.tools import SQL


class PrepaymentConfirmationReportHandler(models.AbstractModel):
    _name = "account.ar.deposit.aged.report.handler"
    _inherit = "account.report.custom.handler"
    _description = "AR + Deposit Aged Report Handler"

    def _get_custom_display_config(self):
        return {
            "pdf_export": {
                "pdf_export_main": "account_reports_ar_deposit_aged.pdf_export_main",
            },
            "components": {
                "AccountReportFilters": (
                    "account_reports_ar_deposit_aged.ArDepositAgedFilters"
                ),
            },
        }

    def _custom_options_initializer(self, report, options, previous_options):
        super()._custom_options_initializer(
            report, options, previous_options=previous_options,
        )
        try:
            interval = int((previous_options or {}).get("aging_interval", 30))
        except (TypeError, ValueError):
            interval = 30
        options["aging_interval"] = max(interval, 1)

        # The report always ages by Accounting Date.  Only the interval is
        # user-configurable, unlike the standard receivable/payable report.
        column_names = {
            "period_1_30": f"1-{options['aging_interval']}",
            "period_31_60": f"{options['aging_interval'] + 1}-{options['aging_interval'] * 2}",
            "period_61_90": f"{options['aging_interval'] * 2 + 1}-{options['aging_interval'] * 3}",
            "period_91_120": f"{options['aging_interval'] * 3 + 1}-{options['aging_interval'] * 4}",
        }
        for column in options["columns"]:
            if column["expression_label"] in column_names:
                column["name"] = column_names[column["expression_label"]]

    def _custom_line_postprocessor(self, report, options, lines):
        """Use the business-approved caption for the report grand total only."""
        usd = self.env.ref('base.USD')
        report_line = report.line_ids[:1]
        report_line_id = report._get_generic_line_id(
            "account.report.line", report_line.id,
        )
        for line in lines:
            for column in line.get("columns", []):
                if column.get("expression_label") == "total_usd":
                    column.setdefault("format_params", {}).update({
                        "currency_id": usd.id,
                        "aged_report_usd_currency": True,
                    })
                    column["currency_symbol"] = usd.symbol
            if (
                line.get("parent_id") == report_line_id
                and line["id"].endswith("total~~")
            ):
                line["name"] = "Total Payable"
        return lines

    def _report_custom_engine_prepayment_confirmation(
        self, expressions, options, date_scope, current_groupby, next_groupby,
        offset=0, limit=None, warnings=None,
    ):
        """Return outstanding prepayment balances by partner as of ``date_to``.

        Reconciliation amounts are restricted to partial reconciliations dated
        on or before the report date.  This makes the report historical rather
        than using today's residual balance for a past As-of Date.
        """
        report = self.env["account.report"].browse(options["report_id"])
        report._check_groupby_fields(
            (next_groupby.split(",") if next_groupby else [])
            + ([current_groupby] if current_groupby else [])
        )

        date_to = fields.Date.from_string(options["date"]["date_to"])
        interval = options["aging_interval"]
        periods = {
            "at_date": (date_to, date_to),
            "period_1_30": (date_to - timedelta(days=interval), date_to - timedelta(days=1)),
            "period_31_60": (date_to - timedelta(days=interval * 2), date_to - timedelta(days=interval + 1)),
            "period_61_90": (date_to - timedelta(days=interval * 3), date_to - timedelta(days=interval * 2 + 1)),
            "period_91_120": (date_to - timedelta(days=interval * 4), date_to - timedelta(days=interval * 3 + 1)),
        }
        older_than = date_to - timedelta(days=interval * 4 + 1)

        # Keep the standard report query builder for multi-company, partner,
        # journal and posted-entry filters. Account selection is matched to
        # each partner's company-dependent property below.
        report_query = report._get_report_query(
            options,
            "strict_range",
            domain=[("partner_id", "!=", False)],
        )
        if current_groupby == "id":
            groupby_sql = SQL("account_move_line.id")
        else:
            groupby_sql = SQL("account_move_line.partner_id")
        select_groupby = SQL("%s AS grouping_key,", groupby_sql)
        tail_query = report._get_engine_query_tail(offset, limit)

        partner_model = self.env["res.partner"]
        receivable_field = partner_model._fields["property_account_receivable_id"]
        receivable_defaults = {}
        for company in self.env["res.company"].browse(report.get_report_company_ids(options)):
            default = receivable_field.get_company_dependent_fallback(partner_model.with_company(company))
            if default:
                receivable_defaults[str(company.id)] = default.id

        residual_balance = SQL(
            "(account_move_line.balance - COALESCE(part_debit.amount, 0) "
            "+ COALESCE(part_credit.amount, 0))"
        )
        residual_amount_currency = SQL(
            "(account_move_line.amount_currency "
            "- COALESCE(part_debit.debit_amount_currency, 0) "
            "+ COALESCE(part_credit.credit_amount_currency, 0))"
        )

        def bucket_amount(column_name, start, stop):
            return SQL(
                "COALESCE(SUM(CASE WHEN account_move_line.date BETWEEN %(start)s AND %(stop)s "
                "THEN %(residual_balance)s ELSE 0 END), 0) AS %(column_name)s",
                start=start,
                stop=stop,
                residual_balance=residual_balance,
                column_name=SQL.identifier(column_name),
            )

        query = SQL(
            """
            SELECT
                %(select_groupby)s
                COUNT(account_move_line.id) AS aml_count,
                COALESCE(partner.code, '') AS partner_code,
                COALESCE(partner.name, %(unknown_partner)s) AS partner_name,
                COALESCE(SUM(CASE
                    WHEN account_move_line.date < %(date_to)s
                     AND currency.name = 'USD'
                    THEN %(residual_amount_currency)s ELSE 0 END), 0) AS total_usd,
                COALESCE(SUM(CASE
                    WHEN account_move_line.date < %(date_to)s
                     AND currency.name = 'USD'
                    THEN %(residual_balance)s ELSE 0 END), 0) AS total_usd_to_mmk,
                COALESCE(SUM(CASE
                    WHEN account_move_line.date < %(date_to)s
                     AND (currency.name IS NULL OR currency.name != 'USD')
                    THEN %(residual_balance)s ELSE 0 END), 0) AS total_mmk,
                COALESCE(SUM(CASE
                    WHEN account_move_line.date < %(date_to)s
                    THEN %(residual_balance)s ELSE 0 END), 0) AS total_before_date,
                %(at_date)s,
                %(period_1_30)s,
                %(period_31_60)s,
                %(period_61_90)s,
                %(period_91_120)s,
                COALESCE(SUM(CASE
                    WHEN account_move_line.date <= %(older_than)s
                    THEN %(residual_balance)s ELSE 0 END), 0) AS older
            FROM %(table_references)s
            LEFT JOIN res_partner partner ON partner.id = account_move_line.partner_id
            LEFT JOIN res_currency currency ON currency.id = account_move_line.currency_id
            LEFT JOIN LATERAL (
                SELECT
                    SUM(part.amount) AS amount,
                    SUM(part.debit_amount_currency) AS debit_amount_currency
                FROM account_partial_reconcile part
                WHERE part.max_date <= %(date_to)s
                  AND part.debit_move_id = account_move_line.id
            ) part_debit ON TRUE
            LEFT JOIN LATERAL (
                SELECT
                    SUM(part.amount) AS amount,
                    SUM(part.credit_amount_currency) AS credit_amount_currency
                FROM account_partial_reconcile part
                WHERE part.max_date <= %(date_to)s
                  AND part.credit_move_id = account_move_line.id
            ) part_credit ON TRUE
            WHERE %(search_condition)s
              AND account_move_line.account_id IN (
                  COALESCE(
                      (partner.property_account_receivable_id ->> account_move_line.company_id::text)::integer,
                      (%(receivable_defaults)s::jsonb ->> account_move_line.company_id::text)::integer
                  ),
                  (partner.property_account_current_liabilities_id ->> account_move_line.company_id::text)::integer
              )
            GROUP BY %(groupby_sql)s, partner.code, partner.name
            HAVING ROUND(SUM(ABS(%(residual_balance)s)), %(currency_precision)s) != 0
            ORDER BY partner.code, partner.name
            %(tail_query)s
            """,
            select_groupby=select_groupby,
            receivable_defaults=json.dumps(receivable_defaults),
            unknown_partner="Unknown Partner",
            date_to=date_to,
            residual_balance=residual_balance,
            residual_amount_currency=residual_amount_currency,
            at_date=bucket_amount("at_date", *periods["at_date"]),
            period_1_30=bucket_amount("period_1_30", *periods["period_1_30"]),
            period_31_60=bucket_amount("period_31_60", *periods["period_31_60"]),
            period_61_90=bucket_amount("period_61_90", *periods["period_61_90"]),
            period_91_120=bucket_amount("period_91_120", *periods["period_91_120"]),
            older_than=older_than,
            table_references=report_query.from_clause,
            search_condition=report_query.where_clause,
            groupby_sql=groupby_sql,
            currency_precision=self.env.company.currency_id.decimal_places,
            tail_query=tail_query,
        )
        self._cr.execute(query)
        rows = self._cr.dictfetchall()

        if not current_groupby:
            result = self._sum_rows(rows)
            result["has_sublines"] = bool(rows)
            return result
        for row in rows:
            # The report engine uses this flag to decide whether a groupby
            # row must show its unfold arrow.  AML detail rows are terminal.
            row["has_sublines"] = current_groupby != "id" and bool(row["aml_count"])
        return [(row["grouping_key"], row) for row in rows]

    @staticmethod
    def _sum_rows(rows):
        amount_keys = (
            "total_usd", "total_usd_to_mmk", "total_mmk", "total_before_date",
            "at_date", "period_1_30", "period_31_60", "period_61_90",
            "period_91_120", "older",
        )
        result = {key: sum(row[key] for row in rows) for key in amount_keys}
        result.update({
            "partner_code": None,
            "partner_name": None,
        })
        return result
