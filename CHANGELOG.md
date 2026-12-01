# Changelog

## v1.0.2

- Move the 11 supplemental mappings into a pre-segmentation OpenCC dictionary
  used by tw2s and tw2sp; remove the need for application-side replacement.

## v1.0.1

- Normalize text line endings and update dictionary checksums for GitHub source archives.

## v1.0.0

- PHP 8.5 NTS process-local converter reuse with independent request handles.
- Bounded cache and working-directory-aware relative configuration names.
- OpenCC 1.4.2 source and optimized dictionaries.
- Linux installation entry point, dependency setup, automatic PHP path detection,
  extension activation, smoke checks and build-directory cleanup.
- No automatic PHP service reload; no text-result cache or telemetry.
