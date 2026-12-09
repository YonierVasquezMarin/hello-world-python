"""Envío directo de trazas y logs a Datadog.

Flask atiende la petición. Al cerrar la respuesta, este módulo arma la traza
y la envía, junto con los logs, desde el mismo proceso. No hay agente ni
otro proceso delante de la aplicación.
"""

import atexit
import json
import logging
import os
import platform
import queue
import random
import socket
import sys
import threading
import time
from dataclasses import dataclass
from typing import Callable, Optional
from urllib.request import Request, urlopen

_STATUS = {
    logging.DEBUG: "debug",
    logging.INFO: "info",
    logging.WARNING: "warn",
    logging.ERROR: "error",
    logging.CRITICAL: "critical",
}
_TRACE_INTAKES = {
    "datadoghq.com": "https://public-trace-http-intake.logs.datadoghq.com/v1/input",
    "datadoghq.eu": "https://public-trace-http-intake.logs.datadoghq.eu/v1/input",
    "us3.datadoghq.com": "https://trace.browser-intake-us3-datadoghq.com/v1/input",
    "us5.datadoghq.com": "https://trace.browser-intake-us5-datadoghq.com/v1/input",
    "ap1.datadoghq.com": "https://browser-intake-ap1-datadoghq.com/v1/input",
    "ap2.datadoghq.com": "https://browser-intake-ap2-datadoghq.com/v1/input",
    "uk1.datadoghq.com": "https://browser-intake-uk1-datadoghq.com/v1/input",
}

LogSender = Callable[[list], None]
TraceSender = Callable[[dict], None]

_local = threading.local()
_posters = []
_posters_registered = False


@dataclass(frozen=True)
class DatadogConfig:
    enabled: bool
    api_key: str
    site: str
    service: str
    env: str
    source: str
    logs_enabled: bool
    logs_injection: bool


def read_datadog_config() -> DatadogConfig:
    api_key = os.environ.get("DD_API_KEY", "").strip()
    return DatadogConfig(
        enabled=bool(api_key),
        api_key=api_key,
        site=os.environ.get("DD_SITE", "").strip() or "datadoghq.com",
        service=os.environ.get("DD_SERVICE", "").strip() or "hello-world-python",
        env=os.environ.get("DD_ENV", "").strip() or "dev",
        source=os.environ.get("DD_SOURCE", "").strip() or "python",
        logs_enabled=_as_bool(os.environ.get("DD_LOGS_ENABLED"), True),
        logs_injection=_as_bool(os.environ.get("DD_LOGS_INJECTION"), True),
    )


def instrument_app(app, config: DatadogConfig, trace_sender: Optional[TraceSender] = None, log_sender: Optional[LogSender] = None) -> None:
    """Engancha el envío después de que Flask termina la respuesta."""
    attach_log_handler(config, sender=log_sender)
    if not config.enabled or app.extensions.get("datadog"):
        return
    app.extensions["datadog"] = True
    _install_request_tracing(app, config, trace_sender)


def attach_log_handler(config: DatadogConfig, sender: Optional[LogSender] = None) -> None:
    if not config.enabled or not config.logs_enabled:
        return
    root = logging.getLogger()
    if any(isinstance(handler, DatadogLogHandler) for handler in root.handlers):
        return
    root.addHandler(
        DatadogLogHandler(
            api_key=config.api_key,
            site=config.site,
            service=config.service,
            env=config.env,
            source=config.source,
            sender=sender,
        )
    )


def logs_intake_url(site: str) -> str:
    return "https://http-intake.logs.%s/api/v2/logs" % site


def trace_intake_url(site: str) -> str:
    normalized = site.strip().lower()
    known = _TRACE_INTAKES.get(normalized)
    if known:
        return known
    prefix, _, tld = normalized.rpartition(".")
    return "https://browser-intake-%s.%s/v1/input" % (prefix.replace(".", "-"), tld)


def build_trace_payload(
    config: DatadogConfig,
    method: str,
    route: str,
    status_code: int,
    started_at: float,
    finished_at: float,
    url: str,
    trace_id: int,
    span_id: int,
    hostname: str,
) -> dict:
    duration = max(int((finished_at - started_at) * 1000000000), 0)
    error = 1 if status_code >= 500 else 0
    return {
        "traces": [
            {
                "hostname": hostname,
                "env": config.env,
                "languageName": "python",
                "languageVersion": platform.python_version(),
                "tracerVersion": "app",
                "spans": [
                    {
                        "trace_id": "%016x" % trace_id,
                        "span_id": "%016x" % span_id,
                        "parent_id": "0000000000000000",
                        "name": "flask.request",
                        "resource": "%s %s" % (method, route),
                        "service": config.service,
                        "error": error,
                        "start": int(started_at * 1000000000),
                        "duration": duration,
                        "type": "web",
                        "meta": {
                            "_dd.compute_stats": "1",
                            "http.method": method,
                            "http.status_code": str(status_code),
                            "http.url": url,
                            "span.kind": "server",
                        },
                        "metrics": {
                            "_sampling_priority_v1": 1,
                            "_top_level": 1,
                            "_trace_root": 1,
                        },
                    }
                ],
            }
        ]
    }


def bind_trace(trace_id: int, span_id: int) -> None:
    _local.trace_id = str(trace_id)
    _local.span_id = str(span_id)


def clear_trace() -> None:
    _local.trace_id = ""
    _local.span_id = ""


