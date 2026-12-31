"""Extract SAS ODS RTF tables and listings into ReporTOON 1.1.9.

This is a read-only, one-way converter for SAS ODS RTF documents containing
one bookmarked table per section. It does not reconstruct the original RTF.
"""

import argparse
import json
import re
import sys
from functools import lru_cache
from pathlib import Path

try:
    from striprtf.striprtf import rtf_to_text
except ImportError as exc:
    raise SystemExit("Install the dependency with: python -m pip install striprtf==0.0.29") from exc


BOOKMARK = re.compile(re.escape(r"{\*\bkmkend IDX") + r"\d*\}")
ROW_END = re.compile(r"\{\\row\}")
CELL = re.compile(
    r"\\pard\\plain\\intbl.*?\\cf1(?:\\[a-z]+-?\d* ?)*\{(.*?)\\cell\}",
    re.DOTALL,
)
CELL_CONTROL = re.compile(r"\\cell(?![a-zA-Z])")
CELL_RIGHT = re.compile(r"\\cellx(-?\d+)")
INDENT = re.compile(r"\\li(-?\d+)")
ALIGNMENT = re.compile(r"\\q([lrcj])(?![a-zA-Z])")
ALIGNMENT_NAMES = {"l": "left", "r": "right", "c": "center", "j": "justify"}
ALIGNMENT_CODES = {value: key for key, value in ALIGNMENT_NAMES.items()}
BORDER_START = re.compile(r"\\(clbrdr|brdr)([tblr])(?![a-zA-Z])")
BORDER_STYLE = re.compile(r"\\(brdr[a-z]+)(-?\d+)? ?")
CONTEXT_TOKEN = re.compile(r"\\([a-zA-Z]+)(-?\d+)? ?|[{}]|\r|\n")
CONTEXT_CONTROLS = {
    "header", "footer", "pard", "plain", "ql", "qc", "qr", "qj",
    "f", "fs", "cf", "sb", "sa", "li", "ri", "par",
}


def _borders(fragment, kind):
    borders = []
    prefix = "clbrdr" if kind == "cell" else "brdr"
    for match in BORDER_START.finditer(fragment):
        if match.group(1) != prefix:
            continue
        side = match.group(2)
        if side not in ("t", "b"):
            raise ValueError(f"Unsupported {kind} border side: {side}")
        if kind == "paragraph":
            before = fragment[:match.start()]
            if re.sub(r"(?:\\[a-z]+-?\d* ?|[{}\s])", "", before):
                if side == "b" and re.fullmatch(
                    r"\\brdrb\\drdrs\s*", fragment[match.start():]
                ):
                    borders.append(["paragraph_tail_brdrb_drdrs", "b", None])
                    continue
                raise ValueError("Paragraph border after cell text is unsupported")
        controls = []
        pos = match.end()
        while True:
            control = BORDER_STYLE.match(fragment, pos)
            if not control or control.group(1) in ("brdrt", "brdrb", "brdrl", "brdrr"):
                break
            controls.append((control.group(1), control.group(2)))
            pos = control.end()
        if not controls or controls[0] != ("brdrs", None):
            raise ValueError(f"Unsupported {kind} border style")
        width = None
        color_seen = False
        for name, value in controls[1:]:
            if name == "brdrw" and value is not None and width is None:
                width = int(value)
                if width <= 0:
                    raise ValueError("Invalid border width")
            elif name == "brdrcf" and value == "1" and not color_seen:
                color_seen = True
            else:
                raise ValueError(f"Unsupported {kind} border property: {name}")
        if any(border[1] == side for border in borders):
            raise ValueError(f"Duplicate {kind} border side: {side}")
        borders.append([kind, side, width])
    return borders


def _group(source, start):
    if source[start] != "{":
        raise ValueError("Invalid RTF group start")
    depth = 0
    escaped = False
    for pos in range(start, len(source)):
        char = source[pos]
        if escaped:
            escaped = False
        elif char == "\\":
            escaped = True
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return source[start:pos + 1]
    raise ValueError("Unclosed RTF group")


@lru_cache(maxsize=50000)
def _text(fragment, preserve_whitespace=True):
    if r"\field" in fragment:
        # PAGE/NUMPAGES fields are dynamically evaluated by an RTF renderer.
        return "[dynamic page field]"
    value = rtf_to_text(r"{\rtf1\ansi\ansicpg1252\uc1 " + fragment + "}")
    return value if preserve_whitespace else value.strip()


