"""Claude API provider (anthropic SDK). Selected with LLM_PROVIDER=anthropic."""

from __future__ import annotations

import base64

from app.llm.base import (Generation, LLMAuthError, LLMError, LLMRateLimited, LLMTimeout, LLMUnavailable)

FALLBACK_BETA = "server-side-fallback-2026-07-01"
FALLBACK_MODELS = {"claude-sonnet-5-5", "claude-opus-5-5"}  # Haiku 5.5 has no server-side fallback


def _claude_image_tokens(w: int, h: int) -> int:
    return -(-w // 28) * -(-h // 28)


class AnthropicProvider:
    name = "anthropic"
    self_retrying = True   # the SDK retries 429/5xx itself (max_retries)
    billing_tier = "paid"
    box_instruction = ("For each region, give `box` as [x0, y0, x1, y1] in pixels of the image provided "
                       "(0,0 is the top-left corner).")
    image_tokens = {"standard": 2240, "high": 3848}  # A4 page at 1568 / 2048 px long edge

    def __init__(self, max_retries: int, timeout_s: float, use_refusal_fallback: bool = True, client=None):
        self._max_retries = max_retries
        self._timeout_s = timeout_s
        self._fallback = use_refusal_fallback
        self._client = client

    def _get_client(self):
        if self._client is None:
            import anthropic

            self._client = anthropic.Anthropic(max_retries=self._max_retries, timeout=self._timeout_s)
        return self._client

    @staticmethod
    def _content(parts: list[dict]) -> list[dict]:
        out = []
        for p in parts:
            if p["type"] == "text":
                out.append({"type": "text", "text": p["text"]})
            elif p["type"] == "image":
                out.append({"type": "image", "source": {"type": "base64", "media_type": p["mime_type"],
                                                        "data": base64.standard_b64encode(p["data"]).decode("ascii")}})
        return out

    def generate_structured(self, *, model, system, parts, schema, max_output_tokens, thinking, cache_system=False):
        import anthropic

        sys_blocks = [{"type": "text", "text": s} for s in system]
        if cache_system and sys_blocks:
            sys_blocks[-1] = {**sys_blocks[-1], "cache_control": {"type": "ephemeral"}}
        kwargs = dict(model=model, max_tokens=max_output_tokens, system=sys_blocks,
                      messages=[{"role": "user", "content": self._content(parts)}],
                      thinking={"type": "adaptive"}, output_config={"effort": thinking or "medium"},
                      output_format=schema)
        try:
            client = self._get_client()
            if self._fallback and model in FALLBACK_MODELS:
                resp = client.beta.messages.parse(betas=[FALLBACK_BETA], fallbacks="default", **kwargs)
            else:
                resp = client.messages.parse(**kwargs)
        except anthropic.APITimeoutError as exc:
            raise LLMTimeout(f"Model call timed out: {exc}") from exc
        except anthropic.RateLimitError as exc:
            ra = exc.response.headers.get("retry-after")
            raise LLMRateLimited("Rate limited by the model API.", retry_after=float(ra) if ra else None) from exc
        except (anthropic.AuthenticationError, anthropic.PermissionDeniedError) as exc:
            raise LLMAuthError("Model API credentials are missing or invalid.") from exc
        except anthropic.BadRequestError as exc:
            raise LLMError(f"Model API rejected the request: {exc.message}") from exc
        except anthropic.APIStatusError as exc:
            raise LLMUnavailable(f"Model API error {exc.status_code}.") from exc
        except anthropic.APIConnectionError as exc:
            raise LLMUnavailable("Could not reach the model API.") from exc
        except anthropic.AnthropicError as exc:
            raise LLMAuthError(f"Model client error: {exc}") from exc
        except TypeError as exc:  # the SDK raises TypeError when no credentials can be resolved
            if "authentication" not in str(exc).lower():
                raise
            raise LLMAuthError("No Claude API credentials are configured (run `ant auth login` or set "
                               "ANTHROPIC_API_KEY).") from exc

        u = resp.usage
        usage = {"input_tokens": u.input_tokens or 0, "cached_tokens": getattr(u, "cache_read_input_tokens", 0) or 0,
                 "cache_write_tokens": getattr(u, "cache_creation_input_tokens", 0) or 0,
                 "output_tokens": u.output_tokens or 0, "thinking_tokens": 0}
        model_version = getattr(resp, "model", None)
        if resp.stop_reason == "refusal":
            return Generation(None, "refusal", "refusal", usage, model_version)
        if resp.stop_reason == "max_tokens":
            return Generation(None, "max_tokens", "max_tokens", usage, model_version)
        parsed = getattr(resp, "parsed_output", None)
        if parsed is None:
            return Generation(None, "invalid", resp.stop_reason, usage, model_version)
        return Generation(parsed, "stop", resp.stop_reason, usage, model_version)

    def box_to_pt(self, box, image_w, image_h, page_w_pt, page_h_pt):
        x0, y0, x1, y1 = (float(v) for v in box)
        sx, sy = page_w_pt / image_w, page_h_pt / image_h
        return [round(x0 * sx, 2), round(y0 * sy, 2), round(x1 * sx, 2), round(y1 * sy, 2)]

    def pt_to_box(self, bbox_pt, image_w, image_h, page_w_pt, page_h_pt):
        sx, sy = image_w / page_w_pt, image_h / page_h_pt
        x0, y0, x1, y1 = bbox_pt
        return [round(x0 * sx), round(y0 * sy), round(x1 * sx), round(y1 * sy)]

    def ping(self, model: str) -> None:
        try:
            self._get_client().models.retrieve(model)
        except TypeError as exc:
            raise LLMAuthError("No Claude API credentials are configured.") from exc
