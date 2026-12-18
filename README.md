# Multimodal Document Intelligence Engine

Upload a PDF, ask a question, and get an answer with its source page, the figure or table it came from, evidence with a bounding box on the page, and an evidence status (sufficient / partial / insufficient).

> This README is being built up milestone by milestone; setup, architecture, evaluation results and limitations are completed in M8. The design is in [PLAN.md](PLAN.md).

## Model provider

The engine needs one hosted vision-language model. It supports two providers, chosen with `LLM_PROVIDER` in `.env`:

| | **Gemini API free tier** (default, `LLM_PROVIDER=gemini`) | **Claude API** (`LLM_PROVIDER=anthropic`) |
|---|---|---|
| Models | answer `gemini-3.8-flash`, page enrichment `gemini-3.5-flash-lite` | answer `claude-sonnet-5-5`, enrichment `claude-haiku-5-5`, escalation `claude-opus-5-5` |
| Cost | **$0**. Responses still report `cost_usd`, what the calls would cost on Gemini's paid tier, with `billed_usd: 0` | Paid: roughly $0.05 per question, ~$0.001 per page |
| Limits | Free-tier quotas per Google project: **20 answer requests per day** (≈ 16 questions), 500 enrichment requests per day, 5 and 15 requests per minute. Google does not guarantee capacity | Your account's rate limits; no daily cap |
| Data use | On the free tier Google may use prompts and responses to improve its products, and human reviewers may read them. **Don't upload confidential documents on the free tier** | Not used for training by default |
| Easy for graders to run | Yes: a free key, no billing | Needs a funded Console account |

When a model's daily allowance is used up, queries fail fast with HTTP 429 `QUOTA_EXHAUSTED` and the reset time (midnight Pacific). `GET /health?deep=true` shows each model's `used_today`, `remaining_today` and `resets_at`.

### Getting a free Gemini key

1. Sign in at [Google AI Studio](https://aistudio.google.com/apikey) and choose **Get API key** → **Create API key**. No billing is needed.
2. Copy `.env.example` to `.env` and set `GEMINI_API_KEY=` to your key. `.env` is git-ignored, and the app never logs the key.
3. Your project's free-tier limits are shown at [aistudio.google.com/rate-limit](https://aistudio.google.com/rate-limit).

### Switching to Claude

Set `LLM_PROVIDER=anthropic` in `.env`, then sign in with `ant auth login` or set `ANTHROPIC_API_KEY`. The model variables default to the provider's own models, and you can override them with `ANSWER_MODEL`, `ENRICH_MODEL` and `ESCALATION_MODEL`.

### Keeping calls low

Every model call uses part of the free allowance, so the defaults keep about 1.2 calls per question:

- query analysis is regex-only (`USE_LLM_QUERY_ANALYSIS=false`)
- one repair round after a failed grounding check; the extra-pages round and escalation are off (`ENABLE_EXTRA_PAGES_ROUND=false`, `ESCALATE_ON_FAILURE=false`)
- only pages with figures, tables, scans or a poor text layer get an enrichment call
- answers and enrichments are cached, so repeating a question or re-uploading a document costs nothing
