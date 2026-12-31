# RTF vs ReporTOON Reasoning Benchmark: Framework and Prompts

## 1. Introduction

### 1.1 Purpose

This guide describes a **transferable benchmark methodology**(But exact reproducibility cannot be guaranteed, as even the same model may produce different results across calls.): use your own reports, questions, and model to compare answer quality and actual model token usage when reading original RTF versus its corresponding ReporTOON representation.

It does not ask others to reproduce a particular experiment, dataset, model, or result. Researchers may select different reports, numbers of questions, and models. The essential requirements are to define and record the protocol in advance and to run both formats for the same question under comparable conditions.

The central question is:

> For the same report and the same question, how do answer quality and model token usage differ between RTF and ReporTOON when the available information and model configuration are equivalent?

Here, **ReporTOON** means a structured text representation converted from a report. This guide does not depend on a particular converter, but a new experiment must record the converter and its version and verify that the conversion retains the information needed to answer the questions.

### 1.2 Scope and limitations

The method compares performance under the **selected data, questions, model, and reading workflow**; results do not automatically generalize to every report, model, or application. Lower token usage does not establish equal answer quality and does not directly imply lower cost. A conversion that runs successfully, or a correct model answer, does not by itself prove a completely lossless conversion.

For end-to-end application cost, separately account for relevant conversion, retrieval, caching, retries, and orchestration. The core metrics here are **actual usage reported for the evaluated model calls**, with failed attempts recorded separately.

---

## 2. Framework

```text
Select reports → Convert to and verify ReporTOON → Design questions and references
               → Freeze questions, read scopes, and scoring criteria
               → Run a separate RTF and ReporTOON session for each question
               → Record actual reads, answers, and per-call usage
               → Score each answer → Calculate and report paired results
```

### 2.1 Unit of comparison: one report × one question

A **case** is an independent question about one report. Run each case twice:

| Condition | Material supplied to the model | Session |
|---|---|---|
| RTF | The specified scope of the original report | Fresh session A |
| ReporTOON | The corresponding conversion and equivalent scope | Fresh session B |

These runs form a pair. The question text is identical in both runs, as is the common instruction apart from the file path and corresponding read range. Do not pass an answer between sessions or put the reference answer in an evaluated session.

For example, `N` reports with `K` questions each produce `N × K` planned pairs and `2 × N × K` format tasks. **The cost of one format task is the sum of all actual model calls within that task**; a model may be called more than once.

Multiple questions about one report share the same source and should not be described as the same number of independent reports.

### 2.2 Data selection and conversion

1. Define the report source, sample size, and inclusion/exclusion criteria in advance, such as coverage of report types, page counts, and sizes. Record whether sampling is random or purposive.
2. To study longer reports, stratify beforehand by file size or an **estimate** of local tokens. The plot's x-axis is actual model usage and cannot be known precisely in advance. Do not select samples based on expected reduction, model answers, or observed results.
3. Generate a corresponding ReporTOON file for each RTF while preserving the original. Record the converter, version, parameters, and hashes of both files.
4. Verify semantic correspondence of question-relevant titles, headings, data, footnotes, and scope. Rendered physical pages, RTF sections, and converted page blocks may not map one-to-one; verify them or explicitly mark uncertainty.
5. Confirm that use of the data and model is authorized. Reports, logs, and answers can contain sensitive information; do not upload them to external services without authorization. Anonymize before publication.

### 2.3 Question design

Design independent questions for each report. They may cover:

- **Structural understanding:** report type, title, analysis population, headings, or heading changes across pages; distinguish row labels and identifiers from data fields.
- **Accurate extraction or calculation:** specify a row, column, and unit that actually exist, and preserve displayed precision. When calculations are required, distinguish reported values from calculated values.
- **Footnotes and limitations:** use existing notes to explain question-relevant table content, counting rules, or missing information without inferring meanings the report does not supply.

Questions should serve report understanding, not inflate the read or seek a particular reduction. When a note does not address a category, “not addressed” is an **information boundary**, not automatically a defect in the note, table, or upstream shell. Do not force irrelevant missing-value categories onto every report.

