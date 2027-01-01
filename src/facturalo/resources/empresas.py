from __future__ import annotations

from typing import Any, Dict, List, Optional
from urllib.parse import quote

from .._http import HttpClient


_SIN_CAMBIO: Any = object()


def _id(valor: str) -> str:
    return quote(valor, safe="")


class Empresas:
    """Empresas de la cuenta (token de usuario user_sk_...)."""

    def __init__(self, http: HttpClient) -> None:
        self._http = http

    def listar(self) -> Any:
        return self._http.request("GET", "/empresas")

    def obtener(self, id: str) -> Dict[str, Any]:
        return self._http.request("GET", f"/empresas/{_id(id)}").get("empresa", {})

    def verificar_ruc(self, ruc: str) -> Dict[str, Any]:
        return self._http.request("GET", f"/empresas/verificar-ruc/{_id(ruc)}")

    def crear(self, empresa: Dict[str, Any]) -> Dict[str, Any]:
        return self._http.request("POST", "/empresas", {"empresa": empresa}).get("empresa", {})

    def actualizar(self, id: str, empresa: Dict[str, Any]) -> Dict[str, Any]:
        return self._http.request("PATCH", f"/empresas/{_id(id)}", {"empresa": empresa}).get("empresa", {})

    def actualizar_webhook(self, id: str, webhook: Dict[str, Any]) -> Dict[str, Any]:
        return self._http.request("PATCH", f"/empresas/{_id(id)}/webhook", {"webhook": webhook}).get("empresa", {})

    def eventos_webhook(self, id: str) -> Any:
        return self._http.request("GET", f"/empresas/{_id(id)}/webhook/eventos")

    def actualizar_eventos_webhook(self, id: str, entorno: str, eventos: List[str]) -> Any:
        return self._http.request(
            "PATCH", f"/empresas/{_id(id)}/webhook/eventos", {"entorno": entorno, "eventos": eventos}
        )

    def regenerar_token(self, id: str, entorno: str) -> Dict[str, Any]:
        return self._http.request("POST", f"/empresas/{_id(id)}/regenerar-token", {"entorno": entorno}).get(
            "empresa", {}
        )

    def regenerar_secret_webhook(self, id: str, entorno: str) -> Dict[str, Any]:
        return self._http.request(
            "POST", f"/empresas/{_id(id)}/webhook/regenerar-secret", {"entorno": entorno}
        ).get("empresa", {})

    def saldo_compartido(self, id: str) -> Dict[str, Any]:
        """Saldo compartido: si la empresa paga por otras, cuáles y su consumo del mes; si usa el
        saldo de otra, cuál, su tope y su uso del mes."""
        return self._http.request("GET", f"/empresas/{_id(id)}/saldo-compartido")

    def guardar_saldo_compartido(
        self,
        id: str,
        saldo_de: Optional[str],
        tope_comprobantes_mes: Any = _SIN_CAMBIO,
        suspendida: Optional[bool] = None,
    ) -> Dict[str, Any]:
        """La empresa emite con el saldo de saldo_de (otra empresa de tu cuenta), con un tope
        opcional de comprobantes al mes (None = sin tope); suspendida=True la frena sin quitarla.
        saldo_de=None la desvincula. Con la misma pagadora, lo que no envíes se mantiene."""
        body: Dict[str, Any] = {"saldoDe": saldo_de}
        if tope_comprobantes_mes is not _SIN_CAMBIO:
            body["topeComprobantesMes"] = tope_comprobantes_mes
        if suspendida is not None:
            body["suspendida"] = suspendida
        return self._http.request("PUT", f"/empresas/{_id(id)}/saldo-compartido", body)

    def certificado(self, id: str) -> Optional[Dict[str, Any]]:
        certificado = self._http.request("GET", f"/empresas/{_id(id)}/certificado").get("certificado")
        return certificado if isinstance(certificado, dict) else None
