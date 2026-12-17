import hashlib
import json
import os
from pathlib import Path

from dotenv import find_dotenv, load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI

_ENV = find_dotenv()
load_dotenv(_ENV)
_CACHE_PATH = (Path(_ENV).parent if _ENV else Path(".")) / "llm_cache" / "calls.json"
_llm = None
_cache = None


def get_llm(temperature=0.0):
    return ChatGoogleGenerativeAI(
        model=os.environ["GEMINI_MODEL"], temperature=temperature, max_retries=1
    )


def text_of(content):
    """Gemini may return a plain string or a list of content blocks."""
    if isinstance(content, str):
        return content
    return "".join(
        b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text"
    )


def ask(system, human):
    """One Gemini call, cached on disk: a repeated prompt costs no quota."""
    global _llm, _cache
    if _cache is None:
        _cache = (json.loads(_CACHE_PATH.read_text(encoding="utf-8"))
                  if _CACHE_PATH.exists() else {})
    key = hashlib.sha256(
        f"{os.environ['GEMINI_MODEL']}\n{system}\n{human}".encode("utf-8")
    ).hexdigest()
    if key in _cache:
        return _cache[key]
    if _llm is None:
        _llm = get_llm()
    text = text_of(_llm.invoke([("system", system), ("human", human)]).content).strip()
    _cache[key] = text
    _CACHE_PATH.parent.mkdir(exist_ok=True)
    _CACHE_PATH.write_text(json.dumps(_cache, ensure_ascii=False), encoding="utf-8")
    return text