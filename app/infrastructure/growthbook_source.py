import threading
from typing import Any, Callable, Mapping, Optional

GrowthBookFactory = Callable[[str, str], Any]


FEATURE_KEY = "ai-assistant"


class GrowthBookSource:
    """Adaptador del SDK síncrono de GrowthBook.

    Lee el feature ``ai-assistant``. Su valor es un objeto JSON:
    hoy incluye ``theme`` y puede traer más propiedades.
    """

    def __init__(
        self,
        api_host: str,
        client_key: str,
        client_factory: Optional[GrowthBookFactory] = None,
    ) -> None:
        self._api_host = api_host
        self._client_key = client_key.strip()
        self._client_factory = client_factory or _default_client
        self._client: Any = None
        self._lock = threading.Lock()

    def fetch_features(self) -> Mapping[str, Any]:
        if not self._client_key:
            raise RuntimeError("GROWTHBOOK_CLIENT_KEY no está configurada")

        with self._lock:
            if self._client is None:
                self._client = self._client_factory(self._api_host, self._client_key)
            self._client.load_features(force_refresh=True)
            value = self._client.get_feature_value(FEATURE_KEY, None)

        if not isinstance(value, dict):
            raise ValueError(
                "GrowthBook no devolvió el feature ai-assistant como objeto JSON."
            )
        return dict(value)


def _default_client(api_host: str, client_key: str) -> Any:
    from growthbook import GrowthBook

    return GrowthBook(
        api_host=api_host,
        client_key=client_key,
        cache_ttl=300,
        http_connect_timeout=3,
        http_read_timeout=5,
    )
