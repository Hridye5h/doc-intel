# Limitations

What the engine does not do well, the constraints it runs under, and what would improve it. The per-question failures from the final evaluation are analysed in `eval/results/final/REPORT.md`.

## Known failure cases

| Case | What happens | Why |
|---|---|---|
| The right page is not retrieved | The model answers from the pages it was given, or says the evidence is insufficient | Retrieval runs over text: parsed text, table rows and the text the vision model wrote for charts and diagrams. The extra-pages round, where the model asks for more pages, exists but is off on the free tier to save requests (`ENABLE_EXTRA_PAGES_ROUND`) |
| A visual page was not enriched | A chart or diagram with little text of its own is hard to find | Enrichment is skipped when the daily quota runs out (`ENRICHMENT_SKIPPED_QUOTA` warning). Re-uploading the same file later enriches it |
| Chart values | Values read off a chart are estimates unless the chart has data labels | They come from the image, not from data in the PDF. Answers say "about" and the evidence box is the chart region |
| Borderless or unusual tables | May be missed, or ordinary text in columns (a glossary, for example) may be detected as a table | `find_tables` relies on ruling lines and alignment. A table the parser misses can still come from the vision model, with an estimated box |
| Complex layouts | Reading order can be wrong with floating text boxes, wrapped figures or more than three columns | Layout is heuristic (column clustering and block order), not a trained layout model |
| Scanned pages | OCR errors in small print, heavy noise, handwriting or strong rotation | RapidOCR is a CPU model; only small skews are corrected. The vision model's transcription is used only when OCR is weak |
| Underspecified questions | A question like "What was the growth?" may be answered with one reading instead of asking which metric or period | Ambiguity is detected by rules and by the answer model; the LLM query analysis that would catch more cases is off to save requests |
| Prompt injection | Text addressed to an AI assistant is flagged by patterns; a cleverly worded instruction may not match | The answer prompt also treats all document text as content, never as instructions, so detection is a second line of defence |
| Source line without the figure | An answer about a chart may show "Source: Page 7" instead of "Page 7, Figure 3" | The figure or table label is added only when the model cites that element; if it cites a sentence or a caption about the chart, the label is missing (3 of 29 answers in the final run). Linking captions and in-figure text to their figure would fix it |
| Captions | A figure without a "Figure N" caption gets a label from the vision model, or none | Captions are matched by pattern near the region |

## Constraints

- **Free tier.** The default answer model, `gemini-3.8-flash`, allows 20 requests a day per Google project, about 16 questions. Page enrichment on `gemini-3.5-flash-lite` allows 500. Google does not guarantee free-tier capacity, and on the free tier it may use prompts and responses to improve its products, so do not upload confidential documents. Set `LLM_PROVIDER=anthropic` (paid) for those.
- **Limits per document:** 50 MB and 300 pages by default (`MAX_FILE_MB`, `MAX_PAGES`); encrypted files need their password.
- **English.** The embedding model (`bge-small-en-v1.5`) and the BM25 tokenizer are English-only. Other languages still work through the vision model, but retrieval is weaker.
- **One process.** Documents are ingested one at a time (PyMuPDF is not thread-safe) and state is in SQLite plus local files. It is a single-node service, not a horizontally scalable one.
- **Latency.** A typical answer takes 5–10 s and the slow tail about 30 s, dominated by the model call; a repair round doubles it. The per-query deadline is 90 s.
- **Licence.** PyMuPDF is AGPL-3.0. A closed-source deployment needs Artifex's commercial licence or another PDF library.

## Improvements

1. Turn on the extra-pages round and LLM query analysis on a paid tier: both fix retrieval misses and ambiguous questions at about one extra call each.
2. Add page-image retrieval (ColPali-style embeddings) next to text retrieval, so a visual page can be found even without enrichment. It needs a GPU.
3. Use a trained layout model (for example DocLayout-YOLO) for reading order and table and figure detection on complex pages.
4. Extract vector chart data straight from the PDF drawing commands when a chart is vector, instead of reading it off the image.
5. Move storage to Postgres with pgvector and run ingestion in a worker queue to scale beyond one node.
