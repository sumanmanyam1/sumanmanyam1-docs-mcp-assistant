---
title: CDN and Response Caching Policy
tags: [public, performance]
updated: 2026-09-16
---
# Cache-Control Headers

Never cache authenticated assistant answers or tag-filtered search responses in shared HTTP proxies; return `Cache-Control: no-store`.

## Static Assets

Immutable versioned artifacts may use `max-age=86400` along with content-hashed filenames.
