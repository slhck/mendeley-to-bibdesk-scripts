#!/usr/bin/env python3
"""
Migrate Mendeley Desktop library.bib to BibDesk format.

- Copies PDFs from "Mendeley Desktop" to "Papers" folder
- Adds BibDesk Bdsk-File-1 references to link entries to PDFs
- Preserves Mendeley folders as BibDesk static groups
- Cleans Mendeley-specific fields (mendeley-tags, file paths)
- Cleans "Folder - " prefixed tags from keywords
"""

import os
import plistlib
import re
import shutil
import sqlite3
import unicodedata
from collections import defaultdict
from pathlib import Path

BIB_INPUT = Path.home() / Path("/Documents/library.bib")
BIB_OUTPUT = Path.home() / Path("/Documents/library-bibdesk.bib")
MENDELEY_DIR = Path.home() / Path("/Documents/Mendeley Desktop")
PAPERS_DIR = Path.home() / Path("/Documents/Papers")
SEARCH_INDEX = Path(
    Path.home()
    / Path("/Library/Application Support/Mendeley Desktop/")
    / Path(
        "www.mendeley.com/086558ae-ea1e-34af-8bc7-6d5ddeadb1f1-25d5/search-index.sqlite"
    )
)

FOLDER_RE = re.compile(r"Folder - [A-Za-z0-9 /°]+")

# Build an index of actual files on disk, keyed by NFC-normalized name
_file_index = {}


def build_file_index():
    """Index all files in Mendeley Desktop folder by normalized name."""
    if not MENDELEY_DIR.exists():
        return
    for entry in os.scandir(MENDELEY_DIR):
        if entry.is_file():
            normalized = unicodedata.normalize("NFC", entry.name)
            _file_index[normalized] = Path(entry.path)


def _normalize_for_compare(s):
    """Aggressively normalize a filename for fuzzy comparison.

    Strips accents, lowercases, replaces smart quotes with ASCII,
    removes non-alphanumeric chars except dots and parens.
    """
    # Replace smart quotes with ASCII
    s = s.replace("\u2018", "'").replace("\u2019", "'")
    s = s.replace("\u201c", '"').replace("\u201d", '"')
    # NFD decompose, strip combining marks (accents)
    s = unicodedata.normalize("NFD", s)
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return s.lower()


def find_mendeley_file(decoded_path):
    """Find a file on disk, handling Unicode normalization mismatches."""
    p = Path(decoded_path)
    if p.exists():
        return p

    # Try NFC normalization of just the filename
    name = unicodedata.normalize("NFC", p.name)
    if name in _file_index:
        return _file_index[name]

    # Try NFD normalization
    name_nfd = unicodedata.normalize("NFD", p.name)
    for key, path in _file_index.items():
        if unicodedata.normalize("NFD", key) == name_nfd:
            return path

    # Fuzzy match: strip accents, normalize quotes, lowercase
    target = _normalize_for_compare(p.name)
    for key, path in _file_index.items():
        if _normalize_for_compare(key) == target:
            return path

    # Last resort: try without "(2)" suffix (Mendeley duplicate markers)
    target_no_dup = re.sub(r"\(\d+\)", "", target).replace("  ", " ")
    for key, path in _file_index.items():
        if _normalize_for_compare(key) == target_no_dup:
            return path

    return None


def extract_folders_from_search_index():
    """Extract folder-name -> set-of-citation-keys from Mendeley search index."""
    folder_to_keys = defaultdict(set)

    if not SEARCH_INDEX.exists():
        return folder_to_keys

    db = sqlite3.connect(str(SEARCH_INDEX))
    cur = db.cursor()
    cur.execute(
        "SELECT d.docid, d.fieldNames, d.fieldOffsets "
        "FROM Documents d WHERE d.fieldNames LIKE '%tags%'"
    )

    for docid, field_names, field_offsets in cur.fetchall():
        fields = field_names.split(" ")
        offsets = list(map(int, field_offsets.split(" ")))

        if "tags" not in fields or "citationkey" not in fields:
            continue

        tags_idx = fields.index("tags")
        tags_start = offsets[tags_idx]
        tags_end = offsets[tags_idx + 1] if tags_idx + 1 < len(offsets) else None

        ck_idx = fields.index("citationkey")
        ck_start = offsets[ck_idx]
        ck_end = offsets[ck_idx + 1] if ck_idx + 1 < len(offsets) else None

        cur.execute(
            "SELECT c0content FROM DocumentFullText_content WHERE docid=?", (docid,)
        )
        row = cur.fetchone()
        if not row:
            continue

        content = row[0]
        tags_text = (
            content[tags_start:tags_end].strip()
            if tags_end
            else content[tags_start:].strip()
        )
        cite_key = (
            content[ck_start:ck_end].strip() if ck_end else content[ck_start:].strip()
        )

        for match in FOLDER_RE.findall(tags_text):
            group_name = match.replace("Folder - ", "").strip()
            folder_to_keys[group_name].add(cite_key)

    db.close()
    return folder_to_keys


