# Changelog

## Unreleased

- Add typed dataclasses and package-wide type annotations, with mypy in CI.
- Split conversion, parsing, and live GNS3 deployment into focused modules while keeping the `Converter` API.
- Load built-in node mappings from package JSON data instead of inline Python.
- Share GNS3 server connection options across CLI commands and drop the duplicate `requirements.txt`.
- Pin GitHub Actions to Ubuntu 24.04 so CI can still install CPython 3.9.

## 0.2.2

- Stop generating misleading topology values and preserve only values supported by the source data.
- Improve GNS3 validation, conversion fidelity, command output, and regression coverage.

## 0.2.1

- Document installation from PyPI and link the package page.
- Align the package summary with the primary CML/VIRL-to-GNS3 workflow.

## 0.2.0

- Correct GNS3 project nodes to use `node_type` and stop generating fake template IDs.
- Add transactional deployment through installed GNS3 server templates.
- Use the official `.gns3project` extension for portable archives.
- Preserve startup configurations by default and remove secret-rewriting behavior.
- Support current CML exports with root-level topology data, nested lab metadata,
  and named configuration records.
- Improve CML, GNS3, and containerlab parsing and reverse-conversion fidelity.
- Move package metadata to `pyproject.toml` and separate CI from release publishing.
- Refresh the project positioning and documentation.
