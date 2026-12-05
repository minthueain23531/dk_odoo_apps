{
    'name': 'Gross Profit',
    'version': '18.0.1.0.0',
    'category': 'Accounting/Reporting',
    'license': 'AGPL-3',
    'depends': [
        'account_report_internal',
        'account_internal',
        'account_custom_currency_rate',
        'account_move_create_picking',
        'custom_calculate_document_uom',
        'purchase_stock',
        'stock_landed_costs',
    ],
    'data': [
        'data/gross_profit_report.xml',
        'views/report_menu.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'account_reports_gross_profit/static/src/components/gross_profit/filters.js',
            'account_reports_gross_profit/static/src/components/gross_profit/filters.xml',
            'account_reports_gross_profit/static/src/components/gross_profit/filters.scss',
        ],
    },
    'installable': True,
}
