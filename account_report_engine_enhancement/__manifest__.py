{
    'name': 'Account Report Engine Enhancement',
    'version': '16.0.1.0.0',
    'category': 'Accounting/Accounting',
    'summary': 'Load Partner Ledger rows on demand in name-prefix groups',
    'depends': ['account_reports'],
    'assets': {
        'web.assets_backend': [
            'account_report_engine_enhancement/static/src/js/partner_ledger_search.js',
        ],
    },
    'license': 'LGPL-3',
    'installable': True,
}
