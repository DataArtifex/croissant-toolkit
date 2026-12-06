"""Python toolkit for MLCommons Croissant metadata and datasets."""

from __future__ import annotations

from .utils import ddi_type_to_croissant_dtype, infer_encoding_format, sanitize_croissant_id
from .validator import normalize_croissant, validate_croissant


def hello(name: str = "World") -> str:
    """Return a greeting."""
    return f"Hello, {name}!"


__all__ = [
    "ddi_type_to_croissant_dtype",
    "hello",
    "infer_encoding_format",
    "normalize_croissant",
    "sanitize_croissant_id",
    "validate_croissant",
]
