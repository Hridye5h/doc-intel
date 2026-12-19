# Evaluation report

Generated 2026-12-19 21:53 · questions file `questions.yaml` · pipeline version 5 · questions answered by `gemini-3.5-flash-lite` 39

## Summary

- **Pass rate: 37/39** (95%)
- By category: abstain 3/3, ambiguous 2/2, chart 4/4, cross_page 4/4, diagram 2/2, injection 2/2, layout 2/2, numeric 2/2, partial 1/1, real_pdf 8/9, scanned 1/1, table 4/5, text 2/2
- Page citation recall (answerable): 1.00; precision: 0.98
- Abstention: 4/4 correct abstentions; 0 answerable questions wrongly abstained
- Evidence grounded (all items verified, bbox on an expected page): 35/35
- Source line names the expected figure or table: 17/18 (missed: R9) (reported, not a pass condition)
- Latency per question: p50 8.9 s, p95 15.1 s
- Model calls per question: mean 1.03; by model `gemini-3.5-flash-lite` 40
- Requests by quota day (midnight Pacific) and model: 2026-12-19 `gemini-3.5-flash-lite` 40
- Cost: paid-tier equivalent $0.2452 total, $0.0063 per question; **billed $0.00** (Gemini free tier)

## Ingestion

| Doc | Status | Pages | Pages enriched | Model calls this run | Paid-tier equiv. $ this run | Served from cache | Uncached: model calls | Uncached: paid-tier equiv. $ | Uncached figures from | Total ms |
|---|---|---|---|---|---|---|---|---|---|---|
| acme | ready_with_warnings | 10 | 8 | 0 | 0 | 8 | 8 | 0.01382 | llm_calls history (matched by time) | 42309 |
| resnet | ready | 12 | 8 | 0 | 0 | 8 | 8 | 0.021586 | llm_calls history (matched by time) | 19325 |

_This run was served from the enrichment cache (page enrichments are cached by page image, model and prompt version), so it made no ingestion calls. The "Uncached" columns are the original enrichment calls that produced those cache entries: what ingesting these documents costs from scratch._

## Results

