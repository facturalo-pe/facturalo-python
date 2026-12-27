from __future__ import annotations

from typing import Any, Dict, Optional

from .._http import HttpClient


class Reportes:
    """Reportes de ventas de la empresa del token. Incluidos también en los planes de Facturalo API."""

    def __init__(self, http: HttpClient) -> None:
        self._http = http

    def ventas(
        self,
        desde: str,
        hasta: str,
        *,
        establecimiento: Optional[str] = None,
        moneda: Optional[str] = None,
    ) -> Dict[str, Any]:
        """GET /reportes/ventas: ventas del periodo (``desde``/``hasta`` en YYYY-MM-DD, hasta un año) con su
        ``resumen`` y agrupadas por día (``porDia``), producto (``porProducto``), cajero (``porCajero``) y medio
        de pago (``porMedio``), más el detalle en ``documentos``. ``establecimiento``: UUID del local."""
        query: Dict[str, Any] = {"desde": desde, "hasta": hasta}
        if establecimiento:
            query["establecimiento"] = establecimiento
        if moneda:
            query["moneda"] = moneda
        return self._http.request("GET", "/reportes/ventas", query=query)
