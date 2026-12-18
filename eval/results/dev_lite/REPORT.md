# Evaluation report

Generated 2026-12-19 03:44 · questions file `dev_questions.yaml` · pipeline version 3 · questions answered by `gemini-3.5-flash-lite` 16

## Summary

- **Pass rate: 16/16** (100%)
- By category: abstain 1/1, ambiguous 1/1, chart 3/3, cross_page 1/1, diagram 2/2, numeric 2/2, partial 1/1, scanned 2/2, table 2/2, text 1/1
- Page citation recall (answerable): 1.00; precision: 1.00
- Abstention: 1/1 correct abstentions; 0 answerable questions wrongly abstained
- Evidence grounded (all items verified, bbox on an expected page): 14/14
- Latency per question: p50 6.6 s, p95 16.9 s
- Model calls per question: mean 1.00; by model `gemini-3.5-flash-lite` 16
- Requests by quota day (midnight Pacific) and model: 2026-12-18 `gemini-3.5-flash-lite` 16
- Cost: paid-tier equivalent $0.0780 total, $0.0049 per question; **billed $0.00** (Gemini free tier)

## Ingestion

| Doc | Status | Pages | Model calls | Paid-tier equiv. $ | Total ms |
|---|---|---|---|---|---|
| acme | ready | 10 | 0 | 0 | 11913 |

## Results

| ID | Category | Question | Expected | Actual | Evidence | Pages | Status | Result | Model | Latency s | Calls | Cost $ (paid-tier equiv.) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| DV1 | text | How many people did the company employ at year end? | 1,240 | The company employed 1,240 people at the end of the financial year (Figure 3, Table 2). | p.1: At the end of the financial year it employed 1,240 people ac; p.6: 1,240 | 1,6 | sufficient | **PASS** | gemini-3.5-flash-lite | 6.0 | 1 | 0.003889 |
| DV2 | table | What were East region sales in FY24 H1? | 5.0 INR lakhs | East region sales in FY24 H1 were 5.0 INR lakhs, as shown in Table 1. | p.4: 5.0 | 4 | sufficient | **PASS** | gemini-3.5-flash-lite | 4.4 | 1 | 0.003516 |
| DV3 | chart | What share of revenue did the Consumer segment contribute? | 15% | The Consumer segment contributed 15% of revenue in FY25 (Figure 2). | p.3: Consumer segment pie slice, labelled 15% | 3 | sufficient | **PASS** | gemini-3.5-flash-lite | 6.7 | 1 | 0.006007 |
| DV4 | diagram | Where do goods go after the Distribution Center? | Retailers | After the Distribution Center, goods go to Retailers (Figure 4). | p.8: Distribution Center connects to Retailers in Figure 4 | 8 | sufficient | **PASS** | gemini-3.5-flash-lite | 8.9 | 1 | 0.001805 |
| DV5 | table | How many people work at Plant B? | 160 | 160 people work at Plant B, according to Table 2 on page 6. | p.6: 160 | 6 | sufficient | **PASS** | gemini-3.5-flash-lite | 4.2 | 1 | 0.003303 |
| DV6 | numeric | What were total FY24 H2 sales across all regions? | 38.4 lakhs | Total FY24 H2 sales across all regions were INR 38.4 lakhs, as reported in Table 1. | p.4: 9.5; p.4: 8.2; p.4: 5.3 | 4,5 | sufficient | **PASS** | gemini-3.5-flash-lite | 16.9 | 1 | 0.009428 |
| DV7 | abstain | How many retail stores does Acme operate? | Not in the document | The document does not state how many retail stores Acme operates. | — |  | insufficient | **PASS** | gemini-3.5-flash-lite | 6.6 | 1 | 0.003271 |
| DV8 | scanned | How are property, plant and equipment carried in the accounts? | At cost less depreciation | Property, plant and equipment are carried at cost less depreciation (Note 4, page 9). | p.9: 4. Property, plant and equipment are carried at cost less de | 9 | sufficient | **PASS** | gemini-3.5-flash-lite | 4.4 | 1 | 0.003642 |
| DV9 | chart | Approximately how many monthly active customers were there in April FY24? | about 50 thousand | In April FY24, there were 50,000 monthly active customers (Figure 1). | p.3: FY24 data point for Apr is at 50,000 customers ('000) | 3 | sufficient | **PASS** | gemini-3.5-flash-lite | 5.0 | 1 | 0.003809 |
| DV10 | chart | Which quarter of FY25 had the lowest revenue? | Q1 (INR 18 lakhs) | Q1 had the lowest revenue in FY25 at INR 18 lakhs (Figure 3). | p.7: Q1 bar is at 18 INR lakhs, Q2 at 21, Q3 at 19.5, Q4 at 24 | 7 | sufficient | **PASS** | gemini-3.5-flash-lite | 7.5 | 1 | 0.004121 |
| DV11 | diagram | Which component supplies the Warehouse? | Supplier | The Supplier supplies the Warehouse (Figure 4). | p.8: Supplier node connected to Warehouse node via an arrow point | 8 | sufficient | **PASS** | gemini-3.5-flash-lite | 5.4 | 1 | 0.004428 |
| DV12 | scanned | What do the notes say about events after the balance sheet date? | There were no material events | The notes to the accounts state that there were no material events after the balance sheet date. | p.9: 5. There were no material events after the balance sheet dat | 9 | sufficient | **PASS** | gemini-3.5-flash-lite | 4.7 | 1 | 0.003689 |
| DV13 | numeric | By how much did total sales in FY25 H2 exceed FY25 H1? | 4.5 lakhs (43.5 - 39.0) | Total sales in FY25 H2 exceeded FY25 H1 by INR 4.5 lakhs (INR 43.5 lakhs vs. INR 39.0 lakhs, Table 1). | p.5: 39.0; p.5: 43.5 | 5 | sufficient | **PASS** | gemini-3.5-flash-lite | 8.7 | 1 | 0.005729 |
| DV14 | ambiguous | How much did it increase? | needs_clarification, or two or more labelled interpretations | Depending on the metric: 1. Revenue growth target for FY2025-26 is 12% (Page 6); 2. Monthly active customers in FY25 increased by 19 thousand from April (46 thousand) to March (65 thousand) (Figure 1, Page 3). | p.6: For FY2025-26 the company targets revenue growth of 12%; p.3: FY25 monthly active customers are 46 thousand in April and 6 | 3,6 | sufficient | **PASS** | gemini-3.5-flash-lite | 10.7 | 1 | 0.0096 |
| DV15 | partial | What dividend per share did the Board declare, and how many shareholders does Acme have? | Dividend INR 2.50 per share; number of shareholders not reported | The Board declared a dividend of INR 2.50 per share, but the document does not state how many shareholders Acme has. | p.9: The Board declared a dividend of INR 2.50 per share. | 9 | partial | **PASS** | gemini-3.5-flash-lite | 8.2 | 1 | 0.00663 |
| DV16 | cross_page | What was Industrial segment revenue in FY25, in INR lakhs? | 37.1 (45% x 82.5) | Industrial segment revenue in FY25 was INR 37.125 lakhs, calculated by applying the 45% share from Figure 2 to the total full-year revenue of INR 82.5 lakhs. | p.7: Full-year revenue reached INR 82.5 lakhs.; p.3: 45% | 3,7 | sufficient | **PASS** | gemini-3.5-flash-lite | 9.1 | 1 | 0.005132 |

## Failure notes (automatic)

- none

## Failure analysis

_Written by hand after the final run._

