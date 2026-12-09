import unittest

from flask import Flask

from app.application.chat_service import ChatUnavailableError
from app.domain.response import ChatResponse
from app.presentation.chat_controller import create_chat_controller


class FakeChatService:
    def __init__(
        self,
        response: ChatResponse | None = None,
        error: Exception | None = None,
    ) -> None:
        self.response = response
        self.error = error
        self.calls: list[tuple[str, str | None]] = []

    def send(self, prompt: str, session_id: str | None) -> ChatResponse:
        self.calls.append((prompt, session_id))
        if self.error is not None:
            raise self.error
        assert self.response is not None
        return self.response


def _client(service: FakeChatService):
    app = Flask(__name__)
    app.register_blueprint(create_chat_controller(service))
    return app.test_client()


class ChatControllerTests(unittest.TestCase):
    def test_post_devuelve_la_respuesta(self) -> None:
        service = FakeChatService(
            ChatResponse(reply="El euro.", session_id="sesion-1")
        )
        client = _client(service)

        response = client.post(
            "/api/v1/chat",
            json={"prompt": " ¿Cuál es la moneda de Francia? ", "sessionId": " sesion-1 "},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.get_json(),
            {"reply": "El euro.", "sessionId": "sesion-1"},
        )
        self.assertEqual(
            service.calls,
            [("¿Cuál es la moneda de Francia?", "sesion-1")],
        )

    def test_sin_sesion_envia_none(self) -> None:
        service = FakeChatService(ChatResponse(reply="Hola.", session_id="nueva"))
        client = _client(service)

        response = client.post("/api/v1/chat", json={"prompt": "Hola"})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["sessionId"], "nueva")
        self.assertEqual(service.calls, [("Hola", None)])

    def test_prompt_vacio_responde_400(self) -> None:
        service = FakeChatService()
        client = _client(service)

        response = client.post("/api/v1/chat", json={"prompt": "   "})

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.get_json(), {"error": "El prompt es obligatorio"})
        self.assertEqual(service.calls, [])

    def test_sin_json_responde_400(self) -> None:
        service = FakeChatService()
        client = _client(service)

        response = client.post("/api/v1/chat", data="hola", content_type="text/plain")

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.get_json(), {"error": "El cuerpo debe ser un objeto JSON"})
        self.assertEqual(service.calls, [])

    def test_session_id_no_texto_responde_400(self) -> None:
        service = FakeChatService()
        client = _client(service)

        response = client.post("/api/v1/chat", json={"prompt": "Hola", "sessionId": 12})

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.get_json(), {"error": "El cuerpo del chat no es válido"})
        self.assertEqual(service.calls, [])

    def test_agente_apagado_responde_503(self) -> None:
        service = FakeChatService(
            error=ChatUnavailableError("Falta GOOGLE_API_KEY. El chat queda apagado.")
        )
        client = _client(service)

        response = client.post("/api/v1/chat", json={"prompt": "Hola"})

        self.assertEqual(response.status_code, 503)
        self.assertEqual(
            response.get_json(),
            {"error": "Falta GOOGLE_API_KEY. El chat queda apagado."},
        )
