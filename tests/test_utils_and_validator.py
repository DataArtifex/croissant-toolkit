"""Tests for Croissant utilities and normalization/validation helpers."""

from __future__ import annotations

import mlcroissant as mlc

from dartfx.croissant import (
    ddi_type_to_croissant_dtype,
    infer_encoding_format,
    normalize_croissant,
    sanitize_croissant_id,
    validate_croissant,
)


def test_utils_and_validator() -> None:
    assert ddi_type_to_croissant_dtype("integer") == mlc.DataType.INTEGER
    assert infer_encoding_format("data.csv") == "text/csv"
    assert sanitize_croissant_id("my file/id")
    norm = normalize_croissant({"name": "Test"}, enrichment={"url": "https://example.org", "name": "Ignored"})
    assert norm["@context"] == "https://schema.org/"
    assert norm["name"] == "Test"
    assert norm["url"] == "https://example.org"
    report = validate_croissant(norm)
    assert isinstance(report.summary.valid, bool)
    assert report.spec == "croissant@1.1"
    assert report.summary.score is not None
    assert "Validation Report" in report.to_markdown()
