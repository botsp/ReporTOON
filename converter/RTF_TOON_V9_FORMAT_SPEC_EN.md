# ReporTOON 1.1.9: SAS ODS RTF Format Specification

## 1. Purpose

`ReporTOON_v1.1.9` is a project-specific structured text format for SAS ODS RTF tables and listings. It uses a TOON-inspired hierarchy, array counts, and tabular rows to represent report content and selected layout information. The text is intended for LLM input and can also be read by the inspection RTF generator.

The format is not an RTF specification, an RTF parsing algorithm, or a CSS/XSL stylesheet. It combines a **TOON-inspired representation with a report data model and field rules defined by this project**. As with JSON or YAML, the syntax used to represent data and the data model itself are different layers.

Some strings, arrays, and objects use JSON syntax. Compatibility with standard TOON encoders and decoders has not been established. The format is therefore described as **project-specific and TOON-inspired**, rather than as fully conformant TOON. See the [TOON Specification](https://github.com/toon-format/spec/blob/main/SPEC.md).

This document describes the current ReporTOON 1.1.9 implementation. It is a working format description, not a published general-purpose standard. See the implementations for [RTF extraction and encoding](./rtf_to_toon.py) and [ReporTOON decoding and inspection RTF generation](./toon_to_rtf.py).

## 2. Design Goals and Scope

1. **Organize the report by block.** Each page block stores its own header, footer, and body. Titles and footnotes do not need to be shared across blocks.
2. **Preserve table relationships.** Rows, columns, and cell boundaries record text and its position instead of flattening the report into plain text.
3. **Record selected layout details.** These include blank rows, alignment, first-cell indentation, supported top and bottom borders, and certain empty paragraphs.
4. **Preserve context around dynamic fields.** Cells containing page fields record their text, fields, and supported tab stops separately.
5. **Support human review.** The inspection RTF is generated from TOON alone, without using the original RTF as a template. It is for comparison and is not a byte-for-byte restoration.

The format does not guarantee complete preservation of clinical information, all RTF formatting, or physical pagination. The generator approximates header and footer cell widths. Page blocks are based on SAS ODS bookmarks and sections and may not correspond to physical pages in Word. See Section 10 for input and validation limitations.

## 3. Overall Structure

The tree below lists the fields in their serialization order. It is a structural overview, not TOON syntax; Section 4 contains a complete readable example.

```text
document
├── format
├── source
├── page_basis
├── cell_boundary_unit
├── alignment_codes
├── alignment_override_indexing
├── special_border_kind
└── pages[N]
    └── page block (repeated N times)
        ├── page_number
        ├── header[H]
        │   └── header row (repeated H times)
        │       ├── cells[K]
        │       ├── cell_alignment_codes[K]
        │       ├── borders[M]
        │       └── fields[F]
        ├── header_paragraph_breaks_before_after
        ├── footer[T]
        │   └── footer row (repeated T times)
        │       ├── cells[K]
        │       ├── cell_alignment_codes[K]
        │       ├── borders[M]
        │       └── fields[F]
        ├── footer_paragraph_breaks_before_after
        ├── body_trailing_paragraph_breaks
        ├── omitted_blank_spacer_rows
        └── blocks[B]
            └── table block (repeated B times)
                ├── kind
                ├── cell_right_edges[K]
                ├── rows[R]{indent_twips,c1,...,cK}
                ├── cell_alignment_overrides[A]
                ├── borders[M]
                └── fields[F]
```

In the tree, `N`, `H`, `T`, `K`, `M`, `F`, `B`, `R`, and `A` stand for counts; they are replaced by actual numbers in a TOON file. The `c1,...,cK` notation is illustrative: actual row declarations list every field name.

`header` and `footer` describe the report header and footer. A body block with `kind: header` contains table header rows; it is not the report header. Footnotes represented as body table rows are stored in the relevant `blocks` and do not necessarily appear in `footer`.

## 4. Complete Fictional Example

The following is a **complete example accepted by the current reader**. All names and values are fictional. The example is converted ReporTOON text, not the original RTF.

```text
format: "ReporTOON_v1.1.9"
source: "example_table.rtf"
page_basis: "SAS ODS bookmark and section blocks; actual rendering not verified"
cell_boundary_unit: "twips"
alignment_codes: "l=left,r=right,c=center,j=justify"
alignment_override_indexing: "0-based within each table block; unlisted cells are left-aligned"
special_border_kind: "paragraph_tail_brdrb_drdrs is preserved verbatim after cell text"
pages[1]:
  - page_number: 1
    header[1]:
      - cells[1]: "Example report"
        cell_alignment_codes[1]: "c"
        borders[0]: []
        fields[0]: []
    header_paragraph_breaks_before_after: [0,0]
    footer[1]:
      - cells[1]: "Program: example.sas\tPage [PAGE] of [NUMPAGES]"
        cell_alignment_codes[1]: "l"
        borders[0]: []
        fields[1]: [[0,{"segments":[["text","Program: example.sas\tPage "],["field","PAGE"],["text"," of "],["field","NUMPAGES"]],"tab_stops":[["right",13680]]}]]
    footer_paragraph_breaks_before_after: [0,0]
    body_trailing_paragraph_breaks: 0
    omitted_blank_spacer_rows: 0
    blocks[2]:
      - kind: header
        cell_right_edges[2]: 3000,6000
        rows[1]{indent_twips,c1,c2}:
          0,"Age group","Group A\n(N=30)"
        cell_alignment_overrides[1]{row_index,cell_index,alignment_code}:
        - [0,1,"c"]
        borders[2]{row_index,cell_index,kind,side,width_twips}:
        - [0,0,"cell","b",10]
        - [0,1,"cell","b",10]
        fields[0]{row_index,cell_index,field_data}:
      - kind: body
        cell_right_edges[2]: 3000,6000
        rows[3]{indent_twips,c1,c2}:
          288,"<50 years","12 (40.0)"
          288,">=50 years","18 (60.0)"
          0,"",""
        cell_alignment_overrides[0]{row_index,cell_index,alignment_code}:
        borders[0]{row_index,cell_index,kind,side,width_twips}:
        fields[0]{row_index,cell_index,field_data}:
```

For example, `rows[3]{indent_twips,c1,c2}` declares three rows in the block. Each row has an indentation value and two text cells. The final row contains two empty cells and is retained even though it has no text.

## 5. Document Metadata

| Field | Meaning |
|---|---|
| `format` | Fixed release identifier `ReporTOON_v1.1.9`, used to select the corresponding reading rules. |
| `source` | Source filename; it identifies the source but is not an embedded source file or restoration template. |
| `page_basis` | States that page blocks are based on SAS ODS bookmarks and sections; physical pagination is not verified. |
| `cell_boundary_unit` | Unit for cell right boundaries: `twips`; 1 point = 20 twips. |
| `alignment_codes` | Alignment mapping: `l` left, `r` right, `c` center, `j` justify. |
| `alignment_override_indexing` | Body alignment overrides use zero-based row and cell indexes within each block; unlisted cells default to left alignment. |
| `special_border_kind` | Describes the recorded special trailing border control `paragraph_tail_brdrb_drdrs`. |
| `pages[N]` | Declares the number of page blocks; `page_number` starts at 1 and increases sequentially. |

The output uses UTF-8. Text values use JSON string escaping: for example, `\n` represents a line break within a cell, `\t` a tab, and `\"` a quotation mark. An empty string `""`, an ordinary space, and a nonbreaking space are distinct values. Leading and trailing whitespace is recorded in header, footer, and body cells.

## 6. Headers, Footers, and Paragraphs

In `header[N]` and `footer[N]`, `N` is the number of table rows, not the number of physical pages. Each row contains:

| Field | Meaning |
|---|---|
| `cells[K]` | The K text values in the row, in cell order. |
| `cell_alignment_codes[K]` | A K-character code string; for example, `"lcr"` means left, center, and right. |
| `borders[M]` | A JSON array of M border entries, each `[cell_index,kind,side,width_twips]`. |
| `fields[M]` | A JSON array of M dynamic-field cell entries, each `[cell_index,field_data]`. |

Header and footer cell indexes start at 0. Empty border and field arrays must still be written as `[]`. `header_paragraph_breaks_before_after` and `footer_paragraph_breaks_before_after` are pairs of nonnegative integers, `[before,after]`, representing empty paragraph counts before and after each table.

`body_trailing_paragraph_breaks` records empty paragraphs after the body table. Blank rows are preserved, so `omitted_blank_spacer_rows` must be `0`.

## 7. Body Table Blocks

The converter preserves source row order and groups adjacent rows with the same **header/body marker and cell right boundaries** into a block. A change in the marker or boundaries starts a new block. Each block contains:

| Field | Meaning |
|---|---|
| `kind` | `header` for table header rows; `body` for other table rows. |
| `cell_right_edges[K]` | K increasing cell right boundaries in twips. The current reader requires the first value to be positive and subsequent values to increase strictly. |
| `rows[R]{indent_twips,c1,...,cK}` | R rows; each row records the first cell's indentation followed by K cell text values. |
| `cell_alignment_overrides[A]` | A entries of `[row_index,cell_index,alignment_code]`; unlisted cells default to left alignment. |
| `borders[B]` | B entries of `[row_index,cell_index,kind,side,width_twips]`. |
| `fields[F]` | F entries of `[row_index,cell_index,field_data]`. |

`indent_twips` is the indentation of the **first cell in each row**, not a separate indentation value for every cell. Row and cell indexes in metadata start at 0 within the current block. The column field names `c1`, `c2`, and so on are numbered from 1.

## 8. Borders and Dynamic Fields

### 8.1 Borders

`kind` can be `cell`, `paragraph`, or the special value `paragraph_tail_brdrb_drdrs`. `side` is `t` for top or `b` for bottom. An ordinary border width is a positive integer in twips, or `null` when no width was recorded. Current RTF extraction supports a limited set of black solid top and bottom borders. The only supported special control sequence after cell text is `\brdrb\drdrs`; its original control sequence is recorded without assigning it a visual meaning.

### 8.2 Dynamic Page Fields

A supported `field_data` object contains:

```json
{"segments":[["text","Page "],["field","PAGE"],["text"," of "],["field","NUMPAGES"]],"tab_stops":[]}
```

- `segments` records `text` and `field` in their original order. The currently supported field names are `PAGE` and `NUMPAGES`.
- The readable cell value represents fields as `[PAGE]` or `[NUMPAGES]`. It must match the concatenation of the text segments and field markers. **Identify a dynamic field from the `fields` metadata, not merely from `[PAGE]` appearing in ordinary text.**
- Each `tab_stops` item is `[alignment,position]`: alignment is `left`, `center`, or `right`, and position is a positive integer in twips. Positions must increase strictly. The current implementation records these tab stops only for cells containing fields.
- The inspection RTF generator creates the fields again; original cached field results and all field formatting are not preserved. The page numbers displayed by Word or another renderer depend on actual pagination and field updates.

## 9. Reading and Validation Rules

The current reader processes a fixed field order, indentation, and line structure. It is not a general YAML, JSON, or TOON parser. Counts in square brackets are used to check the corresponding row or array lengths. The number of table columns must agree with the boundaries and cell values; page blocks must be numbered sequentially; indexes must be in range; and the same type of metadata must not be specified twice for the same cell. Border, alignment, and dynamic-field data must also satisfy the applicable type and value constraints. Empty metadata collections still require their declaration lines.

The implementation rejects some explicitly unsupported inputs and outputs that do not meet its reading rules. However, **successful conversion or an internal round-trip check does not mean every unsupported source element was detected**. Internal checks share parsing logic and may share the same omissions. The output should also be reviewed against the original report using an independent comparison.

## 10. Current Input and Reconstruction Limitations

- The converter targets a limited Windows-1252 SAS ODS RTF structure. It uses bookmarks, sections, and regular headers and footers to extract report blocks.
- Merged cells, nested tables, binary content, row-level borders, and distinct first-page or odd/even headers and footers are explicitly rejected. Unsupported dynamic-field structures, some borders, and certain content outside tables also produce errors.
- The format does not promise to preserve all fonts, colors, inline formatting, header/footer cell widths, margins, field formatting, or physical pagination. Tab stops in cells without fields are not supported.
- A page block number is not a Word-verified physical page number. Inspection RTF display can vary with software, fonts, and pagination.
- Word Compare results depend on the comparison settings. If formatting or field comparison is disabled, the result does not establish that those items are identical. Results from a sample also do not establish lossless conversion for all RTF files.

## 11. Generation and Inspection

```cmd
python rtf_to_toon.py "input.rtf" "output.toon"
python toon_to_rtf.py "output.toon" "check.rtf"
```

These commands use the current ReporTOON format and do not overwrite existing outputs. The inspection RTF is generated from the ReporTOON file alone. The report user should compare it with the original RTF as needed.

## 12. Short Description for a Paper

> We defined ReporTOON, a project-specific, TOON-inspired format for SAS ODS RTF reports. Each report is represented as a sequence of page blocks containing headers, footers, table rows, and selected layout metadata. The format also records supported dynamic page fields and their surrounding text. An inspection RTF can be generated from the representation without using the original report as a template.

This description focuses on the format. The tokenizer benchmark, Word Compare sample, and limitations should be described separately in the paper's methods and results.
