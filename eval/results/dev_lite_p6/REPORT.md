# Evaluation report

Generated 2026-12-19 22:57 · questions file `dev_questions.yaml` · pipeline version 6 · questions answered by `gemini-3.5-flash-lite` 17

## Summary

- **Pass rate: 17/17** (100%)
- By category: abstain 1/1, ambiguous 2/2, chart 3/3, cross_page 1/1, diagram 2/2, numeric 2/2, partial 1/1, scanned 2/2, table 2/2, text 1/1
- Page citation recall (answerable): 1.00; precision: 1.00
- Abstention: 1/1 correct abstentions; 0 answerable questions wrongly abstained
- Evidence grounded (all items verified, bbox on an expected page): 16/16
- Source line names the expected figure or table: 0/0 (reported, not a pass condition)
- Latency per question: p50 5.2 s, p95 15.7 s
- Model calls per question: mean 1.06; by model `gemini-3.5-flash-lite` 18
- Requests by quota day (midnight Pacific) and model: 2026-12-19 `gemini-3.5-flash-lite` 18
- Cost: paid-tier equivalent $0.1044 total, $0.0061 per question; **billed $0.00** (Gemini free tier)

## Ingestion

| Doc | Status | Pages | Pages enriched | Model calls this run | Paid-tier equiv. $ this run | Served from cache | Uncached: model calls | Uncached: paid-tier equiv. $ | Uncached figures from | Total ms |
|---|---|---|---|---|---|---|---|---|---|---|
| acme | ready_with_warnings | 10 | 8 | 0 | 0 | 8 | 8 | 0.01382 | llm_calls history (matched by time) | 42309 |

_This run was served from the enrichment cache (page enrichments are cached by page image, model and prompt version), so it made no ingestion calls. The "Uncached" columns are the original enrichment calls that produced those cache entries: what ingesting these documents costs from scratch._

## Results