def _text_with_fields(fragment, preserve_whitespace=True, tab_prefix=""):
    matches = list(re.finditer(r"\{\\field(?=[\\\s{}])", fragment))
    if not matches:
        if r"\field" in fragment:
            raise ValueError("Unsupported field structure")
        return _text(fragment, preserve_whitespace), None
    tokens = []
    replaced = []
    position = 0
    for index, match in enumerate(matches):
        if match.start() < position:
            raise ValueError("Nested fields are unsupported")
        group = _group(fragment, match.start())
        field = re.fullmatch(
            r"\{\\field\s*\{\\\*\\fldinst\s*(?:\{\s*(PAGE|NUMPAGES)\s*\}|"
            r"(PAGE|NUMPAGES))\s*\}(?:\{\\fldrslt(?:[^{}\\]|"
            r"\\[a-zA-Z]+-?\d* ?|\\[^a-zA-Z])*\})?\s*\}",
            group,
        )
        if not field:
            raise ValueError("Unsupported field instruction or structure")
        token = f"__REPORTOON_FIELD_{index}__"
        if token in fragment:
            raise ValueError("Field placeholder collides with cell text")
        replaced.extend((fragment[position:match.start()], token))
        tokens.append((token, field.group(1) or field.group(2)))
        position = match.start() + len(group)
    replaced.append(fragment[position:])
    remainder = "".join(replaced)
    if r"\field" in remainder:
        raise ValueError("Unsupported field structure")
    text = rtf_to_text(r"{\rtf1\ansi\ansicpg1252\uc1 " + remainder + "}")
    if not preserve_whitespace:
        text = text.strip()
    segments = []
    for token, name in tokens:
        if text.count(token) != 1:
            raise ValueError("Field placeholder could not be decoded uniquely")
        before, text = text.split(token, 1)
        if before:
            segments.append(["text", before])
        segments.append(["field", name])
    if text:
        segments.append(["text", text])

    tab_controls = re.findall(
        r"\\((?:tqr|tqc|tqdec|tqbar)(?![a-zA-Z])|tx-?\d+(?!\d))",
        tab_prefix + fragment,
    )
    tabs = []
    alignment = "left"
    for control in tab_controls:
        if control in ("tqr", "tqc"):
            if alignment != "left":
                raise ValueError("Unsupported tab-stop alignment sequence")
            alignment = "right" if control == "tqr" else "center"
        elif control.startswith("tx"):
            position = int(control[2:])
            if position <= 0 or (tabs and position <= tabs[-1][1]):
                raise ValueError("Invalid tab-stop position")
            tabs.append([alignment, position])
            alignment = "left"
        else:
            raise ValueError("Unsupported tab-stop alignment")
    if alignment != "left":
        raise ValueError("Tab-stop alignment without position")
    value = "".join(part if kind == "text" else f"[{part}]" for kind, part in segments)
    return value, {"segments": segments, "tab_stops": tabs}


def _rows(content, offset=0, preserve_whitespace=True):
    rows = []
    start = 0
    for end in ROW_END.finditer(content):
        row_start = start
        block = content[row_start:end.start()]
        start = end.end()
        if r"\trowd" not in block:
            continue
        cells = list(CELL.finditer(block))
        control_count = len(CELL_CONTROL.findall(block))
        if not cells or len(cells) != control_count:
            raise ValueError(
                f"Could not parse all cells in a row: {len(cells)}/{control_count}"
            )
        edges = [int(value) for value in CELL_RIGHT.findall(block[:cells[0].start()])]
        if len(edges) != len(cells):
            raise ValueError(
                f"Cell count {len(cells)} does not match boundary count {len(edges)}"
            )
        decoded = [
            _text_with_fields(
                cell.group(1), preserve_whitespace,
                cell.group(0)[:cell.start(1) - cell.start(0)],
            )
            for cell in cells
        ]
        values = [value for value, _ in decoded]
        fields = [field for _, field in decoded]
        definitions = block[:cells[0].start()]
        edge_matches = list(CELL_RIGHT.finditer(definitions))
        borders = []
        definition_start = definitions.rfind(r"\trowd")
        for index, edge_match in enumerate(edge_matches):
            definition = definitions[definition_start:edge_match.start()]
            borders.append(
                _borders(definition, "cell") + _borders(cells[index].group(1), "paragraph")
            )
            definition_start = edge_match.end()
        alignments = []
        for cell in cells:
            prefix = cell.group(0)[:cell.start(1) - cell.start(0)]
            controls = list(ALIGNMENT.finditer(prefix))
            alignments.append(
                ALIGNMENT_NAMES[controls[-1].group(1)] if controls else "left"
            )
        indent_match = INDENT.search(cells[0].group(0))
        indent = int(indent_match.group(1)) if indent_match else 0
        item = {
            "header": bool(re.search(r"\\trhdr(?![a-zA-Z])", block)),
            "edges": edges,
            "values": values,
            "alignments": alignments,
            "borders": borders,
            "first_cell_indent_twips": indent,
            "cell_spans": [
                (offset + row_start + cell.start(1), offset + row_start + cell.end(1))
                for cell in cells
            ],
        }
        item["fields"] = fields
        rows.append(item)
    return rows


