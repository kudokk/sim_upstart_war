import os
from typing import Optional
from google import genai

# 戦術査定・描写ともに高速かつ高精度な標準モデルを使用
DEFAULT_MODEL = "gemini-3.5-flash"

def get_gemini_client() -> Optional[genai.Client]:
    """
    環境変数 GEMINI_API_KEY が設定されていれば genai.Client を返す。
    未設定の場合は None を返し、ローカルフォールバックへ移行させる。
    """
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None
    try:
        return genai.Client(api_key=api_key)
    except Exception:
        return None
