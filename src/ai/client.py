import os
import time
from typing import Any
from google import genai

PRIMARY_MODEL = "gemini-4-hydrogen"
FALLBACK_MODELS = [
    "gemini-3.8-flash",
    "gemini-3.5-flash-lite",
]

def get_gemini_client() -> genai.Client | None:
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None
    try:
        return genai.Client(api_key=api_key)
    except Exception:
        return None

def generate_with_fallback(
    client: genai.Client,
    contents: str,
    config: Any,
) -> Any:
    models_to_try = [PRIMARY_MODEL, *FALLBACK_MODELS]
    last_error: Exception | None = None

    for model_name in models_to_try:
        try:
            return client.models.generate_content(
                model=model_name,
                contents=contents,
                config=config,
            )
        except Exception as e:
            last_error = e
            err_str = str(e)
            if "503" in err_str or "429" in err_str or "UNAVAILABLE" in err_str or "NOT_FOUND" in err_str:
                time.sleep(0.5)
                continue
            raise

    if last_error is not None:
        raise last_error
    raise RuntimeError("AIモデルの呼び出しに失敗しました。")
