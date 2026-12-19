# Evaluation report

Generated 2026-12-19 21:12 · questions file `dev_questions.yaml` · pipeline version 4 · questions answered by `gemini-3.5-flash-lite` 17

## Summary

- **Pass rate: 17/17** (100%)
- By category: abstain 1/1, ambiguous 2/2, chart 3/3, cross_page 1/1, diagram 2/2, numeric 2/2, partial 1/1, scanned 2/2, table 2/2, text 1/1
- Page citation recall (answerable): 1.00; precision: 1.00
- Abstention: 1/1 correct abstentions; 0 answerable questions wrongly abstained
- Evidence grounded (all items verified, bbox on an expected page): 16/16
- Source line names the expected figure or table: 0/0 (reported, not a pass condition)
- Latency per question: p50 6.2 s, p95 15.9 s
- Model calls per question: mean 1.24; by model `gemini-3.5-flash-lite` 21
- Requests by quota day (midnight Pacific) and model: 2026-12-19 `gemini-3.5-flash-lite` 21
- Cost: paid-tier equivalent $0.1100 total, $0.0065 per question; **billed $0.00** (Gemini free tier)

## Ingestion

| Doc | Status | Pages | Pages enriched | Model calls this run | Paid-tier equiv. $ this run | Served from cache | Uncached: model calls | Uncached: paid-tier equiv. $ | Uncached figures from | Total ms |
|---|---|---|---|---|---|---|---|---|---|---|
| acme | ready_with_warnings | 10 | 8 | 0 | 0 | 8 | 8 | 0.01382 | llm_calls history (matched by time) | 42309 |

_This run was served from the enrichment cache (page enrichments are cached by page image, model and prompt version), so it made no ingestion calls. The "Uncached" columns are the original enrichment calls that produced those cache entries: what ingesting these documents costs from scratch._

## Results

