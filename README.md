# projectwin

Hackathon 30X · Reto Belo · **Banca agéntica**.

**Pulso** (nombre de trabajo) es un equipo de agentes que cuida, mueve y hace crecer tu plata en Belo, dentro de un pacto de reglas que la IA no puede romper. La IA interpreta y explica, las reglas deciden, tú das el OK y Belo pone la última firma.

| Carpeta | Qué hay |
|---|---|
| [`api/`](api/README.md) | API intermedia (FastAPI): login con Belo y su MCP, aprobación de cada operación, pacto, **agente económico**, **gemelo digital**, **captura inteligente e inflación personal**, **ahorro grupal** y eventos en vivo |

La especificación de las 45 APIs del equipo y dónde quedó cada una está en [`api/docs/trazabilidad.md`](api/docs/trazabilidad.md).

Este repo no guarda datos reales de cuentas: tokens, operaciones, facturas y configuración local viven en `api/var/`, fuera de git.
