import threading
from collections.abc import Callable, Mapping
from typing import Any

GrowthBookFactory = Callable[[str, str], Any]


class GrowthBookSource:
    """Adaptador del SDK síncrono de GrowthBook.

    Devuelve el JSON crudo del feature `theme`, cuyo valor es
    ``{"baseColor": "#0057a8"}``.
    """

    def __init__(
        self,
        api_host: str,
        client_key: str,
        client_factory: GrowthBookFactory | None = None,
    ) -> None:
        self._api_host = api_host
        self._client_key = client_key.strip()
        self._client_factory = client_factory or _default_client
        self._client: Any = None
        self._lock = threading.Lock()

    def fetch_theme(self) -> Mapping[str, Any]:
        if not self._client_key:
            raise RuntimeError("GROWTHBOOK_CLIENT_KEY no está configurada")

        with self._lock:
            if self._client is None:
                self._client = self._client_factory(self._api_host, self._client_key)
            self._client.load_features(force_refresh=True)
            value = self._client.get_feature_value("theme", None)

        if not isinstance(value, dict):
            raise ValueError("El feature theme de GrowthBook no es un objeto JSON")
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
