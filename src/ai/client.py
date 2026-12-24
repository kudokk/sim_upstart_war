import os
import time
from typing import Any
from google import genai
from google.genai import types

PRIMARY_MODEL = "gemini-3.5-flash-lite"
FALLBACK_MODELS = [
    "gemini-3.8-flash",
    "gemini-4-hydrogen",
]


def get_gemini_client() -> genai.Client | None:
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None
    try:
        return genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(timeout=20000),
        )
    except Exception:
        return None


def generate_with_fallback(
    client: genai.Client,
    contents: Any,
    config: Any = None,
    primary_model: str = PRIMARY_MODEL,
) -> Any:
    models_to_try = [primary_model] + [m for m in FALLBACK_MODELS if m != primary_model]
    last_err: Exception | None = None

    for model_name in models_to_try:
        for attempt in range(2):
            try:
                return client.models.generate_content(
                    model=model_name,
                    contents=contents,
                    config=config,
                )
            except Exception as exc:
                last_err = exc
                err_str = str(exc)
                is_transient = any(code in err_str for code in ["503", "429", "UNAVAILABLE", "RESOURCE_EXHAUSTED"])
                if is_transient and attempt == 0:
                    time.sleep(1.0)
                    continue
                break

    if last_err:
        raise last_err
    raise RuntimeError("No Gemini models succeeded")
