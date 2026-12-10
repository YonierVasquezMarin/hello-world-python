import unittest
import uuid
from types import SimpleNamespace
from unittest.mock import patch

from app.application.chat_service import ChatUnavailableError
from app.infrastructure.adk_chat_gateway import (
    APP_NAME,
    USER_ID,
    AdkChatGateway,
    UnavailableChatGateway,
)


class Event:
    def __init__(self, text: str | None, final: bool) -> None:
        self.content = SimpleNamespace(parts=[SimpleNamespace(text=text)])
        self._final = final

    def is_final_response(self) -> bool:
        return self._final


class FakeSessionService:
    def __init__(self, existing: set[str] | None = None) -> None:
        self.existing = set(existing or [])
        self.created: list[str] = []

    async def get_session(self, *, app_name: str, user_id: str, session_id: str) -> object | None:
        self.last_get = (app_name, user_id, session_id)
        if session_id in self.existing:
            return SimpleNamespace(id=session_id)
        return None

    async def create_session(self, *, app_name: str, user_id: str, session_id: str) -> object:
        self.created.append(session_id)
        self.existing.add(session_id)
        return SimpleNamespace(id=session_id)


class FakeRunner:
    def __init__(self, events: list[Event], error: Exception | None = None) -> None:
        self.events = events
        self.error = error
        self.calls: list[tuple[str, str, str]] = []

    async def run_async(self, *, user_id: str, session_id: str, new_message: object):
        parts = getattr(new_message, "parts", None) or []
        text = parts[0].text
        self.calls.append((user_id, session_id, text))
        if self.error is not None:
            raise self.error
        for event in self.events:
            yield event


class AdkChatGatewayTests(unittest.TestCase):
    def setUp(self) -> None:
        self.sessions = FakeSessionService()
        self.runner = FakeRunner(
            [Event("pensando", final=False), Event("El euro.", final=True)]
        )
        self.gateway = AdkChatGateway(self.runner, self.sessions)

    def tearDown(self) -> None:
        self.gateway.close()

    def test_crea_la_sesion_y_devuelve_el_texto_final(self) -> None:
        fixed = uuid.UUID("12345678-1234-5678-1234-567812345678")
        with patch("app.infrastructure.adk_chat_gateway.uuid.uuid4", return_value=fixed):
            turn = self.gateway.reply(None, "¿Cuál es la moneda de Francia?")

        self.assertEqual(turn.reply, "El euro.")
        self.assertEqual(turn.session_id, str(fixed))
        self.assertEqual(self.sessions.created, [str(fixed)])
        self.assertEqual(self.sessions.last_get, (APP_NAME, USER_ID, str(fixed)))
        self.assertEqual(
            self.runner.calls,
            [(USER_ID, str(fixed), "¿Cuál es la moneda de Francia?")],
        )

    def test_reutiliza_la_sesion_existente(self) -> None:
        self.sessions.existing.add("sesion-1")

        turn = self.gateway.reply("sesion-1", "¿Y de Italia?")

        self.assertEqual(turn.session_id, "sesion-1")
        self.assertEqual(turn.reply, "El euro.")
        self.assertEqual(self.sessions.created, [])

    def test_sin_texto_final_queda_indisponible(self) -> None:
        self.runner.events = [Event("pensando", final=False)]

        with self.assertRaises(ChatUnavailableError):
            self.gateway.reply("sesion-1", "Hola")

    def test_un_fallo_del_runner_queda_indisponible(self) -> None:
        self.runner.error = RuntimeError("modelo caído")

        with self.assertLogs("app.infrastructure.adk_chat_gateway", level="ERROR"):
            with self.assertRaises(ChatUnavailableError) as caught:
                self.gateway.reply("sesion-1", "Hola")

        self.assertEqual(str(caught.exception), "El agente no está disponible")


class BuildAdkChatGatewayTests(unittest.TestCase):
    def test_precarga_el_prompt_antes_del_runner(self) -> None:
        order: list[str] = []

        def warm() -> None:
            order.append("warm")

        def runner(*_args: object, **_kwargs: object) -> object:
            order.append("runner")
            return object()

        with (
            patch("agents.asistente.agent.warm_system_prompt", side_effect=warm),
            patch("google.adk.runners.Runner", side_effect=runner),
            patch("google.adk.sessions.InMemorySessionService", return_value=object()),
            patch(
                "app.infrastructure.adk_chat_gateway.AdkChatGateway",
                return_value=object(),
            ),
        ):
            from app.infrastructure.adk_chat_gateway import build_adk_chat_gateway

            build_adk_chat_gateway()

        self.assertEqual(order, ["warm", "runner"])


class UnavailableChatGatewayTests(unittest.TestCase):
    def test_responde_que_falta_la_clave(self) -> None:
        gateway = UnavailableChatGateway()

        with self.assertRaises(ChatUnavailableError) as caught:
            gateway.reply(None, "Hola")

        self.assertEqual(str(caught.exception), "Falta GOOGLE_API_KEY. El chat queda apagado.")
