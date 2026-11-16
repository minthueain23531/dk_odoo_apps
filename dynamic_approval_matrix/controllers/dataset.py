from odoo import http
from odoo.http import request
from odoo.addons.web.controllers.dataset import DataSet

from ..models.guard import button_dispatch


class DynamicApprovalDataSet(DataSet):
    @http.route()
    def call_button(self, model, method, args, kwargs, path=None):
        """Bind approval dispatch to the authenticated button RPC only."""
        ids = tuple(args[0]) if args and isinstance(args[0], list) else ()
        token = button_dispatch.set((request.env.cr, model, method, ids))
        try:
            return super().call_button(model, method, args, kwargs, path=path)
        finally:
            button_dispatch.reset(token)
