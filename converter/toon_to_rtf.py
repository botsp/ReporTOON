"""Generate a human-checkable RTF from ReporTOON 1.1.9.

This converter accepts the exact ReporTOON format produced by rtf_to_toon.py.
It never uses an original RTF or a formatting template.
"""

import argparse
import json
import re
from pathlib import Path


ALIGNMENT_NAMES = {"l": "left", "r": "right", "c": "center", "j": "justify"}


class Reader:
    def __init__(self, text):
        self.lines = text.splitlines()
        self.index = 0

    def take(self, pattern):
        if self.index >= len(self.lines):
            raise ValueError(f"Unexpected end of TOON; expected {pattern}")
        line = self.lines[self.index]
        self.index += 1
        match = re.fullmatch(pattern, line)
        if not match:
            raise ValueError(f"Unexpected TOON syntax on line {self.index}: {line[:120]}")
        return match

    def values(self, payload, count, value_type):
        values = []
        decoder = json.JSONDecoder()
        position = 0
        while position < len(payload):
            value, position = decoder.raw_decode(payload, position)
            if type(value) is not value_type:
                raise ValueError(f"Invalid value type on line {self.index}")
            values.append(value)
            if position < len(payload):
                if payload[position] != ",":
                    raise ValueError(f"Invalid value separator on line {self.index}")
                position += 1
                if position == len(payload):
                    raise ValueError(f"Trailing delimiter on line {self.index}")
        if len(values) != count:
            raise ValueError(f"Declared count mismatch on line {self.index}")
        return values


