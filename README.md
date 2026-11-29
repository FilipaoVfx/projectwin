# Belo Life · Pulso

**Banca agéntica que anticipa, propone y explica decisiones económicas, sin entregar a la IA el control del dinero.**

Hackathon 30X × Makers Fellowship · Reto de Belo: **Banca agéntica**

![Backend](https://img.shields.io/badge/API-FastAPI-009688)
![Frontend](https://img.shields.io/badge/Web-JavaScript%20%7C%20PWA-F7DF1E)
![Integración](https://img.shields.io/badge/Belo-MCP-635BFF)
![Modo](https://img.shields.io/badge/Demo-Simulada-2E8B57)
![Tests API](https://img.shields.io/badge/Tests%20API-86%20passed-2E8B57)
![Tests web](https://img.shields.io/badge/Tests%20web-106%20passed-2E8B57)

> **Belo Life** es la experiencia web; **Pulso** es el backend que conecta la experiencia con Belo. El repositorio se llama `projectwin`. Se trata de un prototipo de hackathon, no de una plataforma financiera certificada ni de un servicio de custodia.

## Contenido

- [1. El problema y la propuesta](#1-el-problema-y-la-propuesta)
- [2. Qué puede hacer Belo Life](#2-qué-puede-hacer-belo-life)
- [3. Arquitectura](#3-arquitectura)
- [4. Inicio rápido para jurados y desarrolladores](#4-inicio-rápido-para-jurados-y-desarrolladores)
- [5. Cómo funcionan las decisiones](#5-cómo-funcionan-las-decisiones)
- [6. Gemelo digital, captura e inflación](#6-gemelo-digital-captura-e-inflación)
- [7. Ahorro grupal y parches](#7-ahorro-grupal-y-parches)
  - [7.3. Finanzas comunitarias: pago compartido de facturas y suscripciones](#73-finanzas-comunitarias-pago-compartido-de-facturas-y-suscripciones)
- [8. Radar del stack](#8-radar-del-stack)
- [9. Integración con Belo y Gmail](#9-integración-con-belo-y-gmail)
- [10. Referencia completa de la API](#10-referencia-completa-de-la-api)
- [11. Contratos y ejemplos de integración](#11-contratos-y-ejemplos-de-integración)
- [12. Configuración y despliegue](#12-configuración-y-despliegue)
- [13. Seguridad y límites](#13-seguridad-y-límites)
- [14. Pruebas y recorrido para jurados](#14-pruebas-y-recorrido-para-jurados)
- [15. Estructura y documentación](#15-estructura-y-documentación)
- [16. Próximos pasos](#16-próximos-pasos)

## 1. El problema y la propuesta

Una billetera permite saber cuánto dinero hay **hoy**. Sin embargo, para tomar una decisión económica también se necesita saber qué compromisos vencen, qué ingresos pueden llegar, cuánto debe reservarse, qué gastos crecieron y qué consecuencias tendría gastar o convertir dinero ahora.

Esto es especialmente relevante para personas que reciben ingresos en distintas monedas, freelancers que pagan suscripciones en dólares y grupos que administran ahorros compartidos y familias que necesitan distribuir el costo de facturas y suscripciones comunes.

Belo Life incorpora una capa económica sobre la billetera Belo:

- **Entiende:** transforma facturas, mensajes, correos y eventos en información útil.
- **Anticipa:** construye una proyección de caja y detecta vencimientos, faltantes y oportunidades.
- **Propone:** prepara conversiones o transferencias cuando las reglas lo permiten.
- **Explica:** conserva razones, alternativas, permisos, decisiones y resultados.
- **Protege:** mantiene separadas la interpretación de IA, la decisión determinista, la autorización y la firma bancaria.

La innovación no consiste en que un modelo de lenguaje tenga permiso ilimitado para gastar: consiste en que un agente pueda preparar decisiones contextualizadas y verificables dentro de un pacto establecido por la persona.

### Alineación con la hackathon

El kickoff de 30X × Makers describe el reto de banca agéntica como la creación de un agente que permita pagar, ahorrar o invertir bajo las reglas de la persona y explicar sus movimientos. Este proyecto aborda ese objetivo mediante anticipación financiera, propuestas de conversión y transferencia, ahorro contable y optimización de recursos. No implementa compra de activos de inversión ni promete rentabilidad.

| Criterio del kickoff | Cómo se aborda en el repositorio |
|---|---|
| Impacto en el reto (30 %) | Disponibilidad real, vencimientos, decisiones explicables y operaciones gobernadas por reglas. |
| Innovación | Gemelo digital económico, inflación personal, radar de gastos tecnológicos y administración de parches. |
| Viabilidad técnica | FastAPI, cliente MCP, simulador, contratos HTTP, frontend y pruebas automatizadas. |
| Viabilidad de implementación | Separación de capas, OAuth, persistencia local y despliegue con proxy; quedan pendientes controles de producción. |
| Presentación | Recorrido de demo con escenarios concretos, razones y resultados. |

El kickoff solicita video pitch de máximo 3 minutos, demo desplegada y repositorio público durante la revisión para los retos de Belo. El enlace público de evaluación y el enlace del pitch deben registrarse en Hack Radar con sus direcciones vigentes; este ZIP no contiene enlaces de entrega verificados para incorporarlos al README.

## 2. Qué puede hacer Belo Life

| Módulo | Experiencia | Código principal |
|---|---|---|
| Inicio / cuenta | Consultar saldo por moneda, movimientos y disponibilidad económica consolidada. | `main.py`, `belo.py` |
| Mi agente | Analizar, conversar, revisar recomendaciones y sus razones; controlar autonomía. | `agente.py`, `pacto.py` |
| Economía | Proyectar ingresos y gastos, gestionar metas y comparar decisiones sin ejecutarlas. | `economia.py`, `tasas.py` |
| Captura inteligente | Interpretar facturas, texto, correo y calendario. | `captura.py`, `ia.py` |
| Consumo | Ver cesta personal, evolución de precios e inflación propia. | `captura.py` |
| Grupos | Ahorrar para objetivos compartidos, registrar aportes y votar retiros. | `grupos.py` |
| Finanzas comunitarias | Organizar aportes para una factura o suscripción familiar, como Netflix; pago al proveedor por fuera de Pulso. | `grupos.py` (ver sección 7.3) |
| Parches (natilleras) | Administrar un fondo con cuotas, conciliación, préstamos, votaciones y resúmenes privados. | `natillera/` |
| Radar del stack | Detectar suscripciones, renovaciones, aumentos y cobros fallidos en correos. | `stack/` |
| Operaciones | Cotizar, comprobar el pacto, aprobar, firmar y sincronizar resultados. | `operaciones.py`, `oauth.py` |
| Aplicación instalable | Interfaz responsive, avisos en la app y cascarón disponible sin conexión. | `web/src/`, `web/sw.js` |

Los apartados contables, las obligaciones y las metas **no son saldos bloqueados en Belo**. La aplicación no reemplaza a Belo como entidad que ejecuta y confirma los movimientos.

## 3. Arquitectura

```mermaid
flowchart TB
    U["Persona / tesorero"] --> W["Belo Life · PWA"]
    W --> P["Proxy Node.js o Vercel · /api"]
    P --> A["Pulso · FastAPI REST"]
    A --> G["Gemelo económico"]
    A --> C["Captura y consumo"]
    A --> N["Grupos y parches"]
    A --> R["Radar del stack"]
    G --> E["Agente · reglas R1 a R11"]
    C --> G
    R --> G
    N --> F["Flujo de operaciones"]
    E --> F
    A --> F
    F --> K{"Pacto determinista"}
    K -->|Permitida| B["Adaptador Belo"]
    K -->|Bloqueada| D["Decisión explicada"]
    B --> M["MCP real de Belo"]
    B --> S["Belo simulado"]
    C -.-> I["IA Claude opcional"]
    E -.-> I
    R -.-> I
    N -.-> I
    R <--> GM["Gmail OAuth"]
    N <--> GM
    A --> DB[("SQLite y archivos locales")]
    A --> EV["Bus de eventos y vigía"]
    EV --> P
    P --> W
```

### Capas y responsabilidades

| Capa | Tecnología | Responsabilidad |
|---|---|---|
| Presentación | HTML, CSS, JavaScript ES modules; PWA | Formularios, recomendaciones, consentimiento, avisos y estados. |
| Intermediario | Node.js 20+ o función Node de Vercel | Mantiene la clave fuera del navegador, valida rutas y origen; controla escrituras reales. |
| API | Python 3.12 recomendado, FastAPI, Uvicorn, Pydantic | Contratos, validaciones, orquestación y errores. |
| Dominio | Python, reglas deterministas y Decimal | Cálculos económicos, pacto, operaciones y libro grupal. |
| Integraciones | MCP, HTTPX, OAuth, Gmail, Anthropic opcional | Consulta y operación bancaria, correo e interpretación. |
| Persistencia | SQLite y JSON / archivos | `documentos.db`, `pulso.db`, `pacto.json`, tokens y capturas, en `PULSO_DIR_DATOS`. |
| Actualización | Long polling, SSE y tareas asíncronas | Sincronización de movimientos, cambios de estado y notificaciones internas. |

`api/app/main.py` inicializa el adaptador real o simulado, almacenes, gemelo, IA, flujo, agente, vigía, radar y programador de natilleras. No hay una base remota ni una cola distribuida en el código entregado.

## 4. Inicio rápido para jurados y desarrolladores

La forma reproducible recomendada es levantar **ambas aplicaciones en modo simulado**, sin credenciales bancarias, de Gmail ni de IA. Usa dos terminales.

### Requisitos

- Python 3.12 (recomendado por las instrucciones originales), pip.
- Node.js 20 o superior.
- Git si se trabaja desde un clon; no es necesario si se descomprime el ZIP.
- Internet para instalar las dependencias Python la primera vez.

### Windows · PowerShell

**Terminal 1 — backend** (desde la raíz `projectwin`):

```powershell
cd api
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
$env:PULSO_MODO = "simulado"
$env:PULSO_SEMBRAR_DEMO = "true"
$env:PULSO_IA_PROVEEDOR = "ninguna"
$env:PULSO_CLAVE_API = "demo-local-cambiar"
$env:PULSO_RADAR_ACTIVO = "false"
$env:PULSO_NATILLERA_ENVIAR = "false"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8760
```

**Terminal 2 — frontend** (abre otra terminal en la raíz):

```powershell
cd web
$env:PULSO_API_URL = "http://localhost:8760"
$env:PULSO_API_KEY = "demo-local-cambiar"
npm.cmd run dev
```

El frontend usa Node sin dependencias npm de terceros; no requiere `npm install`.

### Linux / macOS

**Terminal 1:**

```bash
cd api
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
cp .env.example .env
PULSO_MODO=simulado PULSO_SEMBRAR_DEMO=true PULSO_IA_PROVEEDOR=ninguna \
PULSO_CLAVE_API=demo-local-cambiar PULSO_RADAR_ACTIVO=false PULSO_NATILLERA_ENVIAR=false \
.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8760
```

**Terminal 2:**

```bash
cd web
PULSO_API_URL=http://localhost:8760 PULSO_API_KEY=demo-local-cambiar npm run dev
```

> `demo-local-cambiar` es una clave ilustrativa para loopback. Sustitúyela por una clave fuerte y privada antes de cualquier exposición. Si ya tienes datos, no sobrescribas tu `.env`; usa otra carpeta `PULSO_DIR_DATOS` para una demostración limpia. Desactivar el radar periódico no impide importar recibos manualmente.

### Puntos de acceso locales

| Recurso | Dirección |
|---|---|
| Aplicación web | [localhost:5173](http://localhost:5173) |
| Salud del backend | [localhost:8760/salud](http://localhost:8760/salud) |
| Swagger interactivo | [localhost:8760/docs](http://localhost:8760/docs) |
| ReDoc | [localhost:8760/redoc](http://localhost:8760/redoc) |
| OpenAPI generado en ejecución | [localhost:8760/openapi.json](http://localhost:8760/openapi.json) |

```powershell
Invoke-RestMethod http://localhost:8760/salud
Invoke-RestMethod http://localhost:8760/economia/resumen -Headers @{"X-Pulso-Clave"="demo-local-cambiar"}
```

Comprueba que `modo` sea `simulado`. Si la API no está disponible, la interfaz conectada no cambia silenciosamente a una demo local.

### Si el backend del equipo ya está desplegado

Desde `web/`, ejecuta `CONECTAR_API.cmd` (o `npm.cmd run configure`), introduce la URL **vigente** y la clave autorizada de la instancia simulada; luego `INICIAR_FRONTEND.cmd` o `npm.cmd run dev`. No compartas la clave en el repositorio. No utilices la dirección antigua de un túnel como garantía de disponibilidad.

Como alternativa visual independiente, `web/belo-life-demo.html` se puede abrir directamente. Contiene datos ficticios y no demuestra integración bancaria ni autenticación.

## 5. Cómo funcionan las decisiones

### 5.1. Agente económico

```mermaid
flowchart TD
    A["Saldos + obligaciones + ingresos + metas + radar"] --> B["Gemelo: disponibilidad y proyección"]
    B --> C["Reglas deterministas R1 a R11"]
    C --> H["Hallazgos y alertas"]
    C --> R["Recomendaciones con razones y alternativas"]
    R --> N{"Autonomía autorizada"}
    N -->|sugerir| S["Solo recomendación"]
    N -->|proponer| P["Preparar operación y pedir OK"]
    N -->|autonomo| T{"Dentro del tope y pacto"}
    T -->|No| P
    T -->|Sí| O["OK automático interno"]
    P --> F["Firma externa de Belo"]
    O --> F
    R --> L["Decisión y auditoría"]
    F --> L
```

| Regla | Qué detecta | Resultado esperado |
|---|---|---|
| R1 | Obligación próxima (≤ 7 días) sin saldo suficiente en su moneda | Convertir solo lo que falta. |
| R2 | Obligación próxima (≤ 3 días), destino conocido y fondos suficientes | Proponer transferencia vinculada a la obligación. |
| R3 | Proyección bajo el colchón o negativa | Alertar y sugerir revisar escenarios. |
| R4 | Diferencia de rendimiento ≥ 1,5 puntos entre dólares digitales | Proponer redistribución de parte de los fondos libres; se omite si hay alerta de liquidez. |
| R5 | Meta atrasada respecto al ritmo de ahorro | Sugerir registrar un apartado contable. |
| R6 | Ingreso esperado atrasado | Revisar cobro o marcar ingreso recibido. |
| R7 | Salida superior a tres veces la mediana de su moneda (mínimo tres salidas) | Hallazgo de movimiento inusual. |
| R8 | Renovación próxima o pago fallido de un servicio | Avisar o proponer disponer de USDT. |
| R9 | Incremento relevante del costo de una suscripción | Mostrar aumento y causa detectada. |
| R10 | Dominio próximo a vencer sin renovación automática, o vencido | Proponer decisión sobre el dominio. |
| R11 | Servicios tecnológicos detectados | Resumir costo del stack y su peso en ingresos. |

Los nombres `ruteador`, `guardian` y `ahorrador` representan roles lógicos de las reglas de un agente económico; no son tres LLM independientes. La IA puede redactar una narrativa, interpretar documentos o responder preguntas; las reglas y el pacto gobiernan las acciones.

| Nivel de autonomía | Qué puede hacer |
|---|---|
| `sugerir` | Recomendar sin preparar una operación. |
| `proponer` | Cotizar y dejar una operación pendiente del OK de la persona. |
| `autonomo` | El backend puede aprobar internamente dentro de topes; Belo conserva su firma. El frontend restringe esta configuración. |
| Pausado | No propone ni aprueba operaciones del agente; las manuales permanecen disponibles. |

### 5.2. Pacto de seguridad

`GET /pacto` permite consultar las reglas; `PUT /pacto` las reemplaza. `PUT /agente/permisos` permite ajustes parciales.

| Regla | Control |
|---|---|
| `agente_activo` | Bloquea propuestas del agente pausado. |
| `tipo_permitido` | Restringe conversiones y transferencias a los tipos autorizados. |
| `moneda_protegida` | Impide salidas en las monedas protegidas. |
| `tope_por_operacion` | Comprueba el importe máximo autorizado por moneda. |
| `destino_permitido` | Aplica una lista de destinos permitidos cuando está configurada. |

El pacto utiliza campos estructurados, no órdenes incrustadas en un texto o correo. Una narrativa no modifica permisos. El modo autónomo **no** significa autonomía bancaria sin firma.

### 5.3. Ciclo de una operación financiera

```mermaid
stateDiagram-v2
    [*] --> propuesta
    propuesta --> bloqueada: Pacto incumplido
    propuesta --> esperando_tu_ok: Cotizada y permitida
    esperando_tu_ok --> rechazada: Rechazo
    esperando_tu_ok --> esperando_tu_ok: Recotización y cambio superior al umbral
    esperando_tu_ok --> esperando_belo: OK humano o interno autorizado
    esperando_belo --> rechazada_en_belo: Rechazo de firma
    esperando_belo --> vencida: Firma vencida
    esperando_belo --> en_proceso: Firma
    en_proceso --> completada: Resultado confirmado
    en_proceso --> fallida: Error confirmado
```

```mermaid
sequenceDiagram
    actor U as Persona
    participant W as Belo Life
    participant A as Pulso API
    participant P as Pacto
    participant B as Belo / simulador
    U->>W: Solicita conversión o transferencia
    W->>A: POST /operaciones
    A->>B: Cotizar
    B-->>A: Precio y vigencia
    A->>P: Validar monto, moneda y destino
    alt Permitida
        A-->>W: esperando_tu_ok
        U->>W: Aprobar
        W->>A: POST /operaciones/id/aprobar
        A->>B: Confirmar cotización
        B-->>A: Solicitud de firma
        A-->>W: esperando_belo
        U->>B: Firmar en Belo o simulador
        A->>B: Consultar transacción
        B-->>A: Resultado
        A-->>W: Estado actualizado y evento
    else Bloqueada
        A-->>W: Regla incumplida
    end
```

Las cotizaciones suelen durar aproximadamente 30 segundos. Si vencen, se recotiza; un cambio superior al umbral configurado (2 % por defecto) exige un nuevo OK. Abrir un enlace de firma no confirma un movimiento. Ante una respuesta incierta, consultar el estado y los movimientos antes de repetir.

## 6. Gemelo digital, captura e inflación

### 6.1. Economía personal

El gemelo consolida la cuenta en una moneda base y calcula la situación futura con datos de Belo y compromisos registrados en Pulso.

```mermaid
flowchart LR
    A["Saldos y rendimientos"] --> M["Gemelo económico"]
    B["Obligaciones y recurrencias"] --> M
    C["Ingresos y probabilidad"] --> M
    D["Metas y colchón"] --> M
    T["Tasas con fuente"] --> M
    M --> E["Resumen"]
    M --> F["Disponibilidad"]
    M --> G["Proyección diaria"]
    M --> H["Escenarios y optimización"]
    H --> I["Agente y recomendaciones"]
```

Para un horizonte de N días:

```text
Comprometido = obligaciones del horizonte (incluidas vencidas)
             + colchón mínimo
             + aportes mensuales comprometidos a metas × N / 30

Libre = max(0, total consolidado - comprometido)
Faltante = max(0, comprometido - total consolidado)
```

La proyección añade entradas, resta salidas e incorpora una estimación diaria de rendimiento. El modo conservador excluye ingresos con probabilidad inferior a 1. El modo ordinario los pondera. Los escenarios comparan hasta seis alternativas con el estado actual sin mover dinero.

Las tasas se identifican como `fija`, `simulado`, `belo` o `referencia`. Una criptomoneda volátil sin tasa se señala en `sin_tasa` y se excluye de la suma. No se garantiza una cotización ejecutable a partir del resumen. La paridad de USDC/USDT usada para consolidar es un supuesto del modelo, no ausencia de riesgo.

### 6.2. Captura inteligente

```mermaid
flowchart TD
    A["Factura / texto / correo / calendario"] --> B{"¿IA configurada?"}
    B -->|Sí| C["Claude: extracción estructurada"]
    B -->|No| D["Reglas simples o datos manuales"]
    C --> V["Validar datos y campos"]
    D --> V
    V -->|Completos y aplicar| E["Obligación / ingreso / meta / evento"]
    V -->|Incompletos| F["Pendientes de confirmación"]
    V -->|Factura| G["Ítems y precios unitarios"]
    E --> H["Gemelo y auditoría"]
    G --> I["Cesta e inflación personal"]
```

Se admiten facturas PNG, JPEG, WebP, GIF o PDF de hasta 10 MB. Sin proveedor IA, una foto no se interpreta automáticamente: se debe enviar información estructurada o cargar datos manualmente. `aplicar: false` en texto, correo y calendario permite previsualizar sin registrar.

`/captura/correo` es una entrada manual (asunto, remitente y cuerpo), distinta del lector Gmail de radar y natillera.

### 6.3. Inflación personal

Pulso utiliza la cesta propia: cada producto recibe un peso según el gasto observado y se calcula la variación de precios unitarios de productos con historial suficiente. Se agrega mediante un índice de tipo Laspeyres, con los pesos de la cesta propia y contribuciones por producto. Es un indicador personal basado en las facturas registradas, no el IPC oficial ni un pronóstico macroeconómico.

Ver [guía de captura y consumo](api/docs/captura-consumo.md) para la metodología y los campos exactos.

## 7. Ahorro grupal y parches

### 7.1. Grupos de ahorro

Un grupo cuenta con moneda, custodio, integrantes, reglas, metas, aportes y retiros. Las metas se asignan por fecha. El optimizador estima aportes según capacidad de los integrantes y la proyección indica si el plazo es viable.

```mermaid
flowchart TD
    A["Crear grupo y definir custodio"] --> B["Invitar integrantes"]
    B --> C["Aceptar invitación"]
    C --> D["Registrar aporte"]
    D --> E{"Origen del aporte"}
    E -->|Custodio conectado| F["Apartado contable"]
    E -->|Cuenta conectada no custodio| G["Operación con pacto y firma"]
    E -->|Otro integrante| H["Por verificar / confirmar"]
    F --> I["Libro y progreso grupal"]
    G --> I
    H --> I
    I --> J["Solicitud de retiro"]
    J --> K{"Regla de retiro"}
    K -->|Automática / administrador / mayoría| L["Aprobación según reglas"]
```

La cuenta del custodio conserva el dinero. La invitación identifica a un miembro, pero no crea una cuenta bancaria ni una sesión independiente. Por defecto los módulos propios no concilian mediante lectura MCP; se usan registros o confirmaciones correspondientes.

### 7.2. Parches o natilleras

En la interfaz se llama **Parche**; en el código, `natillera`. Es una especialización del grupo con agente proactivo para ayudar al tesorero sin exponer las razones privadas de los miembros.

```mermaid
flowchart TD
    M["Miembro: paga, escribe o vota por correo"] --> B["Buzón Gmail / importación EML"]
    T["Tesorero: registra pagos"] --> C["Conciliación"]
    B --> V{"Clasificación y verificación"}
    V -->|Alerta válida| C
    V -->|Ambigua| A["Por identificar"]
    V -->|Privada| S["Nota privada + señal"]
    V -->|Préstamo o voto| P["Reglamento y votación"]
    C --> L["Libro de solo agregar"]
    A --> T
    P -->|Aprobado| O["Preparar desembolso"]
    O --> F["Pacto + OK + firma Belo"]
    F --> L
    L --> R["Ciclo nocturno y resumen finito"]
    S --> R
    R --> T
    L --> X["Preliquidación y acta"]
```

- El reglamento se compila a reglas estructuradas, se valida y se aplica después de confirmarlo; conserva versiones.
- El libro no se edita: se corrige con un asiento `AJUSTE`.
- Los préstamos se comprueban con ahorro, caja disponible, tasa límite configurada, plazo y reglas de votación. La tasa de usura es un parámetro que debe mantenerse actualizado; no constituye verificación normativa automática.
- La conciliación puede aprender alias, y los correos dudosos se envían a revisión.
- El ciclo nocturno se programa a las 02:00 y el resumen a las 07:00, según la zona configurada. El resumen del tesorero tiene hasta siete tarjetas; se prioriza no enviar ruido.
- El motivo privado de una situación se separa de la señal operativa; el código restringe su exposición. Esto no equivale a aislamiento multiusuario completo.
- La liquidación calcula el acta y el lote de transferencias. `registrar_pagos` registra contablemente el cierre; no demuestra que las transferencias de cierre se hayan efectuado en Belo.

Para probar sin enviar correos, usar la importación de `.eml` y `PULSO_NATILLERA_ENVIAR=false`. La demo «Los Amigos» contiene seis miembros y diez meses de historia.

### 7.3. Finanzas comunitarias: pago compartido de facturas y suscripciones

**Una sola cuenta por pagar, varias personas que contribuyen.** Belo Life lleva el modelo de ahorro grupal a las obligaciones cotidianas de una familia o comunidad: en vez de que una persona asuma todo el costo de una suscripción, los integrantes pueden organizar sus aportes, identificar quién está al día y reunir el dinero necesario antes del vencimiento.

El caso de uso combina las capacidades existentes de grupos, metas, aportes, custodia y proyección con la gestión de compromisos económicos. El radar de suscripciones es una fuente complementaria de información cuando el recibo es reconocido; la vinculación automática entre una suscripción y un grupo es una evolución propuesta, no un flujo integrado ya implementado.

#### Ejemplo: Netflix entre cuatro integrantes de una familia

Supongamos una suscripción familiar de **60.000 COP al mes**, con vencimiento el día 10. El valor es ficticio y no corresponde a una tarifa oficial de Netflix. Cada integrante acuerda aportar 15.000 COP antes del día 5. Uno de ellos actúa como custodio y titular del medio de pago autorizado por el proveedor.

| Integrante | Aporte mensual | Participación | Estado ilustrativo |
|---|---:|---:|---|
| Padre (custodio) | 15.000 COP | 25 % | Apartado |
| Madre | 15.000 COP | 25 % | Confirmado |
| Hijo | 15.000 COP | 25 % | Confirmado |
| Hija | 15.000 COP | 25 % | Pendiente |
| **Total** | **60.000 COP** | **100 %** | **45.000 COP reunidos (75 %)** |

En este momento faltan **15.000 COP (25 %)**. Cuando se confirme el último aporte, la meta llega al 100 %. El custodio podrá pagar la suscripción por el medio de pago admitido por Netflix. Los aportes no son cuatro cargos separados al proveedor: son contribuciones a una sola obligación económica.

```mermaid
flowchart TD
    N["Netflix: obligación mensual de 60.000 COP"] --> M["Grupo familiar: meta de 60.000 COP"]
    P["Padre: 15.000 COP"] --> C["Custodio y libro del grupo"]
    A["Madre: 15.000 COP"] --> C
    H["Hijo: 15.000 COP"] --> C
    D["Hija: 15.000 COP"] --> C
    M --> C
    C --> V{"Aportes suficientes y confirmados?"}
    V -->|No| F["Consultar faltante y proyección"]
    F --> C
    V -->|Si| L["Meta cubierta: 60.000 COP"]
    L --> X["Custodio paga por medio autorizado externo"]
    X --> R["Conservar comprobante y verificar pago"]
```

#### Cómo participa la banca agéntica

| Etapa | Capacidad y alcance |
|---|---|
| Identificar la obligación | Registrar importe y vencimiento; captura o radar si reconoce el recibo. |
| Organizar la comunidad | Crear un grupo, designar custodio, invitar miembros y definir meta y reglas mensuales. |
| Distribuir el costo | El optimizador reparte lo necesario según períodos y capacidad declarada, sin exceder los topes de cada integrante. |
| Registrar aportes | El custodio aparta su propio aporte; los aportes de otros se registran y se confirman con respaldo. |
| Anticipar faltantes | El progreso y la proyección muestran lo que falta; los avisos específicos de cobro familiar son una extensión propuesta. |
| Pagar y verificar | El custodio usa el medio de pago externo admitido. Una integración directa con el comercio, la confirmación automática del pago y el ciclo recurrente de la factura quedan por desarrollar. |

#### Ejemplo de integración con las APIs existentes

Crear el grupo mediante `POST /grupos` (datos ilustrativos en COP; modo simulado para la revisión):

```json
{
  "nombre": "Netflix familiar",
  "descripcion": "Aportes familiares para la suscripcion mensual",
  "moneda": "COP",
  "reglas": {
    "aporte_minimo": "15000",
    "frecuencia": "mensual",
    "dia_aporte": 5,
    "aprobacion_retiros": "mayoria"
  },
  "meta": {
    "nombre": "Netflix diciembre 2026",
    "monto_objetivo": "60000",
    "fecha_objetivo": "2026-12-05"
  }
}
```

La fecha objetivo corresponde a la recolección del dinero, cinco días antes del vencimiento ilustrativo del servicio. La cuenta conectada es el custodio por defecto.

| Método y ruta | Uso en este escenario |
|---|---|
| `POST /grupos/{grupo_id}/invitar` | Invitar a cada familiar, indicando su identidad y capacidad si procede. |
| `POST /grupos/{grupo_id}/aceptar` | Activar al integrante con el token de invitación. |
| `POST /grupos/{grupo_id}/optimizar` | Estimar el reparto de los aportes restantes. |
| `POST /grupos/{grupo_id}/aportes` | Registrar un aporte individual. |
| `POST /grupos/{grupo_id}/aportes/{aporte_id}/confirmar` | Confirmar manualmente un aporte pendiente tras verificar su respaldo. |
| `GET /grupos/{grupo_id}/aportes` | Revisar aportes y sus estados. |
| `GET /grupos/{grupo_id}` | Consultar cuánto se ha reunido y el progreso de la meta. |
| `GET /grupos/{grupo_id}/proyeccion` | Revisar si el ritmo de aportes permite cumplir la fecha objetivo. |

Ejemplo de registro del aporte de otro integrante, sustituyendo el identificador por el devuelto al crear o consultar el miembro:

```json
{
  "miembro_id": "ID_DEL_INTEGRANTE",
  "monto": "15000",
  "nota": "Aporte Netflix diciembre 2026"
}
```

El registro de un tercero comienza en `por_verificar`; no equivale a un débito de su cuenta. El aporte del custodio queda `apartado` contablemente, sin mover dinero. Para una nueva mensualidad se puede crear otra meta de forma manual; no existe renovación automática de metas vinculada al proveedor. El retiro grupal actual está limitado al aporte neto del miembro y no es una API de pago de comercios.

#### Más allá de Netflix

| Obligación compartida | Comunidad beneficiada |
|---|---|
| Suscripciones de entretenimiento | Familias y hogares, de acuerdo con las condiciones del proveedor. |
| Internet, energía y agua | Integrantes de una vivienda. |
| Arriendo y administración | Compañeros de apartamento o copropietarios. |
| Herramientas de software | Equipos que comparten el costo de planes autorizados. |
| Viajes y compras comunes | Grupos de amigos o familiares. |

El valor diferencial es pasar de transferencias aisladas a una **economía comunitaria organizada por objetivos, fechas y reglas**, con seguimiento del compromiso de cada participante y visibilidad del faltante colectivo.

> **Alcance real del prototipo:** la gestión de grupos, metas, aportes, confirmaciones y proyecciones está implementada. La API usa una sola sesión Belo por instancia, no una cuenta independiente por familiar ni una cuenta bancaria conjunta. No hay integración directa con Netflix, cobro automático a múltiples cuentas, pago recurrente al comercio ni confirmación bancaria del pago externo. El ejemplo ilustra la financiación comunitaria de la obligación y la visión de evolución del producto; no demuestra que Netflix haya sido pagado desde Pulso. Se deben respetar las condiciones de uso del servicio y los permisos de cada participante.

## 8. Radar del stack

Los freelancers y desarrolladores pagan múltiples servicios tecnológicos con fechas, monedas y frecuencias distintas. El radar identifica esos gastos y los convierte en compromisos del gemelo.

```mermaid
flowchart LR
    A["Gmail o archivo EML"] --> B["Lector IA / reglas"]
    B --> C["Normalización y deduplicación"]
    C --> D["Suscripción e historial"]
    D --> E["Costo mensual y renovaciones"]
    E --> F["Obligación en USDT"]
    F --> G["Gemelo"]
    E --> H["Alertas"]
    G --> I["Reglas R8 a R11"]
    H --> I
    I --> J["Recomendación / conversión autorizada"]
```

El catálogo de demo contempla Claude, Supabase, Vercel, Hostinger, dominios, OpenAI API y GitHub Copilot. Normaliza costos anuales y plurianuales a un costo mensual y estima el costo por uso con el historial disponible. Detecta cobros fallidos, renovaciones, aumentos y dominios con riesgo de vencimiento.

Los recibos sintéticos están marcados `[pulso demo]` y no tienen validez comercial ni fiscal. Se incluye un conjunto de 25 recibos de prueba con respuestas esperadas.

```powershell
# Desde api/, con el entorno virtual creado
.\.venv\Scripts\python.exe -m app.stack.generador --perfil indie_hacker --hoy 2026-11-29 --salida var/recibos-demo
.\.venv\Scripts\python.exe -m app.stack.evaluar --lector reglas
```

El radar no paga con tarjeta ni cancela servicios en el proveedor. Su posible integración con grupos de pago compartido se describe en la [sección 7.3](#73-finanzas-comunitarias-pago-compartido-de-facturas-y-suscripciones); no existe todavía un vínculo automático entre ambos módulos. Las decisiones `mantener`, `dejar_vencer`, `cancelada` o `recuperar` ajustan el seguimiento interno. Si faltan USDT, el agente puede proponer una conversión por el importe requerido, a través del pacto y la firma.

## 9. Integración con Belo y Gmail

### Belo · MCP (Model Context Protocol)

La API HTTP de Pulso es un intermediario, no la API oficial de Belo. `BeloReal` usa el MCP configurado en `PULSO_BELO_MCP_URL`; `BeloSimulado` reproduce el contrato para probar localmente sin dinero.

```mermaid
sequenceDiagram
    actor U as Usuario
    participant A as Pulso
    participant B as OAuth de Belo
    participant M as MCP Belo
    U->>A: GET /auth/conectar
    A->>B: Registro y autorización PKCE
    B-->>U: Login y permisos
    U->>B: Autorizar
    B-->>A: Callback / retorno manual
    A->>B: Intercambiar código por token
    B-->>A: Token
    A->>M: Herramientas MCP autorizadas
    M-->>A: Datos / cotización / estado
```

Permisos por defecto: `account:read transactions:read contacts:read transfers:read transfers:initiate swaps:execute offline_access`. Las cuentas reales requieren habilitación para MCP. El callback debe ser localhost o dominio aceptado por Belo; si no, puede completarse con `/auth/pegar` o `/auth/completar`. No pegar códigos OAuth en el repositorio.

| Lectura de Pulso | Herramienta MCP |
|---|---|
| `/cuenta/saldos` | `belo_get_balances` |
| `/cuenta/movimientos` | `belo_list_transactions` |
| `/cuenta/movimientos/{id}` | `belo_get_transaction` |
| `/cuenta/contactos` | `belo_list_contacts` |
| `/cuenta/redes/{moneda}` | `belo_get_transfer_networks` |

`GET /belo/herramientas` permite inspeccionar el catálogo del adaptador y `POST /belo/consultar/{herramienta}` acepta únicamente herramientas de lectura. La integración financiera se orquesta por `/operaciones`.

### Gmail

El radar puede leer un buzón autorizado y enviar correos mediante el módulo Gmail. El buzón separa recibos del stack de mensajes del parche. Para habilitarlo:

1. Registrar un cliente OAuth web de Google con redirect `http://localhost:8765/gmail/callback`.
2. Configurar `PULSO_GMAIL_CLIENTE` con la ruta del JSON privado y `PULSO_GMAIL_CUENTA` con la cuenta autorizada.
3. Abrir `/gmail/conectar`, aprobar los permisos solicitados y copiar el retorno local.
4. Desde `api/`, ejecutar `python -m app.stack.gmail completar "<URL-de-retorno>"` con el Python del entorno virtual.

La integración pide `gmail.readonly` y `gmail.send`. El token se guarda fuera de git. No es necesaria para la demo por importación manual. Usar una cuenta dedicada y consentimiento de los participantes para datos reales.

### IA opcional

| Proveedor | Funcionamiento |
|---|---|
| `ninguna` | Intérpretes simples y datos manuales; reglas económicas siguen disponibles. |
| `api` | SDK Anthropic y credenciales autorizadas. |
| `cli` | Claude Code local sin herramientas ni sesión persistente para la interpretación. |

Los contenidos enviados al proveedor pueden incluir documentos, correo o resumen económico; deben tratarse como datos personales. La IA devuelve información estructurada y no firma operaciones.

## 10. Referencia completa de la API

La revisión estática del código identifica **132 combinaciones método/ruta** (30 en `main.py`, 14 de agente, 23 de economía/perfil, 9 de captura/consumo, 17 de grupos, 12 de radar y 27 de natilleras), sin contar los endpoints automáticos de documentación de FastAPI. Se incluye el callback OAuth, oculto en Swagger.

Las **45 APIs de la especificación inicial del equipo** (12 B + 9 C + 9 D + 15 de grupos) son un subconjunto de la solución actual. Algunas entradas de esa especificación agrupan GET y POST; por eso no se comparan directamente con las 132 operaciones HTTP. Ver [trazabilidad original](api/docs/trazabilidad.md).

**Fuente actual:** decoradores del código Python y Swagger en ejecución. `api/docs/openapi.json` es una instantánea anterior de 90 operaciones en 75 rutas; no contiene el inventario completo actual. Los esquemas de cada solicitud y sus parámetros se consultan en `/docs` o `/openapi.json` de la instancia que se está utilizando.

Salvo las rutas auxiliares públicas indicadas abajo, las operaciones requieren `X-Pulso-Clave` cuando se ha configurado `PULSO_CLAVE_API`.

### 10.1. Estado, conexión, cuenta, operaciones y eventos

Código: [`api/app/main.py`](api/app/main.py). **30 operaciones HTTP.**

| Método | Ruta | Función |
|---|---|---|
| `GET` | `/salud` | ¿Está viva la API? |
| `GET` | `/auth/estado` | ¿Hay una cuenta Belo conectada? |
| `GET` | `/gmail/conectar` | Enlace corto a la autorización de Gmail (radar del stack) |
| `GET` | `/conectar` | Enlace corto al login de Belo (sin clave) |
| `GET` | `/auth/conectar` | Abrir el login de Belo |
| `POST` | `/auth/completar` | Completar el login pegando la dirección de retorno |
| `GET` | `/auth/pegar` | Página para pegar la dirección de retorno del login |
| `GET` | `/auth/callback` | Retorno de OAuth; procesa el código y el estado (no aparece en Swagger). |
| `POST` | `/auth/desconectar` | Olvidar el token de Belo |
| `GET` | `/cuenta/saldos` | Saldos por moneda con su rendimiento |
| `GET` | `/cuenta/movimientos` | Movimientos de Belo |
| `GET` | `/cuenta/movimientos/{transaccion_id}` | Un movimiento con su recibo |
| `GET` | `/cuenta/contactos` | Agenda de Belo |
| `GET` | `/cuenta/redes/{moneda}` | Redes de envío con mínimo y comisión |
| `GET` | `/pacto` | Leer el pacto |
| `PUT` | `/pacto` | Cambiar el pacto (todo de una vez) |
| `POST` | `/operaciones` | Cotizar y validar el pacto; no ejecuta el movimiento. |
| `GET` | `/operaciones` | Historial de operaciones |
| `GET` | `/operaciones/{op_id}` | Ver (y sincronizar) una operación |
| `POST` | `/operaciones/{op_id}/aprobar` | Dar el OK; recotiza si es necesario y solicita la firma de Belo. |
| `POST` | `/operaciones/{op_id}/rechazar` | Rechazar |
| `GET` | `/eventos` | Eventos en vivo (SSE) |
| `GET` | `/eventos/recientes` | Eventos por consulta con espera (funciona detrás de cualquier proxy) |
| `POST` | `/vigia/ahora` | Consultar Belo ya |
| `GET` | `/belo/herramientas` | Herramientas del MCP de Belo |
| `POST` | `/belo/consultar/{herramienta}` | Llamar una herramienta de solo lectura |
| `POST` | `/simulado/deposito` | Simular que entra un cobro |
| `POST` | `/simulado/sembrar` | Sembrar los datos de demostración |
| `POST` | `/simulado/transacciones/{transaccion_id}/{decision}` | Aprobar o rechazar una transacción en el simulador (solo modo simulado). |
| `GET` | `/simulado/aprobar/{transaccion_id}` | Página HTML para firmar una transacción simulada. |

Rutas auxiliares sin la dependencia de clave: `/salud`, `/gmail/conectar`, `/conectar`, `/auth/pegar`, `/auth/callback` y las dos rutas de firma simulada. Restringir la exposición directa de la API. Las rutas de simulación verifican el modo.

### 10.2. Agente económico

Código: [`api/app/agente.py`](api/app/agente.py). **14 operaciones HTTP.**

| Método | Ruta | Función |
|---|---|---|
| `GET` | `/agente/estado` | Estado actual del agente |
| `POST` | `/agente/activar` | Activar la autonomía autorizada |
| `POST` | `/agente/pausar` | Suspender la autonomía |
| `POST` | `/agente/conversar` | Interactuar en lenguaje natural |
| `POST` | `/agente/evaluar` | Evaluar el estado económico |
| `GET` | `/agente/decisiones` | Historial de decisiones |
| `GET` | `/agente/decisiones/{decision_id}` | Explicar una decisión |
| `GET` | `/agente/permisos` | Consultar permisos |
| `PUT` | `/agente/permisos` | Modificar permisos autorizados |
| `POST` | `/agente/simular` | Simular las consecuencias de una decisión |
| `GET` | `/agente/recomendaciones` | Consultar acciones recomendadas |
| `POST` | `/agente/recomendaciones/{rec_id}/aceptar` | Aceptar una recomendación |
| `POST` | `/agente/recomendaciones/{rec_id}/descartar` | Descartar una recomendación |
| `GET` | `/agente/auditoria` | Trazabilidad de acciones |

### 10.3. Perfil y gemelo económico

Código: [`api/app/economia.py`](api/app/economia.py). **23 operaciones HTTP.**

| Método | Ruta | Función |
|---|---|---|
| `GET` | `/perfil` | Perfil de la persona (moneda base, colchón, belotag) |
| `PUT` | `/perfil` | Cambiar el perfil |
| `GET` | `/economia/resumen` | Estado económico consolidado |
| `GET` | `/economia/proyeccion` | Flujo de caja futuro |
| `GET` | `/economia/obligaciones` | Gastos y compromisos futuros |
| `POST` | `/economia/obligaciones` | Registrar una obligación |
| `GET` | `/economia/obligaciones/{obligacion_id}` | Ver una obligación |
| `PUT` | `/economia/obligaciones/{obligacion_id}` | Cambiar una obligación |
| `DELETE` | `/economia/obligaciones/{obligacion_id}` | Borrar una obligación |
| `POST` | `/economia/obligaciones/{obligacion_id}/pagada` | Marcar una ocurrencia como pagada |
| `GET` | `/economia/ingresos-esperados` | Ingresos pendientes |
| `POST` | `/economia/ingresos-esperados` | Registrar un ingreso esperado |
| `PUT` | `/economia/ingresos-esperados/{ingreso_id}` | Cambiar un ingreso esperado |
| `DELETE` | `/economia/ingresos-esperados/{ingreso_id}` | Borrar un ingreso esperado |
| `GET` | `/economia/metas` | Objetivos económicos |
| `POST` | `/economia/metas` | Crear una meta |
| `PUT` | `/economia/metas/{meta_id}` | Cambiar una meta (p. ej. registrar lo ahorrado) |
| `DELETE` | `/economia/metas/{meta_id}` | Borrar una meta |
| `POST` | `/economia/escenarios` | Comparar decisiones alternativas |
| `GET` | `/economia/disponibilidad` | Dinero realmente libre |
| `POST` | `/economia/optimizar` | Distribuir recursos según prioridades |
| `GET` | `/economia/eventos` | Acontecimientos económicos |
| `POST` | `/economia/eventos` | Registrar un acontecimiento económico |

### 10.4. Captura e inflación personal

Código: [`api/app/captura.py`](api/app/captura.py). **9 operaciones HTTP.**

| Método | Ruta | Función |
|---|---|---|
| `POST` | `/captura/factura` | Interpretar una fotografía o PDF |
| `POST` | `/captura/texto` | Interpretar acontecimientos descritos por la persona |
| `POST` | `/captura/correo` | Extraer información económica de un correo |
| `POST` | `/captura/calendario` | Interpretar acontecimientos futuros |
| `GET` | `/consumo/facturas` | Facturas registradas |
| `GET` | `/consumo/productos` | Historial de productos comprados |
| `GET` | `/consumo/cesta` | Cesta de consumo personal |
| `GET` | `/consumo/precios` | Evolución de precios |
| `GET` | `/consumo/inflacion` | Índice de precios personal |

### 10.5. Ahorro grupal

Código: [`api/app/grupos.py`](api/app/grupos.py). **17 operaciones HTTP.**

| Método | Ruta | Función |
|---|---|---|
| `POST` | `/grupos` | Crear un grupo |
| `GET` | `/grupos` | Consultar mis grupos |
| `GET` | `/grupos/{grupo_id}` | Consultar saldo y progreso grupal |
| `PUT` | `/grupos/{grupo_id}` | Modificar condiciones del grupo |
| `POST` | `/grupos/{grupo_id}/invitar` | Invitar integrantes |
| `POST` | `/grupos/{grupo_id}/aceptar` | Aceptar invitación |
| `GET` | `/grupos/{grupo_id}/miembros` | Consultar integrantes |
| `POST` | `/grupos/{grupo_id}/metas` | Crear una meta de ahorro |
| `GET` | `/grupos/{grupo_id}/aportes` | Consultar aportes realizados |
| `POST` | `/grupos/{grupo_id}/aportes` | Iniciar un aporte individual |
| `POST` | `/grupos/{grupo_id}/aportes/{aporte_id}/confirmar` | Confirmar a mano un aporte (administrador) |
| `PUT` | `/grupos/{grupo_id}/reglas` | Configurar condiciones grupales |
| `POST` | `/grupos/{grupo_id}/optimizar` | Calcular aportes económicamente viables |
| `GET` | `/grupos/{grupo_id}/proyeccion` | Proyectar cumplimiento de la meta |
| `POST` | `/grupos/{grupo_id}/retiros` | Solicitar un retiro según las reglas |
| `POST` | `/grupos/{grupo_id}/retiros/{retiro_id}/votar` | Votar un retiro pendiente |
| `POST` | `/grupos/{grupo_id}/salir` | Gestionar salida de un integrante |

### 10.6. Radar del stack

Código: [`api/app/stack/rutas.py`](api/app/stack/rutas.py). **12 operaciones HTTP.**

| Método | Ruta | Función |
|---|---|---|
| `GET` | `/stack/resumen` | Costo del stack, próximos cobros, alertas y estado del lector |
| `GET` | `/stack/suscripciones` | Servicios detectados en el correo |
| `GET` | `/stack/suscripciones/{sus_id}` | Una suscripción con su historial y sus correos |
| `POST` | `/stack/suscripciones/{sus_id}/decision` | Decidir sobre una suscripción (mantener, dejar vencer, cancelada, recuperar) |
| `GET` | `/stack/recibos` | Correos de cobro leídos por el radar |
| `GET` | `/stack/recibos/{correo_id}` | Un correo con lo que entendió el radar |
| `GET` | `/stack/recibos/{correo_id}/original` | El correo tal como llegó (HTML saneado y texto) |
| `POST` | `/stack/recibos/importar` | Importar un correo (.eml) sin pasar por Gmail |
| `GET` | `/stack/lector` | Estado del lector de correo |
| `POST` | `/stack/lector/revisar` | Revisar el correo ahora |
| `POST` | `/stack/lector/reconstruir` | Rearmar suscripciones y obligaciones con correos existentes, sin reinterpretarlos con IA. |
| `POST` | `/stack/demo/en-vivo` | Enviar al correo un recibo de demostración con fecha de hoy (solo modo simulado) |

### 10.7. Parches y natilleras

Código: [`api/app/natillera/rutas.py`](api/app/natillera/rutas.py). **27 operaciones HTTP.**

| Método | Ruta | Función |
|---|---|---|
| `POST` | `/natilleras` | Crear una natillera (el reglamento se compila y queda por confirmar) |
| `POST` | `/natilleras/{gid}/reglamento` | Proponer un reglamento nuevo (no se aplica hasta confirmarlo) |
| `POST` | `/natilleras/{gid}/reglamento/confirmar` | Confirmar las reglas: crea una versión nueva y desde ahí se aplican |
| `GET` | `/natilleras` | Mis natilleras |
| `GET` | `/natilleras/{gid}` | Estado de la natillera: caja, miembros, préstamos, votaciones y señales (nunca razones privadas) |
| `GET` | `/natilleras/{gid}/libro` | Libro de solo agregar |
| `POST` | `/natilleras/{gid}/libro/ajuste` | Corregir con un AJUSTE (el libro nunca se edita) |
| `GET` | `/natilleras/{gid}/explicar` | ¿De dónde sale esta cifra? (RF-27) |
| `POST` | `/natilleras/{gid}/conciliar` | Solicitar conciliación con Belo si la lectura de funciones propias está habilitada. |
| `POST` | `/natilleras/{gid}/pagos/{pid}/asignar` | Decir de quién era un pago sin identificar (el alias queda aprendido) |
| `POST` | `/natilleras/{gid}/pagos` | Registrar un pago que viste en tu cuenta (la natillera no lee Belo) |
| `POST` | `/natilleras/{gid}/correos/importar` | Procesar un correo (.eml) sin pasar por Gmail |
| `GET` | `/natilleras/{gid}/correos` | Correos que leyó el agente (sin su texto) |
| `GET` | `/natilleras/{gid}/salida` | Lo que escribió el agente (los mensajes privados, sin su contenido) |
| `POST` | `/natilleras/{gid}/prestamos` | Solicitar un préstamo (se evalúa contra el reglamento y la usura) |
| `POST` | `/natilleras/{gid}/prestamos/{pid}/desembolsar` | Desembolsar un préstamo aprobado (nivel 2: lo hace el tesorero) |
| `POST` | `/natilleras/{gid}/votaciones/{vid}/votar` | Registrar un voto (también se vota respondiendo SÍ/NO al correo) |
| `POST` | `/natilleras/{gid}/multas/{mid}` | Aprobar o rechazar una multa propuesta |
| `POST` | `/natilleras/{gid}/gastos/{xid}` | Aprobar o rechazar un gasto propuesto |
| `POST` | `/natilleras/{gid}/ciclo` | Correr el ciclo nocturno ahora |
| `GET` | `/natilleras/{gid}/resumen` | El último resumen del tesorero |
| `POST` | `/natilleras/{gid}/resumen/enviar` | Enviar ya el último resumen |
| `POST` | `/natilleras/{gid}/tarjetas/feedback` | «Útil», «no útil» o «no me muestres esto» (ajusta el orden del día siguiente) |
| `GET` | `/natilleras/{gid}/preliquidacion` | Liquidación proyectada (RF-23) |
| `POST` | `/natilleras/{gid}/liquidar` | Calcular acta y lote de transferencias; opcionalmente registrar el cierre contable. |
| `POST` | `/natilleras/demo/sembrar` | Crear la natillera de demostración «Los Amigos» (10 meses de historia) |
| `POST` | `/natilleras/{gid}/demo/correos` | Mandar los correos del guion de la demo (solo modo simulado) |

## 11. Contratos y ejemplos de integración

### Convenciones

- JSON UTF-8, nombres de campos en español y recursos bajo su módulo.
- Montos financieros generales en texto decimal (`"1250.50"`, con punto, sin separadores de miles). El módulo natillera utiliza pesos enteros en varios campos de su libro.
- Fechas `AAAA-MM-DD`; instantes ISO 8601.
- Monedas Belo: `USDT`, `USDC`, `COLt`, `ARGt`, `BRAt`, `MEXt`, `CHLt`, `PERt`, `BOLt`, `BTC`, `ETH`, `SOL`. No enviar `USD` a las operaciones de Belo; en captura se pueden normalizar códigos ISO, por ejemplo `COP` → `COLt`.
- La clave de Pulso se envía como `X-Pulso-Clave`; aunque las rutas protegidas también aceptan `?clave=`, evitarlo salvo necesidad puntual, ya que puede quedar en URLs y registros.
- La interfaz utiliza `/api/...` a través del proxy; al consultar FastAPI directamente, no añadir ese prefijo.

### Ejemplos seguros en modo simulado

En PowerShell, desde cualquier carpeta:

```powershell
$api = "http://localhost:8760"
$h = @{"X-Pulso-Clave"="demo-local-cambiar"}
Invoke-RestMethod "$api/salud"
Invoke-RestMethod "$api/cuenta/saldos" -Headers $h
Invoke-RestMethod "$api/economia/disponibilidad?dias=30" -Headers $h
Invoke-RestMethod "$api/economia/proyeccion?dias=60&conservador=true" -Headers $h
Invoke-RestMethod "$api/agente/recomendaciones" -Headers $h
```

**Evaluar el agente y revisar sus decisiones:**

```powershell
Invoke-RestMethod "$api/agente/evaluar" -Method Post -Headers $h `
  -ContentType "application/json" -Body '{"narrativa":false}'
Invoke-RestMethod "$api/agente/decisiones" -Headers $h
```

**Simular una compra futura sin mover fondos:**

```json
{
  "dias": 60,
  "escenarios": [
    {
      "nombre": "Comprar portátil",
      "cambios": [
        {"tipo": "gasto_unico", "monto": "2500000", "moneda": "COLt", "fecha": "2026-12-10"}
      ]
    }
  ]
}
```

Enviar a `POST /economia/escenarios`. Adaptar la fecha al horizonte de la prueba.

**Previsualizar un texto (sin aplicar):**

```json
{
  "texto": "Me pagan 500 USD el 18/12/2026.",
  "aplicar": false
}
```

Enviar a `POST /captura/texto`. La respuesta indica `fuente`, interpretación y pendientes; las reglas sin IA tienen capacidad limitada.

**Registrar una factura manual de prueba:**

```json
{
  "datos": {
    "emisor": "Proveedor de prueba",
    "fecha": "2026-11-29",
    "vencimiento": "2026-12-10",
    "moneda": "COP",
    "total": "185400",
    "categoria": "servicios",
    "es_cuenta_por_pagar": true,
    "items": []
  }
}
```

Enviar a `POST /captura/factura` con `Content-Type: application/json`. Esto puede registrar una obligación, no pagarla.

**Preparar una transferencia ficticia:**

```powershell
# Comprobar primero que la instancia es simulada.
if ((Invoke-RestMethod "$api/salud").modo -ne "simulado") { throw "Solo demo simulada" }
$body = @{
  tipo="transferencia"; destino="ana.demo"; tipo_destino="BELOTAG"
  moneda="USDT"; monto="1"; motivo="Prueba local"
} | ConvertTo-Json
$op = Invoke-RestMethod "$api/operaciones" -Method Post -Headers $h `
  -ContentType "application/json" -Body $body
$op
```

Verificar contacto, saldo, estado, reglas y cotización antes de continuar. Solo cuando esté en `esperando_tu_ok`, el endpoint `POST /operaciones/{op_id}/aprobar` da el OK interno. Después de aprobar, abrir el enlace simulado de firma devuelto por la API, si está presente, y consultar `GET /operaciones/{op_id}` hasta conocer el estado final. No utilizar este ejemplo con dinero real.

**Crear un grupo de ahorro:**

```json
{
  "nombre": "Viaje de prueba",
  "moneda": "USDT",
  "meta": {
    "nombre": "Viaje",
    "monto_objetivo": "2000",
    "fecha_objetivo": "2027-07-01"
  }
}
```

Enviar a `POST /grupos`. Sin custodio explícito, el grupo usa el de la cuenta conectada según el modelo del backend.

### Eventos en vivo

La PWA utiliza consulta con espera larga, compatible con túneles que no mantienen SSE. Cada evento tiene tipo, momento y datos; el feed incorpora identificador y cursor.

```mermaid
sequenceDiagram
    participant W as Web
    participant P as Proxy
    participant A as Pulso
    participant B as Bus / vigía
    W->>P: GET /api/eventos/recientes?desde=0&espera=25
    P->>A: Añadir clave del servidor
    A->>B: Esperar novedades
    B-->>A: Eventos o timeout
    A-->>P: eventos + cursor
    P-->>W: JSON
    W->>W: Refrescar sin interrumpir formularios
    W->>P: Consultar desde el nuevo cursor
```

Ejemplo de cliente (dentro de una web con el proxy configurado):

```javascript
let cursor = 0;
async function consultarEventos() {
  const respuesta = await fetch(`/api/eventos/recientes?desde=${cursor}&espera=25`);
  if (!respuesta.ok) throw new Error(`HTTP ${respuesta.status}`);
  const datos = await respuesta.json();
  cursor = datos.cursor;
  return datos.eventos;
}
```

El cliente real en `web/src/live.js` añade cancelación, reconexión y manejo de errores. El backend también ofrece `GET /eventos` (SSE). Entre los eventos se encuentran `operacion`, `movimiento`, `saldos`, `conexion`, `decision`, `evaluacion`, `agente`, `auditoria`, `pacto`, `evento_economico`, `grupo` y `stack`.

### Errores

Ejemplo de formato de dominio:

```json
{"error":"insufficient_funds","mensaje":"No te alcanza el saldo para esta operación."}
```

| HTTP | Significado / acción |
|---|---|
| 400 | Solicitud inaplicable, modo incorrecto o rechazo de login; leer mensaje. |
| 401 | Clave inválida o cuenta no conectada; verificar configuración o sesión. |
| 403 | Herramienta no permitida, permiso insuficiente o escritura bloqueada por proxy. |
| 404 | Recurso inexistente o ruta exclusiva de simulación. |
| 409 | Conflicto de estado, invitación/login vencido o liquidación que no cuadra. |
| 413 / 415 | Archivo excesivo o formato no admitido. |
| 422 | Validación de datos, cotización vencida, fondos insuficientes, reglas inválidas u otros rechazos de Belo. |
| 502 / 503 | Proveedor, IA, Gmail, proxy o integración no disponibles; comprobar estado y usar carga manual si corresponde. |

FastAPI mantiene su estructura `detail` para los errores de validación estándar. Ver [catálogo de errores](api/docs/errores.md).

## 12. Configuración y despliegue

### Backend: variables principales

Las variables del proceso tienen prioridad sobre `.env`. Referencias: [`api/.env.example`](api/.env.example) y [`api/app/config.py`](api/app/config.py).

| Variable | Valor por defecto / descripción |
|---|---|
| `PULSO_MODO` | `simulado`; `real` conecta a dinero real. |
| `PULSO_BELO_MCP_URL` | `https://b2b.belo.app/mcp`. |
| `PULSO_URL_PUBLICA` | `http://localhost:8760`; base para enlaces y retorno. |
| `PULSO_URL_UI` | `http://localhost:5173`; retorno al frontend. |
| `PULSO_OAUTH_REDIRECT` | Vacío; permite configurar el retorno aceptado por Belo. |
| `PULSO_CLAVE_API` | Vacío; solo recomendable en local. |
| `PULSO_CORS_ORIGENES` | `*`; restringir a orígenes necesarios en despliegue. |
| `PULSO_DIR_DATOS` | `var`; persistencia fuera de git. |
| `PULSO_SCOPES` | Permisos MCP descritos en la sección 9. |
| `PULSO_MAX_DESVIO_PRECIO` | `0.02` (2 %). |
| `PULSO_INTERVALO_SONDEO_S` | `20` segundos. |
| `PULSO_SIMULADO_DEMORA_S` | `2.0` segundos. |
| `PULSO_ZONA_HORARIA` | `America/Bogota`. |
| `PULSO_SEMBRAR_DEMO` | `true`; solo para modo simulado. No reinicia datos existentes. |
| `PULSO_IA_PROVEEDOR` | `ninguna`, `api` o `cli`. |
| `PULSO_IA_MODELO` | `claude-opus-5-5` (configuración incluida; disponibilidad depende del proveedor). |
| `PULSO_IA_ESFUERZO` | `medium`. |
| `PULSO_IA_TIMEOUT_S` | `180` segundos. |
| `PULSO_GMAIL_CLIENTE` | Ruta privada al cliente OAuth web, si se usa Gmail. |
| `PULSO_GMAIL_CUENTA` | Cuenta Gmail autorizada. |
| `PULSO_RADAR_ACTIVO` | `true`; requiere token Gmail para escuchar automáticamente. |
| `PULSO_RADAR_INTERVALO_S` | `60` segundos. |
| `PULSO_RADAR_CONSULTA` | Filtro Gmail por asuntos de demo, parche, voto y privado. |
| `PULSO_RADAR_LECTOR` | `auto`, `ia` o `reglas`. |
| `PULSO_MCP_LECTURA_FUNCIONES_PROPIAS` | `false`; mantenerlo salvo justificación de conciliación por MCP. |
| `PULSO_NATILLERA_ENVIAR` | `true`; usar `false` en pruebas aisladas. |
| `PULSO_NATILLERA_USURA_EA` | `0.2834`; parámetro histórico incluido, no tasa validada en vivo. |
| `PULSO_NATILLERA_USURA_VIGENCIA` | `2026-11`; actualizar con la tasa aplicable. |
| `PULSO_NATILLERA_TARJETA_EA` | `0.2834`; referencia informativa. |
| `PULSO_NATILLERA_HORA_CICLO` | `02:00`. |
| `PULSO_NATILLERA_HORA_RESUMEN` | `07:00`. |

La configuración de IA con API puede necesitar `ANTHROPIC_API_KEY` o credenciales CLI compatibles. No comprometer credenciales en git.

### Frontend

| Variable | Función |
|---|---|
| `PULSO_API_URL` | URL del backend, local o HTTPS desplegada. |
| `PULSO_API_KEY` | Clave del backend; solo del lado del servidor. |
| `PORT` | Puerto local del servidor web. |
| `BELO_PUBLICO` | `1` habilita el modo público del servidor Node; requiere `BELO_ACCESO`. |
| `BELO_ACCESO` | Clave de acceso compartida al sitio; configurar antes de publicar información financiera. |
| `BELO_ESCRITURAS_REALES` | `1` habilita determinadas escrituras reales en el proxy; no recomendado para jurados. Por defecto, se bloquean, con excepciones del radar sin movimiento de dinero en Vercel. |

`web/.env` y `web/.env.local` son privados. `web/config.js` contiene configuración pública, no secretos. No usar prefijos públicos para credenciales.

### Opciones de despliegue

```mermaid
flowchart LR
    U["Navegador HTTPS"] --> V["Vercel / proxy o túnel del equipo"]
    V -->|API key privada| A["FastAPI · instancia dedicada"]
    A --> DB[("Datos persistentes privados")]
    A --> M["MCP Belo / simulador"]
    A -.-> G["Gmail e IA opcionales"]
```

- **Local:** Node.js en loopback y FastAPI en loopback, con simulación.
- **Servidor del equipo:** plantillas systemd y scripts de túnel en `api/ops/` y `web/ops/`. Las URL de túneles rápidos pueden cambiar.
- **Vercel:** `web/vercel.json`, `web/api/proxy.js` y `web/middleware.js`; ejecutar `npm run build` desde `web/`, configurar variables privadas del proyecto y desplegar con la CLI de Vercel si se dispone de permisos. Mantener autenticación y bloqueo de movimientos reales. El build solo no incluye un backend FastAPI.

La documentación de `web/README.md` describe una configuración Vercel real que no debe tomarse como garantía de que siga publicada o de que esté protegida. Para evaluación abierta, preferir una instancia simulada con datos sintéticos y acceso controlado a la API. No exponer el buzón ni la cuenta bancaria del equipo.

### PWA

El manifiesto y service worker permiten instalar Belo Life y cargar el cascarón de la app sin conexión. Las rutas `/api` no se guardan en la caché del service worker. No permite ejecutar operaciones financieras offline; se requiere conectividad. Las alertas son dentro de la app, no notificaciones push del sistema.

## 13. Seguridad y límites

| Implementado en el prototipo | Pendiente para producción |
|---|---|
| Pacto estructurado, cotización, aprobación y firma externa | Autorización granular por identidad y recurso, auditoría de seguridad independiente. |
| Proxy con clave de servidor, control de origen y rutas | Autenticación individual, rate limiting, controles de sesión y CSRF según arquitectura. |
| Modo simulado y guardas de escritura real | Entorno de pruebas oficial validado y estrategia de integración con Belo. |
| Tokens y datos fuera de git | Gestión de secretos, cifrado de datos en reposo, rotación, respaldos y recuperación. |
| Validación de datos y separación del texto de las órdenes | Pruebas adversariales más extensas, gestión de incidentes y revisión de privacidad. |
| Libro de solo agregar y auditoría funcional | Inmutabilidad verificable y conciliación robusta en un entorno concurrente. |
| Identificación de miembros y separación de notas privadas | Aislamiento multiusuario real, consentimiento verificable y derechos sobre datos. |

**Limitaciones concretas:**

- Una cuenta Belo por instancia. El prototipo no es un sistema multiusuario bancario.
- El simulador es local, no un sandbox oficial. Según la documentación del repositorio, el modo real usa dinero real. La mención de dinero de prueba en el kickoff no confirma un sandbox oficial disponible para esta implementación.
- El README anterior reporta verificación del flujo de inicio de OAuth y token inválido, pero deja por confirmar las respuestas de cotización `SELL` y el enlace de firma reales. Las pruebas ejecutadas aquí no verifican la integración remota.
- No hay pagos programados nativos en el MCP según las guías del equipo; los vencimientos y recordatorios se gestionan en Pulso. No hay webhooks; se utiliza sondeo.
- Los grupos y las metas no son productos de custodia, ni el ledger garantiza que el saldo real esté apartado.
- El pago comunitario de facturas se apoya en el registro y la financiación grupal; no se debitan simultáneamente cuentas familiares ni se paga directamente a Netflix u otros comercios.
- No se pagan tarjetas ni se ejecutan inversiones mediante el radar. Los rendimientos y proyecciones son estimados.
- Las notas de la natillera y los datos Gmail requieren tratamiento de información personal. No usar cuentas de terceros sin autorización.
- El diseño de proxy no reemplaza seguridad de producción; no publicar la API sin protección ni vincular una cuenta real a un sitio abierto.
- Los modelos de IA pueden interpretar mal documentos y textos. Revisar campos, moneda, importes y fechas; no asumir que una extracción equivale a un compromiso confirmado.
- Ante operaciones inciertas, consultar estado y movimientos; no reintentar de forma ciega.

### Publicación responsable

Antes de compartir el repositorio, verificar que no estén incluidos `.env`, `.env.local`, tokens, archivos OAuth de Google, datos de `var/`, documentos personales ni credenciales dentro de capturas o commits. Revisar también documentación y fixtures que contengan identificadores de cuentas del equipo; sustituirlos por ejemplos ficticios cuando no sean necesarios. El `.gitignore` reduce riesgo de archivos accidentales, pero no elimina secretos del historial.

## 14. Pruebas y recorrido para jurados

### Validación reproducida sobre el ZIP

| Suite | Comando | Resultado |
|---|---|---|
| Backend | `python -m pytest -q` en `api/` | **86 aprobadas**, modo simulado, IA deshabilitada en el fixture, sondeo de correo y envío real desactivados para la ejecución. |
| Frontend | `npm test` en `web/` (equivalente a `node --test tests/*.test.mjs`) | **106 aprobadas**, Node 22.16.0. |
| Total | Dos suites independientes | **192 pruebas aprobadas**, sin transacciones reales. |

Backend ejecutado con Python 3.13.5 en el entorno de revisión; Python 3.12 es el recomendado por la guía original. No se probaron credenciales ni conectividad externa de Belo, Gmail o Claude. Los logs históricos de `web/docs/evidence/` corresponden a versiones anteriores y muestran otros conteos. No se ejecutaron aquí las pruebas Playwright ni se comprobó un enlace de despliegue en vivo.

Las suites abarcan operaciones simuladas, restricciones del pacto, economía, captura, grupos, radar, Gmail mediante pruebas controladas, natillera, transporte HTTP, frontend, configuración, avisos, PWA y Vercel.

```powershell
# Backend (desde api/)
.\.venv\Scripts\python.exe -m pytest -q

# Frontend (desde web/)
npm.cmd test
npm.cmd run build
```

### Guion de demostración

| Paso | Mostrar | Resultado que debe verificarse |
|---|---|---|
| 1. Inicio | Modo simulado, saldo por moneda y disponibilidad. | Diferencia entre saldo y dinero libre. |
| 2. Mi agente | Ejecutar análisis en nivel `proponer`; abrir recomendación. | Razones, alternativas, monto y reglas visibles. |
| 3. Economía | Simular compra con horizonte definido. | Impacto proyectado, sin modificar saldos. |
| 4. Operación | Proponer transferencia ficticia, aprobar y firmar en el simulador. | Estados y resultado coherentes; rechazar no mueve dinero. |
| 5. Captura | Registrar texto o factura estructurada. | Hecho reconocido y, si corresponde, obligación registrada. |
| 6. Grupos | Crear la meta Netflix familiar por 60.000 COP y registrar aportes de 15.000 COP (ver 7.3). | Custodia explícita, aportes confirmados, faltantes y progreso contable; sin pago real al proveedor. |
| 7. Radar | Importar un recibo sintético mediante `/stack/recibos/importar`. | Suscripción, próximo cobro, obligación y alertas. |
| 8. Parche | Sembrar «Los Amigos», revisar resumen, libro y preliquidación. | Trazabilidad, señales y control de decisiones del tesorero. |

Para un pitch de tres minutos, priorizar pasos 1–4, mostrar brevemente radar y parches como diferenciadores y cerrar con el principio «la IA interpreta, las reglas deciden, Belo firma». El resto puede demostrarse durante la revisión técnica.

### Demo de radar y natillera sin servicios externos

1. Generar recibos sintéticos como en la sección 8.
2. Importar el contenido de un archivo `.eml` con `POST /stack/recibos/importar`, cuerpo `{"eml":"contenido completo del correo"}`. Consultar `GET /stack/resumen`.
3. Ejecutar `POST /natilleras/demo/sembrar`, consultar la lista `/natilleras` y obtener el identificador de «Los Amigos».
4. Consultar `/natilleras/{gid}/libro` y `/natilleras/{gid}/preliquidacion`. Para ejecutar el ciclo sin correo real, mantener `PULSO_NATILLERA_ENVIAR=false` y llamar `/natilleras/{gid}/ciclo?enviar=false`.

Los endpoints de demo que **envían** correos requieren Gmail autorizado; no son necesarios para la revisión local. Las proyecciones de la demo dependen de la fecha y el estado persistido.

### Diagnóstico rápido

| Problema | Solución |
|---|---|
| `fatal: not a git repository` | Entrar primero en la carpeta clonada `projectwin`. |
| No carga la web | Verificar Node 20+, terminal abierta y puerto 5173. |
| `401 clave_invalida` | Hacer coincidir `PULSO_CLAVE_API` y `PULSO_API_KEY`. |
| Error de túnel / 530 | Usar URL vigente o levantar la instancia local. |
| API real / `solo_lectura` | Cambiar a instancia simulada para evaluar escrituras. |
| `ia_no_configurada` | Enviar datos estructurados o habilitar IA de forma autorizada. |
| Estado de operación incierto | Consultar la operación y movimientos antes de hacer otra. |
| Datos de demo ya modificados | Usar otro `PULSO_DIR_DATOS`; no borrar la base de trabajo del equipo. |

## 15. Estructura y documentación

```text
projectwin/
├── README.md
├── api/
│   ├── .env.example
│   ├── requirements.txt
│   ├── app/
│   │   ├── main.py          # FastAPI, ciclo de arranque y rutas base
│   │   ├── config.py        # Configuración PULSO_*
│   │   ├── belo.py          # Adaptador MCP y normalización
│   │   ├── oauth.py         # Autorización Belo
│   │   ├── simulado.py      # Adaptador de demostración
│   │   ├── pacto.py         # Restricciones deterministas
│   │   ├── operaciones.py   # Cotización, estados, aprobación y firma
│   │   ├── agente.py        # Reglas, decisiones y recomendaciones
│   │   ├── economia.py      # Gemelo, obligaciones, ingresos y metas
│   │   ├── tasas.py         # Tasas y fuentes
│   │   ├── captura.py       # Interpretación, productos e inflación
│   │   ├── grupos.py        # Ahorro colectivo
│   │   ├── ia.py            # Abstracción de proveedores IA
│   │   ├── almacen.py       # Documentos sobre SQLite
│   │   ├── estado.py        # Estado compartido y auditoría
│   │   ├── eventos.py       # Bus y vigía
│   │   ├── formato.py       # Montos y fechas
│   │   ├── demo.py          # Datos iniciales simulados
│   │   ├── stack/           # Radar, lector Gmail, catálogo y generador
│   │   └── natillera/       # Motor, correo, servicio, ciclo y rutas
│   ├── docs/
│   ├── tests/
│   └── ops/
└── web/
    ├── index.html           # Entrada PWA
    ├── belo-life-demo.html  # Demo visual autónoma
    ├── config.js
    ├── package.json
    ├── manifest.webmanifest
    ├── sw.js
    ├── middleware.js        # Acceso en Vercel
    ├── vercel.json
    ├── api/proxy.js         # Proxy serverless
    ├── scripts/             # Servidor, configuración y build
    ├── src/
    │   ├── app.js           # Aplicación y coordinación de vistas
    │   ├── api.js           # Cliente HTTP y guardas
    │   ├── live.js          # Eventos con espera larga
    │   ├── domain.js        # Reglas y utilidades de interfaz
    │   ├── pages/           # Vistas
    │   ├── pulso*.js        # Flujos y diálogos API
    │   ├── stack.js         # Radar
    │   ├── natillera.js     # Parches
    │   ├── notifications.js # Avisos internos
    │   └── styles.css
    ├── assets/
    ├── docs/
    ├── ops/
    └── tests/
```

### Documentación ampliada

| Documento | Para qué sirve |
|---|---|
| [API: guía de inicio](api/README.md) | Introducción al backend y comandos originales. |
| [Arquitectura](api/docs/arquitectura.md) | Principios y persistencia. |
| [Conexión](api/docs/conexion.md) | Integración de otro servicio con la API. |
| [Operaciones y pacto](api/docs/operaciones-y-pacto.md) | OAuth y flujo de aprobación. |
| [Agente](api/docs/agente.md) | Reglas, autonomía, decisiones y permisos. |
| [Gemelo económico](api/docs/gemelo.md) | Fórmulas y contratos de economía. |
| [Captura e inflación](api/docs/captura-consumo.md) | Formatos, interpretación e índice. |
| [Grupos](api/docs/grupos.md) | Custodio, aportes, retiros y reglas. |
| [Natillera](api/docs/natillera.md) | Modelo de parche y trazabilidad de requerimientos. |
| [Radar del stack](api/docs/stack.md) | Recibos sintéticos, Gmail y suscripciones. |
| [IA](api/docs/ia.md) | Configuración y privacidad. |
| [Errores](api/docs/errores.md) | Códigos y acciones sugeridas. |
| [Trazabilidad](api/docs/trazabilidad.md) | 45 APIs del requerimiento original. |
| [Demo backend](api/docs/demo.md) | Guion de demostración. |
| [Frontend](web/README.md) | Inicio, PWA, avisos y despliegue. |
| [Contrato de frontend](web/docs/API_CONTRACT.md) | Integración histórica y contratos de referencia. |
| [Demo jurados](web/docs/DEMO_JURADOS.md) | Recorrido funcional y precauciones. |
| [QA](web/docs/QA.md) | Verificaciones documentadas por el equipo. |

Algunas guías conservan configuración, conteos y rutas de versiones anteriores. Si existe discrepancia, priorizar el código de la rama evaluada y el Swagger generado en ejecución.

## 16. Próximos pasos

Propuesta de evolución (no funcionalidades ya entregadas):

1. Validar respuestas y firma reales del MCP con autorización y entorno adecuado.
2. Separar usuarios y cuentas mediante autenticación individual y autorización por recurso.
3. Robustecer idempotencia, concurrencia, límites, observabilidad y conciliación.
4. Ampliar pruebas con casos adversariales, más idiomas, proveedores y documentos.
5. Auditar privacidad, custodia, consentimiento y requisitos regulatorios antes de operar comercialmente.
6. Regenerar y versionar el OpenAPI en cada cambio de rutas.
7. Publicar una demo simulada estable, con datos reiniciables y sin secretos.
8. Vincular suscripciones y facturas a grupos, generar metas recurrentes, emitir avisos individuales y habilitar pagos a comercios con confirmación e integración autorizada, cuando exista soporte del proveedor.

### Proyecto y atribución

Prototipo presentado en el contexto de la Hackathon 30X × Makers Fellowship, reto de banca agéntica de Belo. Los nombres de Belo y proveedores identifican integraciones o escenarios de uso; no implican certificación, afiliación comercial ni aprobación del prototipo.

El ZIP revisado no incluye una licencia `LICENSE` ni identifica formalmente a todos los integrantes. No se presume una licencia de código abierto; el equipo debe definirla antes de otorgar derechos de reutilización. No se han inventado nombres, enlaces de pitch ni de demo.

---

**Belo Life · Pulso — entender el dinero antes de moverlo.**
