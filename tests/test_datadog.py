import json
import logging
import os
import sys
import unittest
from unittest.mock import patch

from app.infrastructure.datadog import (
    DatadogConfig,
    DatadogLogHandler,
    attach_log_handler,
    bind_trace,
    build_trace_payload,
    clear_trace,
    instrument_app,
    logs_intake_url,
    read_datadog_config,
    trace_intake_url,
)


def _record(message: str, name: str = "app.test", level: int = logging.INFO) -> logging.LogRecord:
    return logging.LogRecord(
        name=name,
        level=level,
        pathname=__file__,
        lineno=1,
        msg=message,
        args=(),
        exc_info=None,
    )


def _enabled(**overrides):
    values = {
        "enabled": True,
        "api_key": "test-key",
        "site": "datadoghq.com",
        "service": "hello-world-python",
        "env": "dev",
        "source": "python",
        "logs_enabled": True,
        "logs_injection": True,
    }
    values.update(overrides)
    return DatadogConfig(**values)


def _payload(**overrides):
    values = {
        "config": _enabled(),
        "method": "GET",
        "route": "/",
        "status_code": 200,
        "started_at": 1000.0,
        "finished_at": 1000.25,
        "url": "http://localhost/",
        "trace_id": 99,
        "span_id": 100,
        "hostname": "local",
    }
    values.update(overrides)
    return build_trace_payload(**values)


class ReadDatadogConfigTests(unittest.TestCase):
    def test_sin_api_key_queda_apagado(self) -> None:
        with patch.dict(os.environ, {}, clear=True):
            config = read_datadog_config()

        self.assertFalse(config.enabled)
        self.assertEqual(config.site, "datadoghq.com")
        self.assertEqual(config.service, "hello-world-python")
        self.assertEqual(config.env, "dev")
        self.assertEqual(config.source, "python")
        self.assertTrue(config.logs_enabled)
        self.assertTrue(config.logs_injection)

    def test_lee_las_variables(self) -> None:
        env = {
            "DD_API_KEY": "  abc  ",
            "DD_SITE": "datadoghq.eu",
            "DD_SERVICE": "svc",
            "DD_ENV": "prod",
            "DD_SOURCE": "flask",
            "DD_LOGS_ENABLED": "false",
            "DD_LOGS_INJECTION": "off",
        }
        with patch.dict(os.environ, env, clear=True):
            config = read_datadog_config()

        self.assertTrue(config.enabled)
        self.assertEqual(config.api_key, "abc")
        self.assertEqual(config.site, "datadoghq.eu")
        self.assertEqual(config.service, "svc")
        self.assertEqual(config.env, "prod")
        self.assertEqual(config.source, "flask")
        self.assertFalse(config.logs_enabled)
        self.assertFalse(config.logs_injection)


class TracePayloadTests(unittest.TestCase):
    def test_describe_la_peticion_atendida(self) -> None:
        payload = _payload()
        trace = payload["traces"][0]
        span = trace["spans"][0]

        self.assertEqual(trace["env"], "dev")
        self.assertEqual(trace["hostname"], "local")
        self.assertEqual(span["service"], "hello-world-python")
        self.assertEqual(span["resource"], "GET /")
        self.assertEqual(span["name"], "flask.request")
        self.assertEqual(span["trace_id"], "0000000000000063")
        self.assertEqual(span["span_id"], "0000000000000064")
        self.assertEqual(span["error"], 0)
        self.assertEqual(span["duration"], 250000000)
        self.assertEqual(span["meta"]["http.status_code"], "200")
        self.assertEqual(span["meta"]["http.method"], "GET")
        self.assertEqual(span["metrics"]["_sampling_priority_v1"], 1)

    def test_marca_error_cuando_la_respuesta_es_5xx(self) -> None:
        span = _payload(status_code=503)["traces"][0]["spans"][0]

        self.assertEqual(span["error"], 1)
        self.assertEqual(span["meta"]["http.status_code"], "503")


class TraceIntakeUrlTests(unittest.TestCase):
    def test_usa_el_sitio_de_la_cuenta(self) -> None:
        self.assertEqual(
            trace_intake_url("datadoghq.com"),
            "https://public-trace-http-intake.logs.datadoghq.com/v1/input",
        )
        self.assertEqual(
            trace_intake_url("us5.datadoghq.com"),
            "https://trace.browser-intake-us5-datadoghq.com/v1/input",
        )
        self.assertEqual(
            trace_intake_url("ddog-gov.com"),
            "https://browser-intake-ddog-gov.com/v1/input",
        )


