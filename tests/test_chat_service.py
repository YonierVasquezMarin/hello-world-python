import unittest

from app.application.chat_service import ChatService, ChatTurn, ChatUnavailableError
from app.domain.response import ChatResponse


class FakeAgent:
    def __init__(self, turn: ChatTurn | None = None, error: Exception | None = None) -> None:
        self.turn = turn
        self.error = error
        self.calls: list[tuple[str | None, str]] = []

    def reply(self, session_id: str | None, prompt: str) -> ChatTurn:
        self.calls.append((session_id, prompt))
        if self.error is not None:
            raise self.error
        assert self.turn is not None
        return self.turn


class ChatServiceTests(unittest.TestCase):
    def test_devuelve_la_respuesta_y_la_sesion(self) -> None:
        agent = FakeAgent(ChatTurn(reply="El euro.", session_id="sesion-1"))
        service = ChatService(agent)

        response = service.send("¿Cuál es la moneda de Francia?", "sesion-1")

        self.assertEqual(agent.calls, [("sesion-1", "¿Cuál es la moneda de Francia?")])
        self.assertEqual(
            response,
            ChatResponse(reply="El euro.", session_id="sesion-1"),
        )
        self.assertEqual(
            response.model_dump(by_alias=True),
            {"reply": "El euro.", "sessionId": "sesion-1"},
        )

    def test_sin_sesion_delega_none_para_crear_una(self) -> None:
        agent = FakeAgent(ChatTurn(reply="El euro.", session_id="nueva"))
        service = ChatService(agent)

        response = service.send("Hola", None)

        self.assertEqual(agent.calls, [(None, "Hola")])
        self.assertEqual(response.session_id, "nueva")

    def test_propaga_la_indisponibilidad(self) -> None:
        agent = FakeAgent(error=ChatUnavailableError("El agente no está disponible"))
        service = ChatService(agent)

        with self.assertRaises(ChatUnavailableError) as caught:
            service.send("Hola", None)

        self.assertEqual(str(caught.exception), "El agente no está disponible")