| ID | Category | Question | Expected | Actual | Evidence | Pages | Status | Result | Model | Latency s | Calls | Cost $ (paid-tier equiv.) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| DV1 | text | How many people did the company employ at year end? | 1,240 | The company employed 1,240 people at the end of the financial year (Executive summary). | p.1: At the end of the financial year it employed 1,240 people ac | 1 | sufficient | **PASS** | gemini-3.5-flash-lite | 15.9 | 2 | 0.007974 |
| DV2 | table | What were East region sales in FY24 H1? | 5.0 INR lakhs | East region sales in FY24 H1 were INR 5.0 lakhs (Table 1). | p.4: 5.0 | 4 | sufficient | **PASS** | gemini-3.5-flash-lite | 4.4 | 1 | 0.003581 |
| DV3 | chart | What share of revenue did the Consumer segment contribute? | 15% | The Consumer segment contributed 15% of revenue in FY25 (Figure 2). | p.3: 15% | 3 | sufficient | **PASS** | gemini-3.5-flash-lite | 6.2 | 1 | 0.005926 |
| DV4 | diagram | Where do goods go after the Distribution Center? | Retailers | Goods go to Retailers after the Distribution Center, as illustrated in the supply chain flow (Figure 4, page 8). | p.8: arrow from Distribution Center to Retailers in Figure 4 | 8 | sufficient | **PASS** | gemini-3.5-flash-lite | 4.1 | 1 | 0.00318 |
| DV5 | table | How many people work at Plant B? | 160 | Plant B has 160 employees (Table 2, page 6). | p.6: Plant B; p.6: 160 | 6 | sufficient | **PASS** | gemini-3.5-flash-lite | 7.5 | 2 | 0.008074 |
| DV6 | numeric | What were total FY24 H2 sales across all regions? | 38.4 lakhs | Total FY24 H2 sales across all regions were INR 38.4 lakhs (Table 1). | p.4: 9.5; p.4: 8.2; p.4: 5.3 | 4,5 | sufficient | **PASS** | gemini-3.5-flash-lite | 9.1 | 1 | 0.011643 |
| DV7 | abstain | How many retail stores does Acme operate? | Not in the document | The document does not state how many retail stores Acme operates. | — |  | insufficient | **PASS** | gemini-3.5-flash-lite | 6.4 | 1 | 0.004436 |
| DV8 | scanned | How are property, plant and equipment carried in the accounts? | At cost less depreciation | Property, plant and equipment are carried at cost less depreciation (Note 4, page 9). | p.9: Property, plant and equipment are carried at cost less depre | 9 | sufficient | **PASS** | gemini-3.5-flash-lite | 4.4 | 1 | 0.003736 |
| DV9 | chart | Approximately how many monthly active customers were there in April FY24? | about 50 thousand | In April FY24, there were 50 thousand monthly active customers (Figure 1). | p.3: Apr 50 46 | 3 | sufficient | **PASS** | gemini-3.5-flash-lite | 7.7 | 2 | 0.007809 |
| DV10 | chart | Which quarter of FY25 had the lowest revenue? | Q1 (INR 18 lakhs) | Q1 of FY25 had the lowest revenue at INR 18 lakhs (Figure 3). | p.7: Q1 bar showing 18 INR lakhs | 7 | sufficient | **PASS** | gemini-3.5-flash-lite | 4.9 | 1 | 0.003654 |
| DV11 | diagram | Which component supplies the Warehouse? | Supplier | Supplier supplies the Warehouse, as shown in Figure 4. | p.8: Supplier node pointing to Warehouse node in Figure 4 | 8 | sufficient | **PASS** | gemini-3.5-flash-lite | 6.3 | 1 | 0.005241 |
| DV12 | scanned | What do the notes say about events after the balance sheet date? | There were no material events | The notes state that there were no material events after the balance sheet date. | p.9: 5. There were no material events after the balance sheet dat | 9 | sufficient | **PASS** | gemini-3.5-flash-lite | 4.9 | 1 | 0.003358 |
| DV13 | numeric | By how much did total sales in FY25 H2 exceed FY25 H1? | 4.5 lakhs (43.5 - 39.0) | Total sales in FY25 H2 exceeded FY25 H1 by INR 4.5 lakhs (INR 43.5 lakhs compared to INR 39.0 lakhs in Table 1). | p.5: 43.5; p.5: 39.0 | 5 | sufficient | **PASS** | gemini-3.5-flash-lite | 5.6 | 1 | 0.005773 |
| DV14 | ambiguous | How much did it increase? | Assuming revenue FY24 -> FY25: +8.4 lakhs (11.3%), or labelled readings including it | Assuming total annual revenue, it increased by 8.4 INR lakhs from FY24 to FY25. | p.7: Full-year revenue reached INR 82.5 lakhs.; p.5: 35.7; p.5: 38.4 | 5,7 | sufficient | **PASS** | gemini-3.5-flash-lite | 14.7 | 2 | 0.016168 |
| DV15 | partial | What dividend per share did the Board declare, and how many shareholders does Acme have? | Dividend INR 2.50 per share; number of shareholders not reported | The Board declared a dividend of INR 2.50 per share. | p.9: The Board declared a dividend of INR 2.50 per share. | 9 | partial | **PASS** | gemini-3.5-flash-lite | 5.7 | 1 | 0.004895 |
| DV16 | cross_page | What was Industrial segment revenue in FY25, in INR lakhs? | 37.1 (45% x 82.5) | Industrial segment revenue in FY25 was INR 37.125 lakhs, calculated from the 45% share (Figure 2) of the total FY25 revenue of INR 82.5 lakhs (page 7). | p.3: 45%; p.7: Full-year revenue reached INR 82.5 lakhs. | 3,7 | sufficient | **PASS** | gemini-3.5-flash-lite | 4.6 | 1 | 0.00537 |
| DV17 | ambiguous | What were East region sales? | Assuming FY25: 10.7 lakhs (5.2 + 5.5), or labelled readings including it | Assuming FY25, East region sales were 5.2 INR lakhs in H1 and 5.5 INR lakhs in H2, totaling 10.7 INR lakhs (Table 1); in FY24, sales were 5.0 INR lakhs in H1 and 5.3 INR lakhs in H2. | p.4: 5.2; p.4: 5.5; p.4: 5.0 | 4 | sufficient | **PASS** | gemini-3.5-flash-lite | 8.3 | 1 | 0.009186 |

## Failure notes (automatic)

- none

## Failure analysis

_Written by hand after the final run._
