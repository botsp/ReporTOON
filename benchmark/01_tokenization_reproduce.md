### Reproduce the Token Benchmark
2026-12

First, we reproduce the tokenization-level reduction benchmark, which is a key prerequisite for reducing reasoning-token usage and **this can be rigorously reproduced**.
As of November 2026, only GPT 5.x [tokenizers](https://developers.openai.com/api/docs/tokenizer) had been publicly released, and we use the GPT 5.4 tokenizer here. Although GPT 6.3 Astra are now available, we have not yet adopted them in this work. Future work will evaluate performance with newer models.


Compare complete RTF source text with matching ReporTOON text using the GPT-5.4 tokenizer. No SAS session or API key is required for token counting.

#### 1. Prepare the files

Download the [benchmark RTF reports](https://github.com/botsp/benchmark_rtf/tree/main/rtf_outputs). Combine the files from `tables` and `listings` into one local `rtf` folder: the counter does not search subfolders.

Prepare the matching converted ReporTOON files in a separate `toon` folder. Each pair must have the same filename stem, for example `T001-Demographics.rtf` and `T001-Demographics.toon`. Conversion is a separate prerequisite; the counter does not convert RTF files.

Download [count_gpt54_tokens.py](../converter/count_gpt54_tokens.py) and arrange the working folder as follows:

```text
benchmark/
  count_gpt54_tokens.py
  rtf/
  toon/
```

Preserve the original file bytes and line endings. Keep the two benchmark rounds in separate folders.

#### 2. Install and run

Install Python and the tokenizer dependency:

```text
python -m pip install tiktoken==0.14.0
```

Open a terminal in the working folder and run:

```text
python count_gpt54_tokens.py "rtf" "toon" "token_counts.csv"
```

GPT-5.4 maps to `o200k_base` in this tokenizer version. Counting runs locally; the first use may download the public tokenizer vocabulary.

The script rejects missing or unmatched pairs and existing output CSV files. For another run, choose a new output filename.

#### 3. Read the results

The CSV contains `file`, `rtf_bytes`, `toon_bytes`, `rtf_tokens`, `toon_tokens` and `reduction_percent`. The terminal prints total token counts, aggregate reduction and median per-file reduction.

RTF bytes are decoded as Windows-1252 and TOON bytes as UTF-8, preserving line endings. Each complete file is counted with `encode_ordinary`. This compares source text, not rendered report text, API request overhead or provider-specific file-upload processing.

#### 4. Calculate reductions

For each report:

- Token reduction (%) = `100 × (1 − toon_tokens / rtf_tokens)`
- File-size reduction (%) = `100 × (1 − toon_bytes / rtf_bytes)`

Aggregate reduction uses summed counts: `100 × (1 − Σtoon / Σrtf)`. It is not the average per-file reduction.

For analysis, recompute per-file reductions from integer counts and retain full precision until display. The counter's `reduction_percent` column is rounded to two decimals, and its printed median uses those rounded values.

#### 5. Group and plot

Add a page count to each report. For Benchmark 2, use SAS ODS bookmark/section blocks as an approximate page measure, not Word-rendered pagination.

Calculate density as `rtf_bytes / 1024 / pages` in KiB/page. Sort reports by unrounded density, breaking ties by filename. Split the sorted list at `floor(i × N / 4)` boundaries for `i = 0…4`. For 183 reports, the groups contain 45, 46, 46 and 46 files.

Separately group reports by page count: `1`, `2–5`, `6–20`, `21–100` and `>100`.

For each group, calculate the median token reduction and median file-size reduction. Plot both metrics against density quartiles and page groups. For the density table, report the minimum–maximum density, file count and median token reduction. Round density ranges to two decimals and plotted percentages to one decimal.

These calculations and plots are separate from the token counter.

#### 6. Check Benchmark 2

For the published 183-report input set:

| Metric | Expected result |
| --- | ---: |
| RTF tokens | 219,225,650 |
| TOON tokens | 49,174,857 |
| Aggregate token reduction | 77.57% |
| Median per-file token reduction | 63.19% |
| Aggregate file-size reduction | 65.20% |
| Median per-file file-size reduction | 45.34% |

Exact reproduction requires the same RTF bytes, converter version (ReporTOON 1.1.9), converted TOON files and tokenizer version. Newly generated RTF files may differ because of timestamps or other run metadata.

Report Benchmark 1 and Benchmark 2 separately; do not pool their results.