class DatadogLogHandler(logging.Handler):
    """Reenvía logs de la aplicación al intake HTTP de Datadog."""

    def __init__(
        self,
        api_key: str,
        site: str,
        service: str,
        env: str,
        source: str,
        sender: Optional[LogSender] = None,
    ) -> None:
        super().__init__()
        self._api_key = api_key
        self._url = logs_intake_url(site)
        self._service = service
        self._env = env
        self._source = source
        self._sender = sender
        self._poster = None
        if sender is None:
            self._poster = _BackgroundPoster(self._post)

    def emit(self, record: logging.LogRecord) -> None:
        if record.name.startswith(("urllib", "urllib3")):
            return
        try:
            payload = self._to_log(record)
        except Exception:
            self.handleError(record)
            return
        if self._sender is not None:
            try:
                self._sender([payload])
            except Exception:
                self.handleError(record)
            return
        if self._poster is not None:
            self._poster.submit(payload)

    def close(self) -> None:
        if self._poster is not None:
            self._poster.close()
            self._poster = None
        super().close()

    def _to_log(self, record: logging.LogRecord) -> dict:
        message = record.getMessage()
        if record.exc_info:
            message = "%s\n%s" % (message, logging.Formatter().formatException(record.exc_info))
        body = {
            "message": message,
            "status": _STATUS.get(record.levelno, "info"),
            "service": self._service,
            "ddsource": self._source,
            "ddtags": "env:%s" % self._env,
            "logger": {"name": record.name},
        }
        trace_id, span_id = _trace_ids(record)
        if trace_id:
            body["dd.trace_id"] = trace_id
            body["dd.span_id"] = span_id
        return body

    def _post(self, payload: dict) -> None:
        _post_json(self._url, self._api_key, [payload], {"Content-Type": "application/json"})


class _BackgroundPoster:
    def __init__(self, post: Callable[[dict], None]) -> None:
        self._post = post
        self._queue = queue.Queue(maxsize=1000)
        self._closing = False
        self._thread = threading.Thread(target=self._drain, name="datadog", daemon=True)
        self._thread.start()
        _remember_poster(self)

    def submit(self, payload: dict) -> None:
        try:
            self._queue.put_nowait(payload)
        except queue.Full:
            pass

    def close(self) -> None:
        if self._closing:
            return
        self._closing = True
        try:
            self._queue.put_nowait(None)
        except queue.Full:
            pass
        self._thread.join(timeout=3)

    def _drain(self) -> None:
        while True:
            payload = self._queue.get()
            if payload is None:
                return
            try:
                self._post(payload)
            except Exception as exc:
                print("No se pudo enviar la telemetría a Datadog: %s" % exc, file=sys.stderr)


def _install_request_tracing(app, config: DatadogConfig, trace_sender: Optional[TraceSender]) -> None:
    from flask import g, request

    poster = None
    if trace_sender is None:
        url = trace_intake_url(config.site)
        api_key = config.api_key

        def _post_trace(payload: dict) -> None:
            _post_json(
                url,
                api_key,
                payload,
                {"Content-Type": "application/json", "x-datadog-trace-count": "1"},
            )

        poster = _BackgroundPoster(_post_trace)

    @app.before_request
    def _datadog_start():
        trace_id = _new_id()
        span_id = _new_id()
        g.datadog_trace_id = trace_id
        g.datadog_span_id = span_id
        g.datadog_started = time.time()
        if config.logs_injection:
            bind_trace(trace_id, span_id)

    @app.after_request
    def _datadog_finish(response):
        try:
            started = getattr(g, "datadog_started", None)
            trace_id = getattr(g, "datadog_trace_id", None)
            span_id = getattr(g, "datadog_span_id", None)
            if started is None or trace_id is None or span_id is None or getattr(g, "datadog_sent", False):
                return response
            g.datadog_sent = True
            route = request.url_rule.rule if request.url_rule is not None else request.path
            payload = build_trace_payload(
                config,
                request.method,
                route,
                response.status_code,
                started,
                time.time(),
                request.base_url,
                trace_id,
                span_id,
                socket.gethostname(),
            )
            if trace_sender is not None:
                trace_sender(payload)
            elif poster is not None:
                poster.submit(payload)
        finally:
            clear_trace()
        return response


def _post_json(url: str, api_key: str, payload, extra_headers: dict) -> None:
    headers = {"dd-api-key": api_key}
    headers.update(extra_headers)
    request = Request(
        url,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    with urlopen(request, timeout=2) as response:
        response.read()


def _trace_ids(record: logging.LogRecord):
    trace_id = _present_id(record.__dict__.get("dd.trace_id"))
    span_id = _present_id(record.__dict__.get("dd.span_id"))
    if trace_id:
        return trace_id, span_id
    return _present_id(getattr(_local, "trace_id", "")), _present_id(getattr(_local, "span_id", ""))


def _present_id(value: object) -> str:
    if value is None:
        return ""
    text = str(value).strip()
    if text in {"", "0"}:
        return ""
    return text


def _new_id() -> int:
    return random.getrandbits(64) or 1


def _as_bool(value: Optional[str], default: bool) -> bool:
    if value is None or value.strip() == "":
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _remember_poster(poster: _BackgroundPoster) -> None:
    global _posters_registered
    _posters.append(poster)
    if not _posters_registered:
        atexit.register(_close_posters)
        _posters_registered = True


def _close_posters() -> None:
    for poster in _posters:
        poster.close()
