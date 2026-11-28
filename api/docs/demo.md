# Guion de demo (modo simulado)

**La persona:** Valentina Ríos, diseñadora freelance en Medellín (belotag `valen.rios`, moneda base `COLt`, colchón de 300.000 COLt).

| Qué | Detalle |
|---|---|
| Saldos | 1.450 USDT · 200 USDC · 380.000 COLt |
| Obligaciones | Arriendo 1.200.000 (día 5, a `arriendo.demo`) · celular 45.000 (vence en 2 días, a `claro.demo`) · internet 89.900 · Adobe 25 USDT · renta 2.400.000 |
| Ingresos | Cliente Miami 1.200 USDT el 15 de cada mes · branding local 1.800.000 (probabilidad 70 %) · logo Bogotá 300 USDT **atrasado** |
| Metas | Viaje a Brasil 800 USDT (al día) · colchón de 3 meses 4.000.000 COLt (**atrasada**) |
| Facturas | 4 de supermercado, una por mes, con precios que suben distinto |
| Grupo | «Vaca para Cartagena» en USDT: Valentina custodia; Ana al día, Camilo atrasado, Sofía invitada |

Las fechas se calculan desde el día en que arranca la API, así que siempre hay algo por vencer.

```bash
cd api && cp .env.example .env            # PULSO_MODO=simulado
.venv/bin/uvicorn app.main:app --port 8760
API=http://localhost:8760; H="X-Pulso-Clave: $(grep PULSO_CLAVE_API .env | cut -d= -f2)"
```

## 1. La foto (30 s)

```bash
curl -s $API/economia/resumen -H "$H" | jq '{total, moneda_base, libre: .disponibilidad.libre, explicacion: .disponibilidad.explicacion}'
```

> «De tus 6.897.500 COLt, 1.433.650 ya están comprometidos en 4 pagos de los próximos 30 días, 300.000 son tu colchón y 316.000 van a tus metas. Lo realmente libre son 4.847.850 COLt.»

## 2. El agente evalúa (60 s)

```bash
curl -s -X POST $API/agente/evaluar -H "$H" -H 'Content-Type: application/json' -d '{}' | jq '.recomendaciones[] | {titulo, detalle, estado}'
```

Lo que aparece:
- **Convertir lo justo para el arriendo:** solo los 865.000 COLt que faltan; el resto sigue rindiendo en dólares.
- **Pagar el celular** a `claro.demo`.
- **Cobro atrasado** de Bogotá.
- **Meta del colchón atrasada.**

Las dos primeras ya quedan como operaciones cotizadas, esperando el OK.

## 3. Por qué (20 s)

```bash
curl -s $API/agente/decisiones -H "$H" | jq '.[0].id' -r | xargs -I{} curl -s $API/agente/decisiones/{} -H "$H" | jq .en_simple
```

## 4. Pagar de punta a punta (60 s)

```bash
OP=$(curl -s "$API/agente/recomendaciones?estado=propuesta" -H "$H" | jq -r '.[] | select(.tipo=="pagar_obligacion") | .operacion_id')
curl -s -X POST $API/operaciones/$OP/aprobar -H "$H" | jq '{estado, enlace: .belo.enlace_aprobacion}'
# Se abre el enlace (en el simulado es una página con «Aprobar»), o:
TX=$(curl -s $API/operaciones/$OP -H "$H" | jq -r .belo.transaction_id)
curl -s -X POST $API/simulado/transacciones/$TX/aprobar
curl -s $API/operaciones/$OP -H "$H" | jq '{estado, explicacion}'
```

El celular queda **pagado** en `/economia/obligaciones`, y la auditoría muestra a la persona, al agente y a Belo, cada uno en su paso.

## 5. El pacto frena al agente (30 s)

```bash
curl -s -X POST $API/agente/simular -H "$H" -H 'Content-Type: application/json' \
  -d '{"accion": {"tipo": "transferencia", "monto": "400", "moneda": "USDT", "destino": "estafador.x"}, "dias": 30}' | jq .explicacion
```

> «Tu pacto NO lo permite: Saldrían 400 USDT; tu tope por operación es 300 USDT. …»

## 6. Captura e inflación personal (45 s)

```bash
curl -s -X POST $API/captura/texto -H "$H" -H 'Content-Type: application/json' \
  -d '{"texto": "El arriendo sube a 1.250.000 desde enero. Me pagan 500 USD el 18/12/2026."}' | jq '.aplicados'
curl -s $API/consumo/inflacion -H "$H" | jq '{variacion_pct, explicacion, top: .contribuciones[0]}'
```

> «Lo que compras subió 11,06 % entre agosto y noviembre», y el café es lo que más pesa.

Con IA configurada, la factura se toma con el celular: `curl -F "archivo=@factura.jpg" $API/captura/factura`.

## 7. La vaca (45 s)

```bash
G=$(curl -s $API/grupos -H "$H" | jq -r '.[0].id')
curl -s $API/grupos/$G -H "$H" | jq '{saldo, metas: .metas[0].progreso_pct, camilo: (.miembros[] | select(.nombre=="Camilo Duque") | .al_dia)}'
curl -s -X POST $API/grupos/$G/optimizar -H "$H" | jq '{requerido_por_periodo, viable, plan: [.plan[] | {nombre, aporte_por_periodo}]}'
```

## En vivo, en la interfaz

`POST /simulado/deposito` con `{"moneda": "USDT", "monto": "1200", "de": "Cliente Miami LLC"}` simula que entra el cobro. El evento `movimiento` llega por `/eventos` al instante, y la siguiente evaluación ya lo tiene en cuenta.

Para volver a empezar, reinicia la API con otra `PULSO_DIR_DATOS` (o borra `var/`).