Example question types below are templates only; adapt them to the actual report before running:

```text
Across the supplied report, identify the report type, title and analysis
population if stated. Review the displayed column headings on every page,
and report whether they change between pages, identifying any differences
and their locations. Distinguish row-label or identifier fields from data
fields. If page boundaries, headings, or population cannot be determined,
say so rather than infer them. Do not disclose participant identifiers,
demographics, dates, or individual listing values.
```

```text
On the specified page, for the row labeled "{ROW_LABEL}", report each
displayed value under its exact column heading and preserve the printed
precision. Do not recalculate or infer missing values.
```

```text
Using the explanatory notes supplied with the specified table, explain
{SPECIFIC_RULE_RELEVANT_TO_THE_QUESTION} and how it applies to
{SPECIFIC_TABLE_CONTENT}. Distinguish what is explicitly stated from what
cannot be determined. Do not infer rules that are not stated.
```

Replace placeholders with objects that **actually exist in the report and have been verified**. The first example is suitable only when a genuinely cross-page read is needed and the scope can be established; other questions do not necessarily require the full report.

### 2.4 References, read scopes, and freezing

Before running the evaluated model, establish a private reference record for each question:

```text
Case ID / report ID / question version:
Full question:
Pages, headings, data, and footnotes needed:
Rendered RTF evidence and location:
Corresponding ReporTOON evidence:
Equivalent read scope for each format:
Reference answer and required calculations, rounding, or missing-value rules:
Itemized mandatory criteria and allowed equivalent wording:
Reference status (verified / unverified / ambiguous), reviewer, and date:
```

Prefer to check the rendered original RTF first, then verify the corresponding information in ReporTOON. **Equal line numbers do not imply equal information**: the two formats may require different line ranges, but must cover the same question-relevant content without unrelated extra reads intended to change token usage.

Before execution, freeze and save the sample, hashes, converter version, questions, references, scoring criteria, common prompt, both scopes, model and tool configuration, order, inclusion/exclusion rules, and failure/retry rules. Resolve ambiguity before running where possible. Do not silently change these after seeing results; retain versions and document the effect of changes.

### 2.5 Controlled execution and audit

1. Record platform, actual model ID, parameters, tool definitions and versions, context limits, execution time, and visible system settings. Mark unobservable settings `unknown`; do not assume hidden contexts are identical.
2. Use a fresh session for each case and format. A recommended design fixes a random seed in advance and randomizes case order and format order within pairs; record the actual order. Verify platform isolation: separate folders are not a hard access-control boundary.
3. Use the same model, configuration, common prompt, question, and tools in both conditions. Change only the path and preverified equivalent range. Prevent evaluated sessions from accessing references, answers from the other format, or other reports.
4. Inspect actual tool calls, whether returned content is complete, and any extra reads. If the platform does not support the `view` parameters shown here, an equivalent tool can be used under a newly documented protocol that applies equally to both conditions. Do not claim identical tool behavior without verification.
5. For each task, save the unique session ID, full actual prompt, file and hash, planned and actual range, tool calls and results, final answer, actual model ID, per-model-call input/output usage, timestamps, and failure or retry reasons. Keep protected raw evidence as appropriate.
6. Before starting, verify that real per-call usage and tool results are available. **A display name, requested model name, estimated file-token count, or total for an entire conversation cannot substitute for actual per-call model usage.** A UI chat ID can differ from the underlying log session ID; verify their mapping.
7. Check that the actual prompt matches the frozen version exactly, including non-ASCII quotation marks. Prefer UTF-8 and programmatic serialization; verify before sending. If critical evidence cannot be collected, mark the gap and pause the affected task rather than filling missing values with zero.

A controlled task often has one model call that requests a read and one model call that answers after the read. That is a common pattern, **not an assumption**: use the actual call trace. If the count differs, record it completely and apply the predefined rule rather than forcing it into two calls.

---

## 3. Prompt: Common Instruction for Evaluated Sessions

