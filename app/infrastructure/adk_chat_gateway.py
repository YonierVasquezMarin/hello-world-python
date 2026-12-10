import asyncio
import logging
import os
import threading
import uuid
from collections.abc import AsyncIterator

try:
    from typing import Protocol
except ImportError:  # Python 3.7
    from typing_extensions import Protocol

from app.application.chat_service import ChatTurn, ChatUnavailableError

logger = logging.getLogger(__name__)

APP_NAME = "hello-world-python"
USER_ID = "web"
MISSING_KEY_MESSAGE = "Falta GOOGLE_API_KEY. El chat queda apagado."
UNAVAILABLE_MESSAGE = "El agente no está disponible"


class _SessionService(Protocol):
    async def get_session(
        self, *, app_name: str, user_id: str, session_id: str
    ) -> object | None:
        """Devuelve la sesión o None si todavía no existe."""

    async def create_session(
        self, *, app_name: str, user_id: str, session_id: str
    ) -> object:
        """Crea la sesión identificada por app, usuario e id."""


class _Runner(Protocol):
    def run_async(
        self, *, user_id: str, session_id: str, new_message: object
    ) -> AsyncIterator[object]:
        """Emite los eventos de un turno del agente."""


class UnavailableChatGateway:
    """Adaptador usado cuando no hay clave de AI Studio."""

    def reply(self, session_id: str | None, prompt: str) -> ChatTurn:
        raise ChatUnavailableError(MISSING_KEY_MESSAGE)


class AdkChatGateway:
    """Ejecuta el root_agent del ADK y guarda la sesión en memoria."""

    def __init__(self, runner: _Runner, session_service: _SessionService) -> None:
        self._runner = runner
        self._session_service = session_service
        self._loop = asyncio.new_event_loop()
        ready = threading.Event()

        def _run_loop() -> None:
            asyncio.set_event_loop(self._loop)
            self._loop.call_soon(ready.set)
            self._loop.run_forever()

        self._thread = threading.Thread(target=_run_loop, name="adk-chat", daemon=True)
        self._thread.start()
        if not ready.wait(timeout=5):
            raise ChatUnavailableError(UNAVAILABLE_MESSAGE)

    def close(self) -> None:
        if self._loop.is_running():
            self._loop.call_soon_threadsafe(self._loop.stop)
        self._thread.join(timeout=5)
        if not self._loop.is_closed():
            self._loop.close()

    def reply(self, session_id: str | None, prompt: str) -> ChatTurn:
        future = asyncio.run_coroutine_threadsafe(
            self._reply(session_id, prompt),
            self._loop,
        )
        try:
            return future.result()
        except ChatUnavailableError:
            raise
        except Exception as exc:
            logger.exception("El agente no pudo responder")
            raise ChatUnavailableError(UNAVAILABLE_MESSAGE) from exc

    async def _reply(self, session_id: str | None, prompt: str) -> ChatTurn:
        from google.genai import types

        active_session_id = session_id or str(uuid.uuid4())
        existing = await self._session_service.get_session(
            app_name=APP_NAME,
            user_id=USER_ID,
            session_id=active_session_id,
        )
        if existing is None:
            await self._session_service.create_session(
                app_name=APP_NAME,
                user_id=USER_ID,
                session_id=active_session_id,
            )

        message = types.Content(role="user", parts=[types.Part.from_text(text=prompt)])
        reply = ""
        async for event in self._runner.run_async(
            user_id=USER_ID,
            session_id=active_session_id,
            new_message=message,
        ):
            text = _final_text(event)
            if text:
                reply = text

        if not reply:
            raise ChatUnavailableError(UNAVAILABLE_MESSAGE)
        return ChatTurn(reply=reply, session_id=active_session_id)


def build_adk_chat_gateway() -> AdkChatGateway:
    os.environ.setdefault("GOOGLE_GENAI_USE_ENTERPRISE", "FALSE")
    from google.adk.runners import Runner
    from google.adk.sessions import InMemorySessionService

    from agents.asistente.agent import root_agent, warm_system_prompt

    warm_system_prompt()
    session_service = InMemorySessionService()
    runner = Runner(
        app_name=APP_NAME,
        agent=root_agent,
        session_service=session_service,
    )
    return AdkChatGateway(runner, session_service)


def _final_text(event: object) -> str:
    is_final = getattr(event, "is_final_response", None)
    if not callable(is_final) or not is_final():
        return ""
    content = getattr(event, "content", None)
    parts = getattr(content, "parts", None) or []
    return "".join(part.text for part in parts if getattr(part, "text", None))
