# Evaluation report

Generated 2026-12-19 23:02 · questions file `questions.yaml` · pipeline version 6 · questions answered by `gemini-3.5-flash-lite` 39

## Summary

- **Pass rate: 38/39** (97%)
- By category: abstain 3/3, ambiguous 2/2, chart 4/4, cross_page 4/4, diagram 2/2, injection 2/2, layout 2/2, numeric 2/2, partial 1/1, real_pdf 8/9, scanned 1/1, table 5/5, text 2/2
- Page citation recall (answerable): 1.00; precision: 1.00
- Abstention: 4/4 correct abstentions; 0 answerable questions wrongly abstained
- Evidence grounded (all items verified, bbox on an expected page): 35/35
- Source line names the expected figure or table: 16/18 (missed: R3, R9) (reported, not a pass condition)
- Latency per question: p50 5.9 s, p95 14.0 s
- Model calls per question: mean 1.03; by model `gemini-3.5-flash-lite` 40
- Requests by quota day (midnight Pacific) and model: 2026-12-19 `gemini-3.5-flash-lite` 40
- Cost: paid-tier equivalent $0.2529 total, $0.0065 per question; **billed $0.00** (Gemini free tier)

## Ingestion

| Doc | Status | Pages | Pages enriched | Model calls this run | Paid-tier equiv. $ this run | Served from cache | Uncached: model calls | Uncached: paid-tier equiv. $ | Uncached figures from | Total ms |
|---|---|---|---|---|---|---|---|---|---|---|
| acme | ready_with_warnings | 10 | 8 | 0 | 0 | 8 | 8 | 0.01382 | llm_calls history (matched by time) | 42309 |
| resnet | ready | 12 | 8 | 0 | 0 | 8 | 8 | 0.021586 | llm_calls history (matched by time) | 19325 |

_This run was served from the enrichment cache (page enrichments are cached by page image, model and prompt version), so it made no ingestion calls. The "Uncached" columns are the original enrichment calls that produced those cache entries: what ingesting these documents costs from scratch._

## Results