def make_bibdesk_static_groups_plist(folder_to_keys):
    """Create plist XML for BibDesk static groups."""
    groups = []
    for name in sorted(folder_to_keys):
        keys = sorted(folder_to_keys[name])
        groups.append({"group name": name, "keys": keys})
    return plistlib.dumps(groups, fmt=plistlib.FMT_XML).decode("utf-8")


def generate_bookmarks(pdf_map):
    """Generate BibDesk bdsk-file binary plists for all PDFs using the Swift helper.

    The Swift helper creates a binary plist with {relativePath, bookmark} for each file,
    matching BibDesk's native format.

    Returns dict of cite_key -> base64 string.
    """
    import subprocess

    # Build input: relativePath\tabsolutePath, one per line
    # relativePath is relative to the .bib file's directory
    bib_dir = BIB_OUTPUT.parent
    keys_order = []
    lines_input = []
    for cite_key, pdf_path in sorted(pdf_map.items()):
        keys_order.append(cite_key)
        abs_path = str(pdf_path.resolve())
        try:
            rel_path = str(pdf_path.resolve().relative_to(bib_dir.resolve()))
        except ValueError:
            rel_path = abs_path
        lines_input.append(f"{rel_path}\t{abs_path}")

    helper = Path(__file__).parent / "gen_bookmarks"
    result = subprocess.run(
        [str(helper)],
        input="\n".join(lines_input),
        capture_output=True,
        text=True,
    )

    bookmarks = {}
    for cite_key, b64line in zip(keys_order, result.stdout.strip().split("\n")):
        if b64line and b64line != "MISSING":
            bookmarks[cite_key] = b64line

    return bookmarks


def decode_latex_path(s):
    """Decode LaTeX escapes in a Mendeley file path to Unicode."""
    # Common LaTeX accent commands
    replacements = {
        '{\\"{a}}': "ä",
        '{\\"{o}}': "ö",
        '{\\"{u}}': "ü",
        '{\\"{A}}': "Ä",
        '{\\"{O}}': "Ö",
        '{\\"{U}}': "Ü",
        '{\\"a}': "ä",
        '{\\"o}': "ö",
        '{\\"u}': "ü",
        '{\\"A}': "Ä",
        '{\\"O}': "Ö",
        '{\\"U}': "Ü",
        "{\\'a}": "á",
        "{\\'e}": "é",
        "{\\'i}": "í",
        "{\\'o}": "ó",
        "{\\'u}": "ú",
        "{\\'A}": "Á",
        "{\\'E}": "É",
        "{\\'I}": "Í",
        "{\\'O}": "Ó",
        "{\\'U}": "Ú",
        "{\\'\\i}": "í",
        "{\\v{c}}": "č",
        "{\\v{s}}": "š",
        "{\\v{z}}": "ž",
        "{\\v{C}}": "Č",
        "{\\v{S}}": "Š",
        "{\\v{Z}}": "Ž",
        "{\\~n}": "ñ",
        "{\\~N}": "Ñ",
        "{\\ss}": "ß",
        "{\\c{c}}": "ç",
        "{\\c{C}}": "Ç",
        "{\\`a}": "à",
        "{\\`e}": "è",
        "{\\`o}": "ò",
        "{\\`u}": "ù",
        "{\\'c}": "ć",
        "{\\'C}": "Ć",
        "{\\v c}": "č",
        "{\\v s}": "š",
        "{\\v z}": "ž",
        "{\\o}": "ø",
        "{\\O}": "Ø",
        "{\\ae}": "æ",
        "{\\AE}": "Æ",
        "{\\aa}": "å",
        "{\\AA}": "Å",
    }
    for latex, char in replacements.items():
        s = s.replace(latex, char)

    # Catch-all for remaining LaTeX accents: {\cmd{X}} or {\cmdX}
    s = re.sub(r'\{\\["\'^`~vc]\{?(\w)\}?\}', r"\1", s)
    s = s.replace("{\\_}", "_")
    s = s.replace("{\\&}", "&")
    return s


