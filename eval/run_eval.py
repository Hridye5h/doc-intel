"""Run the evaluation against a running server, within the free-tier daily allowance (PLAN.md §I.4).

    python -m eval.run_eval --base-url http://127.0.0.1:8000                # estimate, then run if it fits
    python -m eval.run_eval --dry-run                                        # estimate only
    python -m eval.run_eval --resume                                         # skip questions already answered
    python -m eval.run_eval --only chart,table                               # a subset of categories
    python -m eval.run_eval --rescore                                        # re-score stored responses, no calls
    python -m eval.run_eval --questions eval/dev_questions.yaml --out eval/results/dev

Answers are cached on the server by (document, question, pipeline version), so repeating a question costs no
model call. The script stops cleanly on QUOTA_EXHAUSTED; continue the next day with --resume.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import json
import math
import sys
import time
from pathlib import Path

import httpx
import yaml

from eval.scoring import reference_named, score

CALLS_PER_QUESTION = 1.2
ROOT = Path(__file__).resolve().parent


def load_questions(path: Path, only: set[str] | None) -> tuple[dict, list[dict]]:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    qs = data["questions"]
    if only:
        qs = [q for q in qs if q["category"] in only or q["id"] in only]
    return data["docs"], qs


def raw_path(out: Path, qid: str) -> Path:
    return out / "raw" / f"{qid}.json"


def load_raw(out: Path, qid: str) -> dict | None:
    p = raw_path(out, qid)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def estimate_enrichment_calls(pdf: Path) -> int:
    """Pages that ingestion would send to the enrichment model (0 if this pipeline has no enrichment yet)."""
    try:
        from app.ingestion.enrich_plan import estimate_enrichment_calls as est  # added with page enrichment (M4)
    except ImportError:
        return 0
    return est(pdf.read_bytes())


class Client:
    def __init__(self, base_url: str, api_key: str | None, timeout: float = 240.0):
        headers = {"X-API-Key": api_key} if api_key else {}
        self.http = httpx.Client(base_url=base_url, timeout=timeout, headers=headers)

    def health(self) -> dict:
        r = self.http.get("/health", params={"deep": "true"})
        return r.json()

    def get_doc(self, doc_id: str) -> dict | None:
        r = self.http.get(f"/v1/documents/{doc_id}")
        return r.json() if r.status_code == 200 else None

    def upload(self, pdf: Path) -> dict:
        with pdf.open("rb") as f:
            r = self.http.post("/v1/documents", params={"wait": "true"},
                               files={"file": (pdf.name, f, "application/pdf")})
        r.raise_for_status()
        return r.json()

    def ask(self, doc_id: str, question: str, model: str | None = None, use_cache: bool = True) -> tuple[int, dict]:
        opts = {"use_cache": use_cache, **({"answer_model": model} if model else {})}
        r = self.http.post(f"/v1/documents/{doc_id}/query", json={"question": question, "options": opts})
        try:
            return r.status_code, r.json()
        except ValueError:
            return r.status_code, {"error": {"code": "BAD_RESPONSE", "message": r.text[:300]}}


def doc_id_for(pdf: Path) -> str:
    return "d_" + hashlib.sha256(pdf.read_bytes()).hexdigest()[:8]


def quota_by_model(health: dict) -> dict[str, dict]:
    return {q["model"]: q for q in (health.get("checks", {}).get("quota") or [])}


def quota_day_now() -> str:
    from zoneinfo import ZoneInfo

    return dt.datetime.now(ZoneInfo("America/Los_Angeles")).date().isoformat()


def plan_run(args, client: Client, docs: dict, questions: list[dict], health: dict) -> dict:
    pv = health.get("pipeline_version")
    models = health.get("models", {})
    answer_model = args.answer_model or models.get("answer")
    run_models = {answer_model} | ({args.overflow_model} if args.overflow_model else set())
    plan = {"pipeline_version": pv, "docs": {}, "skipped": [], "pending": [], "done": [],
            "answer_model": answer_model, "overflow_model": args.overflow_model}
    for key, name in docs.items():
        pdf = Path(args.docs_dir) / name
        if not pdf.exists() and name == "acme_fy25.pdf":
            from eval.make_synthetic_pdf import build  # the synthetic report is generated, not committed
            build(pdf)
        if not pdf.exists():
            plan["docs"][key] = {"file": name, "present": False}
            continue
        did = doc_id_for(pdf)
        existing = client.get_doc(did)
        ingested = bool(existing and existing.get("status") in ("ready", "ready_with_warnings"))
        plan["docs"][key] = {"file": name, "present": True, "doc_id": did, "ingested": ingested,
                             "enrich_calls": 0 if ingested else estimate_enrichment_calls(pdf)}
    for q in questions:
        d = plan["docs"].get(q["doc"])
        if not d or not d["present"]:
            plan["skipped"].append(q["id"])
            continue
        raw = load_raw(Path(args.out), q["id"])
        answered = bool(raw and raw.get("pipeline_version") == pv and raw.get("doc_id") == d["doc_id"]
                        and raw.get("question") == q["question"] and raw.get("http_status") == 200
                        and raw.get("answer_model") in run_models)
        (plan["done"] if answered else plan["pending"]).append(q["id"])
    plan["answer_calls"] = math.ceil(CALLS_PER_QUESTION * len(plan["pending"]))
    plan["enrich_calls"] = sum(d.get("enrich_calls", 0) for d in plan["docs"].values())
    quota = quota_by_model(health)
    plan["enrich_model"] = models.get("enrich")
    rem = (quota.get(answer_model) or {}).get("remaining_today")
    plan["primary_remaining"] = rem
    if args.overflow_model:
        orem = (quota.get(args.overflow_model) or {}).get("remaining_today")
        plan["overflow_remaining"] = orem
        rem = None if rem is None or orem is None else rem + orem
    plan["answer_remaining"] = rem
    plan["enrich_remaining"] = (quota.get(models.get("enrich")) or {}).get("remaining_today")
    plan["resets_at"] = (quota.get(answer_model) or {}).get("resets_at")
    return plan


def print_plan(plan: dict, resume: bool) -> None:
    print(f"pipeline version {plan['pipeline_version']}; answer model {plan['answer_model']}, "
          f"enrichment model {plan['enrich_model']}")
    for k, d in plan["docs"].items():
        state = "missing" if not d["present"] else ("ingested" if d["ingested"] else f"to ingest, ~{d['enrich_calls']} enrichment calls")
        print(f"  doc {k}: {d['file']} ({state})")
    print(f"  questions: {len(plan['pending'])} to ask, {len(plan['done'])} already answered"
          f"{' (skipped with --resume)' if resume else ' (served from the answer cache)'}, "
          f"{len(plan['skipped'])} skipped (document missing)")
    over = (f" + overflow {plan['overflow_model']} ({plan.get('overflow_remaining')} left)"
            if plan.get("overflow_model") else "")
    print(f"  estimated requests: {plan['answer_calls']} answer ({plan['answer_model']}; "
          f"{plan['primary_remaining']} left today{over}), {plan['enrich_calls']} enrichment ({plan['enrich_model']}; "
          f"{plan['enrich_remaining']} left today); quota resets {plan['resets_at']}")


def fits(plan: dict) -> bool:
    ok = True
    if plan["answer_remaining"] is not None and plan["answer_calls"] > plan["answer_remaining"]:
        ok = False
    if plan["enrich_remaining"] is not None and plan["enrich_calls"] > plan["enrich_remaining"]:
        ok = False
    return ok


def run(args, client: Client, docs: dict, questions: list[dict], plan: dict) -> str:
    out = Path(args.out)
    (out / "raw").mkdir(parents=True, exist_ok=True)
    ingest = {}
    for key, d in plan["docs"].items():
        if not d["present"]:
            continue
        if not d["ingested"]:
            print(f"ingesting {d['file']} ...", flush=True)
        info = client.upload(Path(args.docs_dir) / d["file"]) if not d["ingested"] else client.get_doc(d["doc_id"])
        full = client.get_doc(info["doc_id"]) or info
        ingest[key] = {"doc_id": info["doc_id"], "status": full.get("status"), "pages": full.get("page_count"),
                       "warnings": full.get("warnings"), "processing": full.get("processing")}
    (out / "ingestion.json").write_text(json.dumps(ingest, indent=2), encoding="utf-8")
    stop_reason = "complete"
    model = plan["answer_model"]
    for q in questions:
        if q["id"] in plan["skipped"] or (args.resume and q["id"] in plan["done"]):
            continue
        d = plan["docs"][q["doc"]]
        while True:
            t0 = time.perf_counter()
            status, body = client.ask(d["doc_id"], q["question"], model, use_cache=not args.no_cache)
            wall = round(time.perf_counter() - t0, 2)
            code = (body.get("error") or {}).get("code")
            if status == 429 and code == "QUOTA_EXHAUSTED" and plan.get("overflow_model") and model != plan["overflow_model"]:
                print(f"  {q['id']}: {model} QUOTA_EXHAUSTED, switching to overflow model {plan['overflow_model']}")
                model = plan["overflow_model"]
                continue
            break
        if status == 429 and code == "QUOTA_EXHAUSTED":
            stop_reason = f"quota exhausted at {q['id']}; resets {(body['error'].get('details') or {}).get('resets_at')}"
            print(f"  {q['id']}: QUOTA_EXHAUSTED, stopping. Continue after the reset with --resume.")
            break
        raw = {"pipeline_version": plan["pipeline_version"], "doc_id": d["doc_id"], "question": q["question"],
               "answer_model": model, "overflow": model != plan["answer_model"], "quota_day": quota_day_now(),
               "http_status": status, "wall_s": wall, "ts": dt.datetime.now(dt.timezone.utc).isoformat(),
               "response": body}
        raw_path(out, q["id"]).write_text(json.dumps(raw, indent=2, ensure_ascii=False), encoding="utf-8")
        s = score(q, body if status == 200 else {"error": body.get("error") or {"code": str(status)}})
        calls = (body.get("usage") or {}).get("llm_call_count")
        print(f"  {q['id']:<4} {'PASS' if s.passed else 'FAIL'}  {wall:>6}s  calls={calls}  "
              f"{(body.get('answer') or code or '')[:70]!r}", flush=True)
    return stop_reason


def _ev_summary(resp: dict) -> str:
    parts = []
    for e in (resp.get("evidence") or [])[:3]:
        txt = (e.get("quote") or e.get("text") or "").replace("|", "/").replace("\n", " ")
        parts.append(f"p.{e.get('page')}: {txt[:60]}" + ("" if e.get("verified") else " (unverified)"))
    return "; ".join(parts) or "—"


def _pct(xs, p):
    xs = sorted(xs)
    if not xs:
        return None
    k = min(len(xs) - 1, max(0, math.ceil(p / 100 * len(xs)) - 1))
    return xs[k]


def report(args, questions: list[dict], plan: dict | None, stop_reason: str | None) -> None:
    out = Path(args.out)
    rows, scores, raws = [], [], []
    for q in questions:
        raw = load_raw(out, q["id"])
        if not raw:
            rows.append({"id": q["id"], "category": q["category"], "question": q["question"], "expected": q["expected"],
                         "actual": "(not run)", "evidence": "", "pages": "", "status": "", "result": "NOT RUN",
                         "model": "", "latency_s": "", "calls": "", "cost_usd": ""})
            continue
        resp = raw["response"]
        s = score(q, resp if raw["http_status"] == 200 else {"error": resp.get("error") or {"code": raw["http_status"]}})
        scores.append((q, s, resp))
        raws.append(raw)
        usage = resp.get("usage") or {}
        rows.append({
            "id": q["id"], "category": q["category"], "question": q["question"], "expected": q["expected"],
            "actual": (resp.get("answer") or (resp.get("error") or {}).get("code") or "(no answer)").replace("\n", " "),
            "evidence": _ev_summary(resp), "pages": ",".join(map(str, (resp.get("source") or {}).get("pages") or [])),
            "status": resp.get("evidence_status") or "", "result": "PASS" if s.passed else "FAIL",
            "model": (raw.get("answer_model") or usage.get("answer_model") or "") + (" (overflow)" if raw.get("overflow") else ""),
            "latency_s": round(((usage.get("latency_ms") or {}).get("total") or 0) / 1000, 1),
            "calls": usage.get("llm_call_count", ""), "cost_usd": usage.get("cost_usd", ""),
            "notes": "; ".join(s.notes),
        })
    with (out / "results.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()) + (["notes"] if "notes" not in rows[0] else []),
                           extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)

    n = len(scores)
    passed = sum(1 for _, s, _ in scores if s.passed)
    cats: dict[str, list[bool]] = {}
    for q, s, _ in scores:
        cats.setdefault(q["category"], []).append(s.passed)
    lat = [((r.get("usage") or {}).get("latency_ms") or {}).get("total", 0) / 1000 for _, _, r in scores if r.get("usage")]
    calls = [(r.get("usage") or {}).get("llm_call_count", 0) for _, _, r in scores if r.get("usage")]
    cost = [(r.get("usage") or {}).get("cost_usd", 0) for _, _, r in scores if r.get("usage")]
    answerable = [(q, s) for q, s, _ in scores if q["answer_type"] not in ("abstain", "clarify")]
    abst = [(q, s, r) for q, s, r in scores if q["answer_type"] == "abstain"]
    wrongly_abstained = sum(1 for q, s, r in scores if q["answer_type"] not in ("abstain", "clarify")
                            and r.get("evidence_status") == "insufficient")
    prec = [s.page_precision for _, s in answerable if s.page_precision is not None]
    by_model: dict[str, int] = {}
    by_day: dict[tuple[str, str], int] = {}
    for raw, (_, _, r) in zip(raws, scores):
        if r.get("cache") == "hit":
            continue
        for c in (r.get("usage") or {}).get("llm_calls") or []:
            by_model[c["model"]] = by_model.get(c["model"], 0) + 1
            k = (raw.get("quota_day") or "?", c["model"])
            by_day[k] = by_day.get(k, 0) + 1
    answered_by = {}
    for raw in raws:
        m = (raw.get("answer_model") or "?") + (" (overflow)" if raw.get("overflow") else "")
        answered_by[m] = answered_by.get(m, 0) + 1
    ingest = {}
    if (out / "ingestion.json").exists():
        ingest = json.loads((out / "ingestion.json").read_text(encoding="utf-8"))

    lines = [f"# Evaluation report", "",
             f"Generated {dt.datetime.now().strftime('%Y-%m-%d %H:%M')} · questions file `{Path(args.questions).name}` · "
             f"pipeline version {plan.get('pipeline_version') if plan else (raws[0].get('pipeline_version') if raws else '?')} · questions answered by "
             + (", ".join(f"`{m}` {n_}" for m, n_ in answered_by.items()) or "none"), ""]
    if stop_reason and stop_reason != "complete":
        lines += [f"> **Run incomplete:** {stop_reason}. Rows marked NOT RUN are pending.", ""]
    ref_checks = [(q["id"], reference_named(q, r)) for q, _, r in scores if q.get("expected_reference")]
    ref_missed = [i for i, ok in ref_checks if not ok]
    lines += ["## Summary", "",
              f"- **Pass rate: {passed}/{n}** ({(passed / n * 100 if n else 0):.0f}%)"
              + (f"; {len(questions) - n} not run" if len(questions) > n else ""),
              "- By category: " + ", ".join(f"{c} {sum(v)}/{len(v)}" for c, v in sorted(cats.items())),
              f"- Page citation recall (answerable): {sum(s.page_recall for _, s in answerable) / max(1, len(answerable)):.2f}; "
              f"precision: {(sum(prec) / len(prec)) if prec else 0:.2f}",
              f"- Abstention: {sum(1 for _, s, _ in abst if s.passed)}/{len(abst)} correct abstentions; "
              f"{wrongly_abstained} answerable questions wrongly abstained",
              f"- Evidence grounded (all items verified, bbox on an expected page): "
              f"{sum(1 for _, s in answerable if s.evidence_grounded)}/{len(answerable)}",
              f"- Source line names the expected figure or table: {len(ref_checks) - len(ref_missed)}/{len(ref_checks)}"
              + (f" (missed: {', '.join(ref_missed)})" if ref_missed else "") + " (reported, not a pass condition)",
              f"- Latency per question: p50 {_pct(lat, 50) or 0:.1f} s, p95 {_pct(lat, 95) or 0:.1f} s",
              f"- Model calls per question: mean {(sum(calls) / len(calls)) if calls else 0:.2f}; by model "
              + (", ".join(f"`{m}` {k}" for m, k in by_model.items()) or "none"),
              "- Requests by quota day (midnight Pacific) and model: "
              + (", ".join(f"{d_} `{m}` {k}" for (d_, m), k in sorted(by_day.items())) or "none"),
              f"- Cost: paid-tier equivalent ${sum(cost):.4f} total, ${(sum(cost) / len(cost)) if cost else 0:.4f} "
              f"per question; **billed $0.00** (Gemini free tier)", ""]
    if ingest:
        lines += ["## Ingestion", "",
                  "| Doc | Status | Pages | Pages enriched | Model calls this run | Paid-tier equiv. $ this run "
                  "| Served from cache | Uncached: model calls | Uncached: paid-tier equiv. $ | Uncached figures from | Total ms |",
                  "|---|---|---|---|---|---|---|---|---|---|---|"]
        any_cached = False
        for k, d in ingest.items():
            proc = d.get("processing") or {}
            llm = proc.get("llm") or {}
            enr = llm.get("enrichment") or {}
            unc = enr.get("uncached_equivalent") or {}
            any_cached = any_cached or bool(enr.get("served_from_cache"))
            src = ", ".join(unc.get("origin_sources") or []) or "—"
            if unc.get("pages_without_origin"):
                src += f"; {unc['pages_without_origin']} page(s) without a record"
            lines.append(f"| {k} | {d.get('status')} | {d.get('pages')} | {enr.get('pages_enriched', '—')} "
                         f"| {llm.get('llm_call_count', llm.get('calls', 0))} | {llm.get('cost_usd', 0)} "
                         f"| {enr.get('served_from_cache', '—')} | {unc.get('calls', '—')} | {unc.get('cost_usd', '—')} "
                         f"| {src} | {proc.get('total_ms')} |")
        lines.append("")
        if any_cached:
            lines += ["_This run was served from the enrichment cache (page enrichments are cached by page image, "
                      "model and prompt version), so it made no ingestion calls. The \"Uncached\" columns are the "
                      "original enrichment calls that produced those cache entries: what ingesting these documents "
                      "costs from scratch._", ""]
    lines += ["## Results", "",
              "| ID | Category | Question | Expected | Actual | Evidence | Pages | Status | Result | Model | Latency s | Calls | Cost $ (paid-tier equiv.) |",
              "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        cells = [r["id"], r["category"], r["question"], r["expected"], r["actual"], r["evidence"], r["pages"],
                 r["status"], f"**{r['result']}**", r["model"], r["latency_s"], r["calls"], r["cost_usd"]]
        lines.append("| " + " | ".join(str(c).replace("|", "/").replace("\n", " ") for c in cells) + " |")
    fails = [(r["id"], r.get("notes")) for r in rows if r["result"] == "FAIL"]
    lines += ["", "## Failure notes (automatic)", ""]
    lines += [f"- **{i}**: {n_ or '—'}" for i, n_ in fails] or ["- none"]
    hand = "_Written by hand after the final run._\n"
    old = (out / "REPORT.md").read_text(encoding="utf-8") if (out / "REPORT.md").exists() else ""
    if "\n## Failure analysis\n" in old:  # keep what was written by hand when re-scoring
        hand = old.split("\n## Failure analysis\n", 1)[1].lstrip("\n")
    lines += ["", "## Failure analysis", ""]
    (out / "REPORT.md").write_text("\n".join(lines) + "\n" + hand, encoding="utf-8")
    print(f"wrote {out / 'REPORT.md'} and {out / 'results.csv'}: {passed}/{n} passed")


def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):  # answers may contain ₹ etc.; the Windows console is cp1252
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base-url", default="http://127.0.0.1:8000")
    ap.add_argument("--no-cache", action="store_true", help="ask again even if the server has a cached answer")
    ap.add_argument("--questions", default=str(ROOT / "questions.yaml"))
    ap.add_argument("--docs-dir", default=str(ROOT / "docs"))
    ap.add_argument("--out", default=str(ROOT / "results"))
    ap.add_argument("--only", help="comma-separated categories or question ids")
    ap.add_argument("--resume", action="store_true", help="skip questions with a stored response from this pipeline")
    ap.add_argument("--force", action="store_true", help="run even if the estimate exceeds today's allowance")
    ap.add_argument("--dry-run", action="store_true", help="print the request estimate and exit")
    ap.add_argument("--rescore", action="store_true", help="re-score stored responses only (no server calls)")
    ap.add_argument("--api-key")
    ap.add_argument("--answer-model", help="answer model for this run (default: the server's ANSWER_MODEL)")
    ap.add_argument("--overflow-model", help="free model to switch to when the answer model's daily quota runs out")
    args = ap.parse_args(argv)
    only = set(args.only.split(",")) if args.only else None
    docs, questions = load_questions(Path(args.questions), only)
    Path(args.out).mkdir(parents=True, exist_ok=True)
    if args.rescore:
        report(args, questions, None, None)
        return 0
    client = Client(args.base_url, args.api_key)
    health = client.health()
    if health.get("status") != "ok":
        print(f"server not healthy: {health}", file=sys.stderr)
        return 1
    plan = plan_run(args, client, docs, questions, health)
    print_plan(plan, args.resume)
    if args.dry_run:
        return 0
    if not fits(plan) and not args.force:
        print("This run needs more requests than today's remaining allowance. Not starting "
              "(run a subset with --only, continue later with --resume, or pass --force).", file=sys.stderr)
        return 2
    stop = run(args, client, docs, questions, plan)
    report(args, questions, plan, stop)
    return 0 if stop == "complete" else 3


if __name__ == "__main__":
    sys.exit(main())
