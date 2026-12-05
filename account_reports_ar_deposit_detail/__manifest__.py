{
    'name': 'AR + Deposit Detail',
    'version': '18.0.1.0.0',
    'category': 'Accounting/Reporting',
    'license': 'AGPL-3',
    'depends': ['account_reports', 'account_reconcile_contra'],
    'data': [
        'views/account_account_views.xml',
        'data/ar_deposit_detail_report.xml',
        'views/report_menu.xml',
    ],
    'installable': True,
}
