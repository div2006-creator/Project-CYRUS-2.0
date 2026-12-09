"""Optional local Ollama HTTP adapter with graceful availability & timeout handling."""

import json
from dataclasses import dataclass
from typing import Any, Dict, Optional

import httpx

from app.core.config import get_settings


@dataclass
class OllamaStatus:
    available: bool
    model: str
    reason: str


def check_ollama_availability(
    base_url: Optional[str] = None,
    preferred_model: Optional[str] = None,
) -> OllamaStatus:
    """Check whether local Ollama daemon is reachable and has a usable model."""
    settings = get_settings()
    url = (base_url or settings.OLLAMA_BASE_URL).rstrip("/")
    model = preferred_model or settings.OLLAMA_MODEL

    try:
        with httpx.Client(timeout=2.0, trust_env=False) as client:
            resp = client.get(f"{url}/api/tags")
            if resp.status_code != 200:
                return OllamaStatus(
                    available=False,
                    model=model,
                    reason=f"Ollama returned HTTP {resp.status_code}; using deterministic analysis.",
                )
            data = resp.json()
            models = [m.get("name", "") for m in data.get("models", []) if isinstance(m, dict)]
            if not models:
                return OllamaStatus(
                    available=False,
                    model=model,
                    reason="Ollama is running but no local models are pulled; using deterministic analysis.",
                )
            chosen = model if model in models else models[0]
            return OllamaStatus(available=True, model=chosen, reason="Ollama available.")
    except (httpx.RequestError, httpx.TimeoutException, ValueError) as exc:
        return OllamaStatus(
            available=False,
            model=model,
            reason=f"Ollama unavailable ({type(exc).__name__}); using deterministic analysis.",
        )


def generate_structured_json(
    *,
    system_prompt: str,
    user_prompt: str,
    base_url: Optional[str] = None,
    model_name: Optional[str] = None,
    timeout_seconds: Optional[float] = None,
) -> Optional[Dict[str, Any]]:
    """Invoke local Ollama /api/generate expecting JSON output; return None on any error."""
    settings = get_settings()
    url = (base_url or settings.OLLAMA_BASE_URL).rstrip("/")
    model = model_name or settings.OLLAMA_MODEL
    timeout = timeout_seconds or settings.OLLAMA_TIMEOUT_SECONDS

    payload = {
        "model": model,
        "system": system_prompt,
        "prompt": user_prompt,
        "format": "json",
        "stream": False,
        "options": {"temperature": 0.1},
    }

    try:
        with httpx.Client(timeout=timeout, trust_env=False) as client:
            resp = client.post(f"{url}/api/generate", json=payload)
            if resp.status_code != 200:
                return None
            body = resp.json()
            raw_response = body.get("response", "")
            if not raw_response:
                return None
            parsed = json.loads(raw_response)
            return parsed if isinstance(parsed, dict) else None
    except (httpx.RequestError, httpx.TimeoutException, json.JSONDecodeError, ValueError):
        return None
