"""Validation and normalization helpers for MLCommons Croissant JSON-LD metadata."""

from __future__ import annotations

from typing import Any

import mlcroissant as mlc


def validate_croissant(payload: dict[str, Any] | mlc.Metadata) -> tuple[bool, list[str]]:
    """Validate a Croissant ``mlc.Metadata`` or JSON-LD dict and return ``(is_valid, issues)``."""
    issues_list: list[str] = []
    try:
        if isinstance(payload, mlc.Metadata):
            meta = payload
        else:
            ctx = mlc.Context(is_live_dataset=True)
            meta = mlc.Metadata.from_json(ctx=ctx, json_=payload)
        if hasattr(meta, "issues") and meta.issues:
            for err in getattr(meta.issues, "errors", set()) or ():
                issues_list.append(str(err))
        return len(issues_list) == 0, issues_list
    except Exception as exc:
        issues_list.append(str(exc))
        return False, issues_list


def normalize_croissant(
    payload: dict[str, Any],
    enrichment: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Normalize and optionally enrich a native Croissant JSON-LD payload."""
    out = dict(payload)
    if "@context" not in out:
        out["@context"] = "https://schema.org/"
    if "@type" not in out:
        out["@type"] = "sc:Dataset"

    if enrichment:
        for key, value in enrichment.items():
            if value is not None and not out.get(key):
                out[key] = value
    return out
