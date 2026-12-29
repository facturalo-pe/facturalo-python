import json

import httpx
import pytest

from facturalo import (
    FacturaloApiError,
    FacturaloClient,
    FacturaloCuentaClient,
    FacturaloNotFoundError,
    FacturaloPermissionError,
    FacturaloValidationError,
)
from facturalo.errors import PLAN_SIN_API


def cliente(handler, token="sk_test_abc"):
    return FacturaloClient(token, http_client=httpx.Client(transport=httpx.MockTransport(handler)))


def ok(data, status=200):
    return httpx.Response(status, json={"success": True, "message": "ok", "data": data})


def test_token_de_empresa_obligatorio():
    with pytest.raises(ValueError):
        FacturaloClient("user_sk_abc")
    with pytest.raises(ValueError):
        FacturaloCuentaClient("sk_test_abc")


def test_entorno_segun_token():
    assert FacturaloClient("sk_test_x").entorno == "demo"
    assert FacturaloClient("sk_live_x").entorno == "prod"


def test_saldo_consulta_get_saldo():
    visto = {}
    data = {
        "entorno": "prod", "moneda": "PEN", "saldo": 12.4, "tarifaComprobante": 0.1,
        "tarifaComprobanteConIgv": 0.118, "comprobantesConSaldo": 124, "plan": None,
        "disponibles": 0, "puedeEmitir": False,
        "motivo": {"codigo": "SALDO_INSUFICIENTE", "mensaje": "No tienes saldo para emitir."},
        "recargarUrl": "https://console.facturalo.pe/plan",
    }

    def handler(request: httpx.Request):
        visto["metodo"] = request.method
        visto["url"] = str(request.url)
        return ok(data)

    assert cliente(handler).saldo() == data
    assert visto["metodo"] == "GET"
    assert visto["url"].endswith("/api/v3/saldo")


def test_reportes_ventas_consulta_el_periodo():
    visto = {}
    data = {"periodo": {"desde": "2026-12-01", "hasta": "2026-12-31", "moneda": "PEN"}, "porDia": []}

    def handler(request: httpx.Request):
        visto["metodo"] = request.method
        visto["url"] = str(request.url)
        return ok(data)

    assert cliente(handler).reportes.ventas("2026-12-01", "2026-12-31") == data
    assert visto["metodo"] == "GET"
    assert visto["url"].endswith("/api/v3/reportes/ventas?desde=2026-12-01&hasta=2026-12-31")


def test_enviar_documento_sin_bearer_y_con_idempotencia():
    visto = {}

    def handler(request: httpx.Request):
        visto["auth"] = request.headers["Authorization"]
        visto["idem"] = request.headers.get("Idempotency-Key")
        visto["url"] = str(request.url)
        visto["body"] = json.loads(request.content)
        return ok({"estado": "ACEPTADA", "enlaces": {"pdf": "https://x/doc.pdf"}})

    r = cliente(handler).documentos.enviar({"serie": "F001"}, idempotency_key="pedido-1")
    assert r["estado"] == "ACEPTADA"
    assert visto["auth"] == "sk_test_abc"
    assert visto["idem"] == "pedido-1"
    assert visto["url"] == "https://api.facturalo.pe/api/v3/documentos/enviar"
    assert visto["body"] == {"webhook": False, "documento": {"serie": "F001"}}


def test_enviar_exportacion_hospedaje_con_huesped_tal_cual():
    visto = {}

    def handler(request: httpx.Request):
        visto["body"] = json.loads(request.content)
        return ok({"estado": "ACEPTADA"})

    documento = {
        "sunatTransaccion": "0202",
        "tipoComprobante": "01",
        "moneda": "USD",
        "items": [{
            "unidadMedida": "ZZ", "descripcion": "HOSPEDAJE 2 NOCHES", "cantidad": 1,
            "precioUnitario": 150, "tipoIgv": "40",
            "huesped": {
                "nombre": "JOHN SMITH", "tipoDocumento": "7", "numeroDocumento": "X0000000",
                "paisDocumento": "US", "paisResidencia": "US", "fechaIngresoPais": "2026-12-01",
                "fechaIngreso": "2026-12-01", "fechaSalida": "2026-12-03", "dias": 2,
                "fechaConsumo": "2026-12-03",
            },
        }],
        "totalOtrosCargos": 15,
        "otrosCargosTipo": "46",
        "porcentajeIgv": 15,
    }
    cliente(handler).documentos.enviar(documento)
    assert visto["body"]["documento"] == documento


