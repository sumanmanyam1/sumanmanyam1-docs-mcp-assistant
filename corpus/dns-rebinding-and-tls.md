---
title: TLS Termination and Proxy Host Headers
tags: [public, networking]
updated: 2026-09-14
---
# Ingress Termination

AgentCore Runtime terminates TLS at the managed gateway before forwarding HTTP traffic to the container over localhost or private container networking.

## Host Header Handling

When running behind a managed reverse proxy, disable strict localhost-only DNS rebinding rejection or whitelist the runtime endpoint hostname explicitly.
