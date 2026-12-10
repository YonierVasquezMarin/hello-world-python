import os
import unittest
from unittest.mock import MagicMock, patch

import agents.asistente.agent as agent
from agents.asistente.agent import (
    FALLBACK_INSTRUCTION,
    root_agent,
    system_instruction,
)


class SystemInstructionTests(unittest.TestCase):
    def setUp(self) -> None:
        agent._langfuse_client = None
        agent._fallback_warned = False

    def test_el_agente_usa_la_funcion_de_instruccion(self) -> None:
        self.assertIs(root_agent.instruction, system_instruction)

    def test_sin_claves_usa_el_texto_local_sin_construir_el_cliente(self) -> None:
        cases = (
            {},
            {"LANGFUSE_PUBLIC_KEY": "pk"},
            {"LANGFUSE_SECRET_KEY": "sk"},
            {"LANGFUSE_PUBLIC_KEY": "  ", "LANGFUSE_SECRET_KEY": "  "},
        )
        for env in cases:
            with self.subTest(env=env):
                agent._langfuse_client = None
                with patch.dict(os.environ, env, clear=True):
                    with patch("langfuse.Langfuse") as langfuse:
                        text = system_instruction(None)

                self.assertEqual(text, FALLBACK_INSTRUCTION)
                langfuse.assert_not_called()

    def test_un_prompt_compilado_reemplaza_al_texto_local(self) -> None:
        prompt = MagicMock()
        prompt.is_fallback = False
        prompt.compile.return_value = "  Responde en verso.  "
        client = MagicMock()
        client.get_prompt.return_value = prompt
        env = {
            "LANGFUSE_PUBLIC_KEY": " pk ",
            "LANGFUSE_SECRET_KEY": " sk ",
            "LANGFUSE_BASE_URL": " https://us.cloud.langfuse.com ",
            "LANGFUSE_PROMPT_NAME": "asistente",
            "LANGFUSE_PROMPT_LABEL": "production",
        }

        with patch.dict(os.environ, env, clear=True):
            with patch("langfuse.Langfuse", return_value=client) as langfuse:
                first = system_instruction(None)
                second = system_instruction(None)

        self.assertEqual(first, "Responde en verso.")
        self.assertEqual(second, "Responde en verso.")
        langfuse.assert_called_once_with(
            public_key="pk",
            secret_key="sk",
            base_url="https://us.cloud.langfuse.com",
            tracing_enabled=False,
        )
        self.assertEqual(client.get_prompt.call_count, 2)
        client.get_prompt.assert_called_with(
            "asistente",
            type="text",
            label="production",
            cache_ttl_seconds=300,
            fallback=FALLBACK_INSTRUCTION,
            fetch_timeout_seconds=3,
        )

    def test_un_nombre_vacio_vuelve_a_los_predeterminados(self) -> None:
        prompt = MagicMock()
        prompt.is_fallback = False
        prompt.compile.return_value = "Hola."
        client = MagicMock()
        client.get_prompt.return_value = prompt
        env = {
            "LANGFUSE_PUBLIC_KEY": "pk",
            "LANGFUSE_SECRET_KEY": "sk",
            "LANGFUSE_PROMPT_NAME": "   ",
            "LANGFUSE_PROMPT_LABEL": "",
        }

        with patch.dict(os.environ, env, clear=True):
            with patch("langfuse.Langfuse", return_value=client):
                text = system_instruction(None)

        self.assertEqual(text, "Hola.")
        client.get_prompt.assert_called_once_with(
            "asistente",
            type="text",
            label="production",
            cache_ttl_seconds=300,
            fallback=FALLBACK_INSTRUCTION,
            fetch_timeout_seconds=3,
        )

    def test_el_respaldo_de_langfuse_avisa_una_sola_vez(self) -> None:
        prompt = MagicMock()
        prompt.is_fallback = True
        prompt.compile.return_value = FALLBACK_INSTRUCTION
        client = MagicMock()
        client.get_prompt.return_value = prompt
        env = {"LANGFUSE_PUBLIC_KEY": "pk", "LANGFUSE_SECRET_KEY": "sk"}

        with patch.dict(os.environ, env, clear=True):
            with patch("langfuse.Langfuse", return_value=client):
                with self.assertLogs("agents.asistente.agent", level="WARNING") as logs:
                    first = system_instruction(None)
                    second = system_instruction(None)

        self.assertEqual(first, FALLBACK_INSTRUCTION)
        self.assertEqual(second, FALLBACK_INSTRUCTION)
        self.assertEqual(len(logs.output), 1)
        self.assertIn("Se usa el texto local.", logs.output[0])

    def test_un_prompt_vacio_usa_el_texto_local(self) -> None:
        prompt = MagicMock()
        prompt.is_fallback = False
        prompt.compile.return_value = "   "
        client = MagicMock()
        client.get_prompt.return_value = prompt
        env = {"LANGFUSE_PUBLIC_KEY": "pk", "LANGFUSE_SECRET_KEY": "sk"}

        with patch.dict(os.environ, env, clear=True):
            with patch("langfuse.Langfuse", return_value=client):
                with self.assertLogs("agents.asistente.agent", level="WARNING") as logs:
                    text = system_instruction(None)

        self.assertEqual(text, FALLBACK_INSTRUCTION)
        self.assertEqual(len(logs.output), 1)

    def test_un_fallo_de_langfuse_usa_el_texto_local_y_avisa_una_vez(self) -> None:
        client = MagicMock()
        client.get_prompt.side_effect = RuntimeError("red")
        env = {"LANGFUSE_PUBLIC_KEY": "pk", "LANGFUSE_SECRET_KEY": "sk"}

        with patch.dict(os.environ, env, clear=True):
            with patch("langfuse.Langfuse", return_value=client):
                with self.assertLogs("agents.asistente.agent", level="WARNING") as logs:
                    first = system_instruction(None)
                    second = system_instruction(None)

        self.assertEqual(first, FALLBACK_INSTRUCTION)
        self.assertEqual(second, FALLBACK_INSTRUCTION)
        self.assertEqual(len(logs.output), 1)
        self.assertIn("Se usa el texto local.", logs.output[0])
