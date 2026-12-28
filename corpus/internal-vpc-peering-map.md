---
title: Internal VPC Peering and Private CIDRs
tags: [internal, networking]
updated: 2026-09-26
---
# CIDR Allocation

Core production workloads occupy `10.42.0.0/16`, internal analytics uses `10.44.0.0/16`, and transit gateway peering routes private MCP traffic across availability zones.

## Restricted Endpoints

Internal admin APIs bind exclusively to private transit subnets and must never receive an internet gateway route.