def decode(text):
    reader = Reader(text)
    reader.take(r'format: "ReporTOON_v1\.1\.9"')
    source = json.loads(reader.take(r"source: (\".*\")").group(1))
    reader.take(r'page_basis: "SAS ODS bookmark and section blocks; actual rendering not verified"')
    reader.take(r'cell_boundary_unit: "twips"')
    reader.take(r'alignment_codes: "l=left,r=right,c=center,j=justify"')
    reader.take(
        r'alignment_override_indexing: "0-based within each table block; unlisted cells are left-aligned"'
    )
    reader.take(
        r'special_border_kind: "paragraph_tail_brdrb_drdrs is preserved verbatim after cell text"'
    )
    page_count = int(reader.take(r"pages\[(\d+)\]:").group(1))
    pages = []
    for number in range(1, page_count + 1):
        actual = int(reader.take(r"  - page_number: (\d+)").group(1))
        if actual != number:
            raise ValueError("Unexpected page block number")
        page = {}
        for name in ("header", "footer"):
            count = int(reader.take(rf"    {name}\[(\d+)\]:").group(1))
            context = []
            for _ in range(count):
                match = reader.take(r"      - cells\[(\d+)\]: (.*)")
                cell_count = int(match.group(1))
                cells = reader.values(match.group(2), cell_count, str)
                alignment_match = reader.take(
                    r"        cell_alignment_codes\[(\d+)\]: (.*)"
                )
                try:
                    codes = json.loads(alignment_match.group(2))
                except json.JSONDecodeError as exc:
                    raise ValueError("Invalid header/footer cell alignment codes") from exc
                alignments = _decode_alignment_codes(codes, cell_count)
                if int(alignment_match.group(1)) != cell_count:
                    raise ValueError("Header/footer cell alignment count mismatch")
                _validate_alignments(alignments, cell_count)
                borders = [[] for _ in cells]
                border_match = reader.take(r"        borders\[(\d+)\]: (.*)")
                try:
                    entries = json.loads(border_match.group(2))
                except json.JSONDecodeError as exc:
                    raise ValueError("Invalid context borders") from exc
                if not isinstance(entries, list) or len(entries) != int(border_match.group(1)):
                    raise ValueError("Context border count mismatch")
                for entry in entries:
                    _add_border(borders, entry)
                item = {"values": cells, "alignments": alignments, "borders": borders}
                match = reader.take(r"        fields\[(\d+)\]: (.*)")
                entries = json.loads(match.group(2))
                if not isinstance(entries, list) or len(entries) != int(match.group(1)):
                    raise ValueError("Context field count mismatch")
                fields = [None] * cell_count
                for entry in entries:
                    if (not isinstance(entry, list) or len(entry) != 2
                            or type(entry[0]) is not int or not 0 <= entry[0] < cell_count
                            or fields[entry[0]] is not None):
                        raise ValueError("Invalid context field index")
                    _validate_field_data(entry[1], cells[entry[0]])
                    fields[entry[0]] = entry[1]
                item["fields"] = fields
                context.append(item)
            page[name] = context
            match = reader.take(rf"    {name}_paragraph_breaks_before_after: (.*)")
            try:
                breaks = json.loads(match.group(1))
            except json.JSONDecodeError as exc:
                raise ValueError("Invalid header/footer paragraph breaks") from exc
            if (not isinstance(breaks, list) or len(breaks) != 2
                    or any(type(count) is not int or count < 0 for count in breaks)):
                raise ValueError("Invalid header/footer paragraph breaks")
            page[name + "_paragraph_breaks"] = breaks
        page["body_trailing_paragraph_breaks"] = int(
            reader.take(r"    body_trailing_paragraph_breaks: (\d+)").group(1)
        )
        page["omitted_blank_spacer_rows"] = int(
            reader.take(r"    omitted_blank_spacer_rows: (\d+)").group(1)
        )
        if page["omitted_blank_spacer_rows"]:
            raise ValueError("ReporTOON must preserve all blank spacer rows")
        block_count = int(reader.take(r"    blocks\[(\d+)\]:").group(1))
        blocks = []
        for _ in range(block_count):
            kind = reader.take(r"      - kind: (header|body)").group(1)
            edge_match = reader.take(r"        cell_right_edges\[(\d+)\]: (.*)")
            edge_count = int(edge_match.group(1))
            edges = reader.values(edge_match.group(2), edge_count, int)
            if not edges or edges[0] <= 0 or any(a >= b for a, b in zip(edges, edges[1:])):
                raise ValueError("Invalid column boundaries")
            row_match = reader.take(r"        rows\[(\d+)\]\{([^}]*)\}:")
            names = ["indent_twips"] + [f"c{i}" for i in range(1, edge_count + 1)]
            if row_match.group(2).split(",") != names:
                raise ValueError("Invalid table row field names")
            rows = []
            for _ in range(int(row_match.group(1))):
                line = reader.take(r"          (.*)").group(1)
                decoder = json.JSONDecoder()
                indent, end = decoder.raw_decode(line)
                if type(indent) is not int or end >= len(line) or line[end] != ",":
                    raise ValueError("Invalid row indentation")
                cells = reader.values(line[end + 1:], edge_count, str)
                rows.append((indent, cells, ["left"] * edge_count))
            alignment_match = reader.take(
                r"        cell_alignment_overrides\[(\d+)\]"
                r"\{row_index,cell_index,alignment_code\}:"
            )
            override_count = int(alignment_match.group(1))
            seen = set()
            for _ in range(override_count):
                alignment_line = reader.take(r"        - (.*)").group(1)
                try:
                    override = json.loads(alignment_line)
                except json.JSONDecodeError as exc:
                    raise ValueError("Invalid table cell alignment override") from exc
                if (
                    not isinstance(override, list)
                    or len(override) != 3
                    or type(override[0]) is not int
                    or type(override[1]) is not int
                    or not isinstance(override[2], str)
                ):
                    raise ValueError("Invalid table cell alignment override")
                row_index, cell_index, code = override
                if (
                    not 0 <= row_index < len(rows)
                    or not 0 <= cell_index < edge_count
                    or (row_index, cell_index) in seen
                ):
                    raise ValueError("Table cell alignment override index is invalid")
                if code not in ALIGNMENT_NAMES:
                    raise ValueError("Invalid table cell alignment code")
                seen.add((row_index, cell_index))
                rows[row_index][2][cell_index] = ALIGNMENT_NAMES[code]
            row_borders = [[[] for _ in range(edge_count)] for _ in rows]
            border_match = reader.take(
                r"        borders\[(\d+)\]\{row_index,cell_index,kind,side,width_twips\}:"
            )
            for _ in range(int(border_match.group(1))):
                line = reader.take(r"        - (.*)").group(1)
                try:
                    entry = json.loads(line)
                except json.JSONDecodeError as exc:
                    raise ValueError("Invalid table border") from exc
                if (not isinstance(entry, list) or len(entry) != 5
                        or type(entry[0]) is not int or not 0 <= entry[0] < len(rows)):
                    raise ValueError("Invalid table border row index")
                _add_border(row_borders[entry[0]], entry[1:])
            block = {"kind": kind, "edges": edges, "rows": rows, "borders": row_borders}
            match = reader.take(r"        fields\[(\d+)\]\{row_index,cell_index,field_data\}:")
            fields = [[None] * edge_count for _ in rows]
            for _ in range(int(match.group(1))):
                entry = json.loads(reader.take(r"        - (.*)").group(1))
                if (not isinstance(entry, list) or len(entry) != 3
                        or type(entry[0]) is not int or not 0 <= entry[0] < len(rows)
                        or type(entry[1]) is not int or not 0 <= entry[1] < edge_count
                        or fields[entry[0]][entry[1]] is not None):
                    raise ValueError("Invalid table field index")
                _validate_field_data(entry[2], rows[entry[0]][1][entry[1]])
                fields[entry[0]][entry[1]] = entry[2]
            block["fields"] = fields
            blocks.append(block)
        page["blocks"] = blocks
        pages.append(page)
    if reader.index != len(reader.lines):
        raise ValueError(f"Unexpected content after page blocks on line {reader.index + 1}")
    return source, pages


