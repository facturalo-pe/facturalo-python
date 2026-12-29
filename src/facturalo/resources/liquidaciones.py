from __future__ import annotations

from typing import Any, Dict, List, Optional

from .._http import HttpClient


class Liquidaciones:
    """Liquidaciones de compra (tipo 04).

    La empresa las emite cuando le compra a una persona sin RUC (productores, acopiadores): retiene el
    IGV y la renta y le paga el neto al vendedor. Se consultan, listan (``tipo="04"``) y descargan con
    ``documentos``. No se anulan ni se reenvían.
    """

    def __init__(self, http: HttpClient) -> None:
        self._http = http

    def emitir(
        self,
        liquidacion: Dict[str, Any],
        *,
        establecimiento: Optional[str] = None,
        idempotency_key: Optional[str] = None,
    ) -> Dict[str, Any]:
        """POST /documentos/liquidaciones: firma el XML, lo envía a SUNAT y devuelve el resultado.

        Responde como `documentos.enviar` (`estado`, `documento`, `sunat`, `enlaces`…) más
        `liquidacion` {tipoOperacion, valorVenta, igv, importeTotal, retencionIgv, retencionRenta,
        tasaRetencionRenta, anticipos, netoAPagar}. Un rechazo de SUNAT no es una excepción: vuelve con
        `estado == "RECHAZADA"`; esa liquidación no se corrige ni se reenvía, se emite otra con otro
        número. Si la serie-número ya existe lanza `FacturaloApiError` con `status` 409.

        `liquidacion` (va en `documento`): `vendedor` {tipoDocumento "1" DNI | "4" carné de extranjería
        | "7" pasaporte, numeroDocumento, nombre, direccion, ubigeo (INEI, 6 dígitos), condicion
        (catálogo 60: "01" punto de venta, "02" producción por defecto, "03" extracción, "04"
        explotación, "05" ninguno)} e `items` [{descripcion, unidadMedida, cantidad, precioUnitario (lo
        que se paga por unidad, con IGV si es gravado), tipoIgv "10" | "20" | "30", codigo,
        codigoProductoSunat, oro}].

        Opcionales: `tipoOperacion` "0501" compra interna (por defecto), "0502" anticipo, "0503" compra
        de oro (cada ítem lleva `oro` {codigoConcesion, leyMineral, naturaleza, nombreDerecho});
        `serie` (L + 3 letras o números; por defecto la del local o L001), `correlativo` (por defecto el
        siguiente), `fechaEmision` (no futura), `moneda`, `retencionRenta` 1.5 (por defecto) o 5,
        `observaciones`, `lugarOperacion` {direccion, ubigeo, condicion} y `anticipos` [{serie,
        correlativo}] (liquidaciones 0502 aceptadas del mismo vendedor y moneda; se descuentan completas).
        """
        body: Dict[str, Any] = {}
        if establecimiento is not None:
            body["establecimiento"] = establecimiento
        body["documento"] = liquidacion
        headers = {"Idempotency-Key": idempotency_key} if idempotency_key else {}
        return self._http.request("POST", "/documentos/liquidaciones", body, headers=headers)

    def anticipos(self, vendedor: str, *, moneda: str = "PEN") -> List[Dict[str, Any]]:
        """GET /documentos/anticipos?tipo=04: liquidaciones de anticipo (0502) aceptadas del vendedor.

        Solo las que aún tienen saldo, en la moneda dada. Cada una: {id, serie, correlativo,
        fechaEmision, total, neto, usado, saldo}; `neto` es lo que ya se le pagó al vendedor y es lo
        que se descuenta.
        """
        data = self._http.request(
            "GET", "/documentos/anticipos", query={"tipo": "04", "cliente": vendedor, "moneda": moneda}
        )
        return list((data or {}).get("anticipos") or [])