| ID | Category | Question | Expected | Actual | Evidence | Pages | Status | Result | Model | Latency s | Calls | Cost $ (paid-tier equiv.) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| DV1 | text | How many people did the company employ at year end? | 1,240 | At the end of the financial year (31 March 2025), the company employed 1,240 people (Table 2, page 6). | p.1: At the end of the financial year it employed 1,240 people ac; p.6: 1,240 | 1,6 | sufficient | **PASS** | gemini-3.5-flash-lite | 4.0 | 1 | 0.003845 |
| DV2 | table | What were East region sales in FY24 H1? | 5.0 INR lakhs | East region sales in FY24 H1 were INR 5.0 lakhs (Table 1). | p.4: 5.0 | 4 | sufficient | **PASS** | gemini-3.5-flash-lite | 3.3 | 1 | 0.004044 |
| DV3 | chart | What share of revenue did the Consumer segment contribute? | 15% | The Consumer segment contributed 15% of revenue in FY25. | p.3: Consumer slice of the pie chart labelled 15% | 3 | sufficient | **PASS** | gemini-3.5-flash-lite | 6.4 | 1 | 0.007211 |
| DV4 | diagram | Where do goods go after the Distribution Center? | Retailers | After the Distribution Center, goods go to retailers, as shown in Figure 4. | p.8: Distribution Center -> Retailers arrow in Figure 4 | 8 | sufficient | **PASS** | gemini-3.5-flash-lite | 3.4 | 1 | 0.003227 |
| DV5 | table | How many people work at Plant B? | 160 | As of 31 March 2025, 160 people work at Plant B (Table 2). | p.6: 160 | 6 | sufficient | **PASS** | gemini-3.5-flash-lite | 3.2 | 1 | 0.003922 |
| DV6 | numeric | What were total FY24 H2 sales across all regions? | 38.4 lakhs | Total FY24 H2 sales across all regions were INR 38.4 lakhs (Table 1). | p.4: 9.5; p.4: 8.2; p.4: 5.3 | 4,5 | sufficient | **PASS** | gemini-3.5-flash-lite | 5.8 | 1 | 0.0086 |
| DV7 | abstain | How many retail stores does Acme operate? | Not in the document | (no answer) | — |  | insufficient | **PASS** | gemini-3.5-flash-lite | 5.7 | 1 | 0.004509 |
| DV8 | scanned | How are property, plant and equipment carried in the accounts? | At cost less depreciation | Property, plant and equipment are carried at cost less depreciation (Note 4, page 9). | p.9: 4. Property, plant and equipment are carried at cost less de | 9 | sufficient | **PASS** | gemini-3.5-flash-lite | 4.9 | 1 | 0.003696 |
| DV9 | chart | Approximately how many monthly active customers were there in April FY24? | about 50 thousand | In April FY24, there were 50,000 monthly active customers (Figure 1). | p.3: April FY24 point on the line chart is at 50 on the y-axis, r | 3 | sufficient | **PASS** | gemini-3.5-flash-lite | 4.5 | 1 | 0.004339 |
| DV10 | chart | Which quarter of FY25 had the lowest revenue? | Q1 (INR 18 lakhs) | Q1 had the lowest revenue in FY25, with INR 18 lakhs (Figure 3). | p.7: Q1 bar is labelled 18 INR lakhs, which is the lowest value a | 7 | sufficient | **PASS** | gemini-3.5-flash-lite | 5.1 | 1 | 0.005061 |
| DV11 | diagram | Which component supplies the Warehouse? | Supplier | The Supplier supplies the Warehouse (Figure 4). | p.8: Supplier -> Warehouse edge in Figure 4 | 8 | sufficient | **PASS** | gemini-3.5-flash-lite | 5.8 | 1 | 0.004581 |
| DV12 | scanned | What do the notes say about events after the balance sheet date? | There were no material events | The notes to the accounts state that there were no material events after the balance sheet date. | p.9: 5.There were no material events after the balance sheet date | 9 | sufficient | **PASS** | gemini-3.5-flash-lite | 3.9 | 1 | 0.00341 |
| DV13 | numeric | By how much did total sales in FY25 H2 exceed FY25 H1? | 4.5 lakhs (43.5 - 39.0) | Total sales in FY25 H2 exceeded FY25 H1 by 4.5 INR lakhs, reaching 43.5 INR lakhs compared to 39.0 INR lakhs in H1 (Table 1). | p.5: 43.5; p.5: 39.0 | 5 | sufficient | **PASS** | gemini-3.5-flash-lite | 6.2 | 1 | 0.006562 |
| DV14 | ambiguous | How much did it increase? | Assuming revenue FY24 -> FY25: +8.4 lakhs (11.3%), or labelled readings including it | Assuming total revenue increase, full-year total revenue increased by INR 8.4 lakhs from INR 74.1 lakhs in FY24 to INR 82.5 lakhs in FY25. | p.5: 35.7; p.5: 38.4; p.5: 39.0 | 5 | sufficient | **PASS** | gemini-3.5-flash-lite | 15.7 | 2 | 0.020715 |
| DV15 | partial | What dividend per share did the Board declare, and how many shareholders does Acme have? | Dividend INR 2.50 per share; number of shareholders not reported | The Board declared a dividend of INR 2.50 per share, but the document does not state how many shareholders Acme has. | p.9: 2. The Board declared a dividend of INR 2.50 per share. | 9 | partial | **PASS** | gemini-3.5-flash-lite | 5.4 | 1 | 0.004809 |
| DV16 | cross_page | What was Industrial segment revenue in FY25, in INR lakhs? | 37.1 (45% x 82.5) | Industrial segment revenue in FY25 was 37.125 INR lakhs, calculated from the 45% revenue share of the total INR 82.5 lakhs full-year revenue (Figure 2, Figure 3). | p.3: Industrial segment slice in Figure 2 labelled 45%; p.7: Full-year revenue reached INR 82.5 lakhs. | 3,7 | sufficient | **PASS** | gemini-3.5-flash-lite | 5.2 | 1 | 0.006444 |
| DV17 | ambiguous | What were East region sales? | Assuming FY25: 10.7 lakhs (5.2 + 5.5), or labelled readings including it | Assuming FY25 total sales, East region sales were INR 10.7 lakhs (Table 1); for FY24, total sales were INR 10.3 lakhs. | p.4: 5.2; p.4: 5.5; p.4: 5.0 | 4 | sufficient | **PASS** | gemini-3.5-flash-lite | 7.6 | 1 | 0.009406 |

## Failure notes (automatic)

- none

## Failure analysis

_Written by hand after the final run._
