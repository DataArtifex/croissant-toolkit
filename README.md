# dartfx-croissant

[![Development Status](https://img.shields.io/badge/status-beta-blue.svg)](https://github.com/DataArtifex/croissant-toolkit)
[![Documentation](https://img.shields.io/badge/docs-blue)](https://www.dataartifex.org/croissant-toolkit/)
[![Ask DeepWiki](https://img.shields.io/badge/Ask%20DeepWiki-AI%20Docs-5C54E5)](https://deepwiki.com/DataArtifex/croissant-toolkit)
[![Python 3.12+](https://img.shields.io/badge/python-3.12+-blue.svg)](https://www.python.org/downloads/)
[![Package Status](https://img.shields.io/badge/PyPI-not%20published-lightgrey)](https://github.com/DataArtifex/croissant-toolkit)
[![CI](https://github.com/DataArtifex/croissant-toolkit/actions/workflows/test.yml/badge.svg)](https://github.com/DataArtifex/croissant-toolkit/actions/workflows/test.yml)
[![Code style: Ruff](https://img.shields.io/badge/code%20style-ruff-261230.svg?logo=ruff&logoColor=D7FF64)](https://github.com/astral-sh/ruff)
[![pre-commit](https://img.shields.io/badge/pre--commit-enabled-brightgreen?logo=pre-commit)](https://github.com/pre-commit/pre-commit)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE.txt)
[![Contributor Covenant](https://img.shields.io/badge/Contributor%20Covenant-2.1-4baaaa.svg)](CODE_OF_CONDUCT.md)

**This project is currently in beta. APIs may evolve as features are added.**

## Overview

`dartfx-croissant` is a Python toolkit for working with [MLCommons Croissant](https://mlcommons.org/working-groups/data/croissant/) metadata and datasets, leveraging the [`mlcroissant`](https://github.com/mlcommons/croissant/tree/main/python/mlcroissant) library within the Data Artifex ecosystem.

## Installation

This project recommends using [uv](https://github.com/astral-sh/uv) for fast and reliable Python package management.

### Using uv (Recommended)

To set up the development environment with `uv`:

```bash
# Install dependencies and create virtual environment
uv sync
```

### Using Hatch

You can also use [Hatch](https://hatch.pypa.io/) directly:

```bash
# Run tests
hatch run test

# Enter the default shell
hatch shell
```

### Local Installation

For traditional installation:

```bash
pip install -e .
```


## Development

### Version Management
Versions are managed dynamically in `src/dartfx/croissant/__about__.py`. You can use `hatch version` to view or bump the version.

### Secret Management
For local development, create a `.env` file in the root directory. This file is git-ignored and can be used to store local API keys or configuration. These are automatically loaded by the test suite.

### Running Tests
```bash
uv run pytest
```

### Building Documentation
```bash
hatch run docs:build
```



## Usage

```python
from dartfx.croissant import codebook_to_croissant, normalize_croissant, validate_croissant
from dartfx.ddi.ddicodebook import loadxml

codebook = loadxml("study_ddi.xml")
metadata = codebook_to_croissant(codebook, include_codes=True, max_codes=100)
payload = metadata.to_json()

is_valid, issues = validate_croissant(metadata)
```

Features:
- **DDI-Codebook → MLCommons Croissant** (`codebook_to_croissant`): Supports single- and multi-file DDI-Codebook studies (`FileObject` + `RecordSet` per file), water-filling per-file variable budgeting (`max_variables`), and category/code-list `RecordSet`s.
- **Validation & Normalization** (`validate_croissant`, `normalize_croissant`): Validates Croissant JSON-LD via `mlcroissant` and enriches native Croissant payloads.

## Roadmap

...

## Contributing

Contributions are welcome! Please see [CONTRIBUTING.md](./CONTRIBUTING.md) for guidelines and information on how to get started.
