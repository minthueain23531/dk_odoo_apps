# Odoo 20 source upgrade

Version: 20.0.1.0.2. This release is for a new Odoo 20 installation; it does not
migrate an Odoo 18 database or import old approval configuration or history.

Install both `web_push_notify` and `dynamic_approval_matrix` on the configured
addons path. Installing Dynamic Approval Matrix installs its dependency.
Restart all Odoo workers, update the Apps list and install Dynamic Approval Matrix.
Reload browser tabs after installation or an asset update.

## Compatibility changes

- Share one button discovery result between guard installation and catalog sync.
- Batch new catalog entries using Odoo's multi-create API.

- Reconcile the button catalog on registry rebuilds so business apps installed
  later (including Purchase) are selectable without a manual catalog refresh.
- Refresh Buttons also reconciles the current registry's method guards.

- Use Odoo 20 `Domain` validation and `models.Constraint` declarations.
- Replace old ACL and record-rule records with Odoo 20 `ir.access` permissions
  and global company restrictions. Keep approval history read-only for managers.
- Use the Odoo 20 group privilege structure and explicit group/user field names.
- Inherit the JSON-RPC button routes and preserve their optional path argument.
- Exclude model-level methods using the Odoo 20 decorator metadata.
- Validate native `BinaryValue` PNG signatures and serialize panel images with
  `to_base64()`; preserve signed evidence in the approval step and history.
- Adapt the UI to Owl 3 props, proxy state, existing web layout-effect helpers,
  and Odoo 20 list-renderer template selectors.
- Use Odoo 20 document URLs and supported Settings action targets.

Sequential approval, amount bands, reject/reset, permission checks, transaction
locking, rollback, queued email, inbox messages and popup behavior are retained.

The isolated verification addon is kept in the development workspace and is
not deployed with the production addons.
