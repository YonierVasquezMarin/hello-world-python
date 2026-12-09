from dataclasses import dataclass

try:
    from typing import Protocol
except ImportError:  # Python 3.7
    from typing_extensions import Protocol

from app.domain.response import ChatResponse


class ChatUnavailableError(Exception):
    """El agente no puede responder este turno."""


@dataclass(frozen=True)
class ChatTurn:
    reply: str
    session_id: str


class _ChatAgent(Protocol):
    def reply(self, session_id: str | None, prompt: str) -> ChatTurn:
        """Responde el prompt y devuelve el id de la sesión usada."""


class ChatService:
    """Caso de uso del endpoint de chat."""

    def __init__(self, agent: _ChatAgent) -> None:
        self._agent = agent

    def send(self, prompt: str, session_id: str | None) -> ChatResponse:
        turn = self._agent.reply(session_id, prompt)
        return ChatResponse(reply=turn.reply, session_id=turn.session_id)