class DatadogLogHandlerTests(unittest.TestCase):
    def tearDown(self) -> None:
        clear_trace()

    def test_arma_el_payload_con_el_trace_id(self) -> None:
        sent = []
        handler = DatadogLogHandler(
            api_key="test-key",
            site="datadoghq.com",
            service="svc",
            env="dev",
            source="python",
            sender=sent.append,
        )
        record = _record("hola mundo")
        record.__dict__["dd.trace_id"] = "123"
        record.__dict__["dd.span_id"] = "456"

        handler.emit(record)

        self.assertEqual(
            sent[0][0],
            {
                "message": "hola mundo",
                "status": "info",
                "service": "svc",
                "ddsource": "python",
                "ddtags": "env:dev",
                "logger": {"name": "app.test"},
                "dd.trace_id": "123",
                "dd.span_id": "456",
            },
        )

    def test_toma_el_trace_id_de_la_peticion_en_curso(self) -> None:
        sent = []
        handler = DatadogLogHandler(
            api_key="test-key",
            site="us5.datadoghq.com",
            service="svc",
            env="dev",
            source="python",
            sender=sent.append,
        )
        bind_trace(99, 100)

        handler.emit(_record("hola"))

        self.assertEqual(sent[0][0]["dd.trace_id"], "99")
        self.assertEqual(sent[0][0]["dd.span_id"], "100")
        self.assertEqual(handler._url, "https://http-intake.logs.us5.datadoghq.com/api/v2/logs")

    def test_ignora_los_logs_del_cliente_http(self) -> None:
        sent = []
        handler = DatadogLogHandler(
            api_key="test-key",
            site="datadoghq.com",
            service="svc",
            env="dev",
            source="python",
            sender=sent.append,
        )

        handler.emit(_record("interno", name="urllib3.connectionpool"))

        self.assertEqual(sent, [])

    def test_post_manda_la_api_key_en_el_header(self) -> None:
        handler = DatadogLogHandler(
            api_key="test-key",
            site="datadoghq.eu",
            service="svc",
            env="dev",
            source="python",
            sender=lambda payload: None,
        )
        with patch("app.infrastructure.datadog.urlopen") as urlopen:
            urlopen.return_value.__enter__.return_value.read.return_value = b""
            handler._post({"message": "hola"})

        called_args, _called_kwargs = urlopen.call_args
        request = called_args[0]
        self.assertEqual(request.full_url, "https://http-intake.logs.datadoghq.eu/api/v2/logs")
        self.assertEqual(request.get_method(), "POST")
        self.assertEqual(request.get_header("Dd-api-key"), "test-key")
        self.assertEqual(json.loads(request.data.decode()), [{"message": "hola"}])

    def test_incluye_el_traceback(self) -> None:
        sent = []
        handler = DatadogLogHandler(
            api_key="test-key",
            site="datadoghq.com",
            service="svc",
            env="dev",
            source="python",
            sender=sent.append,
        )
        try:
            raise RuntimeError("fallo")
        except RuntimeError:
            record = _record("error", level=logging.ERROR)
            record.exc_info = sys.exc_info()

        handler.emit(record)

        self.assertEqual(sent[0][0]["status"], "error")
        self.assertIn("fallo", sent[0][0]["message"])


class AttachLogHandlerTests(unittest.TestCase):
    def setUp(self) -> None:
        self._root = logging.getLogger()
        self._previous = list(self._root.handlers)
        self._root.handlers.clear()

    def tearDown(self) -> None:
        for handler in list(self._root.handlers):
            handler.close()
        self._root.handlers[:] = self._previous

    def test_agrega_un_solo_handler(self) -> None:
        attach_log_handler(_enabled(), sender=lambda payload: None)
        attach_log_handler(_enabled(), sender=lambda payload: None)

        found = [handler for handler in self._root.handlers if isinstance(handler, DatadogLogHandler)]
        self.assertEqual(len(found), 1)

    def test_no_agrega_handler_si_los_logs_estan_apagados(self) -> None:
        attach_log_handler(_enabled(logs_enabled=False), sender=lambda payload: None)
        attach_log_handler(_enabled(enabled=False), sender=lambda payload: None)

        self.assertEqual(self._root.handlers, [])


class LogsIntakeUrlTests(unittest.TestCase):
    def test_usa_el_sitio_de_la_cuenta(self) -> None:
        self.assertEqual(
            logs_intake_url("datadoghq.com"),
            "https://http-intake.logs.datadoghq.com/api/v2/logs",
        )


class RequestTracingTests(unittest.TestCase):
    def setUp(self) -> None:
        try:
            from flask import Flask
        except ImportError:
            self.skipTest("Flask no está instalado en este intérprete")
        self.Flask = Flask
        self._root = logging.getLogger()
        self._previous_handlers = list(self._root.handlers)
        self._previous_level = self._root.level
        self._root.handlers.clear()
        self._root.setLevel(logging.INFO)

    def tearDown(self) -> None:
        clear_trace()
        for handler in list(self._root.handlers):
            handler.close()
        self._root.handlers[:] = self._previous_handlers
        self._root.setLevel(self._previous_level)

    def test_la_vista_responde_y_despues_queda_la_traza(self) -> None:
        app = self.Flask(__name__)
        events = []
        traces = []
        logs = []

        @app.route("/")
        def index():
            events.append("vista")
            logging.getLogger("app.test").info("dentro")
            return "ok", 200

        instrument_app(app, _enabled(service="svc"), trace_sender=traces.append, log_sender=logs.append)
        instrument_app(app, _enabled(service="svc"), trace_sender=traces.append, log_sender=logs.append)

        response = app.test_client().get("/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_data(as_text=True), "ok")
        self.assertEqual(events, ["vista"])
        self.assertEqual(len(traces), 1)
        span = traces[0]["traces"][0]["spans"][0]
        self.assertEqual(span["resource"], "GET /")
        self.assertEqual(span["meta"]["http.status_code"], "200")
        self.assertEqual(logs[0][0]["message"], "dentro")
        self.assertEqual(logs[0][0]["dd.trace_id"], str(int(span["trace_id"], 16)))
        self.assertEqual(logs[0][0]["dd.span_id"], str(int(span["span_id"], 16)))

    def test_sin_api_key_la_ruta_sigue_respondiendo(self) -> None:
        app = self.Flask(__name__)
        traces = []

        @app.route("/")
        def index():
            return "ok"

        instrument_app(app, _enabled(enabled=False, api_key=""), trace_sender=traces.append)

        response = app.test_client().get("/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(traces, [])
