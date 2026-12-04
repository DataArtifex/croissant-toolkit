"""Shared utilities for MLCommons Croissant metadata generation."""

from __future__ import annotations

import re
from typing import Any

import mlcroissant as mlc

_DDI_TO_CROISSANT_TYPE: dict[str, Any] = {
    "integer": mlc.DataType.INTEGER,
    "int": mlc.DataType.INTEGER,
    "decimal": mlc.DataType.FLOAT,
    "float": mlc.DataType.FLOAT,
    "numeric": mlc.DataType.FLOAT,
    "double": mlc.DataType.FLOAT,
    "boolean": mlc.DataType.BOOL,
    "bool": mlc.DataType.BOOL,
    "date": mlc.DataType.DATE,
    "datetime": mlc.DataType.DATE,
    "string": mlc.DataType.TEXT,
    "character": mlc.DataType.TEXT,
}

_EXT_TO_MEDIA_TYPE: dict[str, str] = {
    ".csv": "text/csv",
    ".tsv": "text/tab-separated-values",
    ".tab": "text/tab-separated-values",
    ".json": "application/json",
    ".parquet": "application/vnd.apache.parquet",
    ".sav": "application/x-spss-sav",
    ".zsav": "application/x-spss-sav",
    ".dta": "application/x-stata-dta",
    ".sas7bdat": "application/x-sas-data",
    ".rds": "application/x-r-data",
    ".rdata": "application/x-r-data",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".zip": "application/zip",
}


def sanitize_croissant_id(raw: str) -> str:
    """Sanitize a string into a safe Croissant identifier segment."""
    cleaned = re.sub(r"[^A-Za-z0-9_.-]+", "_", raw.strip())
    return cleaned or "item"


def ddi_type_to_croissant_dtype(data_type: str | None) -> Any:
    """Map a canonical DDI/CodebookMetadata variable data type to ``mlcroissant.DataType``."""
    key = (data_type or "string").strip().lower()
    return _DDI_TO_CROISSANT_TYPE.get(key, mlc.DataType.TEXT)


def infer_encoding_format(filename: str | None, media_type: str | None = None) -> str:
    """Infer a MIME encoding format from explicit media type or filename extension."""
    if media_type and "/" in media_type:
        return media_type.strip()
    if filename:
        low = filename.strip().lower()
        for ext, mime in _EXT_TO_MEDIA_TYPE.items():
            if low.endswith(ext):
                return mime
    return "text/csv"