def test_enviar_exportacion_servicios_con_pais_uso_tal_cual():
    visto = {}

    def handler(request: httpx.Request):
        visto["body"] = json.loads(request.content)
        return ok({"estado": "ACEPTADA"})

    documento = {
        "sunatTransaccion": "0201",
        "tipoComprobante": "01",
        "paisUso": "US",
        "cliente": {"tipoDocumento": "0", "denominacion": "CLIENTE DEL EXTERIOR INC."},
        "items": [{"unidadMedida": "ZZ", "descripcion": "CONSULTORÍA", "cantidad": 1,
                   "precioUnitario": 500, "tipoIgv": "40"}],
    }
    cliente(handler).documentos.enviar(documento)
    assert visto["body"]["documento"] == documento


def test_enviar_credito_con_pago_inicial_tal_cual():
    visto = {}

    def handler(request: httpx.Request):
        visto["body"] = json.loads(request.content)
        return ok({"estado": "ACEPTADA"})

    documento = {
        "tipoComprobante": "01",
        "fechaEmision": "2026-12-02",
        "formaPago": "CREDITO",
        "items": [{"unidadMedida": "NIU", "descripcion": "LAPTOP", "cantidad": 1,
                   "precioUnitario": 1000, "tipoIgv": "10"}],
        "pagoInicial": 200,
        "cuotas": [{"monto": 800, "fechaPago": "2026-12-31"}],
    }
    cliente(handler).documentos.enviar(documento)
    assert visto["body"]["documento"] == documento


def test_rechazo_sunat_no_es_excepcion():
    r = cliente(lambda req: ok({"estado": "RECHAZADA", "sunat": {"codigo": "2800"}})).documentos.enviar({})
    assert r["estado"] == "RECHAZADA"


def test_errores_mapean_por_status():
    def handler(request):
        return httpx.Response(422, json={"success": False, "message": "Datos inválidos", "errors": {"serie": ["requerido"]}})

    with pytest.raises(FacturaloValidationError) as e:
        cliente(handler).documentos.enviar({})
    assert e.value.status == 422
    assert e.value.errors == {"serie": ["requerido"]}

    with pytest.raises(FacturaloNotFoundError):
        cliente(lambda req: httpx.Response(404, json={"message": "No existe"})).documentos.consultar("x")


def test_error_de_plan_expone_code():
    def handler(request):
        return httpx.Response(
            403,
            json={"success": False, "code": "PLAN_SIN_API", "message": "El plan Gratis no incluye la API."},
        )

    with pytest.raises(FacturaloPermissionError) as e:
        cliente(handler, token="sk_live_x").documentos.enviar({})
    assert e.value.status == 403
    assert e.value.code == PLAN_SIN_API

    with pytest.raises(FacturaloNotFoundError) as e2:
        cliente(lambda req: httpx.Response(404, json={"message": "No existe"})).documentos.consultar("x")
    assert e2.value.code is None


def test_post_sin_idempotencia_no_se_reintenta():
    llamadas = []

    def handler(request):
        llamadas.append(1)
        return httpx.Response(503, json={"message": "caído"})

    with pytest.raises(Exception):
        cliente(handler).documentos.enviar({})
    assert len(llamadas) == 1


def test_validar_guia_envuelve_y_devuelve_la_prediccion():
    visto = {}
    data = {
        "valido": False,
        "prediccion": "RECHAZADA",
        "guia": {"tipo": "09", "serie": "T001", "correlativo": "1"},
        "errores": [{"codigo": "3343", "mensaje": "Fecha de traslado anterior a la emisión", "detalle": "x"}],
        "observaciones": [],
    }

    def handler(request: httpx.Request):
        visto["metodo"] = request.method
        visto["url"] = str(request.url)
        visto["body"] = json.loads(request.content)
        return ok(data)

    guia = {"serie": "T001", "correlativo": "1", "motivoTraslado": "02"}
    r = cliente(handler).guias.validar(guia)
    assert r["prediccion"] == "RECHAZADA"
    assert r["errores"][0]["codigo"] == "3343"
    assert visto["metodo"] == "POST"
    assert visto["url"] == "https://api.facturalo.pe/api/v3/guias/validar"
    assert visto["body"] == {"guia": guia}


def test_validar_guia_422_y_503_sin_reintentar():
    def invalida(request):
        return httpx.Response(422, json={"success": False, "message": "x", "errors": {"guia.proveedor": ["obligatorio"]}})

    with pytest.raises(FacturaloValidationError) as e:
        cliente(invalida).guias.validar({"serie": "T001"})
    assert e.value.errors == {"guia.proveedor": ["obligatorio"]}

    llamadas = []

    def no_disponible(request):
        llamadas.append(1)
        return httpx.Response(503, json={"success": False, "message": "x", "data": {"valido": None}})

    with pytest.raises(FacturaloApiError) as e2:
        cliente(no_disponible).guias.validar({"serie": "T001"})
    assert e2.value.status == 503
    assert len(llamadas) == 1


