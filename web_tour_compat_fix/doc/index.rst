Web Tour Compatibility
======================

This Odoo 20 addon provides two focused frontend compatibility fixes for the
standard ``web_tour`` module.

Features
--------

* Provides the minimal ``navigator.clipboard.writeText`` function expected by
  Odoo's tour helper when the browser Clipboard API is unavailable.
* Normalizes an interactive tour action index that has moved beyond the action
  list so Odoo can follow its normal completion path.
* Modifies no Odoo core file and stores no data.

Clipboard limitation
--------------------

The HTTP fallback resolves a tour clipboard write without copying text. It is a
compatibility measure for guided tours, not a general Clipboard API polyfill.
It does not grant browser clipboard permission and does not make HTTP secure.

Nginx and HTTPS
---------------

Nginx is not required. The addon changes frontend asset bundles only and adds no
route, port, service, or websocket endpoint. It therefore needs no
module-specific reverse-proxy configuration.

For production, serve Odoo over HTTPS. If the deployment already uses Nginx,
retain the standard Odoo reverse-proxy configuration, including ``proxy_mode =
True`` only behind the proxy and the forwarded host, client, protocol, and IP
headers. No additional Nginx rule is needed for this addon.

Installation
------------

1. Copy ``web_tour_compat_fix`` into an Odoo addons directory.
2. Restart Odoo and update the Apps list.
3. Install **Web Tour Compatibility**.
4. After upgrading the addon, refresh generated assets and the browser cache if
   an old bundle remains loaded.

Compatibility
-------------

* Odoo 20.0 Community and Enterprise.
* Odoo.sh and on-premise deployments that allow third-party addons.
* Requires the standard ``web_tour`` module.
* No external service or Python dependency.
* Not available on Odoo Online, which does not accept arbitrary third-party
  addons.
