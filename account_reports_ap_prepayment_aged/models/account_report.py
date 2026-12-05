# -*- coding: utf-8 -*-
"""Export presentation specific to the AP + Prepayment Aged report."""

import io
from numbers import Number

from odoo import fields, models
from odoo.tools.misc import xlsxwriter


class AccountReport(models.Model):
    _inherit = "account.report"

    def _format_value(self, options, value, figure_type, format_params=None):
        if format_params and format_params.get("aged_report_usd_currency"):
            options = {**options, "multi_currency": True}
        return super()._format_value(options, value, figure_type, format_params=format_params)

    def _is_ap_prepayment_aged_report(self):
        self.ensure_one()
        handler_name = self.custom_handler_model_name
        if not handler_name and self.root_report_id:
            handler_name = self.root_report_id.custom_handler_model_name
        return handler_name == "account.ap.prepayment.aged.report.handler"

    def _get_ap_prepayment_aged_export_title(self, options):
        """Return the business title shared by PDF and XLSX exports."""
        self.ensure_one()
        as_of_date = fields.Date.to_date(options["date"]["date_to"])
        return (
            "Total Payable and Prepayment Aging As of "
            f"{as_of_date.day}-{as_of_date.month}-{as_of_date.year}"
        )

    def export_to_xlsx(self, options, response=None):
        """Generate the business XLSX layout without generic report rows."""
        self.ensure_one()
        if not self._is_ap_prepayment_aged_report():
            return super().export_to_xlsx(options, response=response)

        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output, {
            "in_memory": True,
            "strings_to_formulas": False,
        })
        print_options = self.get_options(
            previous_options={**options, "export_mode": "print"},
        )
        sheet = workbook.add_worksheet("AP + Prepayment Aged")
        self._write_ap_prepayment_aged_xlsx(sheet, workbook, print_options)
        workbook.close()
        output.seek(0)
        generated_file = output.read()
        output.close()

        return {
            "file_name": self.get_default_report_filename(options, "xlsx"),
            "file_content": generated_file,
            "file_type": "xlsx",
        }

    def _write_ap_prepayment_aged_xlsx(self, sheet, workbook, options):
        """Write the agreed flat partner-summary sheet and its presentation."""
        company_names = ", ".join(
            company["name"].upper() for company in options["companies"]
        )
        as_of_date = fields.Date.to_date(options["date"]["date_to"])
        as_of_display = f"{as_of_date.day}-{as_of_date.month}-{as_of_date.year}"
        columns = options["columns"]
        last_column = max(len(columns) - 1, 0)

        company_format = workbook.add_format({
            "font_name": "Arial", "font_size": 12, "bold": True,
            "align": "center", "valign": "vcenter",
        })
        title_format = workbook.add_format({
            "font_name": "Arial", "font_size": 11, "bold": True,
            "align": "center", "valign": "vcenter",
        })
        as_of_label_format = workbook.add_format({
            "font_name": "Arial", "font_size": 10, "bold": True,
            "bottom": 1,
        })
        header_format = workbook.add_format({
            "font_name": "Arial", "font_size": 10, "bold": True,
            "align": "center", "valign": "vcenter", "text_wrap": True,
            "top": 1, "bottom": 1,
        })
        text_format = workbook.add_format({
            "font_name": "Arial", "font_size": 10, "bottom": 1,
        })
        amount_format = workbook.add_format({
            "font_name": "Arial", "font_size": 10, "align": "right",
            "num_format": "#,##0.00;[Red]-#,##0.00", "bottom": 1,
        })
        total_text_format = workbook.add_format({
            "font_name": "Arial", "font_size": 10, "bold": True, "top": 1,
        })
        total_amount_format = workbook.add_format({
            "font_name": "Arial", "font_size": 10, "bold": True,
            "align": "right", "num_format": "#,##0.00;[Red]-#,##0.00", "top": 1,
        })
        usd_amount_format = workbook.add_format({
            "font_name": "Arial", "font_size": 10, "align": "right", "bottom": 1,
            "num_format": '"$"#,##0.00;[Red]-"$"#,##0.00',
        })
        usd_total_format = workbook.add_format({
            "font_name": "Arial", "font_size": 10, "bold": True, "align": "right", "top": 1,
            "num_format": '"$"#,##0.00;[Red]-"$"#,##0.00',
        })

        sheet.hide_gridlines(2)
        sheet.freeze_panes(5, 0)
        sheet.set_row(0, 19)
        sheet.set_row(1, 18)
        sheet.merge_range(0, 0, 0, last_column, company_names, company_format)
        sheet.merge_range(
            1, 0, 1, last_column,
            self._get_ap_prepayment_aged_export_title(options), title_format,
        )
        sheet.write(3, 0, "As of Date:", as_of_label_format)
        sheet.write(3, 1, as_of_display, as_of_label_format)

        column_widths = [16, 34, 14, 20, 16, 24, 14, 13, 13, 13, 13, 13]
        for column_index, width in enumerate(column_widths[:len(columns)]):
            sheet.set_column(column_index, column_index, width)
        for column_index, column in enumerate(columns):
            sheet.write(4, column_index, column["name"], header_format)

        lines = self.with_context(no_format=True)._get_lines(options)
        partner_lines = [line for line in lines if line.get("unfoldable")]
        total_line = next(
            (line for line in lines if line.get("name") == "Total Payable"),
            None,
        )
        row = 5
        for line in partner_lines:
            self._write_ap_prepayment_aged_xlsx_row(
                sheet, row, line["columns"], text_format, amount_format,
                usd_format=usd_amount_format,
            )
            row += 1
        if total_line:
            self._write_ap_prepayment_aged_xlsx_row(
                sheet, row, total_line["columns"], total_text_format,
                total_amount_format, first_value="Total Payable", usd_format=usd_total_format,
            )

    @staticmethod
    def _write_ap_prepayment_aged_xlsx_row(
        sheet, row, values, text_format, amount_format, first_value=None, usd_format=None,
    ):
        for column_index, cell in enumerate(values):
            value = cell.get("name", "")
            if column_index == 0 and first_value is not None:
                value = first_value
            cell_format = amount_format if isinstance(value, Number) else text_format
            if usd_format and cell.get("expression_label") == "total_usd" and isinstance(value, Number):
                cell_format = usd_format
            sheet.write(row, column_index, value, cell_format)