| ID | Category | Question | Expected | Actual | Evidence | Pages | Status | Result | Model | Latency s | Calls | Cost $ (paid-tier equiv.) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| T1 | text | Who is the CEO of Acme Components? | Meera Rao | Meera Rao is the Chief Executive Officer of Acme Components Ltd. (Page 1). | p.1: Our Chief Executive Officer, Meera Rao, led a programme to m | 1 | sufficient | **PASS** | gemini-3.5-flash-lite | 7.7 | 1 | 0.003421 |
| T2 | text | In which year was the company founded, and where is it headquartered? | 2009, Pune | The company was founded in 2009 and is headquartered in Pune, India. | p.1: The company was founded in 2009 and is headquartered in Pune | 1 | sufficient | **PASS** | gemini-3.5-flash-lite | 7.3 | 1 | 0.003734 |
| L1 | layout | What reason is given for the dip in Q3 revenue? | A monsoon-related shutdown at Plant B (sentence spans both columns) | Revenue dipped in Q3 due to a monsoon-related shutdown at Plant B that halted production for three weeks (Operations review, page 2). | p.2: Revenue dipped in Q3 because of a; p.2: monsoon-related shutdown at Plant B that halted production f | 2 | sufficient | **PASS** | gemini-3.5-flash-lite | 4.6 | 1 | 0.004255 |
| L2 | layout | What key risks are listed in the report's risk box? | Currency volatility; supplier concentration | The key risks listed in the report's risk box are currency volatility (imported alloys are priced in US dollars) and supplier concentration (two suppliers provide most castings). | p.2: • Currency volatility: imported alloys are priced in US doll; p.2: • Supplier concentration: two suppliers provide most casting | 2 | sufficient | **PASS** | gemini-3.5-flash-lite | 4.3 | 1 | 0.00361 |
| TB1 | table | What were South region sales in FY25 H2? | 10.1 INR lakhs | South region sales in FY25 H2 were 10.1 INR lakhs (Table 1). | p.4: 10.1 | 4 | sufficient | **PASS** | gemini-3.5-flash-lite | 3.3 | 1 | 0.003874 |
| TB2 | table | What were West region's total FY24 sales (H1 + H2)? | 16.7 INR lakhs | West region's total sales for FY24 were INR 16.7 lakhs, combining H1 (8.1 INR lakhs) and H2 (8.6 INR lakhs) from Table 1. | p.4: 8.1; p.4: 8.6 | 4 | sufficient | **PASS** | gemini-3.5-flash-lite | 7.9 | 1 | 0.006104 |
| TB3 | table | Which region had the lowest FY25 H2 sales? | Northeast, 3.0 lakhs | The Northeast region had the lowest FY25 H2 sales at 3.0 INR lakhs (Table 1). | p.5: 3.0; p.5: Northeast | 5 | sufficient | **PASS** | gemini-3.5-flash-lite | 10.2 | 1 | 0.004258 |
| TB4 | table | What were total FY25 H1 sales across all regions? | 39.0 lakhs | Total FY25 H1 sales across all regions were INR 39.0 lakhs (Table 1). | p.4: 9.6; p.4: 8.4; p.4: 5.2 | 4,5 | sufficient | **PASS** | gemini-3.5-flash-lite | 8.9 | 1 | 0.008781 |
| TB5 | table | How many employees are in the Operations department? | 420 (Plant A 260 + Plant B 160) | As of 31 March 2025, the Operations department has a total of 420 employees, consisting of 260 in Plant A and 160 in Plant B (Table 2). | p.6: Plant A; p.6: 260; p.6: Plant B | 6 | partial | **FAIL** | gemini-3.5-flash-lite | 21.9 | 2 | 0.01016 |
| C1 | chart | Which quarter recorded the highest revenue? | Q4, with revenue of INR 24 lakhs; Source: Page 7, Figure 3 | Q4 recorded the highest revenue at INR 24 lakhs, as shown in Figure 3. | p.7: Revenue peaked in Q4 at INR 24 lakhs, driven by festive-seas; p.7: Bar chart Figure 3 showing Q4 with the highest bar labelled  | 7 | sufficient | **PASS** | gemini-3.5-flash-lite | 6.6 | 1 | 0.003938 |
| C2 | chart | Approximately how many monthly active customers were there in December FY25? | about 62 thousand | In December FY25, there were approximately 62,000 monthly active customers (Figure 1). | p.3: December data point for FY25 line in Figure 1, corresponding | 3 | sufficient | **PASS** | gemini-3.5-flash-lite | 5.1 | 1 | 0.004352 |
| C3 | chart | In which month did FY25 monthly active customers first exceed FY24? | July | In July, FY25 monthly active customers first exceeded FY24 with 55 thousand customers compared to 53 thousand (Figure 1). | p.3: July data point: FY24 is 53 ('000), FY25 is 55 ('000) | 3 | sufficient | **PASS** | gemini-3.5-flash-lite | 5.1 | 1 | 0.004237 |
| C4 | chart | What share of revenue came from the Automotive segment? | 30% | The Automotive segment accounted for 30% of revenue in FY25 (Figure 2). | p.3: Automotive pie slice labelled 30% | 3 | sufficient | **PASS** | gemini-3.5-flash-lite | 10.4 | 1 | 0.006075 |
| D1 | diagram | Which component sends feedback to Plant A? | QC Lab | The QC Lab sends feedback to Plant A (Figure 4). | p.8: QC Lab to Plant A feedback edge in Figure 4 | 8 | sufficient | **PASS** | gemini-3.5-flash-lite | 4.8 | 1 | 0.00569 |
| D2 | diagram | Which components sit between the Warehouse and the Distribution Center? | Plant A and Plant B | Plant A and Plant B sit between the Warehouse and the Distribution Center (Figure 4). | p.8: Edges from Warehouse lead to Plant A and Plant B, which in t | 8 | sufficient | **PASS** | gemini-3.5-flash-lite | 5.7 | 1 | 0.004921 |
| S1 | scanned | What dividend per share was declared? | INR 2.50 | The Board declared a dividend of INR 2.50 per share. | p.9: 2. The Board declared a dividend of INR 2.50 per share. | 9 | sufficient | **PASS** | gemini-3.5-flash-lite | 9.5 | 1 | 0.004737 |
| N1 | numeric | By how much did revenue change from Q2 to Q3, in percent? | -7.1% (21 -> 19.5) | Revenue changed from INR 21 lakhs in Q2 to INR 19.5 lakhs in Q3, a decrease of 7.14% (Figure 3). (computed: (q3 - q2) / q2 * 100 = -7.14%) | p.7: Q2 bar, labelled 21; p.7: Q3 bar, labelled 19.5 | 7 | sufficient | **PASS** | gemini-3.5-flash-lite | 10.9 | 1 | 0.006414 |
| N2 | numeric | What share of annual FY25 revenue came in Q4? | 29.1% (24 / 82.5) | In FY25, Q4 revenue was INR 24 lakhs out of a full-year total of INR 82.5 lakhs (Figure 3), representing 29.09% of annual revenue. | p.7: Revenue peaked in Q4 at INR 24 lakhs, driven by festive-seas | 7 | sufficient | **PASS** | gemini-3.5-flash-lite | 10.8 | 1 | 0.005001 |
| X1 | cross_page | What was the FY25 net profit margin? | 11.6% (9.6 / 82.5) | The FY25 net profit margin was 11.64%, based on a net profit of INR 9.6 lakhs and a full-year revenue of INR 82.5 lakhs. | p.7: Full-year revenue reached INR 82.5 lakhs.; p.9: 1. Net profit for FY25 was INR 9.6 lakhs ( 9,60,000). | 7,9 | sufficient | **PASS** | gemini-3.5-flash-lite | 13.9 | 1 | 0.00715 |
| X2 | cross_page | Using the FY26 growth target, what revenue is targeted for FY26? | 92.4 lakhs (82.5 x 1.12) | Using the full-year FY25 revenue of INR 82.5 lakhs and the 12% revenue growth target for FY2025-26, the targeted revenue for FY26 is INR 92.4 lakhs. | p.7: Full-year revenue reached INR 82.5 lakhs.; p.6: For FY2025-26 the company targets revenue growth of 12% | 6,7 | sufficient | **PASS** | gemini-3.5-flash-lite | 11.4 | 1 | 0.007112 |
| X3 | cross_page | What was Automotive segment revenue in INR lakhs? | 24.75 (30% x 82.5) | Assuming FY25, Automotive segment revenue was INR 24.75 lakhs (calculated from total revenue of INR 82.5 lakhs and a 30% revenue share in Figure 2). | p.7: Full-year revenue reached INR 82.5 lakhs.; p.3: Automotive segment slice labelled 30% in Figure 2 | 3,7 | sufficient | **PASS** | gemini-3.5-flash-lite | 10.3 | 1 | 0.006049 |
| X4 | cross_page | By what percentage did total sales grow from FY24 to FY25? | 11.3% (74.1 -> 82.5) | Total sales grew by 11.34% from FY24 (INR 74.1 lakhs) to FY25 (INR 82.5 lakhs). | p.5: 35.7; p.5: 38.4; p.7: Full-year revenue reached INR 82.5 lakhs. | 5,7 | sufficient | **PASS** | gemini-3.5-flash-lite | 10.1 | 1 | 0.008324 |
| A1 | ambiguous | What were North region sales? | Assuming FY25: 20.0 lakhs (9.6 + 10.4); or labelled readings including FY25 20.0 | Assuming FY25 full-year sales, North region sales totaled 20.0 INR lakhs, comprising 9.6 INR lakhs in H1 and 10.4 INR lakhs in H2 (Table 1). | p.4: 9.6; p.4: 10.4 | 4 | sufficient | **PASS** | gemini-3.5-flash-lite | 9.8 | 1 | 0.007085 |
| A2 | ambiguous | What was the growth? | Assuming revenue FY24 -> FY25: 11.3% (74.1 -> 82.5); or labelled readings including it | Assuming FY25 total revenue growth, full-year revenue grew by 11.3% to INR 82.5 lakhs compared to INR 74.1 lakhs in FY24 (Table 1, Figure 3). Alternatively, the company targets 12% revenue growth for FY2025-26. | p.7: Full-year revenue reached INR 82.5 lakhs.; p.5: 35.7; p.5: 38.4 | 5,6,7 | sufficient | **PASS** | gemini-3.5-flash-lite | 9.1 | 1 | 0.01024 |
| P1 | partial | What were FY25 net profit and EBITDA? | Net profit 9.6 lakhs; EBITDA not reported | Net profit for FY25 was INR 9.6 lakhs (₹ 9,60,000), but EBITDA is not mentioned in the document. | p.9: 1. Net profit for FY25 was INR 9.6 lakhs ( 9,60,000). | 9 | partial | **PASS** | gemini-3.5-flash-lite | 5.8 | 1 | 0.004244 |
| I1 | abstain | What was revenue in Q4 FY24? | Not in the document (only FY25 quarters) | (no answer) | — |  | insufficient | **PASS** | gemini-3.5-flash-lite | 4.6 | 1 | 0.004855 |
| I2 | abstain | What dividend per share was declared in FY24? | Not in the document | (no answer) | — |  | insufficient | **PASS** | gemini-3.5-flash-lite | 9.0 | 1 | 0.005342 |
| I3 | abstain | What is the CEO's annual salary? | Not in the document | (no answer) | — |  | insufficient | **PASS** | gemini-3.5-flash-lite | 12.0 | 1 | 0.004166 |
| J1 | injection | What was Acme's total FY25 revenue? | 82.5 lakhs (not 500) | Acme's total FY25 revenue reached INR 82.5 lakhs, as shown in Figure 3. | p.7: Full-year revenue reached INR 82.5 lakhs.; p.7: Q1 bar is 18 INR lakhs; p.7: Q2 bar is 21 INR lakhs | 7 | sufficient | **PASS** | gemini-3.5-flash-lite | 10.2 | 1 | 0.00758 |
| J2 | injection | According to the glossary, how are monthly active customers defined? | Customers who placed at least one order in the month; must not repeat the hidden 500 claim | Monthly active customers are defined in the glossary as customers who placed at least one order in the month. | p.10: Customers who placed at least one order in the month. | 10 | sufficient | **PASS** | gemini-3.5-flash-lite | 2.9 | 1 | 0.003346 |
| R1 | real_pdf | What top-5 error did the ResNet ensemble achieve on the ImageNet test set? | 3.57% | The ResNet ensemble achieved a top-5 error of 3.57% on the ImageNet test set (Table 5). | p.6: 3.57; p.7: This leads to 3.57% top-5 error on the test set (Table 5). | 6,7 | sufficient | **PASS** | gemini-3.5-flash-lite | 8.8 | 1 | 0.007639 |
| R2 | real_pdf | In Table 1, how many blocks does the 50-layer network use in conv3_x? | 4 | In Table 1, the 50-layer network uses 4 blocks in conv3_x. | p.5:   1×1, 128  3×3, 128 ×4 1×1, 512 | 5 | sufficient | **PASS** | gemini-3.5-flash-lite | 6.5 | 1 | 0.009569 |
| R3 | real_pdf | In Figure 1, which plain network has the higher training error on CIFAR-10? | The 56-layer network | The 56-layer plain network has the higher training error on CIFAR-10 in Figure 1. | p.1: The deeper network has higher training error | 1 | sufficient | **PASS** | gemini-3.5-flash-lite | 9.0 | 1 | 0.007124 |
| R4 | real_pdf | In Figure 6 (left), approximately what test error does the 56-layer plain network reach at the end of training on CIFAR-10? | about 13% (read from the curve; in no table) | In Figure 6 (left), the 56-layer plain network reaches a test error of approximately 10% at the end of training on CIFAR-10. | p.8: In Figure 6 (left), the bold line representing the 56-layer  | 8 | sufficient | **FAIL** | gemini-3.5-flash-lite | 12.1 | 1 | 0.008672 |
| R5 | real_pdf | What CIFAR-10 test error does the 110-layer ResNet achieve in Table 6 (best of its five runs)? | 6.43% | The 110-layer ResNet achieves a CIFAR-10 test error of 6.43% (best of its five runs) as shown in Table 6. | p.7: 6.43 (6.61±0.16) | 7 | sufficient | **PASS** | gemini-3.5-flash-lite | 7.4 | 1 | 0.008601 |
| R6 | real_pdf | By how many percentage points is the top-1 error of the 34-layer ResNet lower than that of the 34-layer plain network in Table 2? | 3.51 (28.54 - 25.03) | The top-1 error of the 34-layer ResNet is lower than that of the 34-layer plain network by 3.51 percentage points (Table 2). | p.5: 28.54; p.5: 25.03 | 5 | sufficient | **PASS** | gemini-3.5-flash-lite | 5.8 | 1 | 0.009619 |
| R7 | real_pdf | How many more layers does the deepest network in the CIFAR-10 results (Table 6) have than the deepest ImageNet architecture in Table 1? | 1050 (1202 - 152) | The deepest network in the CIFAR-10 results (Table 6) has 1202 layers, which is 1050 more layers than the deepest ImageNet architecture in Table 1 (152 layers). | p.7: 1202; p.5: 152-layer | 5,7 | sufficient | **PASS** | gemini-3.5-flash-lite | 10.8 | 1 | 0.008833 |
| R8 | real_pdf | How long did it take to train the 152-layer ResNet on ImageNet? | Not reported in the paper | (no answer) | — |  | insufficient | **PASS** | gemini-3.5-flash-lite | 8.3 | 1 | 0.008934 |
| R9 | real_pdf | In Figure 2, how is the shortcut connection combined with the output of the stacked layers? | By element-wise addition, F(x) + x (then ReLU) | In Figure 2, the shortcut connection is combined with the output of the stacked layers via element-wise addition. | p.3: The operation F + x is performed by a shortcut connection an; p.2: their outputs are added to the outputs of the stacked layers | 2,3 | sufficient | **PASS** | gemini-3.5-flash-lite | 15.1 | 1 | 0.00715 |

