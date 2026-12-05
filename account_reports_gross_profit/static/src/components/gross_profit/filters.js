/** @odoo-module */
import { AccountReport } from "@account_reports/components/account_report/account_report";
import { AccountReportFilters } from "@account_reports/components/account_report/filters/filters";
import { MultiRecordSelector } from "@web/core/record_selectors/multi_record_selector";
import { RecordAutocomplete } from "@web/core/record_selectors/record_autocomplete";
import { useService } from "@web/core/utils/hooks";

class CategoryAutocomplete extends RecordAutocomplete {
    addNames() {}
}

class CategorySelector extends MultiRecordSelector {
    static components = { ...MultiRecordSelector.components, RecordAutocomplete: CategoryAutocomplete };

    setup() {
        super.setup();
        this.orm = useService("orm");
    }

    async getDisplayNames(props) {
        if (!props.resIds.length) return {};
        const records = await this.orm.read(props.resModel, props.resIds, ["name"]);
        return Object.fromEntries(records.map((record) => [record.id, record.name]));
    }
}

export class GrossProfitFilters extends AccountReportFilters {
    static template = "account_reports_gross_profit.GrossProfitFilters";
    static components = { ...AccountReportFilters.components, CategorySelector };
    get selectedGrossProfitFilterCount() {
        return this.grossProfitFilters.reduce((count, filter) => count + this.controller.options[filter.key].length, 0)
            + this.controller.options.gp_voucher_types.length;
    }
    get grossProfitFilters() {
        return [
            { label: "Customer", model: "res.partner", key: "gp_customer_ids", domain: [] },
            { label: "Product", model: "product.product", key: "gp_product_ids", domain: [] },
            { label: "Subcategory Product Group", model: "product.category", key: "gp_subcategory_ids", domain: [["category_level", "=", "level_3"]] },
            { label: "Plant", model: "stock.warehouse", key: "gp_warehouse_ids", domain: [] },
            { label: "Income GL", model: "account.account", key: "gp_account_ids", domain: [["account_type", "in", ["income", "income_other"]]] },
            { label: "Billing No / Invoice No", model: "account.move", key: "gp_invoice_ids", domain: [["move_type", "in", ["out_invoice", "out_refund"]], ["state", "=", "posted"]] },
            { label: "Sale Order", model: "sale.order", key: "gp_sale_order_ids", domain: [] },
            { label: "DO No", model: "stock.picking", key: "gp_picking_ids", domain: [] },
            { label: "Sales Types", model: "sales.types", key: "gp_sales_type_ids", domain: [] },
            { label: "Order Type", model: "order.type", key: "gp_order_type_ids", domain: [] },
            { label: "Industry", model: "res.partner.industry", key: "gp_industry_ids", domain: [] },
        ];
    }
    toggleVoucher(value) {
        const values = this.controller.options.gp_voucher_types;
        const selected = values.includes(value) ? values.filter((item) => item !== value) : [...values, value];
        return this.filterClicked({ optionKey: "gp_voucher_types", optionValue: selected, reload: true });
    }
}
AccountReport.registerCustomComponent(GrossProfitFilters);