The following portable English template assumes the platform provides a `view` tool with line-range and `forceReadLargeFiles` support. Verify those capabilities first. The `{...}` fields are placeholders for the experimenter to replace, not literal text to send to the model.

```text
Use the supplied report only. Give sufficient evidence for each answer.
Distinguish a reported value from a calculation or inference. If information
is missing or cannot be determined, say so. For listings, do not include
participant identifiers, demographics or dates.

Read only the supplied file: {ABSOLUTE_FILE_PATH}
Make exactly one view call with view_range: [{START_LINE}, {END_LINE}] and
forceReadLargeFiles: true. Then answer the question. Do not list directories,
search, use a shell, read another file, or make another tool call. If the
required information is not available in that read, say so.

Question:
{FROZEN_QUESTION}
```

**How to use it:**

1. Create a fresh session for RTF and another for ReporTOON.
2. Replace `{ABSOLUTE_FILE_PATH}` with the appropriate file in each session and use its own preverified equivalent range.
3. Supply the **identical** `{FROZEN_QUESTION}` in both sessions and leave the other wording unchanged. Do not include the reference answer or scoring rubric.
4. Check the actual call and return against the protocol, then collect all model-call usage and the answer for the task.

Whether line-range endpoints are inclusive and whether `-1` means end-of-file depend on the tool; do not assume them from the template. If a single return is truncated or redirected to another file, apply the predefined deviation rule instead of claiming a complete read.

This is a **controlled-read** template intended to supply equivalent question-relevant information in both formats. To evaluate free search or multiple reads, define and freeze symmetric tool rules separately and record all calls. Report that as a different experiment rather than treating it as directly interchangeable with controlled reading.

---

## 4. Scoring and Failure Handling

### 4.1 Score independently against the reference

Check the RTF and ReporTOON answers separately against the frozen reference and itemized criteria. One possible scale is:

| Status | Definition |
|---|---|
| `pass` | All predefined mandatory items are correct, with no unsupported or contradictory statement affecting the conclusion. |
| `partial` | Some mandatory items are correct, but others are omitted or wrong, or an unsupported statement affects the conclusion. |
| `fail` | The core conclusion is wrong, or none of the mandatory items is satisfied. |
| `unscorable` | The question, reference, or evidence is insufficient for a fair score; record why. |

Record each item as correct, incorrect, omitted, or not applicable. Do not silently treat an ambiguous reference as a model error. Where appropriate, use an independent scorer or cross-review and disclose whether scoring was blinded. If only the operator or a model performed an initial review, label it **provisional**, not independently validated.

Report counts by status for each format, the number scorable, and the pairwise combinations. When reporting pass rates, define the denominator and treatment of `unscorable`. Answer quality and token-data completeness are separate dimensions: **an incorrect answer with a protocol-compliant read and usage is generally still a valid token observation**.

### 4.2 Failures, deviations, and retries

Before execution, define technical failure, whether retries are allowed, their limit, and how they enter the primary analysis. Preserve actual logs, calls, and usage for every attempt, whether retried or not. A poor answer or disappointing reduction is not a reason to retry. Mark changed questions, truncated reads, missing usage, incorrect prompts, or model mismatches as the relevant deviation; do not present them as compliant tasks.

Report at least:

- **Compliant paired model usage:** for the predefined paired analysis; retain low-reduction cases and technically compliant incorrect answers.
- **Actual task usage across all attempts:** include failures and authorized retries, attributed to the appropriate task and format; separately identify unmeasured orchestration costs.
- Counts and reasons for failures, incomplete tasks, and unscorable answers. Missing data are not zero.

If needed, results filtered after the fact by answer quality or another condition can only be an explicitly labeled **supplementary analysis**, alongside the complete predefined primary results and the filtering rule. Do not filter after seeing results to reach a target reduction.

---

## 5. Token Metrics and Calculations

### 5.1 Two distinct metrics

**A. Answer-call metric:** `input + output` for the one model call that produces the final answer after reading. This includes the prompt, tool result, and other context received by the model; it is not the file's token count.

