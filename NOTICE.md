# Notices

Copyright (c) 2026 rtzor (Palimbit).

The project's own RTL, tests, tools, diagnostics and documentation are
licensed under GPL-3.0-or-later. The full text is in LICENSE.

This project is not affiliated with, endorsed by or sponsored by Intel
Corporation. Intel, 8086, 8087, 80287 and related names belong to their
owners and are used only to identify the hardware being modelled.

## Reference material

- Intel documentation and data sheets for the 8086/8087 family were used as
  references. They keep their owners' rights; they are cited by title and
  page, and no copy is included in this repository.
- The Intel E8087 software emulator (object files from a public historical
  software archive) was used as a numeric reference. Its object files are not
  included and are not redistributed. `evidence/` keeps only results of
  running it and descriptive metadata (sizes, hashes, record and symbol
  structure) under the `e8087-*` names.
- `evidence/pcs86-capture-*` holds results captured by the project from a
  physical Intel D8087-2 coprocessor, using the project's own DOS test
  programs (sources in `diagnostics/` and built by `tools/`).

No ROM images, disk images, third-party executables or data-sheet copies are
included.
