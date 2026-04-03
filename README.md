# Mendeley Desktop to BibDesk Migration Scripts

Scripts for migrating a Mendeley Desktop library to BibDesk on macOS, preserving PDF links and folder structure.

## Files

- `mendeley_to_bibdesk.py` -- Main migration script. Reads a Mendeley-exported `.bib` file, extracts folder data from the Mendeley search index SQLite database, copies PDFs to a new location, generates BibDesk-compatible `bdsk-file-1` bookmark fields, and writes a clean `.bib` file.
- `gen_bookmarks.swift` -- Swift helper that generates macOS NSURL bookmarks for BibDesk's `bdsk-file-1` format. Reads `relativePath\tabsolutePath` lines from stdin, outputs base64-encoded binary plists. Compile with `swiftc gen_bookmarks.swift -o gen_bookmarks`.
- `gen_bookmarks` -- Pre-compiled binary of the above (macOS arm64).
- `harmonize_keywords.py` -- Post-migration cleanup script. Maps ~960 heterogeneous keywords down to ~38 canonical keywords and removes noise (copyright fragments, broken LaTeX, generic terms).
- `add_bibdesk_groups.scpt` -- AppleScript that creates static groups in BibDesk from the Mendeley folder structure. Run manually in Script Editor after opening the `.bib` file in BibDesk.
- `mendeley_groups.json` -- Mendeley folder-to-citation-key mapping extracted from the search index.

## Usage

All scripts have semi-hardcoded paths near the top of each file. Edit these before running.

```bash
# 1. Export library.bib from Mendeley Desktop

# 2. Run the migration
python3 mendeley_to_bibdesk.py

# 3. Open the output .bib in BibDesk, then run the AppleScript
#    to recreate Mendeley folders as BibDesk static groups

# 4. Harmonize keywords (optional)
python3 harmonize_keywords.py
```

## Requirements

- Python 3.10+
- macOS (for the Swift bookmark helper and AppleScript)
- BibDesk
