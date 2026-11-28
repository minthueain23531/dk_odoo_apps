{
    "name": "Web Tour Compatibility",
    "summary": "Keep Odoo 20 web tours stable on HTTP and at the final action",
    "version": "20.0.1.0.0",
    "category": "Extra Tools",
    "author": "fei",
    "maintainer": "fei",
    "description": """
        Prevent Odoo 20 web tours from failing when the browser Clipboard API is
        unavailable, as can happen on plain-HTTP development or LAN instances,
        and safely finish a tour if its current action index moves past the end.

        The clipboard fallback is deliberately limited to web-tour helpers and
        resolves writes without copying data. It does not make HTTP secure and
        does not replace HTTPS for production deployments.
    """,
    "license": "LGPL-3",
    "depends": ["web_tour"],
    "assets": {
        "web_tour.helpers": [
            (
                "replace",
                "web_tour/static/src/tour_helpers/tour_helpers_clipboard.js",
                "web_tour_compat_fix/static/src/tour_helpers_clipboard.js",
            ),
        ],
        "web_tour.interactive": [
            "web_tour_compat_fix/static/src/tour_interactive_patch.js",
        ],
    },
    "images": ["static/description/cover.png"],
    "installable": True,
    "auto_install": False,
    "application": False,
}
