import logging
import os
from typing import Any

from google.adk.agents.llm_agent import Agent

logger = logging.getLogger(__name__)

DEFAULT_MODEL = "gemini-3.5-flash-lite"
DEFAULT_PROMPT_NAME = "asistente"
DEFAULT_PROMPT_LABEL = "production"
PROMPT_CACHE_TTL_SECONDS = 300
PROMPT_FETCH_TIMEOUT_SECONDS = 3

FALLBACK_INSTRUCTION = (
    "Eres un asistente breve y claro. "
    "Respondes en español. "
    "Si no sabes algo, lo dices."
)

_langfuse_client: Any = None
_fallback_warned = False


def _model_name() -> str:
    configured = os.environ.get("GEMINI_MODEL", DEFAULT_MODEL).strip()
    return configured or DEFAULT_MODEL


def _setting(name: str, default: str) -> str:
    configured = os.environ.get(name, default).strip()
    return configured or default


def langfuse_configured() -> bool:
    public_key = os.environ.get("LANGFUSE_PUBLIC_KEY", "").strip()
    secret_key = os.environ.get("LANGFUSE_SECRET_KEY", "").strip()
    return bool(public_key and secret_key)


def _langfuse() -> Any:
    global _langfuse_client
    if _langfuse_client is None:
        from langfuse import Langfuse

        kwargs: dict[str, Any] = {
            "public_key": os.environ.get("LANGFUSE_PUBLIC_KEY", "").strip(),
            "secret_key": os.environ.get("LANGFUSE_SECRET_KEY", "").strip(),
            "tracing_enabled": False,
        }
        base_url = os.environ.get("LANGFUSE_BASE_URL", "").strip()
        if base_url:
            kwargs["base_url"] = base_url
        _langfuse_client = Langfuse(**kwargs)
    return _langfuse_client


def _warn_fallback_once(exc: BaseException | None = None) -> None:
    global _fallback_warned
    if _fallback_warned:
        return
    _fallback_warned = True
    logger.warning(
        "Langfuse no entregó el prompt. Se usa el texto local.",
        exc_info=exc,
    )


def system_instruction(_context: object) -> str:
    if not langfuse_configured():
        return FALLBACK_INSTRUCTION
    try:
        prompt = _langfuse().get_prompt(
            _setting("LANGFUSE_PROMPT_NAME", DEFAULT_PROMPT_NAME),
            type="text",
            label=_setting("LANGFUSE_PROMPT_LABEL", DEFAULT_PROMPT_LABEL),
            cache_ttl_seconds=PROMPT_CACHE_TTL_SECONDS,
            fallback=FALLBACK_INSTRUCTION,
            fetch_timeout_seconds=PROMPT_FETCH_TIMEOUT_SECONDS,
        )
    except Exception as exc:
        _warn_fallback_once(exc)
        return FALLBACK_INSTRUCTION

    if getattr(prompt, "is_fallback", False):
        _warn_fallback_once()

    text = str(prompt.compile()).strip()
    if not text:
        _warn_fallback_once()
        return FALLBACK_INSTRUCTION
    return text


def warm_system_prompt() -> None:
    system_instruction(None)


root_agent = Agent(
    model=_model_name(),
    name="asistente",
    description="Responde preguntas en español.",
    instruction=system_instruction,
)