def _validate_field_data(data, value):
    if not isinstance(data, dict) or set(data) != {"segments", "tab_stops"}:
        raise ValueError("Invalid field data")
    segments, tabs = data["segments"], data["tab_stops"]
    if not isinstance(segments, list) or not segments:
        raise ValueError("Invalid field segments")
    for segment in segments:
        if (not isinstance(segment, list) or len(segment) != 2
                or segment[0] not in ("text", "field") or not isinstance(segment[1], str)
                or (segment[0] == "field" and segment[1] not in ("PAGE", "NUMPAGES"))):
            raise ValueError("Invalid field segment")
    if not any(segment[0] == "field" for segment in segments):
        raise ValueError("Field data must contain a field")
    if "".join(part if kind == "text" else f"[{part}]" for kind, part in segments) != value:
        raise ValueError("Field segments do not match cell value")
    if not isinstance(tabs, list):
        raise ValueError("Invalid tab stops")
    previous = 0
    for tab in tabs:
        if (not isinstance(tab, list) or len(tab) != 2
                or tab[0] not in ("left", "right", "center")
                or type(tab[1]) is not int or tab[1] <= previous):
            raise ValueError("Invalid tab stop")
        previous = tab[1]


def _add_border(cells, entry):
    if (
        not isinstance(entry, list) or len(entry) != 4
        or type(entry[0]) is not int or not 0 <= entry[0] < len(cells)
        or entry[1] not in ("cell", "paragraph", "paragraph_tail_brdrb_drdrs")
        or entry[2] not in ("t", "b")
        or (entry[3] is not None and (type(entry[3]) is not int or entry[3] <= 0))
    ):
        raise ValueError("Invalid border data")
    cell_index, kind, side, width = entry
    if kind == "paragraph_tail_brdrb_drdrs" and (side != "b" or width is not None):
        raise ValueError("Invalid trailing paragraph border")
    if any(b[0] == kind and b[1] == side for b in cells[cell_index]):
        raise ValueError("Duplicate border")
    cells[cell_index].append([kind, side, width])


def _validate_alignments(alignments, count):
    allowed = {"left", "right", "center", "justify"}
    if (
        not isinstance(alignments, list)
        or len(alignments) != count
        or any(alignment not in allowed for alignment in alignments)
    ):
        raise ValueError("Invalid cell alignment values")


def _decode_alignment_codes(codes, count):
    if not isinstance(codes, str) or len(codes) != count:
        raise ValueError("Cell alignment code count mismatch")
    try:
        alignments = [ALIGNMENT_NAMES[code] for code in codes]
    except KeyError as exc:
        raise ValueError("Invalid cell alignment code") from exc
    _validate_alignments(alignments, count)
    return alignments


def rtf_text(text):
    result = []
    for char in text:
        code = ord(char)
        if char in r"\{}":
            result.append("\\" + char)
        elif char == "\n":
            result.append(r"\line ")
        elif char == "\t":
            result.append(r"\tab ")
        elif char == "\r" or code < 32:
            raise ValueError("Unsupported control character in TOON content")
        elif code < 128:
            result.append(char)
        elif code <= 0xFFFF and not 0xD800 <= code <= 0xDFFF:
            result.append(f"\\u{code if code < 0x8000 else code - 0x10000}?")
        elif code > 0xFFFF:
            value = code - 0x10000
            result.append(f"\\u{0xD800 + (value >> 10) - 0x10000}?")
            result.append(f"\\u{0xDC00 + (value & 1023) - 0x10000}?")
        else:
            raise ValueError("Unpaired surrogate in TOON content")
    return "".join(result)