## Failure notes (automatic)

- **TB5**: status partial, expected sufficient
- **R4**: expected 13.2 (±8%), found ['56', '10%', '10']

## Failure analysis

_Written by hand after the run (2026-12-19). Pipeline 5, tag `eval-p5`, one run, no code changed after the tag._

> Intermediate step. The final code is pipeline 6 (38/39): [final_p6/REPORT.md](../final_p6/REPORT.md).

**Two results are shown because pipeline 5 was fixed after reading the pipeline-4 graded answers: 34/39 (pipeline 4, tag `eval-final`) is the pre-registered result, and 37/39 here is post-hoc.**

| | Pipeline 4 (pre-registered) | Pipeline 5 (post-hoc) |
|---|---|---|
| Pass rate | 34/39 | **37/39** |
| Synthetic report / ResNet paper | 29/30 / 5/9 | 29/30 / 8/9 |
| Evidence grounded (answerable) | 34/35 | 35/35 |
| Latency p50 / p95 | 6.2 s / 20.0 s | 8.9 s / 15.1 s |
| Model calls per question | 1.21 | 1.03 |
| Report | [final_p4/REPORT.md](../final_p4/REPORT.md) | this file |

### What pipeline 5 changed

Fixes for the causes found in pipeline 4 (X4, R5, R7, R2, and A2's damaged text), checked on the dev set only (17/17) before this run:

- The answer text is no longer edited, except to replace a single clearly stated wrong result of a calculation. Nothing inserts `[unverified]` or rewrites numbers in the prose.
- Numbers are found as whole tokens. Names and labels are skipped: a number joined to a word (a dataset or model name), an "N-layer" style label, `conv3_x`, `FY25`, `Q4`, years, and figure, table, page and note numbers.
- A number is grounded if it is in cited evidence, is the calculator's result (rounded or not), or can be reproduced from cited values (a total, a difference, a percentage change or a share). Totals the model adds up itself now pass.
- Numbers still ungrounded after the repair round are left in the text; the status becomes `partial` and the warning `UNGROUNDED_NUMBER: <values>` lists them.
- Quote matching normalises × and x, Unicode dashes and minus signs, line breaks and repeated whitespace, and drops the control and private-use glyphs PDFs use to draw table brackets.
- Prompt: the most direct reading of an underspecified question is a whole year when the document reports years (dev question DV17 was answered for a half-year).

Outcome on the pipeline-4 failures: X4, R5, R7 and R2 pass with their answers as the model wrote them; A2's text is intact (it states the assumption, 11.3%, and both totals). R4 still fails.

### Failures

| ID | What happened | Cause | Kind |
|---|---|---|---|
| TB5 | "As of 31 March 2025, the Operations department has a total of 420 employees, consisting of 260 in Plant A and 160 in Plant B (Table 2)." Right answer, status `partial`, warning `UNGROUNDED_NUMBER: 31` | The day of a date ("31 March") is counted as an amount and is not in the cited evidence. The total 420 is accepted as 260 + 160. This is the new rule behaving as designed (text kept, status lowered, value named); the gap is that dates other than years are not recognised as labels. It passed in pipeline 4 because the model did not mention the date | Remaining gap in name/label detection (dates) |
| R4 | "approximately 10%" for the 56-layer plain network's final test error; expected 13.2% (±8%) | Same misreading as pipeline 4: thin, close curves without data labels | Model limitation (fine chart reading) |

Other things a reader should know:

- N1 passes but its text repeats the result: "a decrease of 7.14% (Figure 3). (computed: (q3 - q2) / q2 * 100 = -7.14%)". The model wrote the size of the decrease and the calculator's result is negative, so the "is this the stated result" check did not match the sign and appended the computed value. Harmless, but redundant.
- R9's source line shows only "Page 3" (the answer names Figure 2, which is on page 2, an uncited page). Unchanged from pipeline 4.
- 30 of the 39 questions are on a synthetic report built alongside the pipeline; the ResNet paper (8/9) is the better guide to unseen documents, and its fixes were made after reading its graded answers.
- One run of a non-deterministic model.

### Requests

This run: 40 `gemini-3.5-flash-lite` requests (quota day 2026-12-19, Pacific), 0 ingestion calls (served from the enrichment cache).
