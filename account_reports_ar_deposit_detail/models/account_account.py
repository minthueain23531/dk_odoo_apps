from odoo import fields, models


class AccountAccount(models.Model):
    _inherit = 'account.account'

    is_discount = fields.Boolean(string='Is Discount / Allowance')
