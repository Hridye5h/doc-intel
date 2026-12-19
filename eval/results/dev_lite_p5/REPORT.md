# Evaluation report

Generated 2026-12-19 21:47 · questions file `dev_questions.yaml` · pipeline version 5 · questions answered by `gemini-3.5-flash-lite` 17

## Summary

- **Pass rate: 17/17** (100%)
- By category: abstain 1/1, ambiguous 2/2, chart 3/3, cross_page 1/1, diagram 2/2, numeric 2/2, partial 1/1, scanned 2/2, table 2/2, text 1/1
- Page citation recall (answerable): 1.00; precision: 0.97
- Abstention: 1/1 correct abstentions; 0 answerable questions wrongly abstained
- Evidence grounded (all items verified, bbox on an expected page): 16/16
- Source line names the expected figure or table: 0/0 (reported, not a pass condition)
- Latency per question: p50 7.2 s, p95 19.1 s
- Model calls per question: mean 1.06; by model `gemini-3.5-flash-lite` 18
- Requests by quota day (midnight Pacific) and model: 2026-12-19 `gemini-3.5-flash-lite` 18
- Cost: paid-tier equivalent $0.0945 total, $0.0056 per question; **billed $0.00** (Gemini free tier)

## Ingestion

| Doc | Status | Pages | Pages enriched | Model calls this run | Paid-tier equiv. $ this run | Served from cache | Uncached: model calls | Uncached: paid-tier equiv. $ | Uncached figures from | Total ms |
|---|---|---|---|---|---|---|---|---|---|---|
| acme | ready_with_warnings | 10 | 8 | 0 | 0 | 8 | 8 | 0.01382 | llm_calls history (matched by time) | 42309 |

_This run was served from the enrichment cache (page enrichments are cached by page image, model and prompt version), so it made no ingestion calls. The "Uncached" columns are the original enrichment calls that produced those cache entries: what ingesting these documents costs from scratch._

## Results

