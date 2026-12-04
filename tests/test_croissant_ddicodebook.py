"""Tests for croissant-toolkit DDI-Codebook conversion and validation."""

from __future__ import annotations

from pathlib import Path

import pytest

from dartfx.croissant import codebook_to_croissant, normalize_croissant, validate_croissant
from dartfx.ddi.ddicodebook import loadxml, loadxmlstring

AFG_XML_PATH = Path(__file__).parents[2] / "ddi-toolkit" / "tests" / "data" / "codebook" / "AFG_2021_WBCS_v01_M.xml"

MULTI_FILE_XML = """<?xml version="1.0" encoding="UTF-8"?>
<codeBook version="2.5" ID="MULTI_CR" xmlns="ddi:codebook:2_5">
  <stdyDscr><citation><titlStmt><titl>Multi-file Study</titl></titlStmt></citation></stdyDscr>
  <fileDscr ID="F1"><fileTxt><fileName>hh.csv</fileName></fileTxt></fileDscr>
  <fileDscr ID="F2"><fileTxt><fileName>ind.csv</fileName></fileTxt></fileDscr>
  <dataDscr>
    <var ID="V1" name="id" files="F1" dcml="0"><labl>HH ID</labl><varFormat type="numeric"/></var>
    <var ID="V2" name="sex" files="F2">
      <labl>Sex</labl>
      <catgry><catValu>1</catValu><labl>Female</labl></catgry>
      <catgry><catValu>2</catValu><labl>Male</labl></catgry>
      <catgry><catValu>9</catValu><labl>Other</labl></catgry>
    </var>
    <var ID="V3" name="id" files="F2" dcml="0"><labl>Person ID</labl><varFormat type="numeric"/></var>
  </dataDscr>
</codeBook>
"""


def test_afg_xml_to_croissant() -> None:
    cb = loadxml(str(AFG_XML_PATH))
    meta = codebook_to_croissant(cb, include_codes=True, max_codes=10)
    payload = meta.to_json()
    assert payload["name"] == "World Bank Group Country Survey 2021"
    assert len(payload["distribution"]) == 1
    assert len(payload["recordSet"]) >= 1


def test_multifile_duplicate_var_names_and_code_truncation() -> None:
    cb = loadxmlstring(MULTI_FILE_XML)
    meta = codebook_to_croissant(cb, include_codes=True, max_codes=2)
    payload = meta.to_json()
    rs_names = [rs["name"] for rs in payload["recordSet"] if "name" in rs]
    assert "hh.csv" in rs_names
    assert "ind.csv" in rs_names
    code_sets = [rs for rs in payload["recordSet"] if rs["@id"].endswith("_codes")]
    assert len(code_sets) == 1
    assert len(code_sets[0]["data"]) == 2  # truncated from 3 to 2
    assert "Partial list (2 of 3 categories)" in code_sets[0]["description"]


def test_croissant_non_tabular_raises() -> None:
    with pytest.raises(ValueError, match="tabular"):
        codebook_to_croissant({"id": "DOC", "title": "Doc", "files": [], "variables": []})


def test_normalize_and_validate_croissant() -> None:
    norm = normalize_croissant({"name": "Test"}, enrichment={"url": "https://example.org", "name": "Ignored"})
    assert norm["@context"] == "https://schema.org/"
    assert norm["name"] == "Test"
    assert norm["url"] == "https://example.org"
    is_valid, _issues = validate_croissant(norm)
    assert isinstance(is_valid, bool)
