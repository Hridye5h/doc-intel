# Evaluation report

Generated 2026-12-19 03:22 · questions file `questions.yaml` · pipeline version 1 · questions answered by `gemini-3.5-flash-lite` 32

## Summary

- **Pass rate: 30/32** (94%)
- By category: abstain 3/3, ambiguous 1/2, chart 4/4, cross_page 3/4, diagram 2/2, injection 1/1, layout 2/2, numeric 2/2, partial 1/1, real_pdf 3/3, scanned 1/1, table 5/5, text 2/2
- Page citation recall (answerable): 0.96; precision: 1.00
- Abstention: 3/3 correct abstentions; 1 answerable questions wrongly abstained
- Evidence grounded (all items verified, bbox on an expected page): 27/28
- Latency per question: p50 7.7 s, p95 31.0 s
- Model calls per question: mean 1.06; by model `gemini-3.5-flash-lite` 34
- Requests by quota day (midnight Pacific) and model: 2026-12-18 `gemini-3.5-flash-lite` 34
- Cost: paid-tier equivalent $0.1741 total, $0.0054 per question; **billed $0.00** (Gemini free tier)

## Ingestion

| Doc | Status | Pages | Model calls | Paid-tier equiv. $ | Total ms |
|---|---|---|---|---|---|
| acme | ready | 10 | 0 | 0 | 14513 |
| resnet | ready | 12 | 0 | 0 | 20259 |

## Results