def parse_mendeley_file_field(raw_value):
    """Parse a Mendeley file field value, return list of (path, type) tuples.

    Mendeley format: {:path1:type1;:path2:type2}
    """
    # Strip outer braces
    s = raw_value.strip()
    if s.startswith("{") and s.endswith("}"):
        s = s[1:-1]

    results = []
    # Split on ;: which separates multiple files
    parts = re.split(r";(?=:)", s)
    for part in parts:
        part = part.strip()
        if not part:
            continue
        # Format: :path:type
        if part.startswith(":"):
            part = part[1:]
        # Split on last :type
        last_colon = part.rfind(":")
        if last_colon > 0:
            path = part[:last_colon]
            ftype = part[last_colon + 1 :]
        else:
            path = part
            ftype = "pdf"

        path = decode_latex_path(path)
        if not path.startswith("/"):
            path = "/" + path
        results.append((path, ftype))

    return results


def collect_file_field(lines, start_idx):
    """Collect a possibly multi-line file = {...} field value.

    Returns (full_value_string, next_line_index).
    """
    value = ""
    brace_depth = 0
    i = start_idx
    # Get everything after 'file = '
    first_line = lines[i].strip()
    content = first_line[len("file = ") :]
    value = content

    for ch in content:
        if ch == "{":
            brace_depth += 1
        elif ch == "}":
            brace_depth -= 1

    i += 1
    while brace_depth > 0 and i < len(lines):
        line = lines[i]
        value += " " + line.strip()
        for ch in line:
            if ch == "{":
                brace_depth += 1
            elif ch == "}":
                brace_depth -= 1
        i += 1

    # Strip trailing comma
    value = value.rstrip().rstrip(",")
    return value, i


def process_bib(bib_content, pdf_map_out, folder_to_keys_out, bookmarks=None):
    """Process bib content line by line. Writes cleaned entries and populates pdf_map and folders."""
    if bookmarks is None:
        bookmarks = {}
    lines = bib_content.split("\n")
    out = []

    # Skip Mendeley header
    start = 0
    for i, line in enumerate(lines):
        if line.startswith("@"):
            start = i
            break
    lines = lines[start:]

    PAPERS_DIR.mkdir(exist_ok=True)
    copied = 0
    already = 0
    linked = 0
    missing = []

    current_key = None
    i = 0
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        # Entry start
        entry_match = re.match(r"@\w+\{(\S+),\s*$", line)
        if entry_match:
            current_key = entry_match.group(1)
            out.append(line)
            i += 1
            continue

        # Entry end — inject Bdsk-File before closing brace
        if stripped == "}":
            if current_key and current_key in bookmarks:
                # Ensure previous field line has a trailing comma
                if out and not out[-1].rstrip().endswith(","):
                    out[-1] = out[-1].rstrip() + ","
                out.append(f"bdsk-file-1 = {{{bookmarks[current_key]}}}")
            out.append(line)
            current_key = None
            i += 1
            continue

        # Detect field
        field_match = re.match(r"\s*(\S+)\s*=\s*", stripped)
        if not field_match:
            out.append(line)
            i += 1
            continue

        field_name = field_match.group(1)

        # --- file field: extract PDF path, copy to Papers/, don't output ---
        if field_name == "file":
            raw_value, next_i = collect_file_field(lines, i)
            file_entries = parse_mendeley_file_field(raw_value)
            # Pick the first PDF
            pdf_path_str = None
            for fpath, ftype in file_entries:
                if ftype.lower() == "pdf":
                    pdf_path_str = fpath
                    break
            if not pdf_path_str and file_entries:
                pdf_path_str = file_entries[0][0]

            if pdf_path_str and current_key:
                src = find_mendeley_file(pdf_path_str)
                if src:
                    dst = PAPERS_DIR / src.name
                    if not dst.exists():
                        shutil.copy2(src, dst)
                        copied += 1
                    else:
                        already += 1
                    pdf_map_out[current_key] = dst
                    linked += 1
                else:
                    missing.append((current_key, pdf_path_str))

            i = next_i
            continue

        # --- mendeley-tags: extract folders, don't output ---
        if field_name == "mendeley-tags":
            # Collect full field
            raw, next_i = _collect_field(lines, i)
            for folder in FOLDER_RE.findall(raw):
                group_name = folder.replace("Folder - ", "").strip()
                if current_key:
                    folder_to_keys_out[group_name].add(current_key)
            i = next_i
            continue

        # --- keywords: clean folder entries ---
        if field_name == "keywords":
            raw, next_i = _collect_field(lines, i)
            # Extract the content between braces
            brace_match = re.search(r"\{(.*)\}", raw, re.DOTALL)
            if brace_match:
                kw_text = brace_match.group(1)
                # Extract folders
                for folder in FOLDER_RE.findall(kw_text):
                    group_name = folder.replace("Folder - ", "").strip()
                    if current_key:
                        folder_to_keys_out[group_name].add(current_key)
                # Clean
                parts = [p.strip() for p in kw_text.split(",")]
                parts = [p for p in parts if p and not p.startswith("Folder - ")]
                if parts:
                    out.append(f"keywords = {{{','.join(parts)}}},")
            i = next_i
            continue

        # --- all other fields: pass through ---
        out.append(line)
        i += 1

    print(f"  {copied} PDFs copied, {already} already existed")
    print(f"  {linked} entries linked to PDFs")
    if missing:
        print(f"  {len(missing)} PDFs not found:")
        for ck, p in missing:
            print(f"    {ck}: {Path(p).name}")

    return "\n".join(out)


