# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.2.1] - 2026-12-19

### Added
- Added `min_severity` filtering support to `validate_croissant()` in `dartfx.croissant.validator`.

## [0.2.0] - 2026-12-12

### Changed
- Upgraded `validate_croissant()` to return the unified `dartfx.utils.validation.ValidationReport` capturing both `mlcroissant` errors and warnings, offline JSON-LD expansion sanity check, and default/`rai` profile QA rules.
- Added `dartfx-utils` dependency.

## [0.1.0] - 2026-12-06

### Changed
- Extracted DDI-Codebook → MLCommons Croissant crosswalk conversion (`codebook_to_croissant`) out of `dartfx-croissant` into `dartfx-crosswalk` to keep `dartfx-croissant` free of cross-specification dependencies.
- Updated `README.md` to document `normalize_croissant`, `validate_croissant`, and shared `utils` helpers (`ddi_type_to_croissant_dtype`, `infer_encoding_format`, `sanitize_croissant_id`), pointing users to `dartfx-crosswalk` for Croissant `1.0` / `1.1` conversions.