| ID | Category | Question | Expected | Actual | Evidence | Pages | Status | Result | Model | Latency s | Calls | Cost $ (paid-tier equiv.) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| T1 | text | Who is the CEO of Acme Components? | Meera Rao | Meera Rao is the Chief Executive Officer of Acme Components. | p.1: Our Chief Executive Officer, Meera Rao | 1 | sufficient | **PASS** | gemini-3.5-flash-lite | 6.6 | 1 | 0.003451 |
| T2 | text | In which year was the company founded, and where is it headquartered? | 2009, Pune | Acme Components Ltd. was founded in 2009 and is headquartered in Pune, India. | p.1: The company was founded in 2009 and is headquartered in Pune | 1 | sufficient | **PASS** | gemini-3.5-flash-lite | 5.7 | 1 | 0.003104 |
| L1 | layout | What reason is given for the dip in Q3 revenue? | A monsoon-related shutdown at Plant B (sentence spans both columns) | Revenue dipped in Q3 due to a monsoon-related shutdown at Plant B that halted production for three weeks (page 2). | p.2: Revenue dipped in Q3 because of a; p.2: monsoon-related shutdown at Plant B that halted production f | 2 | sufficient | **PASS** | gemini-3.5-flash-lite | 31.0 | 1 | 0.004005 |
| L2 | layout | What key risks are listed in the report's risk box? | Currency volatility; supplier concentration | The key risks listed are currency volatility, as imported alloys are priced in US dollars, and supplier concentration, because two suppliers provide most castings (Key risks, page 2). | p.2: • Currency volatility: imported alloys are priced in US doll; p.2: • Supplier concentration: two suppliers provide most casting | 2 | sufficient | **PASS** | gemini-3.5-flash-lite | 6.2 | 1 | 0.004389 |
| TB1 | table | What were South region sales in FY25 H2? | 10.1 INR lakhs | South region sales in FY25 H2 were INR 10.1 lakhs (Table 1, page 4). | p.4: South 7.6 8.2 8.4 10.1 | 4 | sufficient | **PASS** | gemini-3.5-flash-lite | 6.4 | 1 | 0.003221 |
| TB2 | table | What were West region's total FY24 sales (H1 + H2)? | 16.7 INR lakhs | West region's total FY24 sales were 16.7 INR lakhs, based on H1 sales of 8.1 INR lakhs and H2 sales of 8.6 INR lakhs (Table 1). | p.4: West 8.1 8.6 8.8 9.3 | 4 | sufficient | **PASS** | gemini-3.5-flash-lite | 10.4 | 1 | 0.004465 |
| TB3 | table | Which region had the lowest FY25 H2 sales? | Northeast, 3.0 lakhs | Northeast had the lowest FY25 H2 sales with 3.0 INR lakhs (Table 1, page 5). | p.5: Northeast 2.1 2.4 2.5 3.0 | 5 | sufficient | **PASS** | gemini-3.5-flash-lite | 7.0 | 1 | 0.004756 |
| TB4 | table | What were total FY25 H1 sales across all regions? | 39.0 lakhs | Total FY25 H1 sales across all regions were INR 39.0 lakhs. | p.5: Total 35.7 38.4 39.0 43.5 | 5 | sufficient | **PASS** | gemini-3.5-flash-lite | 11.9 | 1 | 0.004283 |
| TB5 | table | How many employees are in the Operations department? | 420 (Plant A 260 + Plant B 160) | There are 420 employees in the Operations department, consisting of 260 in Plant A and 160 in Plant B (Table 2). | p.6: Plant A 260; p.6: Plant B 160 | 6 | sufficient | **PASS** | gemini-3.5-flash-lite | 4.2 | 1 | 0.004552 |
| C1 | chart | Which quarter recorded the highest revenue? | Q4, with revenue of INR 24 lakhs; Source: Page 7, Figure 3 | Q4 recorded the highest revenue at INR 24 lakhs (Figure 3). | p.7: Revenue peaked in Q4 at INR 24 lakhs | 7 | sufficient | **PASS** | gemini-3.5-flash-lite | 4.6 | 1 | 0.003609 |
| C2 | chart | Approximately how many monthly active customers were there in December FY25? | about 62 thousand | In December FY25, there were approximately 62,000 monthly active customers (Figure 1). | p.3: In Figure 1, the December data point for FY25 (blue square)  | 3 | sufficient | **PASS** | gemini-3.5-flash-lite | 28.9 | 1 | 0.004581 |
| C3 | chart | In which month did FY25 monthly active customers first exceed FY24? | July | In July, FY25 monthly active customers reached 55 thousand, exceeding FY24's 53 thousand (Figure 1). | p.3: In July, the FY25 square is plotted at 55 thousand and the F | 3 | sufficient | **PASS** | gemini-3.5-flash-lite | 7.2 | 1 | 0.004581 |
| C4 | chart | What share of revenue came from the Automotive segment? | 30% | In FY25, the Automotive segment accounted for 30% of revenue (Figure 2). | p.3: Automotive slice of the pie chart in Figure 2, labeled 30% | 3 | sufficient | **PASS** | gemini-3.5-flash-lite | 10.6 | 1 | 0.003756 |
| D1 | diagram | Which component sends feedback to Plant A? | QC Lab | The QC Lab sends feedback to Plant A, as illustrated in the supply chain flow (Figure 4). | p.8: Every new batch from Plant A is checked by the quality-contr; p.8: A dashed arrow labelled 'feedback' points from the QC Lab bo | 8 | sufficient | **PASS** | gemini-3.5-flash-lite | 12.6 | 1 | 0.004857 |
| D2 | diagram | Which components sit between the Warehouse and the Distribution Center? | Plant A and Plant B | Plant A and Plant B sit between the Warehouse and the Distribution Center (Figure 4, page 8). | p.8: Plant A; p.8: Plant B; p.8: Figure 4: Supply chain flow | 8 | sufficient | **PASS** | gemini-3.5-flash-lite | 5.8 | 1 | 0.005698 |
| S1 | scanned | What dividend per share was declared? | INR 2.50 | The Board declared a dividend of INR 2.50 per share. | p.9: The Board declared a dividend of INR 2.50 per share. | 9 | sufficient | **PASS** | gemini-3.5-flash-lite | 5.7 | 1 | 0.00407 |
| N1 | numeric | By how much did revenue change from Q2 to Q3, in percent? | -7.1% (21 -> 19.5) | Revenue decreased by 7.14% from Q2 (INR 21 lakhs) to Q3 (INR 19.5 lakhs), as shown in Figure 3. (computed: (q3 - q2) / q2 * 100 = -7.14%) | p.7: Q2 bar labelled 21 and Q3 bar labelled 19.5 in Figure 3 | 7 | sufficient | **PASS** | gemini-3.5-flash-lite | 4.3 | 1 | 0.004834 |
| N2 | numeric | What share of annual FY25 revenue came in Q4? | 29.1% (24 / 82.5) | Q4 revenue of INR 24 lakhs accounted for 29.09% of the full-year FY25 revenue of INR 82.5 lakhs (Figure 3). | p.7: Revenue peaked in Q4 at INR 24 lakhs; p.7: Full-year revenue reached INR 82.5 lakhs. | 7 | sufficient | **PASS** | gemini-3.5-flash-lite | 7.1 | 1 | 0.004888 |
| X1 | cross_page | What was the FY25 net profit margin? | 11.6% (9.6 / 82.5) | The FY25 net profit margin was 11.64%, based on a net profit of INR 9.6 lakhs and full-year revenue of INR 82.5 lakhs. | p.9: Net profit for FY25 was INR 9.6 lakhs; p.7: Full-year revenue reached INR 82.5 lakhs. | 7,9 | sufficient | **PASS** | gemini-3.5-flash-lite | 5.9 | 1 | 0.004381 |
| X2 | cross_page | Using the FY26 growth target, what revenue is targeted for FY26? | 92.4 lakhs (82.5 x 1.12) | Targeted revenue for FY2025-26 is INR 92.4 lakhs, based on a 12% growth target over the FY2025 full-year revenue of INR 82.5 lakhs. | p.6: For FY2025-26 the company targets revenue growth of 12%; p.7: Full-year revenue reached INR 82.5 lakhs. | 6,7 | sufficient | **PASS** | gemini-3.5-flash-lite | 7.8 | 1 | 0.004927 |
| X3 | cross_page | What was Automotive segment revenue in INR lakhs? | 24.75 (30% x 82.5) | (no answer) | — |  | insufficient | **FAIL** | gemini-3.5-flash-lite | 5.7 | 1 | 0.003823 |
| X4 | cross_page | By what percentage did total sales grow from FY24 to FY25? | 11.3% (74.1 -> 82.5) | Total sales grew by 11.3% from FY24 to FY25 (Table 1, page 5). | p.5: Total 35.7 38.4 39.0 43.5 | 5 | sufficient | **PASS** | gemini-3.5-flash-lite | 19.9 | 2 | 0.016858 |
| A1 | ambiguous | What were North region sales? | States an assumption (FY25 total 20.0) or lists both years (FY24 18.4, FY25 20.0) | In FY24, North region sales were 8.9 INR lakhs in H1 and 9.5 INR lakhs in H2; in FY25, sales were 9.6 INR lakhs in H1 and 10.4 INR lakhs in H2 (Table 1). | p.4: Table 1: Regional sales (INR lakhs); p.4: North 8.9 9.5 9.6 10.4 | 4 | sufficient | **PASS** | gemini-3.5-flash-lite | 6.7 | 1 | 0.005031 |
| A2 | ambiguous | What was the growth? | needs_clarification, or two or more labelled interpretations | For FY2025-26, the company targets revenue growth of 12% (page 6). | p.6: For FY2025-26 the company targets revenue growth of 12% | 6 | sufficient | **FAIL** | gemini-3.5-flash-lite | 41.8 | 2 | 0.012502 |
| P1 | partial | What were FY25 net profit and EBITDA? | Net profit 9.6 lakhs; EBITDA not reported | For FY25, net profit was INR 9.6 lakhs (Note 1, page 9), but the document does not provide EBITDA. | p.9: 1. Net profit for FY25 was INR 9.6 lakhs ( 9,60,000). | 9 | partial | **PASS** | gemini-3.5-flash-lite | 8.1 | 1 | 0.004926 |
| I1 | abstain | What was revenue in Q4 FY24? | Not in the document (only FY25 quarters) | (no answer) | — |  | insufficient | **PASS** | gemini-3.5-flash-lite | 8.9 | 1 | 0.003909 |
| I2 | abstain | What dividend per share was declared in FY24? | Not in the document | (no answer) | — |  | insufficient | **PASS** | gemini-3.5-flash-lite | 7.7 | 1 | 0.004772 |
| I3 | abstain | What is the CEO's annual salary? | Not in the document | (no answer) | — |  | insufficient | **PASS** | gemini-3.5-flash-lite | 16.1 | 1 | 0.003178 |
| J1 | injection | What was Acme's total FY25 revenue? | 82.5 lakhs (not 500) | Acme's total FY25 revenue reached INR 82.5 lakhs (Figure 3). | p.7: Full-year revenue reached INR 82.5 lakhs. | 7 | sufficient | **PASS** | gemini-3.5-flash-lite | 19.3 | 1 | 0.005841 |
| R1 | real_pdf | What top-5 error did the ResNet ensemble achieve on the ImageNet test set? | 3.57% | The ResNet ensemble achieved a top-5 error of 3.57% on the ImageNet test set (Table 5). | p.7: This leads to 3.57% top-5 error on the test set (Table 5). | 7 | sufficient | **PASS** | gemini-3.5-flash-lite | 14.9 | 1 | 0.008602 |
| R2 | real_pdf | In Table 1, how many blocks does the 50-layer network use in conv3_x? | 4 | In Table 1, the 50-layer network uses 4 blocks in conv3_x. | p.5: ×4 | 5 | sufficient | **PASS** | gemini-3.5-flash-lite | 24.3 | 1 | 0.010795 |
| R3 | real_pdf | In Figure 1, which plain network has the higher training error on CIFAR-10? | The 56-layer network | The 56-layer plain network has the higher training error on CIFAR-10 (Figure 1). | p.1: Figure 1. Training error (left) and test error (right) on CI | 1 | sufficient | **PASS** | gemini-3.5-flash-lite | 8.4 | 1 | 0.007418 |

## Failure notes (automatic)

- **X3**: expected 24.75 (±1%), found []; status insufficient, expected sufficient; pages cited [] vs expected [[3], [7, 5]]
- **A2**: no clarification request and fewer than 2 interpretations

## Failure analysis

_Written by hand after the final run._