def _collect_field(lines, start_idx):
    """Collect a full BibTeX field value (possibly multi-line). Returns (raw_text, next_idx)."""
    text = lines[start_idx]
    brace_depth = 0
    for ch in text:
        if ch == "{":
            brace_depth += 1
        elif ch == "}":
            brace_depth -= 1

    i = start_idx + 1
    while brace_depth > 0 and i < len(lines):
        text += "\n" + lines[i]
        for ch in lines[i]:
            if ch == "{":
                brace_depth += 1
            elif ch == "}":
                brace_depth -= 1
        i += 1

    return text, i


def main():
    print("Reading library.bib...")
    bib_content = BIB_INPUT.read_text()
    entry_count = len(re.findall(r"^@\w+\{", bib_content, re.MULTILINE))
    print(f"  {entry_count} entries found")

    print("\nIndexing Mendeley Desktop PDFs...")
    build_file_index()
    print(f"  {len(_file_index)} files indexed")

    print("\nExtracting folder assignments from search index...")
    folders_idx = extract_folders_from_search_index()

    # First pass: collect PDF mappings
    print("\nProcessing bib entries (pass 1: collect PDFs)...")
    pdf_map = {}
    folders_bib = defaultdict(set)
    process_bib(bib_content, pdf_map, folders_bib)

    # Generate macOS bookmarks for all linked PDFs
    print(f"\nGenerating macOS bookmarks for {len(pdf_map)} PDFs...")
    bookmarks = generate_bookmarks(pdf_map)
    print(f"  {len(bookmarks)} bookmarks generated")

    # Second pass: rebuild bib with bookmarks injected
    print("\nRebuilding bib with bookmarks...")
    pdf_map2 = {}
    folders_bib2 = defaultdict(set)
    cleaned = process_bib(bib_content, pdf_map2, folders_bib2, bookmarks=bookmarks)

    # Merge folders from all sources
    folder_to_keys = defaultdict(set)
    for src in [folders_idx, folders_bib, folders_bib2]:
        for group, keys in src.items():
            folder_to_keys[group].update(keys)

    print("\nBibDesk static groups:")
    for name in sorted(folder_to_keys):
        print(f"  {name}: {len(folder_to_keys[name])} papers")

    # Build output
    plist_xml = make_bibdesk_static_groups_plist(folder_to_keys)
    groups_block = f"\n@comment{{BibDesk Static Groups{{\n{plist_xml}}}}}\n"
    output = cleaned.rstrip("\n") + "\n" + groups_block
    BIB_OUTPUT.write_text(output)

    entry_count_out = (
        len(re.findall(r"^@\w+\{", output, re.MULTILINE)) - 1
    )  # minus @comment
    print(f"\nWritten: {BIB_OUTPUT}")
    print(f"  {entry_count_out} bib entries + static groups")


if __name__ == "__main__":
    main()