def _context_rows(group, preserve_whitespace=True):
    result = []
    for row in _rows(group, preserve_whitespace=preserve_whitespace):
        item = {"values": row["values"], "alignments": row["alignments"], "borders": row["borders"]}
        item["fields"] = row["fields"]
        result.append(item)
    return result


def _empty_paragraph_breaks(fragment, location):
    count = 0
    position = 0
    while position < len(fragment):
        token = CONTEXT_TOKEN.match(fragment, position)
        if (
            not token
            or (token.group(1) and token.group(1) not in CONTEXT_CONTROLS)
            or (token.group(1) == "par" and token.group(2) is not None)
        ):
            raise ValueError(f"Unsupported content {location}")
        if token.group(1) == "par":
            count += 1
        position = token.end()
    return count


def _context_paragraph_breaks(group):
    starts = list(re.finditer(r"\\trowd(?![a-zA-Z])", group))
    ends = list(ROW_END.finditer(group))
    if len(starts) != len(ends) or any(
        start.start() >= end.start() for start, end in zip(starts, ends)
    ):
        raise ValueError("Unsupported header/footer table structure")
    if not starts:
        fragments = [group, ""]
    else:
        fragments = [group[:starts[0].start()]]
        fragments.extend(
            group[end.end():start.start()] for end, start in zip(ends, starts[1:])
        )
        fragments.append(group[ends[-1].end():])
    counts = [
        _empty_paragraph_breaks(fragment, "outside header/footer table rows")
        for fragment in fragments
    ]
    if any(counts[1:-1]):
        raise ValueError("Paragraphs between header/footer table rows are unsupported")
    return [counts[0], counts[-1]]


def extract(source, preserve_whitespace=True):
    if not source.startswith(r"{\rtf"):
        raise ValueError("Not an RTF document")
    if re.search(r"\\(?:headerl|headerr|headerf|footerl|footerr|footerf)\b", source):
        raise ValueError("Distinct first/odd/even header or footer variants are unsupported")
    if re.search(r"\\(?:clmgf|clmrg|clvmgf|clvmrg|nestcell|bin)\b", source):
        raise ValueError("Merged, nested, or binary RTF content is unsupported")
    if re.search(r"\\trbrdr[a-z]+", source):
        raise ValueError("Row-level borders are unsupported")
    if not re.search(r"\\ansicpg1252\b", source):
        raise ValueError("Only Windows-1252 RTF is currently supported")
    color_table = re.search(r"\{\\colortbl\s*;([^;]*);", source)
    if color_table and re.sub(r"\s+", "", color_table.group(1)) != r"\red0\green0\blue0":
        raise ValueError("Only black color table entry 1 is supported for borders")
    if not color_table and re.search(r"\\brdrcf1(?!\d)", source):
        raise ValueError("Border color refers to a missing color table entry")

    bookmarks = list(BOOKMARK.finditer(source))
    if not bookmarks:
        raise ValueError("No SAS ODS table bookmarks found")
    pages = []
    last_bookmark = 0
    for index, bookmark in enumerate(bookmarks):
        preamble = source[last_bookmark:bookmark.start()]
        header_matches = list(re.finditer(r"\{\\header(?=[\\\s])", preamble))
        footer_matches = list(re.finditer(r"\{\\footer(?=[\\\s])", preamble))
        if len(header_matches) != 1 or len(footer_matches) != 1:
            raise ValueError(
                f"Page block {index + 1}: expected one header and footer; "
                f"found {len(header_matches)} and {len(footer_matches)}"
            )
        header = _group(preamble, header_matches[0].start())
        footer = _group(preamble, footer_matches[0].start())
        end = bookmarks[index + 1].start() if index + 1 < len(bookmarks) else len(source)
        body = source[bookmark.end():end]
        next_section = body.find(r"\sect\sectd")
        if next_section >= 0:
            body = body[:next_section]
        rows = _rows(body, bookmark.end(), preserve_whitespace)
        if not rows:
            raise ValueError(f"Page block {index + 1} has no table rows")
        row_ends = list(ROW_END.finditer(body))
        trailing_breaks = (
            _empty_paragraph_breaks(body[row_ends[-1].end():], "after the body table")
            if preserve_whitespace else 0
        )
        pages.append({
            "header": _context_rows(header, preserve_whitespace),
            "footer": _context_rows(footer, preserve_whitespace),
            "header_paragraph_breaks": _context_paragraph_breaks(header) if preserve_whitespace else [0, 0],
            "footer_paragraph_breaks": _context_paragraph_breaks(footer) if preserve_whitespace else [0, 0],
            "body_trailing_paragraph_breaks": trailing_breaks,
            "rows": rows,
        })
        last_bookmark = bookmark.end()
    return pages


