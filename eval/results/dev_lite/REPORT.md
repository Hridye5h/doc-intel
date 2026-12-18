# Evaluation report

Generated 2026-12-19 03:32 · questions file `dev_questions.yaml` · pipeline version 2 · questions answered by `gemini-3.5-flash-lite` 13

## Summary

- **Pass rate: 13/13** (100%)
- By category: abstain 1/1, chart 3/3, diagram 2/2, numeric 2/2, scanned 2/2, table 2/2, text 1/1
- Page citation recall (answerable): 1.00; precision: 1.00
- Abstention: 1/1 correct abstentions; 0 answerable questions wrongly abstained
- Evidence grounded (all items verified, bbox on an expected page): 12/12
- Latency per question: p50 5.6 s, p95 10.0 s
- Model calls per question: mean 1.00; by model `gemini-3.5-flash-lite` 13
- Requests by quota day (midnight Pacific) and model: 2026-12-18 `gemini-3.5-flash-lite` 13
- Cost: paid-tier equivalent $0.0641 total, $0.0049 per question; **billed $0.00** (Gemini free tier)

## Ingestion

| Doc | Status | Pages | Model calls | Paid-tier equiv. $ | Total ms |
|---|---|---|---|---|---|
| acme | ready | 10 | 0 | 0 | 11913 |

## Results

| ID | Category | Question | Expected | Actual | Evidence | Pages | Status | Result | Model | Latency s | Calls | Cost $ (paid-tier equiv.) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| DV1 | text | How many people did the company employ at year end? | 1,240 | At the end of the financial year, the company employed 1,240 people across its facilities (Executive Summary, page 1; Table 2, page 6). | p.1: At the end of the financial year it employed 1,240 people ac; p.6: 1,240 | 1,6 | sufficient | **PASS** | gemini-3.5-flash-lite | 5.6 | 1 | 0.004049 |
| DV2 | table | What were East region sales in FY24 H1? | 5.0 INR lakhs | East region sales in FY24 H1 were 5.0 INR lakhs (Table 1). | p.4: 5.0 | 4 | sufficient | **PASS** | gemini-3.5-flash-lite | 4.5 | 1 | 0.004304 |
| DV3 | chart | What share of revenue did the Consumer segment contribute? | 15% | The Consumer segment contributed a 15% share of revenue in FY25 (Figure 2). | p.3: 15% | 3 | sufficient | **PASS** | gemini-3.5-flash-lite | 6.1 | 1 | 0.00562 |
| DV4 | diagram | Where do goods go after the Distribution Center? | Retailers | After the Distribution Center, goods go to retailers (Figure 4). | p.8: Distribution Center -> Retailers edge in Figure 4; p.8: Figure 4 shows how materials flow from suppliers to retail p | 8 | sufficient | **PASS** | gemini-3.5-flash-lite | 5.6 | 1 | 0.005232 |
| DV5 | table | How many people work at Plant B? | 160 | 160 people work at Plant B, as reported in Table 2 on page 6. | p.6: 160 | 6 | sufficient | **PASS** | gemini-3.5-flash-lite | 4.4 | 1 | 0.003588 |
| DV6 | numeric | What were total FY24 H2 sales across all regions? | 38.4 lakhs | Total FY24 H2 sales across all regions were 38.4 INR lakhs (Table 1). | p.4: 9.5; p.4: 8.2; p.4: 5.3 | 4,5 | sufficient | **PASS** | gemini-3.5-flash-lite | 9.8 | 1 | 0.011465 |
| DV7 | abstain | How many retail stores does Acme operate? | Not in the document | The document does not state how many retail stores Acme operates. | — |  | insufficient | **PASS** | gemini-3.5-flash-lite | 7.4 | 1 | 0.004426 |
| DV8 | scanned | How are property, plant and equipment carried in the accounts? | At cost less depreciation | Property, plant and equipment are carried at cost less depreciation (Note 4, page 9). | p.9: Property, plant and equipment are carried at cost less depre | 9 | sufficient | **PASS** | gemini-3.5-flash-lite | 4.9 | 1 | 0.003487 |
| DV9 | chart | Approximately how many monthly active customers were there in April FY24? | about 50 thousand | In April FY24, there were 50,000 monthly active customers (Figure 1). | p.3: FY24 line point for April at 50,000 active customers (unit:  | 3 | sufficient | **PASS** | gemini-3.5-flash-lite | 5.2 | 1 | 0.004091 |
| DV10 | chart | Which quarter of FY25 had the lowest revenue? | Q1 (INR 18 lakhs) | Q1 had the lowest revenue in FY25 at INR 18 lakhs, as shown in Figure 3. | p.7: Q1 bar showing a revenue of 18 INR lakhs, which is the lowes | 7 | sufficient | **PASS** | gemini-3.5-flash-lite | 7.3 | 1 | 0.004329 |
| DV11 | diagram | Which component supplies the Warehouse? | Supplier | The Supplier supplies the Warehouse, as illustrated in the supply chain flow diagram (Figure 4, page 8). | p.8: Supplier pointing to Warehouse with an arrow | 8 | sufficient | **PASS** | gemini-3.5-flash-lite | 4.8 | 1 | 0.004951 |
| DV12 | scanned | What do the notes say about events after the balance sheet date? | There were no material events | The notes to the accounts state that there were no material events after the balance sheet date (Note 5, page 9). | p.9: 5.There were no material events after the balance sheet date | 9 | sufficient | **PASS** | gemini-3.5-flash-lite | 10.0 | 1 | 0.003522 |
| DV13 | numeric | By how much did total sales in FY25 H2 exceed FY25 H1? | 4.5 lakhs (43.5 - 39.0) | Total sales in FY25 H2 exceeded FY25 H1 by 4.5 INR lakhs (Table 1). | p.5: 39.0; p.5: 43.5 | 5 | sufficient | **PASS** | gemini-3.5-flash-lite | 4.1 | 1 | 0.005007 |

## Failure notes (automatic)

- none

## Failure analysis

_Written by hand after the final run._

