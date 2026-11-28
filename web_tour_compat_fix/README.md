# Web Tour Compatibility

Technical compatibility addon for Odoo 20 Community and Enterprise. It applies
two isolated frontend fixes without editing Odoo core files:

- When the browser Clipboard API is unavailable, it provides the minimal
  `navigator.clipboard.writeText` function expected by Odoo's web-tour helper.
  The fallback resolves successfully but **does not copy text**.
- It prevents `TourInteractive.play()` from reading an action beyond the end of
  the tour and lets Odoo follow its normal completion path.

The module has no settings screen, stores no data, sends no network requests,
and requires no external Python package or service.

## Compatibility

- Odoo 20.0 only.
- Odoo Community and Enterprise.
- Odoo.sh and on-premise installations that allow third-party addons.
- Dependency: the standard Odoo `web_tour` module.
- Odoo Online is not supported because arbitrary third-party addons cannot be
  installed there.

## Installation

1. Copy `web_tour_compat_fix` into an Odoo addons directory.
2. Restart Odoo and update the Apps list.
3. Install **Web Tour Compatibility**.
4. After upgrading this module, rebuild/update Odoo assets and hard-refresh the
   browser if an old asset bundle is still cached.

Command-line example:

```text
odoo-bin -d DATABASE -i web_tour_compat_fix --stop-after-init
```

For a later update, replace `-i` with `-u`.

## Nginx and HTTPS

**Nginx is not required by this module.** The addon only changes Odoo frontend
asset bundles. It does not add a route, controller, port, websocket endpoint,
or long-running request, so it needs no module-specific Nginx rule.

The HTTP fallback exists for development, test, and trusted LAN environments
where browsers may not expose `navigator.clipboard`. It prevents a web tour from
failing; it does not make plain HTTP secure and it does not enable real
clipboard writes. Production Odoo should still be served over HTTPS.

If Odoo is already behind Nginx, keep the standard Odoo reverse-proxy setup. In
particular, enable `proxy_mode = True` only when Odoo is behind the proxy, pass
`X-Forwarded-Host`, `X-Forwarded-For`, `X-Forwarded-Proto`, and `X-Real-IP`, and
redirect HTTP to HTTPS. No extra location, header, cache bypass, or timeout is
needed for this addon.

Minimal relevant part of an existing reverse-proxy block:

```nginx
location / {
    proxy_set_header X-Forwarded-Host $http_host;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_redirect off;
    proxy_pass http://odoo;
}
```

This excerpt is not a complete production Nginx configuration. TLS certificates,
the HTTP-to-HTTPS redirect, websocket routing, timeouts, and hardening belong to
the normal Odoo deployment configuration, not to this module.

## Verification

1. Open an Odoo 20 instance through the URL that previously triggered the issue.
2. Start the affected guided tour.
3. Confirm there is no error about `navigator.clipboard.writeText` and the tour
   reaches its normal completion state.
4. Repeat on HTTPS to confirm that the normal secure deployment still works.

## 中文说明

本模块仅修复 Odoo 20 网页导览（`web_tour`）的两个前端兼容问题：

- 在纯 HTTP 环境中浏览器没有 Clipboard API 时，提供导览所需的最小兼容
  函数。该函数只返回成功，**不会真的写入剪贴板**。
- 导览动作索引意外超过动作总数时，将其归一到结束位置，避免读取不存在的
  动作。

本模块不需要 Nginx，也没有专用的 Nginx 配置。若生产环境本来就使用 Nginx
反向代理，请继续采用 Odoo 官方 HTTPS 配置；本模块不替代 HTTPS，也不会把
HTTP 连接变安全。安装后重启 Odoo、更新应用列表并安装模块即可；模块升级后
如仍加载旧代码，请更新资产并强制刷新浏览器缓存。
