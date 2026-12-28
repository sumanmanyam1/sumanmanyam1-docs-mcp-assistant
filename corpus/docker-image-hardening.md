---
title: Docker Image Hardening Checklist
tags: [public, security, containers]
updated: 2026-09-22
---
# Base Images and Non-Root User

Build production images from `python:3.13-slim`, install only pinned runtime dependencies, and switch to a non-root `appuser` before `ENTRYPOINT`.

## Layer Hygiene

Exclude tests, `.git`, local virtual environments, and `.env` files via `.dockerignore` to keep image size small and prevent secret leakage.
