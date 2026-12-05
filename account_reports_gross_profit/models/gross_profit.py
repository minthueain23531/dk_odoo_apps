from odoo import models
from odoo.tools import SQL


class GrossProfitCurrencyFormatting(models.Model):
    _inherit = 'account.report'

    def _format_value(self, options, value, figure_type, format_params=None):
        if format_params and format_params.get('gross_profit_document_currency'):
            options = {**options, 'multi_currency': True}
        return super()._format_value(options, value, figure_type, format_params=format_params)


    def _inject_report_into_xlsx_sheet(self, options, workbook, sheet):
        result = super()._inject_report_into_xlsx_sheet(options, workbook, sheet)
        gross_profit = self.env.ref('account_reports_gross_profit.sale_and_cogs_report', raise_if_not_found=False)
        if self != gross_profit:
            return result

        quantity_columns = {'pcs', 'base_qty', 'billed_quantity'}
        indexes = [index + 1 for index, column in enumerate(options['columns'])
                   if column.get('expression_label') in quantity_columns]
        quantity_format = workbook.add_format({
            'font_name': 'Lato', 'font_size': 12, 'font_color': '#666666',
            'num_format': '#,##0.00000',
        })
        for row_index, cells in sheet.table.items():
            for column_index in indexes:
                cell = cells.get(column_index)
                if cell is not None and hasattr(cell, 'number'):
                    sheet.write_number(row_index, column_index, cell.number, quantity_format)
        for column_index in indexes:
            sheet.set_column(column_index, column_index, 16)
        return result