def _row(cells, edges, indent=0, header=False, page_fields=False, alignments=None, borders=None,
         fields=None):
    alignments = alignments or ["left"] * len(cells)
    _validate_alignments(alignments, len(cells))
    alignment_controls = {
        "left": r"\ql",
        "right": r"\qr",
        "center": r"\qc",
        "justify": r"\qj",
    }
    prefix = r"\trowd\trgaph0" + (r"\trhdr" if header else "")
    if borders is None:
        borders = [[] for _ in cells]
    if len(borders) != len(cells):
        raise ValueError("Border count does not match cells")
    if fields is not None and len(fields) != len(cells):
        raise ValueError("Field count does not match cells")
    def border_rtf(border):
        kind, side, width = border
        return (
            ("\\" + ("clbrdr" if kind == "cell" else "brdr") + side)
            + r"\brdrs" + (r"\brdrw" + str(width) if width is not None else "")
            + (r"\brdrcf1" if kind == "cell" else "")
        )
    definitions = "".join(
        "".join(border_rtf(b) for b in cell_borders if b[0] == "cell")
        + r"\cellx" + str(edge)
        for edge, cell_borders in zip(edges, borders)
    )
    rendered = []
    for index, cell in enumerate(cells):
        left_indent = r"\li" + str(indent) + " " if index == 0 and indent else ""
        paragraph_borders = "".join(
            border_rtf(b) for b in borders[index] if b[0] == "paragraph"
        )
        field_data = fields[index] if fields is not None else None
        if field_data is not None:
            _validate_field_data(field_data, cell)
            tab_controls = {"left": "", "right": r"\tqr", "center": r"\tqc"}
            content = "".join(
                tab_controls[align] + r"\tx" + str(position) + " "
                for align, position in field_data["tab_stops"]
            )
            for kind, value in field_data["segments"]:
                if kind == "text":
                    content += rtf_text(value)
                else:
                    content += r"{\field{\*\fldinst " + value + r"}{\fldrslt 1}}"
        elif fields is None and page_fields and cell == "[dynamic page field]":
            content = (
                r"Page {\field{\*\fldinst PAGE}{\fldrslt 1}}"
                r" of {\field{\*\fldinst NUMPAGES}{\fldrslt 1}}"
            )
        else:
            content = rtf_text(cell)
        rendered.append(
            r"\pard\plain\intbl" + alignment_controls[alignments[index]] + r"\f0\fs16\cf1{"
            + paragraph_borders + (" " if paragraph_borders and not left_indent else "")
            + left_indent + content
            + "".join(
                r"\brdrb\drdrs" for b in borders[index]
                if b[0] == "paragraph_tail_brdrb_drdrs"
            )
            + r"\cell}"
        )
    return prefix + definitions + "\n" + "\n".join(rendered) + "\n" + r"{\row}" + "\n"


def _context(rows):
    output = []
    for row in rows:
        if isinstance(row, dict):
            cells = row["values"]
            alignments = row["alignments"]
            borders = row.get("borders")
            fields = row.get("fields")
        else:
            cells = row
            alignments = ["left"] * len(cells)
            borders = None
            fields = None
        if not cells:
            raise ValueError("Empty header or footer row is unsupported")
        edges = [round(13680 * (i + 1) / len(cells)) for i in range(len(cells))]
        output.append(_row(cells, edges, page_fields=True, alignments=alignments,
                           borders=borders, fields=fields))
    return "".join(output)


def generate(pages):
    result = [
        r"{\rtf1\ansi\ansicpg1252\uc1",
        r"{\fonttbl{\f0\fmodern Courier New;}}",
        r"{\colortbl;\red0\green0\blue0;}",
        r"\paperw15840\paperh12240\landscape\margl1080\margr1080\margt720\margb720",
        "\n",
    ]
    for number, page in enumerate(pages):
        if number:
            if "body_trailing_paragraph_breaks" not in pages[number - 1]:
                result.append("\\pard\\plain\\par\n")
            result.append("\\sect\n")
        result.append(
            r"\sectd\sbkpage\pgwsxn15840\pghsxn12240\lndscpsxn"
            r"\marglsxn1080\margrsxn1080\margtsxn1080\margbsxn1080"
            r"\headery360\footery360"
            "\n"
        )
        for name in ("header", "footer"):
            breaks = page.get(name + "_paragraph_breaks")
            if breaks is None:
                before, after = "", "\\pard\\par"
            else:
                before = "\\pard\\plain\\par\n" * breaks[0]
                after = "\\pard" + "\\par\\pard" * breaks[1]
            result.append("{\\" + name + "\n" + before + _context(page[name]) + after + "}\n")
        for block in page["blocks"]:
            fields_by_row = block.get("fields", [None] * len(block["rows"]))
            for (indent, cells, alignments), borders, fields in zip(
                block["rows"], block["borders"], fields_by_row
            ):
                result.append(
                    _row(
                        cells, block["edges"], indent, block["kind"] == "header",
                        alignments=alignments, borders=borders, fields=fields,
                    )
                )
        if "body_trailing_paragraph_breaks" in page:
            result.append(
                "\\pard\\plain" + "\\par" * page["body_trailing_paragraph_breaks"] + "\n"
            )
    result.append("}\n")
    return "".join(result).encode("ascii")


def convert(input_path, output_path):
    source, pages = decode(input_path.read_text(encoding="utf-8"))
    content = generate(pages)
    with output_path.open("xb") as target:
        target.write(content)
    return source, len(pages)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="TOON file")
    parser.add_argument("output", type=Path, help="New RTF file (never overwritten)")
    args = parser.parse_args()
    source, pages = convert(args.input, args.output)
    print(f"Generated {args.output.name} from TOON only ({pages} page blocks).")


if __name__ == "__main__":
    main()