def _quote(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def _inline(values):
    return ",".join(_quote(value) if isinstance(value, str) else str(value) for value in values)


def encode(source_name, pages):
    lines = [
        'format: "ReporTOON_v1.1.9"',
        "source: " + _quote(source_name),
        'page_basis: "SAS ODS bookmark and section blocks; actual rendering not verified"',
        'cell_boundary_unit: "twips"',
        'alignment_codes: "l=left,r=right,c=center,j=justify"',
        'alignment_override_indexing: "0-based within each table block; unlisted cells are left-aligned"',
        'special_border_kind: "paragraph_tail_brdrb_drdrs is preserved verbatim after cell text"',
    ]
    lines.append(f"pages[{len(pages)}]:")
    for page_number, page in enumerate(pages, 1):
        lines.append(f"  - page_number: {page_number}")
        for name in ("header", "footer"):
            context = page[name]
            lines.append(f"    {name}[{len(context)}]:")
            for row in context:
                lines.append(
                    f"      - cells[{len(row['values'])}]: " + _inline(row["values"])
                )
                lines.append(
                    f"        cell_alignment_codes[{len(row['alignments'])}]: "
                    + _quote("".join(ALIGNMENT_CODES[a] for a in row["alignments"]))
                )
                borders = [[i] + border for i, cell in enumerate(row["borders"]) for border in cell]
                lines.append(f"        borders[{len(borders)}]: " + _quote(borders))
                fields = [[i, field] for i, field in enumerate(row["fields"]) if field is not None]
                lines.append(f"        fields[{len(fields)}]: " + _quote(fields))
            lines.append(
                f"    {name}_paragraph_breaks_before_after: "
                + _quote(page[name + "_paragraph_breaks"])
            )

        blocks = []
        for row in page["rows"]:
            key = (row["header"], tuple(row["edges"]))
            if not blocks or blocks[-1]["key"] != key:
                blocks.append({"key": key, "rows": []})
            blocks[-1]["rows"].append(row)
        lines.append(
            f"    body_trailing_paragraph_breaks: {page['body_trailing_paragraph_breaks']}"
        )
        lines.append("    omitted_blank_spacer_rows: 0")
        lines.append(f"    blocks[{len(blocks)}]:")
        for block in blocks:
            is_header, edges = block["key"]
            lines.append("      - kind: " + ("header" if is_header else "body"))
            lines.append(f"        cell_right_edges[{len(edges)}]: " + _inline(edges))
            names = ["indent_twips"] + [f"c{i}" for i in range(1, len(edges) + 1)]
            lines.append(
                f"        rows[{len(block['rows'])}]{{{','.join(names)}}}:"
            )
            for row in block["rows"]:
                lines.append(
                    "          " + _inline([row["first_cell_indent_twips"]] + row["values"])
                )
            overrides = [
                (row_index, cell_index, ALIGNMENT_CODES[alignment])
                for row_index, row in enumerate(block["rows"])
                for cell_index, alignment in enumerate(row["alignments"])
                if alignment != "left"
            ]
            lines.append(
                f"        cell_alignment_overrides[{len(overrides)}]"
                "{row_index,cell_index,alignment_code}:"
            )
            for override in overrides:
                lines.append("        - " + _quote(list(override)))
            borders = [
                [row_index, cell_index] + border
                for row_index, row in enumerate(block["rows"])
                for cell_index, cell in enumerate(row["borders"])
                for border in cell
            ]
            lines.append(
                f"        borders[{len(borders)}]"
                "{row_index,cell_index,kind,side,width_twips}:"
            )
            for border in borders:
                lines.append("        - " + _quote(border))
            fields = [
                [row_index, cell_index, field]
                for row_index, row in enumerate(block["rows"])
                for cell_index, field in enumerate(row["fields"])
                if field is not None
            ]
            lines.append(
                f"        fields[{len(fields)}]{{row_index,cell_index,field_data}}:"
            )
            for field in fields:
                lines.append("        - " + _quote(field))
    return "\n".join(lines) + "\n"


def validate_encoded(text, pages):
    declared = re.compile(r"^\s+rows\[(\d+)\]\{([^}]+)\}:$")
    lines = text.splitlines()
    rows = []
    i = 0
    while i < len(lines):
        match = declared.match(lines[i])
        if not match:
            i += 1
            continue
        count = int(match.group(1))
        width = len(match.group(2).split(","))
        i += 1
        for _ in range(count):
            if i >= len(lines) or not lines[i].startswith("          "):
                raise ValueError("TOON row count mismatch")
            line = lines[i].strip()
            parsed = []
            decoder = json.JSONDecoder()
            position = 0
            while position < len(line):
                value, position = decoder.raw_decode(line, position)
                parsed.append(str(value))
                if position < len(line):
                    if line[position] != ",":
                        raise ValueError("Invalid TOON cell delimiter")
                    position += 1
            if len(parsed) != width:
                raise ValueError("TOON row width mismatch")
            rows.append(parsed)
            i += 1
    expected = [
        [str(row["first_cell_indent_twips"])] + row["values"]
        for page in pages
        for row in page["rows"]
    ]
    if rows != expected:
        raise ValueError("Serialized rows do not match extracted RTF rows")
    from toon_to_rtf import decode

    _, decoded = decode(text)
    if len(decoded) != len(pages):
        raise ValueError("TOON page count mismatch")
    for actual, expected_page in zip(decoded, pages):
        for name in ("header", "footer"):
            if actual[name] != expected_page[name]:
                raise ValueError(f"Serialized {name} rows or borders mismatch")
            if actual[name + "_paragraph_breaks"] != expected_page[name + "_paragraph_breaks"]:
                raise ValueError(f"Serialized {name} paragraph breaks mismatch")
        if actual["body_trailing_paragraph_breaks"] != expected_page["body_trailing_paragraph_breaks"]:
            raise ValueError("Serialized body trailing paragraph breaks mismatch")
        actual_rows = [
            (indent, cells, alignments, borders, fields, block["edges"])
            for block in actual["blocks"]
            for (indent, cells, alignments), borders, fields in zip(
                block["rows"], block["borders"], block["fields"]
            )
        ]
        expected_rows = [
            (row["first_cell_indent_twips"], row["values"], row["alignments"],
             row["borders"], row["fields"], row["edges"])
            for row in expected_page["rows"]
        ]
        if actual_rows != expected_rows:
            raise ValueError("Serialized table rows, borders, or fields mismatch")


def convert(input_path, output_path):
    pages = extract(input_path.read_bytes().decode("cp1252"))
    text = encode(input_path.name, pages)
    validate_encoded(text, pages)
    with output_path.open("x", encoding="utf-8", newline="\n") as out:
        out.write(text)
    return len(pages), sum(len(page["rows"]) for page in pages)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="RTF input file or folder")
    parser.add_argument("output", type=Path, help="TOON output file or folder")
    parser.add_argument(
        "--skip-existing", action="store_true", help="Do not overwrite existing outputs"
    )
    args = parser.parse_args()
    if args.input.is_file():
        pages, rows = convert(args.input, args.output)
        print(f"{args.input.name}: {pages} page blocks, {rows} rows")
        return
    if not args.input.is_dir() or not args.output.is_dir():
        parser.error("For batch conversion both input and output must be existing directories")
    candidates = sorted(args.input.glob("*.rtf"))
    lock_files = [path for path in candidates if path.name.startswith("~$")]
    files = [path for path in candidates if not path.name.startswith("~$")]
    if not files:
        parser.error("No RTF files found")
    failures = []
    skipped = 0
    for path in files:
        output = args.output / (path.stem + ".toon")
        if args.skip_existing and output.exists():
            skipped += 1
            print(f"SKIPPED {path.name}: output already exists", flush=True)
            continue
        try:
            pages, rows = convert(path, output)
            print(f"OK {path.name}: {pages} page blocks, {rows} rows", flush=True)
        except (ValueError, OSError, UnicodeError) as exc:
            failures.append((path.name, str(exc)))
            print(f"FAILED {path.name}: {exc}", file=sys.stderr, flush=True)
    print(
        f"Converted {len(files) - len(failures) - skipped}/{len(files)} files; "
        f"skipped {skipped} existing outputs and {len(lock_files)} Word lock files; "
        f"failed {len(failures)}.",
        flush=True,
    )
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