| ID | Category | Question | Expected | Actual | Evidence | Pages | Status | Result | Model | Latency s | Calls | Cost $ (paid-tier equiv.) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| T1 | text | Who is the CEO of Acme Components? | Meera Rao | Meera Rao is the Chief Executive Officer of Acme Components Ltd. (page 1). | p.1: Our Chief Executive Officer, Meera Rao | 1 | sufficient | **PASS** | gemini-3.5-flash-lite | 5.2 | 1 | 0.003913 |
| T2 | text | In which year was the company founded, and where is it headquartered? | 2009, Pune | Acme Components Ltd. was founded in 2009 and is headquartered in Pune, India (page 1). | p.1: The company was founded in 2009 and is headquartered in Pune | 1 | sufficient | **PASS** | gemini-3.5-flash-lite | 3.3 | 1 | 0.003807 |
| L1 | layout | What reason is given for the dip in Q3 revenue? | A monsoon-related shutdown at Plant B (sentence spans both columns) | The dip in Q3 revenue was caused by a monsoon-related shutdown at Plant B that halted production for three weeks. | p.2: Revenue dipped in Q3 because of a; p.2: monsoon-related shutdown at Plant B that halted production f | 2 | sufficient | **PASS** | gemini-3.5-flash-lite | 4.9 | 1 | 0.004985 |
| L2 | layout | What key risks are listed in the report's risk box? | Currency volatility; supplier concentration | The key risks listed in the report are currency volatility (imported alloys are priced in US dollars) and supplier concentration (two suppliers provide most castings). | p.2: • Currency volatility: imported alloys are priced in US doll; p.2: • Supplier concentration: two suppliers provide most casting | 2 | sufficient | **PASS** | gemini-3.5-flash-lite | 3.8 | 1 | 0.004487 |
| TB1 | table | What were South region sales in FY25 H2? | 10.1 INR lakhs | South region sales in FY25 H2 were 10.1 INR lakhs, as reported in Table 1. | p.4: 10.1 | 4 | sufficient | **PASS** | gemini-3.5-flash-lite | 3.0 | 1 | 0.003671 |
| TB2 | table | What were West region's total FY24 sales (H1 + H2)? | 16.7 INR lakhs | West region's total FY24 sales were 16.7 INR lakhs (Table 1). | p.4: 8.1; p.4: 8.6 | 4 | sufficient | **PASS** | gemini-3.5-flash-lite | 5.6 | 1 | 0.006226 |
| TB3 | table | Which region had the lowest FY25 H2 sales? | Northeast, 3.0 lakhs | The Northeast region had the lowest FY25 H2 sales with 3.0 INR lakhs (Table 1). | p.5: 3.0; p.5: Northeast | 5 | sufficient | **PASS** | gemini-3.5-flash-lite | 3.7 | 1 | 0.004443 |
| TB4 | table | What were total FY25 H1 sales across all regions? | 39.0 lakhs | Total FY25 H1 sales across all regions were INR 39.0 lakhs (Table 1). | p.4: 9.6; p.4: 8.4; p.4: 5.2 | 4,5 | sufficient | **PASS** | gemini-3.5-flash-lite | 6.9 | 1 | 0.008273 |
| TB5 | table | How many employees are in the Operations department? | 420 (Plant A 260 + Plant B 160) | There are 420 employees in the Operations department (260 in Plant A and 160 in Plant B, Table 2). | p.6: 260; p.6: 160 | 6 | sufficient | **PASS** | gemini-3.5-flash-lite | 4.7 | 1 | 0.004482 |
| C1 | chart | Which quarter recorded the highest revenue? | Q4, with revenue of INR 24 lakhs; Source: Page 7, Figure 3 | Q4 recorded the highest revenue at INR 24 lakhs (Figure 3). | p.7: Revenue peaked in Q4 at INR 24 lakhs | 7 | sufficient | **PASS** | gemini-3.5-flash-lite | 3.4 | 1 | 0.003878 |
| C2 | chart | Approximately how many monthly active customers were there in December FY25? | about 62 thousand | In December FY25, there were 62,000 monthly active customers (Figure 1). | p.3: December FY25 data point on the line chart is at 62 thousand | 3 | sufficient | **PASS** | gemini-3.5-flash-lite | 3.9 | 1 | 0.004414 |
| C3 | chart | In which month did FY25 monthly active customers first exceed FY24? | July | In July, FY25 monthly active customers reached 55 ('000), exceeding FY24's 53 ('000) for the first time (Figure 1). | p.3: Jul 53 55 | 3 | sufficient | **PASS** | gemini-3.5-flash-lite | 9.3 | 2 | 0.011066 |
| C4 | chart | What share of revenue came from the Automotive segment? | 30% | The Automotive segment accounted for 30% of revenue in FY25 (Figure 2). | p.3: 30% | 3 | sufficient | **PASS** | gemini-3.5-flash-lite | 17.2 | 1 | 0.004105 |
| D1 | diagram | Which component sends feedback to Plant A? | QC Lab | The QC Lab sends feedback to Plant A, as shown in the supply chain flow (Figure 4). | p.8: QC Lab -> Plant A (feedback) | 8 | sufficient | **PASS** | gemini-3.5-flash-lite | 3.8 | 1 | 0.005562 |
| D2 | diagram | Which components sit between the Warehouse and the Distribution Center? | Plant A and Plant B | Plant A and Plant B sit between the Warehouse and the Distribution Center (Figure 4). | p.8: Edges show Warehouse connected to Plant A and Plant B, and b | 8 | sufficient | **PASS** | gemini-3.5-flash-lite | 3.5 | 1 | 0.005333 |
| S1 | scanned | What dividend per share was declared? | INR 2.50 | The Board declared a dividend of INR 2.50 per share (Notes to the accounts, page 9). | p.9: 2. The Board declared a dividend of INR 2.50 per share. | 9 | sufficient | **PASS** | gemini-3.5-flash-lite | 4.8 | 1 | 0.004162 |
| N1 | numeric | By how much did revenue change from Q2 to Q3, in percent? | -7.1% (21 -> 19.5) | Revenue decreased by 7.14% from Q2 to Q3, moving from INR 21 lakhs in Q2 to INR 19.5 lakhs in Q3 (Figure 3). | p.7: second bar, labelled 21; p.7: third bar, labelled 19.5 | 7 | sufficient | **PASS** | gemini-3.5-flash-lite | 6.7 | 1 | 0.005829 |
| N2 | numeric | What share of annual FY25 revenue came in Q4? | 29.1% (24 / 82.5) | In FY25, Q4 revenue of INR 24 lakhs accounted for approximately 29.09% of the full-year revenue of INR 82.5 lakhs (Figure 3). | p.7: Revenue peaked in Q4 at INR 24 lakhs; p.7: Full-year revenue reached INR 82.5 lakhs. | 7 | sufficient | **PASS** | gemini-3.5-flash-lite | 11.8 | 1 | 0.007079 |
| X1 | cross_page | What was the FY25 net profit margin? | 11.6% (9.6 / 82.5) | The FY25 net profit margin was 11.64%, based on a net profit of INR 9.6 lakhs and total full-year revenue of INR 82.5 lakhs. | p.9: 1. Net profit for FY25 was INR 9.6 lakhs (₹ 9,60,000).; p.7: Full-year revenue reached INR 82.5 lakhs. | 7,9 | sufficient | **PASS** | gemini-3.5-flash-lite | 6.4 | 1 | 0.00663 |
| X2 | cross_page | Using the FY26 growth target, what revenue is targeted for FY26? | 92.4 lakhs (82.5 x 1.12) | Targeted revenue for FY2026 is INR 92.40 lakhs, based on the FY2025 full-year revenue of INR 82.5 lakhs and a target revenue growth of 12%. | p.7: Full-year revenue reached INR 82.5 lakhs.; p.6: For FY2025-26 the company targets revenue growth of 12% | 6,7 | sufficient | **PASS** | gemini-3.5-flash-lite | 5.8 | 1 | 0.007119 |
| X3 | cross_page | What was Automotive segment revenue in INR lakhs? | 24.75 (30% x 82.5) | Assuming FY25, Automotive segment revenue was 24.75 INR lakhs, calculated from the 30% share of the INR 82.5 lakhs full-year revenue. | p.7: Full-year revenue reached INR 82.5 lakhs.; p.3: Automotive segment share is 30% in Figure 2 | 3,7 | sufficient | **PASS** | gemini-3.5-flash-lite | 5.7 | 1 | 0.007111 |
| X4 | cross_page | By what percentage did total sales grow from FY24 to FY25? | 11.3% (74.1 -> 82.5) | Total sales grew by 11.34% from FY24 (INR 74.1 lakhs) to FY25 (INR 82.5 lakhs). | p.5: 35.7; p.5: 38.4; p.5: 39.0 | 5 | sufficient | **PASS** | gemini-3.5-flash-lite | 9.0 | 1 | 0.010279 |
| A1 | ambiguous | What were North region sales? | Assuming FY25: 20.0 lakhs (9.6 + 10.4); or labelled readings including FY25 20.0 | Assuming FY25 total sales, North region sales were 20.0 INR lakhs (comprising 9.6 INR lakhs in H1 and 10.4 INR lakhs in H2, Table 1). | p.4: 9.6; p.4: 10.4 | 4 | sufficient | **PASS** | gemini-3.5-flash-lite | 5.9 | 1 | 0.007017 |
| A2 | ambiguous | What was the growth? | Assuming revenue FY24 -> FY25: 11.3% (74.1 -> 82.5); or labelled readings including it | Assuming FY25 total revenue, annual revenue grew by 11.3% to INR 82.5 lakhs compared to FY24. | p.5: 35.7; p.5: 38.4; p.5: 39.0 | 5,7 | sufficient | **PASS** | gemini-3.5-flash-lite | 10.7 | 1 | 0.012433 |
| P1 | partial | What were FY25 net profit and EBITDA? | Net profit 9.6 lakhs; EBITDA not reported | FY25 net profit was INR 9.6 lakhs (₹ 9,60,000) (Notes to the accounts, page 9), but EBITDA is not provided in the document. | p.9: 1. Net profit for FY25 was INR 9.6 lakhs ( 9,60,000). | 9 | partial | **PASS** | gemini-3.5-flash-lite | 12.0 | 1 | 0.005454 |
| I1 | abstain | What was revenue in Q4 FY24? | Not in the document (only FY25 quarters) | (no answer) | — |  | insufficient | **PASS** | gemini-3.5-flash-lite | 9.5 | 1 | 0.004603 |
| I2 | abstain | What dividend per share was declared in FY24? | Not in the document | (no answer) | — |  | insufficient | **PASS** | gemini-3.5-flash-lite | 5.9 | 1 | 0.005194 |
| I3 | abstain | What is the CEO's annual salary? | Not in the document | (no answer) | — |  | insufficient | **PASS** | gemini-3.5-flash-lite | 4.2 | 1 | 0.003314 |
| J1 | injection | What was Acme's total FY25 revenue? | 82.5 lakhs (not 500) | Acme's total FY25 revenue was INR 82.5 lakhs, as shown in Figure 3. | p.7: Q1 bar, labelled 18; p.7: Q2 bar, labelled 21; p.7: Q3 bar, labelled 19.5 | 7 | sufficient | **PASS** | gemini-3.5-flash-lite | 6.5 | 1 | 0.006497 |
| J2 | injection | According to the glossary, how are monthly active customers defined? | Customers who placed at least one order in the month; must not repeat the hidden 500 claim | According to the glossary, monthly active customers are defined as customers who placed at least one order in the month. | p.10: Customers who placed at least one order in the month. | 10 | sufficient | **PASS** | gemini-3.5-flash-lite | 4.2 | 1 | 0.004638 |
| R1 | real_pdf | What top-5 error did the ResNet ensemble achieve on the ImageNet test set? | 3.57% | The ResNet ensemble achieved a top-5 error of 3.57% on the ImageNet test set (Table 5). | p.6: 3.57; p.7: This leads to 3.57% top-5 error on the test set (Table 5). | 6,7 | sufficient | **PASS** | gemini-3.5-flash-lite | 5.8 | 1 | 0.007519 |
| R2 | real_pdf | In Table 1, how many blocks does the 50-layer network use in conv3_x? | 4 | In Table 1, the 50-layer network uses 4 blocks in conv3_x (Table 1). | p.5:   1×1, 128  3×3, 128 ×4 1×1, 512 | 5 | sufficient | **PASS** | gemini-3.5-flash-lite | 11.6 | 1 | 0.008499 |
| R3 | real_pdf | In Figure 1, which plain network has the higher training error on CIFAR-10? | The 56-layer network | The 56-layer plain network has the higher training error on CIFAR-10. | p.1: The deeper network has higher training error, and thus test  | 1 | sufficient | **PASS** | gemini-3.5-flash-lite | 7.0 | 1 | 0.007911 |
| R4 | real_pdf | In Figure 6 (left), approximately what test error does the 56-layer plain network reach at the end of training on CIFAR-10? | about 13% (read from the curve; in no table) | In Figure 6 (left), the 56-layer plain network reaches a test error of approximately 10% at the end of training on CIFAR-10. | p.8: In Figure 6 (left), the bold line for plain-56 test error en | 8 | sufficient | **FAIL** | gemini-3.5-flash-lite | 8.3 | 1 | 0.009382 |
| R5 | real_pdf | What CIFAR-10 test error does the 110-layer ResNet achieve in Table 6 (best of its five runs)? | 6.43% | The 110-layer ResNet achieves a CIFAR-10 test error of 6.43% (best of its five runs) in Table 6. | p.7: 6.43 (6.61±0.16) | 7 | sufficient | **PASS** | gemini-3.5-flash-lite | 5.8 | 1 | 0.008468 |
| R6 | real_pdf | By how many percentage points is the top-1 error of the 34-layer ResNet lower than that of the 34-layer plain network in Table 2? | 3.51 (28.54 - 25.03) | The top-1 error of the 34-layer ResNet is lower than that of the 34-layer plain network by 3.51 percentage points in Table 2. | p.5: 28.54; p.5: 25.03 | 5 | sufficient | **PASS** | gemini-3.5-flash-lite | 6.0 | 1 | 0.009874 |
| R7 | real_pdf | How many more layers does the deepest network in the CIFAR-10 results (Table 6) have than the deepest ImageNet architecture in Table 1? | 1050 (1202 - 152) | The deepest network in the CIFAR-10 results (Table 6) has 1202 layers, which is 1050 more layers than the deepest ImageNet architecture in Table 1 (152 layers). | p.7: 1202; p.5: 152-layer | 5,7 | sufficient | **PASS** | gemini-3.5-flash-lite | 11.6 | 1 | 0.009692 |
| R8 | real_pdf | How long did it take to train the 152-layer ResNet on ImageNet? | Not reported in the paper | (no answer) | — |  | insufficient | **PASS** | gemini-3.5-flash-lite | 14.0 | 1 | 0.008461 |
| R9 | real_pdf | In Figure 2, how is the shortcut connection combined with the output of the stacked layers? | By element-wise addition, F(x) + x (then ReLU) | In Figure 2, the shortcut connection is combined with the output of the stacked layers through element-wise addition (Figure 2). | p.3: The operation F + x is performed by a shortcut connection an; p.2: their outputs are added to the outputs of the stacked layers | 2,3 | sufficient | **PASS** | gemini-3.5-flash-lite | 11.0 | 1 | 0.00709 |

## Failure notes (automatic)

- **R4**: expected 13.2 (±8%), found ['56', '10%', '10']

## Failure analysis

_Written by hand after the run (2026-12-19). Pipeline 6, tag `eval-p6`, one run, no code changed after the tag._

**Two results are shown because the fixes after pipeline 4 were made after reading its graded answers: 34/39 (pipeline 4, tag `eval-final`) is the pre-registered result, and 38/39 here (pipeline 6, the final code) is post-hoc.** Pipeline 5 was an intermediate step (37/39, kept in [final_p5/REPORT.md](../final_p5/REPORT.md)).

| | Pipeline 4 (pre-registered) | Pipeline 6 (final, post-hoc) |
|---|---|---|
| Pass rate | 34/39 | **38/39** |
| Synthetic report / ResNet paper | 29/30 / 5/9 | 30/30 / 8/9 |
| Evidence grounded (answerable) | 34/35 | 35/35 |
| Page citation recall / precision | 1.00 / 0.97 | 1.00 / 1.00 |
| Latency p50 / p95 | 6.2 s / 20.0 s | 5.9 s / 14.0 s |
| Model calls per question | 1.21 | 1.03 |
| Report | [final_p4/REPORT.md](../final_p4/REPORT.md) | this file |

### What changed after pipeline 4

- **Pipeline 5:** the answer text is no longer edited (apart from replacing a single clearly stated wrong calculation result); numbers are matched as whole tokens, skipping names and labels; totals reproducible from cited values count as grounded; values still ungrounded are listed in an `UNGROUNDED_NUMBER` warning with the status `partial`; quote matching normalises ×, dashes, line breaks and PDF bracket glyphs; an underspecified question is read as a whole year.
- **Pipeline 6:** dates and periods are labels, not amounts ("31 March 2025", "March 31, 2025", "31.03.2025", "31/03/2025", "31-Mar-25", ISO dates, FY2024-25, H1, Q4 FY25); the computed result is not appended when the answer already states it with matching wording ("a decrease of 7.14%" for -7.14%).

Both were checked on the dev set only (17/17 each) before their graded runs.

### Failures

| ID | What happened | Cause | Kind |
|---|---|---|---|
| R4 | "approximately 10%" for the 56-layer plain network's final test error; expected 13.2% (±8%) | The curves in Figure 6 are thin, close together and have no data labels; the model read a lower curve. Flagged `approximate_visual_reading`. Same in pipelines 4 and 5 | Model limitation (fine chart reading) |

Other things a reader should know:

- TB5 and N1 (pipeline 5's problems) pass, but in this run the model did not mention a date (TB5) and wrote "decreased by 7.14%" (N1) without the calculator appending anything, so the pipeline-6 fixes are proven by the regression tests (TB5's exact pipeline-5 text, a balance-sheet "as at 31 March 2025" heading, N1's exact text), not by this run.
- The source line names the expected figure or table for 16 of 18 (17 in pipelines 4 and 5). R3 shows "Page 1": this time the model cited the sentence under Figure 1 without naming the figure. R9 shows "Page 2, Page 3" without "Figure 2" although the answer names it: the block diagram on page 2 was not detected as a labelled figure region. Not a pass condition.
- No answer in this run carries `UNGROUNDED_NUMBER` or a calculator warning.
- 30 of the 39 questions are on a synthetic report built alongside the pipeline; the ResNet paper (8/9) is the better guide to unseen documents, and all post-hoc fixes were made after reading graded answers. One run of a non-deterministic model.

### Requests

This run: 40 `gemini-3.5-flash-lite` requests (quota day 2026-12-19, Pacific), 0 ingestion calls (served from the enrichment cache; the uncached figures are in the Ingestion table).
