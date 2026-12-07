import logging
import threading
from typing import Any, Mapping

try:
    from typing import Protocol
except ImportError:  # Python 3.7
    from typing_extensions import Protocol

from app.domain.models import AppFeatures

logger = logging.getLogger(__name__)


class FeaturesUnavailableError(Exception):
    """No hay un snapshot válido de flags para responder."""


class FeatureSource(Protocol):
    def fetch_features(self) -> Mapping[str, Any]:
        """Documento JSON de flags, con las propiedades que publique la fuente."""


class FeatureFlagService:
    """Caché del documento de flags.

    No interpreta secciones concretas: guarda el snapshot completo,
    incluidas las propiedades que todavía no tienen modelo propio.
    """

    def __init__(self, source: FeatureSource, refresh_seconds: float) -> None:
        self._source = source
        self._refresh_seconds = refresh_seconds
        self._snapshot: AppFeatures | None = None
        self._lock = threading.Lock()
        self._refresh_lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        self.refresh()
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(
            target=self._loop,
            name="feature-flag-refresh",
            daemon=True,
        )
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        thread = self._thread
        if thread is not None:
            thread.join(timeout=1)
            self._thread = None

    def refresh(self) -> None:
        with self._refresh_lock:
            try:
                payload = self._source.fetch_features()
                snapshot = AppFeatures.model_validate(payload)
            except Exception:
                logger.exception("No se pudo refrescar los flags de GrowthBook")
                return
            with self._lock:
                self._snapshot = snapshot

    def get_app_features(self) -> AppFeatures:
        with self._lock:
            if self._snapshot is not None:
                return self._snapshot
        self.refresh()
        with self._lock:
            if self._snapshot is None:
                raise FeaturesUnavailableError("Los flags no están disponibles")
            return self._snapshot

    def _loop(self) -> None:
        while not self._stop.wait(self._refresh_seconds):
            self.refresh()
