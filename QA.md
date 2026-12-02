##### 1. Wht R-generated RTF not supproted;
R and SAS generate RTF files differently. Even when the layouts look identical, the underlying RTF code can differ. However, parsing R-generated RTF files should still be feasible.

##### 2. Why use a page-oriented representation?   
Honestly this is not the most efficient compact structure. TOON allows for better compression of repeated fields, which are also common in TFLs. However, the page-oriented approach is designed to accommodate more complex layouts, such as different layouts on odd and even pages or multiple table structures across pages.
So far, this strategy has performed well, without requiring us to constantly worry about whether a particular table structure can be parsed. In the past, implementing this kind of parsing in SAS could have required very complex code, but Python and TOON make it much easier. Even converting hundreds of RTF files can be completed in just a few minutes.

##### 3. Why not use JSON as the container format for the mapping?       
The primary goal is to ensure that output information(data content and layout) is fully extracted from the RTF source and mapped into a structured representation and can be efficiently processed by LLM. Actually both JSON and TOON provide more compact representations, whereas Raw RTF is more inefficient for this purpose, .

This project did not directly compare JSON and TOON. Instead, the choice of TOON was based on reserach from the [TOON community](https://github.com/toon-format/toon#using-toon-with-llms), which suggested advantages over JSON in both LLM comprehension and token efficiency, although these advantages were less pronounced than those over raw RTF.

##### 4. How to ensure LLM can fully, exactly, correctly understand the TOON file?
Not 100%; First, if we use the human interpretation of RTF as the reference standard, even supplying RTF itself-or any other format-cannot guarantee LLM's complete understanding; From personal perspective, LLMs is more like black boxes, I guess this is why always emphasis on LLM-assisted review, with humans serving as the final QC gate.     

Based on non-professional, personal-user’s experience, an LLM’s understanding ability may depend more on the model’s capabilities than on the file format (strictly speaking, this is not entirely correct: the TOON and other AI community has already demonstrated noticeable differences in LLM accuracy across formats). 3 years ago, LLMs could struggle with a single image; today, some models can interpret videos quite well.

From that perspective, I guess we can focus less on the format itself(accuracy) and more on preserving complete, human-interpretable information while reducing token use. After all, in a regulatory submission workflow, we originally cannot rely on an LLM to provide correct answers 100% accuracy of the time.
```text
                                                ┌────────> Human
┌────────┐                                      │
│ Output │──── RTF, PDF, Image, TOON... ────────┤
└────────┘                                      │
                                                └────────> LLM
```
What ReporTOON can gaurrante is that it can fully retain output information during conversion. We can even set the standard as: round-trip reconstruction and Word Compare showed no differences in the content and layout examined. This supports conversion fidelity, but does not guarantee that an LLM will interpret the information correctly.

LLM's understanding ability should be assessed separately through benchmarks. The TOON community has reported promising results in broader evaluations, includes data from other industry. With limited resources, this project implemented a small benchmark, achieving 100% accuracy on the evaluated questions. This may reflect the highly structured nature of clinical reports, but the benchmark may also be too small to capture more challenging cases. 

##### 4. How to evaluate the token reduction performance?  

The 74.98% reduction measures how much more compact the report files became after conversion. The review-and-response step also includes questions, prompts, and generated answers, so its total token usage does not necessarily decrease by the same proportion; the observed reduction was 41.35%. The complete workflow includes additional token-consuming activities, yielding an overall reduction of 28.76%. 


