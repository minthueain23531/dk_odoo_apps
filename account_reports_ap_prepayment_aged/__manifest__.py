# -*- coding: utf-8 -*-
{
    "name": "AP + Prepayment Aged",
    "summary": "Partner-wise payable and prepayment ageing report",
    "version": "18.0.1.0.0",
    "category": "Accounting/Reporting",
    "license": "AGPL-3",
    "depends": ["account", "account_reports", "account_reconcile_contra"],
    "data": [
        "data/prepayment_confirmation_report.xml",
        "views/report_menu.xml",
        "views/prepayment_aged_pdf.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "account_reports_ap_prepayment_aged/static/src/components/prepayment_confirmation/filters.js",
            "account_reports_ap_prepayment_aged/static/src/components/prepayment_confirmation/filters.xml",
        ],
    },
    "installable": True,
    "application": False,
}