class GrossProfitReportCustomHandler(models.AbstractModel):
    _name = 'account.gross.profit.standalone.handler'
    _inherit = 'account.report.custom.handler'
    _description = 'Gross Profit Report Custom Handler'

    def _get_custom_display_config(self):
        return {'components': {'AccountReportFilters': 'account_reports_gross_profit.GrossProfitFilters'}}

    def _custom_options_initializer(self, report, options, previous_options):
        super()._custom_options_initializer(report, options, previous_options=previous_options)
        previous_options = previous_options or {}
        for key in ('customer', 'product', 'subcategory', 'warehouse', 'account',
                    'invoice', 'sale_order', 'picking', 'sales_type', 'order_type', 'industry'):
            option_key = 'gp_%s_ids' % key
            values = previous_options.get(option_key) or []
            options[option_key] = [int(value) for value in values if str(value).isdigit() and int(value) > 0]
        options['gp_voucher_types'] = [value for value in previous_options.get('gp_voucher_types', []) if value in ('tax', 'non')]

    def _dynamic_lines_generator(
            self, report, options, all_column_groups_expression_totals, warnings=None
    ):
        lines = []
        results = self._get_query_values(report, options)
        currency_ids = {row['document_currency_id'] for row in results if row.get('document_currency_id')}
        currencies = {currency.id: currency for currency in self.env['res.currency'].browse(currency_ids)}
        document_amount_columns = {'discount_value', 'vat', 'net_value', 'total_value'}
        quantity_columns = {'pcs', 'base_qty', 'billed_quantity'}

        for row in results:
            line_columns = []

            for column in options['columns']:
                col_key = column.get('expression_label')
                value = row.get(col_key)

                # Round floats safely
                if isinstance(value, float) and col_key not in quantity_columns:
                    value = round(value, 2)

                currency = currencies.get(row.get('document_currency_id')) if col_key in document_amount_columns else False
                cell = report._build_column_dict(value, column, options=options, currency=currency, digits=5 if col_key in quantity_columns else 1)
                if currency:
                    cell['format_params']['gross_profit_document_currency'] = True
                    cell['currency_symbol'] = currency.symbol
                line_columns.append(cell)

            lines.append({
                'id': report._get_generic_line_id(
                    'account.move.line',
                    row.get('line_id')
                ),
                'name': '',
                'columns': line_columns,
                'level': 2,
                'caret_options': 'account.move.line',
            })
        return [(0, line) for line in lines]

    def _get_query_values(self, report, options):
        query = self._get_query_sums(report, options)
        self._cr.execute(query)
        return self._cr.dictfetchall()

    def _get_query_sums(self, report, options) -> SQL:

        date_from = options['date']['date_from']
        date_to = options['date']['date_to']
        line_discount = SQL(
            "aml.quantity * aml.price_unit * aml.discount / 100.0"
        )
        if 'discount_amt' in self.env['account.move.line']._fields:
            # The custom invoice flow lets users enter either a fixed amount
            # or a percentage. A fixed amount takes precedence when present.
            line_discount = SQL(
                "COALESCE(NULLIF(aml.discount_amt, 0), %s)", line_discount
            )
        transaction_sign = SQL(
            "CASE WHEN am.move_type = 'out_refund' THEN -1 ELSE 1 END"
        )
        net_value_mmk = SQL(
            "ROUND(%s * aml.quantity * aml.price_unit * am.exchange_rate, 2)",
            transaction_sign,
        )

        # Apply the standard company, access-rule and report option domain,
        # without its accounting-date restriction: this report uses invoice date.
        report_query = report._get_report_query(options, None)
        predicates = []
        direct_filters = {
            'customer': SQL('am.partner_id'), 'product': SQL('aml.product_id'),
            'subcategory': SQL('product_template.categ_id'), 'account': SQL('aml.account_id'),
            'invoice': SQL('am.id'), 'sales_type': SQL('am.sales_types_id'),
            'order_type': SQL('am.order_type_id'),
        }
        for key, column in direct_filters.items():
            selected = options.get('gp_%s_ids' % key, [])
            if selected:
                predicates.append(SQL('%s = ANY(%s)', column, selected))
        if options.get('gp_voucher_types'):
            predicates.append(SQL('am.tax_type = ANY(%s)', options['gp_voucher_types']))
        if options.get('gp_industry_ids'):
            field = self.env['account.move']._fields['industry_ids']
            predicates.append(SQL(
                'EXISTS (SELECT 1 FROM %s rel WHERE rel.%s = am.id AND rel.%s = ANY(%s))',
                SQL.identifier(field.relation), SQL.identifier(field.column1),
                SQL.identifier(field.column2), options['gp_industry_ids'],
            ))
        if options.get('gp_sale_order_ids'):
            predicates.append(SQL('''EXISTS (
                SELECT 1 FROM sale_order_line_invoice_rel rel
                JOIN sale_order_line sol ON sol.id = rel.order_line_id
                WHERE rel.invoice_line_id = aml.id AND sol.order_id = ANY(%s)
            )''', options['gp_sale_order_ids']))
        picking_ids = options.get('gp_picking_ids')
        warehouse_ids = options.get('gp_warehouse_ids')
        if picking_ids or warehouse_ids:
            picking_conditions = []
            if picking_ids:
                picking_conditions.append(SQL('sp.id = ANY(%s)', picking_ids))
            if warehouse_ids:
                picking_conditions.append(SQL('spt.warehouse_id = ANY(%s)', warehouse_ids))
            picking_filter = SQL(' AND ').join(picking_conditions)
            predicates.append(SQL('''(
                EXISTS (
                    SELECT 1 FROM move_pick_rel mpr
                    JOIN stock_picking sp ON sp.id = mpr.pick_id
                    JOIN stock_picking_type spt ON spt.id = sp.picking_type_id
                    WHERE mpr.move_id = am.id AND %s
                ) OR EXISTS (
                    SELECT 1 FROM stock_picking sp
                    JOIN stock_picking_type spt ON spt.id = sp.picking_type_id
                    WHERE sp.id = am.stock_picking_id AND %s
                )
            )''', picking_filter, picking_filter))
        filter_sql = SQL(' AND ').join(predicates) if predicates else SQL('TRUE')

        query = SQL("""
            WITH report_invoice_lines AS (
                SELECT aml.id, aml.move_id, aml.product_id, am.move_type
                  FROM %(report_from)s
                  JOIN account_move_line aml ON aml.id = account_move_line.id
                  JOIN account_move am ON am.id = aml.move_id
                  JOIN product_product product ON product.id = aml.product_id
                  JOIN product_template product_template ON product_template.id = product.product_tmpl_id
                 WHERE am.move_type IN ('out_invoice', 'out_refund')
                   AND am.state = 'posted'
                   AND product_template.type != 'service'
                   AND am.invoice_date BETWEEN %(date_from)s AND %(date_to)s
                   AND %(report_where)s AND %(filter_sql)s
            ), invoice_line_pickings AS (
                SELECT report_line.id AS line_id, invoice_picking.pick_id
                  FROM report_invoice_lines report_line
                  JOIN move_pick_rel invoice_picking
                    ON invoice_picking.move_id = report_line.move_id
                UNION ALL
                SELECT report_line.id AS line_id, credit_note.stock_picking_id AS pick_id
                  FROM report_invoice_lines report_line
                  JOIN account_move credit_note ON credit_note.id = report_line.move_id
                 WHERE report_line.move_type = 'out_refund'
                   AND credit_note.stock_picking_id IS NOT NULL
                   AND NOT EXISTS (
                       SELECT 1 FROM move_pick_rel invoice_picking
                        WHERE invoice_picking.move_id = report_line.move_id
                   )
            ), invoice_product_base_qty AS (
                SELECT report_line.id AS line_id,
                       SUM(stock_move.base_qty) AS base_qty
                  FROM report_invoice_lines report_line
                  JOIN invoice_line_pickings invoice_picking
                    ON invoice_picking.line_id = report_line.id
                  JOIN stock_move stock_move
                    ON stock_move.picking_id = invoice_picking.pick_id
                   AND stock_move.product_id = report_line.product_id
                  JOIN stock_picking picking ON picking.id = invoice_picking.pick_id
                  JOIN stock_picking_type picking_type ON picking_type.id = picking.picking_type_id
                 WHERE stock_move.state = 'done'
                   AND (report_line.move_type != 'out_refund'
                        OR picking_type.code = 'incoming')
              GROUP BY report_line.id
            ), relevant_moves AS (
                SELECT DISTINCT move_id FROM report_invoice_lines
            ), invoice_service_totals AS (
                SELECT all_lines.move_id,
                       SUM(all_lines.price_subtotal) FILTER (WHERE pt.service_product_type = 'is_labour') AS labour,
                       SUM(all_lines.price_subtotal) FILTER (WHERE pt.service_product_type = 'is_tc_product') AS tc,
                       COUNT(*) FILTER (WHERE pt.type != 'service') AS product_count
                  FROM relevant_moves moves
                  JOIN account_move_line all_lines ON all_lines.move_id = moves.move_id
                  JOIN product_product pp ON pp.id = all_lines.product_id
                  JOIN product_template pt ON pt.id = pp.product_tmpl_id
              GROUP BY all_lines.move_id
            ), invoice_product_cogs AS (
                SELECT report_line.id AS line_id,
                       -SUM(valuation_layer.value) AS amount
                  FROM report_invoice_lines report_line
                  JOIN invoice_line_pickings invoice_picking
                    ON invoice_picking.line_id = report_line.id
                  JOIN stock_move stock_move
                    ON stock_move.picking_id = invoice_picking.pick_id
                   AND stock_move.product_id = report_line.product_id
                  JOIN stock_picking picking ON picking.id = invoice_picking.pick_id
                  JOIN stock_picking_type picking_type ON picking_type.id = picking.picking_type_id
                  JOIN stock_valuation_layer valuation_layer
                    ON valuation_layer.stock_move_id = stock_move.id
                 WHERE report_line.move_type != 'out_refund'
                    OR picking_type.code = 'incoming'
              GROUP BY report_line.id
            )
            select aml.id as line_id,
            am.id as move_id, am.currency_id as document_currency_id,
            TO_CHAR(am.invoice_date,'dd/MM/YYYY') as billing_date,
            am.name as invoice_no,am.payment_reference as billing_no,
            TO_CHAR(am.create_date,'dd/MM/YYYY') as create_date,
            partner_region.name as division,
            (SELECT STRING_AGG(rpi.name->>'en_US',',')
                FROM res_partner_res_partner_industry_rel rel
                JOIN res_partner_industry rpi on rpi.id=rel.res_partner_industry_id
                WHERE partner.id=rel.res_partner_id) as cus_grp_name,
            COALESCE((SELECT STRING_AGG(DISTINCT sl.complete_name,',')	
                        FROM stock_picking sp
                        JOIN stock_location sl on sl.id=sp.location_id		
                        LEFT JOIN move_pick_rel amsp on amsp.pick_id =sp.id
                        WHERE sp.id=am.stock_picking_id or amsp.move_id=am.id),'')as plant,
            COALESCE((SELECT STRING_AGG(DISTINCT so.name,',')
                        FROM sale_order_line_invoice_rel solr
                        JOIN sale_order_line sol on sol.id=solr.order_line_id
                        JOIN sale_order so on so.id=sol.order_id
                        WHERE solr.invoice_line_id =aml.id),'')as sale_order,
            COALESCE((SELECT STRING_AGG(DISTINCT sp2.name,',')
                        FROM move_pick_rel mpr
                        JOIN stock_picking sp2 on sp2.id=mpr.pick_id
                        WHERE mpr.move_id=am.id),'')as delivery_no,
            partner.code as customer_code,partner.name as customer_name,
            COALESCE(sales_team.name->>%(lang)s, sales_team.name->>'en_US') as division_description,he.name as sales_person,
            pg.name as grade,pc.category_code as material_group,pc.complete_name as group_name,
            ptl.default_code as material,ptl.name->>'en_US' as material_description,
            ptl.density as diameter,ptl.density as density,ptl.thick as thickness,ptl.width as width,ptl.length as length,
            NULLIF(SPLIT_PART(BTRIM(aml.ground_qty), ' ', 1), '')::double precision AS pcs,
            %(transaction_sign)s * invoice_product_base_qty.base_qty AS base_qty,
            uu.name->>'en_US' as sales_unit,
            aml.quantity as billed_quantity,sol.base_uom_name as base_uom,
            %(net_value_mmk)s AS net_value_mmk,
            COALESCE(invoice_product_cogs.amount, 0) AS sale_cost,
            %(transaction_sign)s * COALESCE(ROUND(service_totals.labour / NULLIF(service_totals.product_count, 0), 2), 0) AS labour,
            %(transaction_sign)s * COALESCE(ROUND(service_totals.tc / NULLIF(service_totals.product_count, 0), 2), 0) AS tc,
            %(net_value_mmk)s - COALESCE(invoice_product_cogs.amount, 0) AS gross_margin,
            ROUND(%(transaction_sign)s * COALESCE(%(line_discount)s, 0) * am.exchange_rate, 2) AS discount_value_mmk,
        
        ROUND(
            %(transaction_sign)s * COALESCE(aml.price_subtotal * (at.amount / 100), 0) * am.exchange_rate, 2
        ) AS vat_mmk,
            %(transaction_sign)s * ABS(aml.balance) AS total_value_mmk,comp_curr.name as local_currency,
            am.exchange_rate as exchange_rate,aml.price_unit as unit_price,
            %(transaction_sign)s * (aml.price_unit * aml.quantity) as net_value,
            ROUND(%(transaction_sign)s * COALESCE(%(line_discount)s, 0), 2) AS discount_value,
            at.name AS tax_name,
            at.amount AS tax_rate,
            ROUND(%(transaction_sign)s * aml.price_subtotal * (at.amount / 100), 2) AS vat,
            %(transaction_sign)s * aml.price_subtotal as total_value,
            inv_curr.name as document_currency,am.ref as customer_ref,aa.name->>'en_US' as revenue_gl,
            stock_output_account.name->>'en_US' as cogs_gl
        FROM report_invoice_lines filtered_line
        JOIN account_move_line aml ON aml.id = filtered_line.id
        INNER JOIN account_move am on am.id=aml.move_id
            INNER JOIN res_partner partner on partner.id = am.partner_id
        LEFT JOIN product_product pp on pp.id =aml.product_id
        LEFT JOIN product_template ptl on ptl.id = pp.product_tmpl_id
        LEFT JOIN product_grade pg
            ON pg.id = ptl.product_grade
        LEFT JOIN product_category pc on pc.id = ptl.categ_id
        LEFT JOIN ir_model_fields stock_output_field
            ON stock_output_field.model = 'product.category'
           AND stock_output_field.name = 'property_stock_account_output_categ_id'
        LEFT JOIN ir_default stock_output_default
            ON stock_output_default.field_id = stock_output_field.id
           AND stock_output_default.company_id = am.company_id
           AND stock_output_default.user_id IS NULL
           AND stock_output_default.condition IS NULL
        LEFT JOIN account_account stock_output_account
            ON stock_output_account.id = COALESCE(
                (pc.property_stock_account_output_categ_id ->> am.company_id::text)::integer,
                NULLIF(stock_output_default.json_value::text, 'false')::integer
            )
        LEFT JOIN res_country_state partner_region ON partner_region.id = partner.state_id
        LEFT JOIN crm_team sales_team ON sales_team.id = am.team_id
        LEFT JOIN hr_employee he on he.id= am.employee_id
        LEFT JOIN sale_order_line_invoice_rel solir on solir.invoice_line_id=aml.id
        LEFT JOIN sale_order_line sol on sol.id=solir.order_line_id
        LEFT JOIN uom_uom uu on uu.id=ptl.sale_uom_id
        LEFT JOIN account_move_line_account_tax_rel aml_tax_rel on aml.id=aml_tax_rel.account_move_line_id
        LEFT JOIN account_tax at on aml_tax_rel.account_tax_id=at.id
        LEFT JOIN res_company rc ON rc.id = am.company_id
        LEFT JOIN res_currency inv_curr ON inv_curr.id = am.currency_id
        LEFT JOIN res_currency comp_curr ON comp_curr.id = rc.currency_id
        LEFT JOIN account_account aa ON aa.id = aml.account_id
        LEFT JOIN invoice_product_cogs ON invoice_product_cogs.line_id = aml.id
        LEFT JOIN invoice_product_base_qty ON invoice_product_base_qty.line_id = aml.id
        LEFT JOIN invoice_service_totals service_totals ON service_totals.move_id = am.id
        WHERE am.move_type IN ('out_invoice', 'out_refund')
        AND am.state='posted'
        AND ptl.type !='service'
        AND am.invoice_date BETWEEN %(date_from)s AND %(date_to)s
        ORDER BY am.invoice_date, am.name
        """, date_from=date_from, date_to=date_to, line_discount=line_discount,
            report_from=report_query.from_clause, report_where=report_query.where_clause,
            filter_sql=filter_sql, net_value_mmk=net_value_mmk,
            transaction_sign=transaction_sign, lang=self.env.lang)

        return query