If the actual task has exactly a read-request call and an answer call, A is the second call. If the trace differs, identify the actual answer call rather than mechanically taking the second entry.

**B. Task-total metric:** the sum of `input + output` across **all actual model calls** from task start through its final answer. Also provide an all-attempt total including failures and retries, and state whether orchestration, conversion, and other overhead are included.

Do not present A's reduction as B's reduction. Cache and reasoning fields may already be included in input/output totals, depending on the provider; verify their meanings and report them separately without double-counting. Token usage is not automatically a monetary charge.

### 5.2 Pairwise and aggregate reduction

For one case and one chosen metric, let `R` be RTF tokens and `T` be ReporTOON tokens:

```text
Pairwise reduction (%) = 100 × (R - T) / R
```

`R` must be positive. If `T > R`, reduction is negative, meaning usage increased; retain that result.

For complete valid pairs, calculate **token-weighted aggregate reduction**:

```text
Aggregate reduction (%) = 100 × (1 - sum of T / sum of R)
```

All R and T values must use the same metric. The simple average of pairwise percentages may be reported separately, but it is not the weighted aggregate reduction.

For example, **hypothetical numbers solely to illustrate the formula**: if a case has 50,000 RTF answer-call tokens and 35,000 ReporTOON answer-call tokens, its answer-call reduction is 30%. This is not a measured result for this or any new experiment and does not represent its task-total reduction.

### 5.3 Plot and x-axis

To examine how savings vary with original RTF usage, plot one point per **complete valid pair**:

```text
X-axis = actual RTF answer-call input + output
Y-axis = pairwise reduction using answer-call tokens in both formats (%)
```

Show task totals in a separate table or chart with an explicit metric label. Keep every valid point, including negative values; explain or mark overlaps. Define and report any x-axis range of interest in advance, but do not add unrelated reads, change questions, or remove points to force results into that range.

The x-axis and reduction formula both use RTF tokens, so they share a quantity. A scatter-plot trend alone does not establish causation. Disclose clustering of multiple questions within a report and limitations of the sample and question selection.

---

## 6. Minimum Records and Deliverables

The following per-call table applies to a **compliant two-call pair**. Preserve raw usage and call identifiers separately for verification:

```csv
case_id,format,session_id,model,stage,input_tokens,output_tokens
```

- `format`: `RTF` or `TOON`. Use a different `session_id` for each format, never reused across tasks.
- `stage`: `read_request` or `answer`. A pair typically has four rows, two per format.
- `input_tokens`, `output_tokens`: nonnegative integers from the corresponding actual calls. If the actual call count differs, retain the full trace and apply the frozen rule; do not force four rows.

In addition to the per-call table, deliver at least:

1. **Protocol and dataset manifest:** selection criteria, converter and hashes, model/tool settings, question and reference versions, and frozen rules.
2. **Task audit table:** status for every planned task, read evidence, session and model, answer location, failures/retries and reasons, including unfinished tasks.
3. **Scoring table:** itemized criteria, each format's result, reference status, scorer, and pending reviews.
4. **Paired results:** answer-call usage, task totals, and corresponding reductions for both formats, traceable to raw usage.
5. **Summary and plot:** sample size, question and format breakdowns, score distributions, X/Y definitions, weighted reduction, x-axis range, missing/failing tasks, and reference/isolation limitations.
6. **All-attempt costs:** failures, retries, and valid tasks separately and in total; state treatment of conversion, cache billing, and orchestration.

### Preflight checklist

- [ ] Question-relevant information and ranges are verified in both formats; references and criteria are frozen.
- [ ] Each question has a separate session per format, with identical model, common prompt, and tool configuration.
- [ ] Actual model identity, complete read results, and per-call usage can be saved.
- [ ] Order, failure/retry rules, scoring, and primary analysis metrics are predefined.
- [ ] Sensitive-data processing is authorized and public material is anonymized.
- [ ] No questions, extra reads, retries, or exclusions were chosen to achieve a desired reduction or x-axis value.
