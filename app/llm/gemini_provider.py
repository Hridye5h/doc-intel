"""Google Gemini API provider (google-genai SDK, generate_content)."""

from __future__ import annotations

import copy
import json
import re

from pydantic import BaseModel, ValidationError

from app.llm.base import (Generation, LLMAuthError, LLMError, LLMQuotaExhausted, LLMRateLimited, LLMTimeout,
                          LLMUnavailable)

# Measured with count_tokens on gemini-3.8-flash (same for any pixel size): see config/pricing.yaml.
IMAGE_TOKENS = {"standard": 1092, "high": 2184}
_RESOLUTION = {"standard": "MEDIA_RESOLUTION_HIGH", "high": "MEDIA_RESOLUTION_ULTRA_HIGH"}
_REFUSAL = {"SAFETY", "RECITATION", "BLOCKLIST", "PROHIBITED_CONTENT", "SPII", "IMAGE_SAFETY",
            "IMAGE_PROHIBITED_CONTENT", "MODEL_ARMOR", "LANGUAGE"}
_DROP_KEYS = {"title", "default"}


def gemini_schema(model: type[BaseModel]) -> dict:
    """Pydantic JSON schema adapted for Gemini's response_json_schema: $refs inlined, titles/defaults dropped.

    Gemini supports anyOf (used for nullable fields), enums, required and additionalProperties; unsupported
    keywords would be ignored rather than rejected, so the app still validates every response with Pydantic.
    """
    raw = model.model_json_schema()
    defs = raw.pop("$defs", {})

    def walk(node):
        """A schema node: drop annotation keywords, inline $refs. Property *names* are never dropped."""
        if isinstance(node, list):
            return [walk(x) for x in node]
        if not isinstance(node, dict):
            return node
        if "$ref" in node:
            name = node["$ref"].split("/")[-1]
            merged = {**copy.deepcopy(defs[name]), **{k: v for k, v in node.items() if k != "$ref"}}
            return walk(merged)
        out = {}
        for k, v in node.items():
            if k in _DROP_KEYS:
                continue
            if k == "properties" and isinstance(v, dict):
                out[k] = {name: walk(sub) for name, sub in v.items()}
            else:
                out[k] = walk(v)
        return out

    return walk(raw)


def _is_timeout(exc: BaseException) -> bool:
    return "timeout" in type(exc).__name__.lower()


def _parse_retry(details) -> tuple[float | None, bool, str | None]:
    """From a 429 body: (retry delay seconds, is the daily quota, quota id)."""
    delay, daily, quota_id = None, False, None
    try:
        err = details.get("error", details) if isinstance(details, dict) else {}
        for d in err.get("details", []) or []:
            t = d.get("@type", "")
            if t.endswith("RetryInfo") and d.get("retryDelay"):
                delay = float(str(d["retryDelay"]).rstrip("s"))
            if t.endswith("QuotaFailure"):
                for v in d.get("violations", []) or []:
                    quota_id = v.get("quotaId") or v.get("quotaMetric")
                    if quota_id and re.search(r"per\s*day|perday|_day|daily", quota_id, re.I):
                        daily = True
        if delay is None:
            m = re.search(r"retry in ([\d.]+)\s*s", str(err.get("message", "")), re.I)
            if m:
                delay = float(m.group(1))
    except Exception:  # never let error parsing hide the real error
        pass
    return delay, daily, quota_id


