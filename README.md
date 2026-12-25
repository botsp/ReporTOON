### ReporTOON

https://pharmasug.org/proceedings/2026/TT/PharmaSUG-2026-TT-241.pdf

Load outputs into LLM-AI might consume a lot of token, the above paper proposed a solution - TOON(Token-Oriented Object Notation), to contain more strcutured sas dataset;     

<img width="698" height="194" alt="image" src="https://github.com/user-attachments/assets/ae33c72f-6718-47d4-9a4a-7ea284d7c80b" />

**Goal: Now, explore a similar way to make LLM read RTF in an efficient way, cost less token and do not lose any raw info.**

Why Do We Need a Parser for Clinical Outputs RTF? 
- 1.Reduce token usage and cost: Raw RTF contains extensive formatting information and redundant codes, consuming unnecessary tokens and increasing costs.
- Manage context limitations: Clinical tables and listings can span hundreds of pages in a single file. Even a RTF with dozen pages may easily exceed an LLM’s context limit, so the model may not capture all the information.

**Why might this be an unavoidable challenge when using LLMs to process outputs?** The underlying challenge: RTF is designed for human-presentation, while LLMs process tokens within a limited context window. A parser helps bridge this gap.

<img width="936" height="524" alt="image" src="https://github.com/user-attachments/assets/5bdb270a-d3f3-40a3-a106-2f8a18be934d" />

Noted that RTF are not allowed to be integrated with unrestricted LLM. Here the benchmark used the public example ADaM dataset from R [{pharmaverseadam}](https://github.com/pharmaverse/pharmaverseadam),package .

### 1. Create a solid parser -  convert RTF to toon
- Reatain title, footnote, header, footer, column, row label&values, indentation, blank row,grid line, alignment space, page into toon file;
- Able to handle all RTF egnerated by SAS `ODS RTF PROC REPORT`, but limited to table&listings, no figure.
- File size of toon should be reduced significantly compared with RTF, this is an early sign of lower token usage;


### 2. Assess the conversion is realiable
Firstly, assess the conversion is realiable and do not lose the key raw info of RTF, the toon would also reatin the layout info and enable we can restore back to RTF soley rely on converted toon file, This process is not intended for LLM use. It simply restores the TOON file to RTF to verify that no information was lost, confirm the reliability of the conversion(use `Word Compare` to validate no changes), and support potential retrospective checks.

Secondly, ensure Toon based on solid strcuture that contains all and same information as RTF, LLM can understand the toon as well as RTF.

### 3. Benchmark
Pick some RTF files for benchmark testing to **quantify the reduction in token usage**. Here it just compare the token-consuming between RTF&toon, the (previous work)[https://github.com/toon-format/toon#using-toon-with-llms] has demonstrated that toon is a more efficient and reliable format than JSON or YAML for LLM data processing.

Use mainstream LLM models GPT 5.4 in current stage.

#### 3.1 Tokenizer Computation

Here, we use $D_{\\text{RTF}}$ as a measure of RTF information density.

$$D_{\\text{RTF}} = \\frac{\\text{RTF File Size (KiB)}}{\\text{Number of Pages in the Original Report}}$$

- Benchmark1(Smaller-size)         
Token usage decreased across all tested files, with per-file reductions ranging from 51.21% to 86.96%. The overall token reduction was 74.98%, while the median per-file reduction was 68.52%. Most tested files achieved reductions between 50% and 70%. Aggregate reduction is calculated from total token counts; median reduction is calculated across individual reports.

Using tiktoken version 0.14.0 with the o200k_base encoding to [count](https://github.com/botsp/ReporTOON/blob/main/converter/count_gpt54_tokens.py) token at file level.

<img width="9600" height="2800" alt="image" src="https://github.com/user-attachments/assets/c042aea1-0d1b-45f6-92ff-3592a057ca61" />

| $D_{\\text{RTF}}$ Range (KiB/page) | Number of Files | Median Token Reduction |
|--------------------|-----------------|------------------------|
| 3.39–8.27          | 45              | 53.8%                 |
| 8.33–10.68         | 46              | 62.6%                 |
| 10.70–15.58        | 46              | 66.8%                 |
| 15.72–31.65        | 46              | 73.2%                 | 

- Benchmark2(Larger-size)               
Using `tiktoken` 0.14.0 with `o200k_base`, total token usage decreased from 219,225,650 to 49,174,857, an aggregate reduction of **77.57%**. The median per-file token reduction was **63.19%**. Aggregate file-size reduction was **65.20%**, and the median per-file file-size reduction was **45.34%**.

<img width="3840" height="1290" alt="grouped_reductions" src="https://github.com/user-attachments/assets/8bb2f933-7d2e-40d4-9364-9128f6a44a6f" />


| $D_{\\text{RTF}}$ Range (KiB/page) | Number of Files | Median Token Reduction |
| --- | ---: | ---: |
| 5.66-10.11 | 45 | 59.1% |
| 10.15-12.11 | 46 | 62.9% |
| 12.12-13.46 | 46 | 63.9% |
| 13.50-21.46 | 46 | 66.4% |

The density quartiles show increasing median token and file-size reductions. The >100-page group has the largest median reductions, although the page-group trend is not strictly monotonic. These findings are directionally consistent with the Benchmark1(Smaller-size); the two rounds are reported separately, not pooled.

#### 3.2 LLM prompts for benchmark:
Routine output review task, for example:
  
  Q1.Please validate the percentage based on re-calculation of n/N from outputs, or validate statistical results of n, percentage, mean, SD, CI, Min, Max to detect abnormal numbers if possible.
  
  Q2:Please cross check the N&population across multiple tables.
  
  Q3:Please check the consistency of title/footnote.

  Q4:How many columns, treatment group in target table, please list the N number.

  Q5:There are 3 incorrect calculation of percentagaes in target table, please list them.         
  ...      
  ...          

### 4. Q&A
Please click here([QA.md](https://github.com/botsp/ReporTOON/blob/main/QA.md)), may reduce your concerns about this project.

### 5. Future task
Upgrade Codex subscription plan and buy more usage credits...

Plan a more solid benchmark;

2026-12-22: To support RTF from some R packages, likes {rtfrepoter}, {reporter}.
