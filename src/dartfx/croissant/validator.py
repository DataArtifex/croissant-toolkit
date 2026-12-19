"""Validation and normalization helpers for MLCommons Croissant JSON-LD metadata."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

import mlcroissant as mlc

from dartfx.utils.validation import (
    DimensionScore,
    ValidationIssue,
    ValidationLevel,
    ValidationReport,
    ValidationSeverity,
    dimension_status_from_score,
)


def _coerce_croissant_dict(
    payload: dict[str, Any] | mlc.Metadata | str | Path,
) -> tuple[dict[str, Any] | None, mlc.Metadata | None]:
    if isinstance(payload, mlc.Metadata):
        try:
            return payload.to_json(), payload
        except Exception:
            return None, payload
    if isinstance(payload, dict):
        return payload, None
    if isinstance(payload, Path):
        raw = json.loads(payload.read_text(encoding="utf-8"))
        return raw if isinstance(raw, dict) else None, None
    if isinstance(payload, str):
        stripped = payload.lstrip()
        if stripped.startswith("{"):
            raw = json.loads(payload)
            return raw if isinstance(raw, dict) else None, None
        p = Path(payload)
        if p.is_file():
            raw = json.loads(p.read_text(encoding="utf-8"))
            return raw if isinstance(raw, dict) else None, None
        raise ValueError(f"Croissant file not found or invalid JSON: {payload}")
    raise ValueError(f"Unsupported Croissant payload type: {type(payload).__name__}")


def _check_jsonld_expansion(doc: dict[str, Any]) -> list[ValidationIssue]:
    """Offline JSON-LD expansion sanity check using rdflib if available."""
    issues: list[ValidationIssue] = []
    try:
        from rdflib import Graph
    except ImportError:
        return issues

    ctx = doc.get("@context")
    if ctx is None:
        return issues
    # Avoid network fetches when @context is a bare remote URL; only parse inline dicts/lists
    if isinstance(ctx, str) and ctx.startswith(("http://", "https://")):
        return issues

    try:
        g = Graph()
        g.parse(data=json.dumps(doc), format="json-ld")
    except Exception as exc:
        issues.append(
            ValidationIssue(
                code="jsonld.expansion_error",
                level=ValidationLevel.SCHEMA,
                severity=ValidationSeverity.WARNING,
                message=f"JSON-LD expansion failed: {exc}",
                location="@context",
                engine="rdflib",
            )
        )
    return issues


def _evaluate_croissant_profile(
    doc: dict[str, Any],
    *,
    profile: str,
) -> tuple[list[ValidationIssue], dict[str, DimensionScore], float]:
    issues: list[ValidationIssue] = []
    dim_passed: dict[str, int] = {"discovery": 0, "distribution": 0, "variables": 0}
    dim_total: dict[str, int] = {"discovery": 0, "distribution": 0, "variables": 0}
    dim_labels = {
        "discovery": "Discovery & Citation",
        "distribution": "Distribution & Integrity",
        "variables": "RecordSets & Fields",
    }

    def check(dim: str, code: str, cond: bool, severity: ValidationSeverity, msg: str, loc: str = "#") -> None:
        dim_total[dim] = dim_total.get(dim, 0) + 1
        if cond:
            dim_passed[dim] = dim_passed.get(dim, 0) + 1
        else:
            issues.append(
                ValidationIssue(
                    code=code,
                    level=ValidationLevel.PROFILE,
                    severity=severity,
                    message=msg,
                    location=loc,
                    dimension=dim,
                    engine="profile-rule",
                )
            )

    check(
        "discovery",
        "croissant.missing_name",
        bool(doc.get("name")),
        ValidationSeverity.ERROR,
        "Dataset is missing 'name'.",
        "$.name",
    )
    check(
        "discovery",
        "croissant.missing_description",
        bool(doc.get("description")),
        ValidationSeverity.WARNING,
        "Dataset is missing 'description'.",
        "$.description",
    )
    check(
        "discovery",
        "croissant.missing_license",
        bool(doc.get("license")),
        ValidationSeverity.WARNING,
        "Dataset is missing 'license'.",
        "$.license",
    )
    check(
        "discovery",
        "croissant.missing_citation",
        bool(doc.get("citeAs") or doc.get("citation")),
        ValidationSeverity.INFO,
        "Dataset lacks 'citeAs' or 'citation'.",
        "$.citeAs",
    )
    check(
        "discovery",
        "croissant.missing_creator",
        bool(doc.get("creator")),
        ValidationSeverity.WARNING,
        "Dataset lacks 'creator'.",
        "$.creator",
    )

    dists = doc.get("distribution") or []
    if isinstance(dists, dict):
        dists = [dists]
    check(
        "distribution",
        "croissant.missing_distribution",
        len(dists) > 0,
        ValidationSeverity.WARNING,
        "Dataset has no 'distribution' entries.",
        "$.distribution",
    )
    for idx, dist in enumerate(dists[:50]):
        if not isinstance(dist, dict):
            continue
        check(
            "distribution",
            "croissant.dist_missing_format",
            bool(dist.get("encodingFormat")),
            ValidationSeverity.WARNING,
            "Distribution lacks 'encodingFormat'.",
            f"$.distribution[{idx}].encodingFormat",
        )
        check(
            "distribution",
            "croissant.dist_missing_checksum",
            bool(dist.get("sha256") or dist.get("md5")),
            ValidationSeverity.INFO,
            "Distribution lacks 'sha256'/'md5' checksum.",
            f"$.distribution[{idx}].sha256",
        )

    record_sets = doc.get("recordSet") or []
    if isinstance(record_sets, dict):
        record_sets = [record_sets]
    check(
        "variables",
        "croissant.missing_recordset",
        len(record_sets) > 0,
        ValidationSeverity.INFO,
        "Dataset has no 'recordSet' definitions.",
        "$.recordSet",
    )
    for ridx, rs in enumerate(record_sets[:20]):
        if not isinstance(rs, dict):
            continue
        fields = rs.get("field") or []
        if isinstance(fields, dict):
            fields = [fields]
        for fidx, fld in enumerate(fields[:200]):
            if not isinstance(fld, dict):
                continue
            check(
                "variables",
                "croissant.field_missing_datatype",
                bool(fld.get("dataType")),
                ValidationSeverity.WARNING,
                "Field lacks 'dataType'.",
                f"$.recordSet[{ridx}].field[{fidx}].dataType",
            )
            check(
                "variables",
                "croissant.field_missing_description",
                bool(fld.get("description")),
                ValidationSeverity.INFO,
                "Field lacks 'description'.",
                f"$.recordSet[{ridx}].field[{fidx}].description",
            )

    if profile.lower() == "rai":
        dim_labels["rai"] = "Responsible AI (RAI)"
        dim_passed["rai"] = 0
        dim_total["rai"] = 0
        for field in (
            "rai:dataCollection",
            "rai:dataPreprocessingProtocol",
            "rai:dataAnnotationProtocol",
            "rai:personalSensitiveInformation",
        ):
            check(
                "rai",
                f"croissant.rai_missing_{field.split(':')[-1]}",
                bool(doc.get(field)),
                ValidationSeverity.WARNING,
                f"RAI profile recommends '{field}'.",
                f"$.{field}",
            )

    dimensions: dict[str, DimensionScore] = {}
    total_passed = 0
    total_checks = 0
    for dim_key, label in dim_labels.items():
        tot = dim_total.get(dim_key, 0)
        pas = dim_passed.get(dim_key, 0)
        if tot == 0:
            continue
        dim_score = round((pas / tot) * 100.0, 2)
        dimensions[dim_key] = DimensionScore(
            dimension=dim_key,
            label=label,
            score=dim_score,
            status=dimension_status_from_score(dim_score),
            passed_checks=pas,
            total_checks=tot,
        )
        total_passed += pas
        total_checks += tot

    overall = round((total_passed / total_checks) * 100.0, 2) if total_checks else 100.0
    return issues, dimensions, overall


def validate_croissant(
    payload: dict[str, Any] | mlc.Metadata | str | Path,
    *,
    version: str = "1.1",
    profile: str | None = None,
    strict: bool = False,
    include_profile: bool = True,
    max_issues: int = 200,
    min_severity: ValidationSeverity | str = ValidationSeverity.WARNING,
) -> ValidationReport:
    """Validate a Croissant JSON-LD artifact and return a unified ``ValidationReport``.

    Level 1 (``schema``): ``mlcroissant`` validation capturing both errors and
    warnings, plus offline JSON-LD expansion sanity check.
    Level 2 (``profile``): Completeness/FAIR profile rules (and ``rai`` checks
    when ``profile="rai"``).
    """
    t0 = time.perf_counter()
    issues: list[ValidationIssue] = []
    engines_run: list[str] = ["mlcroissant"]
    doc: dict[str, Any] | None = None
    meta: mlc.Metadata | None = None

    try:
        doc, meta = _coerce_croissant_dict(payload)
    except Exception as exc:
        issues.append(
            ValidationIssue(
                code="croissant.parse_error",
                level=ValidationLevel.SCHEMA,
                severity=ValidationSeverity.ERROR,
                message=str(exc),
                engine="mlcroissant",
            )
        )

    if doc is not None or meta is not None:
        try:
            if meta is None and doc is not None:
                ctx = mlc.Context(is_live_dataset=True)
                meta = mlc.Metadata.from_json(ctx=ctx, json_=doc)
            if meta is not None and hasattr(meta, "issues") and meta.issues:
                for err in getattr(meta.issues, "errors", set()) or ():
                    issues.append(
                        ValidationIssue(
                            code="croissant.mlc_error",
                            level=ValidationLevel.SCHEMA,
                            severity=ValidationSeverity.ERROR,
                            message=str(err),
                            engine="mlcroissant",
                        )
                    )
                for warn in getattr(meta.issues, "warnings", set()) or ():
                    issues.append(
                        ValidationIssue(
                            code="croissant.mlc_warning",
                            level=ValidationLevel.SCHEMA,
                            severity=ValidationSeverity.WARNING,
                            message=str(warn),
                            engine="mlcroissant",
                        )
                    )
        except Exception as exc:
            issues.append(
                ValidationIssue(
                    code="croissant.mlc_exception",
                    level=ValidationLevel.SCHEMA,
                    severity=ValidationSeverity.ERROR,
                    message=str(exc),
                    engine="mlcroissant",
                )
            )

    if doc is not None:
        issues.extend(_check_jsonld_expansion(doc))

    dimensions: dict[str, DimensionScore] = {}
    score: float | None = None
    active_profile = profile or "default"
    if include_profile and doc is not None:
        engines_run.append("profile-rule")
        prof_issues, dimensions, score = _evaluate_croissant_profile(doc, profile=active_profile)
        issues.extend(prof_issues)

    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    return ValidationReport.from_issues(
        spec=f"croissant@{version}",
        profile=active_profile if include_profile else None,
        issues=issues,
        dimensions=dimensions,
        strict=strict,
        include_profile=include_profile,
        score=score,
        max_issues=max_issues,
        min_severity=min_severity,
        duration_ms=elapsed_ms,
        metadata={"engines_run": engines_run, "strict": strict},
    )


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