class GeminiProvider:
    name = "gemini"
    self_retrying = False  # the SDK retries only when HttpRetryOptions is passed; our wrapper retries instead
    billing_tier = "free"
    box_instruction = ("For each region, give `box` as [ymin, xmin, ymax, xmax] normalised to 0-1000 relative to "
                       "the image (0,0 is the top-left corner).")
    image_tokens = IMAGE_TOKENS

    def __init__(self, api_key: str | None, timeout_s: float, client=None):
        self._api_key = api_key
        self._timeout_ms = int(timeout_s * 1000)
        self._client = client

    def _get_client(self):
        if self._client is None:
            from google import genai
            from google.genai import types

            if not self._api_key:
                raise LLMAuthError("No Gemini API key is configured (set GEMINI_API_KEY in .env).")
            self._client = genai.Client(api_key=self._api_key, http_options=types.HttpOptions(timeout=self._timeout_ms))
        return self._client

    def check_credentials(self) -> None:
        self._get_client()

    @staticmethod
    def build_request(model: str, system: list[str], parts: list[dict], schema: type[BaseModel], max_output_tokens: int,
                      thinking: str) -> tuple[list, object]:
        from google.genai import types

        contents = []
        for p in parts:
            if p["type"] == "text":
                contents.append(types.Part(text=p["text"]))
            elif p["type"] == "image":
                contents.append(types.Part.from_bytes(data=p["data"], mime_type=p["mime_type"],
                                                      media_resolution={"level": _RESOLUTION[p.get("detail", "standard")]}))
        config = types.GenerateContentConfig(
            system_instruction="\n\n".join(system) if system else None,
            response_mime_type="application/json",
            response_json_schema=gemini_schema(schema),
            max_output_tokens=max_output_tokens,
            thinking_config=types.ThinkingConfig(thinking_level=thinking) if thinking else None,
        )
        return contents, config

    def generate_structured(self, *, model, system, parts, schema, max_output_tokens, thinking, cache_system=False):
        from google.genai import errors

        contents, config = self.build_request(model, system, parts, schema, max_output_tokens, thinking)
        try:
            resp = self._get_client().models.generate_content(model=model, contents=contents, config=config)
        except errors.ClientError as exc:
            code = exc.code or 400
            if code == 429:
                delay, daily, quota_id = _parse_retry(exc.details)
                if daily:
                    raise LLMQuotaExhausted("The model's daily free-tier request limit is used up.",
                                            details={"quota_id": quota_id}) from exc
                raise LLMRateLimited("Rate limited by the Gemini API.", retry_after=delay,
                                     details={"quota_id": quota_id}) from exc
            if code in (401, 403):
                raise LLMAuthError("The Gemini API key is missing, invalid or not allowed to use this model.") from exc
            if code == 408:
                raise LLMTimeout("The Gemini API timed out.") from exc
            raise LLMError(f"Gemini API rejected the request ({code}): {str(exc.message)[:300]}") from exc
        except errors.ServerError as exc:
            raise LLMUnavailable(f"Gemini API error {exc.code}.") from exc
        except LLMError:
            raise
        except Exception as exc:
            if _is_timeout(exc):
                raise LLMTimeout("The Gemini API call timed out.") from exc
            if "connect" in type(exc).__name__.lower():
                raise LLMUnavailable("Could not reach the Gemini API.") from exc
            raise

        u = resp.usage_metadata
        prompt = (u.prompt_token_count or 0) if u else 0
        cached = (u.cached_content_token_count or 0) if u else 0
        usage = {"input_tokens": max(0, prompt - cached), "cached_tokens": cached, "cache_write_tokens": 0,
                 "output_tokens": (u.candidates_token_count or 0) if u else 0,
                 "thinking_tokens": (u.thoughts_token_count or 0) if u else 0,
                 "image_input_tokens": sum((d.token_count or 0) for d in (getattr(u, "prompt_tokens_details", None) or [])
                                           if "IMAGE" in str(getattr(d, "modality", "")))}

        fb = resp.prompt_feedback
        if fb is not None and fb.block_reason:
            return Generation(None, "refusal", f"BLOCKED:{fb.block_reason}", usage, resp.model_version,
                              detail=str(fb.block_reason))
        if not resp.candidates:
            return Generation(None, "invalid", None, usage, resp.model_version, detail="no candidates")
        raw = resp.candidates[0].finish_reason
        raw_name = getattr(raw, "name", str(raw)) if raw is not None else None
        if raw_name == "MAX_TOKENS":
            return Generation(None, "max_tokens", raw_name, usage, resp.model_version)
        if raw_name in _REFUSAL:
            return Generation(None, "refusal", raw_name, usage, resp.model_version)
        if raw_name not in ("STOP", None, "FINISH_REASON_UNSPECIFIED"):
            return Generation(None, "invalid", raw_name, usage, resp.model_version)
        try:
            parsed = schema.model_validate_json(resp.text or "")
        except (ValidationError, json.JSONDecodeError, ValueError) as exc:
            return Generation(None, "invalid", raw_name, usage, resp.model_version, detail=str(exc)[:500])
        return Generation(parsed, "stop", raw_name, usage, resp.model_version)

    def box_to_pt(self, box, image_w, image_h, page_w_pt, page_h_pt):
        ymin, xmin, ymax, xmax = (max(0.0, min(1000.0, float(v))) for v in box)
        return [round(xmin / 1000 * page_w_pt, 2), round(ymin / 1000 * page_h_pt, 2),
                round(xmax / 1000 * page_w_pt, 2), round(ymax / 1000 * page_h_pt, 2)]

    def pt_to_box(self, bbox_pt, image_w, image_h, page_w_pt, page_h_pt):
        x0, y0, x1, y1 = bbox_pt
        return [round(y0 / page_h_pt * 1000), round(x0 / page_w_pt * 1000),
                round(y1 / page_h_pt * 1000), round(x1 / page_w_pt * 1000)]

    def ping(self, model: str) -> None:
        """Checks the key and model with count_tokens, which uses no generation quota."""
        from google.genai import errors

        try:
            self._get_client().models.count_tokens(model=model, contents="ok")
        except errors.APIError as exc:
            raise LLMError(f"Gemini ping failed ({exc.code}).") from exc