def test_get_se_reintenta(monkeypatch):
    monkeypatch.setattr("facturalo._http.time.sleep", lambda s: None)
    llamadas = []

    def handler(request):
        llamadas.append(1)
        return httpx.Response(503) if len(llamadas) < 3 else ok({"compra": 3.45})

    assert cliente(handler).consultas.tipo_cambio("2026-10-30") == {"compra": 3.45}
    assert len(llamadas) == 3


def test_query_sin_vacios():
    visto = {}

    def handler(request):
        visto["params"] = dict(request.url.params)
        return ok([])

    cliente(handler).documentos.listar(pagina=2, estado="ACEPTADA")
    assert visto["params"] == {"page": "2", "estado": "ACEPTADA"}


def test_url_archivo():
    c = cliente(lambda req: ok({}))
    assert c.documentos.url_archivo("abc", "ticket") == "https://api.facturalo.pe/api/v3/documentos/abc.ticket.pdf"
    with pytest.raises(ValueError):
        c.documentos.url_archivo("abc", "zip")


def test_validar_codigo_producto_sunat():
    visto = {}

    def handler(request: httpx.Request):
        visto["metodo"] = request.method
        visto["url"] = str(request.url)
        return ok({"codigo": "43211503", "valido": True, "descripcion": "Computadores notebook"})

    r = cliente(handler).consultas.validar_codigo_producto_sunat("43211503")
    assert r["valido"] is True
    assert visto["metodo"] == "GET"
    assert visto["url"] == "https://api.facturalo.pe/api/v3/catalogos/productos-sunat/43211503"


LIQUIDACION = {
    "serie": "L001",
    "correlativo": "15",
    "retencionRenta": 1.5,
    "vendedor": {
        "tipoDocumento": "1",
        "numeroDocumento": "45678912",
        "nombre": "JUAN PEREZ QUISPE",
        "direccion": "CASERIO EL PORVENIR S/N",
        "ubigeo": "130101",
        "condicion": "02",
    },
    "items": [{"descripcion": "MAIZ AMARILLO DURO", "unidadMedida": "KGM", "cantidad": 500, "precioUnitario": 1.416, "tipoIgv": "10"}],
}


def test_liquidaciones_emitir_envuelve_con_establecimiento_e_idempotencia():
    visto = {}

    def handler(request: httpx.Request):
        visto["method"] = request.method
        visto["idem"] = request.headers.get("Idempotency-Key")
        visto["url"] = str(request.url)
        visto["body"] = json.loads(request.content)
        return ok({
            "estado": "ACEPTADA",
            "documento": {"id": "uuid-l", "estado": "ACEPTADA", "serie": "L001", "correlativo": "00000015", "tipo": "LIQUIDACION_COMPRA"},
            "enlaces": {"pdf": "https://x/uuid-l.pdf"},
            "liquidacion": {"netoAPagar": 591, "retencionRenta": 9, "retencionIgv": 108},
        })

    r = cliente(handler).liquidaciones.emitir(LIQUIDACION, establecimiento="est-1", idempotency_key="compra-77")
    assert visto["method"] == "POST"
    assert visto["url"] == "https://api.facturalo.pe/api/v3/documentos/liquidaciones"
    assert visto["idem"] == "compra-77"
    assert visto["body"] == {"establecimiento": "est-1", "documento": LIQUIDACION}
    assert r["documento"]["tipo"] == "LIQUIDACION_COMPRA"
    assert r["liquidacion"]["netoAPagar"] == 591


def test_liquidaciones_emitir_409_lanza_sin_reintentar():
    llamadas = []

    def handler(request: httpx.Request):
        llamadas.append(json.loads(request.content))
        return httpx.Response(409, json={"success": False, "message": "Ya emitiste la liquidación L001-00000015."})

    with pytest.raises(FacturaloApiError) as e:
        cliente(handler).liquidaciones.emitir(LIQUIDACION)
    assert e.value.status == 409
    assert llamadas == [{"documento": LIQUIDACION}]


def test_liquidaciones_anticipos_consulta_con_tipo_04():
    visto = {}
    anticipos = [{"id": "a1", "serie": "L001", "correlativo": "10", "fechaEmision": "2026-12-20", "total": 200, "neto": 197, "usado": 0, "saldo": 200}]

    def handler(request: httpx.Request):
        visto["url"] = str(request.url)
        return ok({"anticipos": anticipos})

    assert cliente(handler).liquidaciones.anticipos("45678912") == anticipos
    assert visto["url"] == "https://api.facturalo.pe/api/v3/documentos/anticipos?tipo=04&cliente=45678912&moneda=PEN"
