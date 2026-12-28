---
title: Python Packaging and Dependency Pinning
tags: [public, developer-guide]
updated: 2026-09-21
---
# Project Metadata

Define dependencies and pytest configuration in `pyproject.toml` using `uv` for reproducible virtual environments.

## Virtualenv Isolation

Keep `.venv` out of Docker build contexts and source control; build container environments cleanly from `pyproject.toml`.