| ID | Category | Question | Expected | Actual | Evidence | Pages | Status | Result | Model | Latency s | Calls | Cost $ (paid-tier equiv.) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| DV1 | text | How many people did the company employ at year end? | 1,240 | At the end of FY2024-25, the company employed 1,240 people. | p.1: At the end of the financial year it employed 1,240 people ac; p.6: 1,240 | 1,6 | sufficient | **PASS** | gemini-3.5-flash-lite | 6.0 | 1 | 0.004007 |
| DV2 | table | What were East region sales in FY24 H1? | 5.0 INR lakhs | East region sales in FY24 H1 were INR 5.0 lakhs (Table 1). | p.4: 5.0 | 4 | sufficient | **PASS** | gemini-3.5-flash-lite | 7.1 | 1 | 0.003324 |
| DV3 | chart | What share of revenue did the Consumer segment contribute? | 15% | The Consumer segment contributed a 15% share of revenue (Figure 2), amounting to INR 12.38 lakhs based on the full-year revenue of INR 82.5 lakhs. | p.3: Consumer slice labelled 15%; p.7: Full-year revenue reached INR 82.5 lakhs. | 3,7 | sufficient | **PASS** | gemini-3.5-flash-lite | 8.8 | 1 | 0.008298 |
| DV4 | diagram | Where do goods go after the Distribution Center? | Retailers | Goods go to retailers after the Distribution Center, as shown in Figure 4. | p.8: Distribution Center -> Retailers edge in Figure 4; p.8: Figure 4 shows how materials flow from suppliers to retail p | 8 | sufficient | **PASS** | gemini-3.5-flash-lite | 3.8 | 1 | 0.003657 |
| DV5 | table | How many people work at Plant B? | 160 | Plant B has a headcount of 160 employees (Table 2). | p.6: 160 | 6 | sufficient | **PASS** | gemini-3.5-flash-lite | 10.9 | 2 | 0.00829 |
| DV6 | numeric | What were total FY24 H2 sales across all regions? | 38.4 lakhs | Total FY24 H2 sales across all regions were INR 38.4 lakhs (Table 1). | p.4: 9.5; p.4: 8.2; p.4: 5.3 | 4,5 | sufficient | **PASS** | gemini-3.5-flash-lite | 6.6 | 1 | 0.008425 |
| DV7 | abstain | How many retail stores does Acme operate? | Not in the document | (no answer) | — |  | insufficient | **PASS** | gemini-3.5-flash-lite | 7.2 | 1 | 0.003621 |
| DV8 | scanned | How are property, plant and equipment carried in the accounts? | At cost less depreciation | Property, plant and equipment are carried at cost less depreciation (Note 4, page 9). | p.9: 4. Property, plant and equipment are carried at cost less de | 9 | sufficient | **PASS** | gemini-3.5-flash-lite | 5.0 | 1 | 0.003686 |
| DV9 | chart | Approximately how many monthly active customers were there in April FY24? | about 50 thousand | In April FY24, there were 50,000 monthly active customers (Figure 1). | p.3: April FY24 point on the line chart at 50 thousand customers | 3 | sufficient | **PASS** | gemini-3.5-flash-lite | 5.0 | 1 | 0.004451 |
| DV10 | chart | Which quarter of FY25 had the lowest revenue? | Q1 (INR 18 lakhs) | Q1 of FY25 had the lowest revenue at INR 18 lakhs, as shown in Figure 3. | p.7: Q1 bar showing 18 INR lakhs, which is the lowest among all q | 7 | sufficient | **PASS** | gemini-3.5-flash-lite | 7.4 | 1 | 0.004608 |
| DV11 | diagram | Which component supplies the Warehouse? | Supplier | The Supplier supplies the Warehouse, as illustrated in the supply chain flow (Figure 4). | p.8: An arrow points from the Supplier node to the Warehouse node | 8 | sufficient | **PASS** | gemini-3.5-flash-lite | 7.8 | 1 | 0.005531 |
| DV12 | scanned | What do the notes say about events after the balance sheet date? | There were no material events | The notes state that there were no material events after the balance sheet date (Note 5, page 9). | p.9: 5. There were no material events after the balance sheet dat | 9 | sufficient | **PASS** | gemini-3.5-flash-lite | 5.6 | 1 | 0.003628 |
| DV13 | numeric | By how much did total sales in FY25 H2 exceed FY25 H1? | 4.5 lakhs (43.5 - 39.0) | Total sales in FY25 H2 exceeded FY25 H1 by INR 4.5 lakhs (Table 1). | p.5: 39.0; p.5: 43.5 | 5 | sufficient | **PASS** | gemini-3.5-flash-lite | 10.3 | 1 | 0.005499 |
| DV14 | ambiguous | How much did it increase? | Assuming revenue FY24 -> FY25: +8.4 lakhs (11.3%), or labelled readings including it | Assuming total annual revenue, revenue increased by INR 8.4 lakhs (from INR 74.1 lakhs in FY24 to INR 82.5 lakhs in FY25). | p.5: 35.7; p.5: 38.4; p.7: Full-year revenue reached INR 82.5 lakhs. | 5,7 | sufficient | **PASS** | gemini-3.5-flash-lite | 19.1 | 1 | 0.007656 |
| DV15 | partial | What dividend per share did the Board declare, and how many shareholders does Acme have? | Dividend INR 2.50 per share; number of shareholders not reported | The Board declared a dividend of INR 2.50 per share, but the document does not state the number of shareholders Acme has. | p.9: 2. The Board declared a dividend of INR 2.50 per share. | 9 | partial | **PASS** | gemini-3.5-flash-lite | 11.9 | 1 | 0.006112 |
| DV16 | cross_page | What was Industrial segment revenue in FY25, in INR lakhs? | 37.1 (45% x 82.5) | Industrial segment revenue in FY25 was 37.125 INR lakhs, calculated from the 45% revenue share (Figure 2) and total FY25 revenue of INR 82.5 lakhs (Figure 3). | p.3: Industrial slice labelled 45%; p.7: Full-year revenue reached INR 82.5 lakhs. | 3,7 | sufficient | **PASS** | gemini-3.5-flash-lite | 10.6 | 1 | 0.006717 |
| DV17 | ambiguous | What were East region sales? | Assuming FY25: 10.7 lakhs (5.2 + 5.5), or labelled readings including it | Assuming FY25 full year sales, East region sales were 10.7 INR lakhs (Table 1); sales were 5.0 INR lakhs in FY24 H1, 5.3 INR lakhs in FY24 H2, 5.2 INR lakhs in FY25 H1, and 5.5 INR lakhs in FY25 H2. | p.4: 5.2; p.4: 5.5; p.4: 5.0 | 4 | sufficient | **PASS** | gemini-3.5-flash-lite | 6.9 | 1 | 0.007036 |

## Failure notes (automatic)

- none

## Failure analysis

_Written by hand after the final run._
