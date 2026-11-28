# Odoo Apps Store Submission Checklist

## Ready in this module

- The app name is no longer than 25 characters.
- The version identifies the Odoo 20 series: `20.0.1.0.0`.
- Dependency, license, category, summary, author, and maintainer are declared.
- No `price` or `currency` is declared, so the Odoo Apps listing is free.
- `static/description/index.html` is English, local-only, and contains no JavaScript.
- A PNG icon, PNG cover, and HTML listing are included.
- English RST documentation and a bilingual README are included.
- Requirements, limitations, privacy behavior, and the HTTP clipboard no-op are disclosed.
- Nginx is explicitly documented as optional and not module-specific.

## Publisher actions before upload

1. Confirm `author` and `maintainer` in `__manifest__.py` match the Odoo Apps publisher identity.
2. Add `website` and `support` manifest values only when public, monitored destinations exist.
3. Publish from a dedicated Git repository registered with the Odoo Apps account and keep the Odoo 20 module in the scanned branch.
4. Install the exact upload commit on a clean Odoo 20 Community database and, separately, an Enterprise database if both are advertised.
5. Verify the affected tour once over plain HTTP in a test/LAN environment and once over production-like HTTPS.
6. Check the generated Apps listing, icon, cover, dependency, LGPL-3 license, and FREE price before publishing.
7. Add real screenshots only if a reproducible affected tour can be shown clearly. Do not imply that this technical addon adds a configuration screen.
8. Maintain a monitored bug-report channel and a tested update process for the published Odoo 20 version.

## Listing disclosures

- Odoo 20 only; requires the standard `web_tour` module.
- Supports Community and Enterprise on Odoo.sh or on-premise deployments.
- Does not support Odoo Online installation.
- The HTTP fallback prevents a tour failure but does not perform a real clipboard write and does not secure HTTP traffic.
- No data collection, external service, external Python package, or module-specific Nginx configuration.

Re-check the current Odoo Apps vendor guidelines and upload page before publishing because marketplace rules can change.
