"""Google Gemini API integration with strict key protection, rate-limit retry, and error handling."""

from __future__ import annotations

import json
import re
import time
from typing import Any

from google import genai
from google.genai import types

from app.config import settings


class GeminiNotConfiguredError(RuntimeError):
    """Raised when GEMINI_API_KEY is missing from backend environment configuration."""


class GeminiAPIError(RuntimeError):
    """Raised when Google Gemini API returns an error, rate-limit, or timeout."""


class GeminiProvider:
    """Backend-only wrapper around the official google-genai SDK."""

    FALLBACK_MODELS = ("gemini-2.5-flash", "gemini-2.0-flash", "gemini-1.5-flash")

    def _get_client(self) -> genai.Client:
        if not settings.has_gemini_key:
            raise GeminiNotConfiguredError(
                "Google Gemini API key is not configured. Add GEMINI_API_KEY to your .env file "
                "or configure it on the Settings page."
            )
        return genai.Client(api_key=settings.gemini_api_key)

    def _candidate_models(self) -> list[str]:
        preferred = settings.gemini_model
        models = [preferred]
        for m in self.FALLBACK_MODELS:
            if m not in models:
                models.append(m)
        return models

    def generate_text(
        self,
        prompt: str,
        system_instruction: str = "",
        temperature: float = 0.1,
        timeout_seconds: int = 45,
        max_retries: int = 2,
    ) -> tuple[str, str]:
        """Generate text from Gemini; returns (response_text, model_used)."""
        client = self._get_client()
        last_error: Exception | None = None

        for model_name in self._candidate_models():
            for attempt in range(max_retries + 1):
                try:
                    config = types.GenerateContentConfig(
                        temperature=temperature,
                        system_instruction=system_instruction or None,
                        http_options=types.HttpOptions(timeout=timeout_seconds * 1000),
                    )
                    response = client.models.generate_content(
                        model=model_name,
                        contents=prompt,
                        config=config,
                    )
                    text = (response.text or "").strip()
                    if not text:
                        raise GeminiAPIError("Gemini returned an empty response.")
                    return text, model_name
                except Exception as exc:
                    last_error = exc
                    msg = str(exc).lower()
                    # Rate limit / transient error -> backoff and retry
                    if any(tok in msg for tok in ("429", "resource_exhausted", "rate", "quota", "503", "timeout")):
                        if attempt < max_retries:
                            time.sleep(1.5 * (attempt + 1))
                            continue
                    # Model not found or unsupported -> try next candidate model
                    if any(tok in msg for tok in ("404", "not found", "not supported", "invalid argument")):
                        break
                    # Authentication failure -> fail fast
                    if any(tok in msg for tok in ("401", "403", "api_key_invalid", "permission_denied")):
                        raise GeminiAPIError(
                            "Gemini API key was rejected (invalid or unauthorized). Please check Settings."
                        ) from exc
                    break

        raise GeminiAPIError(f"Gemini API request failed: {last_error}")

    def generate_json(
        self,
        prompt: str,
        system_instruction: str = "",
        temperature: float = 0.0,
        timeout_seconds: int = 45,
    ) -> tuple[dict[str, Any] | list[Any], str]:
        """Generate structured JSON from Gemini and parse it safely."""
        client = self._get_client()
        last_error: Exception | None = None

        for model_name in self._candidate_models():
            for attempt in range(2):
                try:
                    config = types.GenerateContentConfig(
                        temperature=temperature,
                        system_instruction=system_instruction or None,
                        response_mime_type="application/json",
                        http_options=types.HttpOptions(timeout=timeout_seconds * 1000),
                    )
                    response = client.models.generate_content(
                        model=model_name,
                        contents=prompt,
                        config=config,
                    )
                    raw = (response.text or "").strip()
                    parsed = _extract_json(raw)
                    return parsed, model_name
                except Exception as exc:
                    last_error = exc
                    msg = str(exc).lower()
                    if any(tok in msg for tok in ("429", "resource_exhausted", "503", "timeout")):
                        if attempt == 0:
                            time.sleep(1.5)
                            continue
                    if any(tok in msg for tok in ("404", "not found", "not supported")):
                        break
                    if any(tok in msg for tok in ("401", "403", "api_key_invalid")):
                        raise GeminiAPIError(
                            "Gemini API key was rejected (invalid or unauthorized). Please check Settings."
                        ) from exc
                    break

        raise GeminiAPIError(f"Gemini structured JSON request failed: {last_error}")

    def check_connection(self) -> dict[str, Any]:
        """Verify live Gemini connectivity without exposing API credentials."""
        if not settings.has_gemini_key:
            return {
                "configured": False,
                "connected": False,
                "model": settings.gemini_model,
                "message": "GEMINI_API_KEY is not configured.",
            }
        try:
            text, used_model = self.generate_text(
                prompt="Reply with the single word: OK",
                temperature=0.0,
                timeout_seconds=15,
                max_retries=0,
            )
            return {
                "configured": True,
                "connected": True,
                "model": used_model,
                "message": f"Connected successfully ({text[:20]}).",
            }
        except Exception as exc:
            return {
                "configured": True,
                "connected": False,
                "model": settings.gemini_model,
                "message": str(exc),
            }


def _extract_json(raw: str) -> dict[str, Any] | list[Any]:
    """Parse JSON safely, stripping optional markdown code fences."""
    cleaned = raw.strip()
    fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)```", cleaned)
    if fence_match:
        cleaned = fence_match.group(1).strip()
    return json.loads(cleaned)


gemini_provider = GeminiProvider()
