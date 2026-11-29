"""Generador de recibos sintéticos del stack: montos, plazos investigados y marcas de demostración."""

import email
import json
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from email import policy

from app.stack.generador import ETIQUETA, PIE, asunto, correo, dinero, escribir, html_, perfil_indie_hacker

HOY = date(2026, 11, 29)


def test_es_determinista_y_cuadra_los_montos():
    a, b = perfil_indie_hacker(HOY), perfil_indie_hacker(HOY)
    assert [(r.id, r.numero, r.total) for r in a] == [(r.id, r.numero, r.total) for r in b]
    assert len({r.id for r in a}) == len(a) == 25
    for r in a:
        assert r.subtotal + r.impuesto == r.total
        assert r.impuesto == (r.subtotal * Decimal("0.19")).quantize(Decimal("0.01"), ROUND_HALF_UP) or r.subtotal <= 0


def test_avisos_de_dominio_dentro_de_las_ventanas_de_icann():
    for r in perfil_indie_hacker(HOY):
        if r.servicio != "godaddy" or not r.vence:
            continue
        dias = (r.vence - r.fecha).days
        if r.escenario == "aviso_30_dias":
            assert 26 <= dias <= 35
        elif r.escenario == "aviso_7_dias":
            assert 4 <= dias <= 10
        elif r.escenario == "vencido":
            assert -5 <= dias < 0 and "Renovar" in r.intro


def test_vps_se_cobra_14_dias_antes_y_al_precio_de_renovacion():
    vps = [r for r in perfil_indie_hacker(HOY) if r.servicio == "hostinger"]
    compra, aviso, fallido = vps
    assert (fallido.vence - fallido.fecha).days == 14 and not fallido.pagado
    assert aviso.precio_anterior == compra.total < aviso.total == fallido.total
    assert "14,99" in aviso.lineas[0].detalle


def test_subidas_de_precio_traen_el_precio_anterior():
    subidas = [r for r in perfil_indie_hacker(HOY) if r.escenario == "subida_precio"]
    assert {r.servicio for r in subidas} == {"supabase", "vercel", "hostinger"}
    assert all(r.precio_anterior is not None and r.precio_anterior < r.total for r in subidas)


def test_cada_correo_dice_que_es_sintetico_y_no_lleva_la_respuesta():
    for r in perfil_indie_hacker(HOY):
        m = email.message_from_bytes(bytes(correo(r)), policy=policy.default)
        assert m["Subject"].startswith(ETIQUETA) and m["X-Pulso-Demo"] == "1"
        cuerpo = m.get_body(("plain",)).get_content()
        assert PIE["es"].format(proveedor=r.info["proveedor"]) in cuerpo
        assert "no tiene validez" in html_(r)
        assert '"escenario"' not in cuerpo and "precio_anterior" not in cuerpo


def test_formatos_de_dinero_por_idioma():
    assert dinero(Decimal("1234.5"), "en") == "$1,234.50"
    assert dinero(Decimal("-10"), "en") == "-$10.00"
    assert dinero(Decimal("1234.5"), "es") == "US$ 1.234,50"


def test_sin_iva_y_escritura_del_indice(tmp_path):
    recibos = perfil_indie_hacker(HOY, iva=False)
    assert all(r.impuesto == 0 for r in recibos)
    indice = escribir(recibos, tmp_path)
    assert len(list(tmp_path.glob("*.eml"))) == 25 and (tmp_path / "vista.html").exists()
    guardado = json.loads((tmp_path / "indice.json").read_text())
    assert guardado == json.loads(json.dumps(indice)) and guardado["recibos"][0]["asunto"] == asunto(recibos[0])
