# Conexion a Pulso desplegado

Base solicitada: ZIP frontend API v2 y PDF privado "Pulso API - Como conectarse" del 28-nov-2026. No se modifica el backend.

Objetivo: abrir la interfaz existente contra la instancia simulada desplegada; mantener permisos, revision de sospechas y bloqueo de escrituras reales.

Diseno elegido: conservar JavaScript sin dependencias. Configuracion publica con URL HTTPS simulada; iniciador Node con puente de mismo origen /api y clave en .env.local no servido ni compilado. Hosting estatico mantiene conexion directa con clave introducida en memoria. No copiar claves del PDF a codigo, tests, docs o distribucion.

Otras opciones: solo cambiar URL (no cubre espera de eventos ni CORS/clave); incrustar VITE_PULSO_CLAVE (expondria la clave en archivos publicos). La eleccion anterior preserva el contrato sin esas limitaciones.

Eventos: GET /eventos/recientes?desde=cursor&espera=25; timeout superior a 25 s, un solo ciclo, cancelacion al cambiar conexion, retroceso ante fallos y pausa en pestanas ocultas. Sin SSE. No reemplazar formularios ni dialogos mientras se editan; refrescar cuando sea seguro.

Transporte: mostrar errores {error,mensaje}, 401, 409, 503 y 530; no repetir escrituras. Enlaces de aprobacion solo HTTP(S) esperado, no dar estado completado por abrir enlace. Firma directa del simulador existente permanece.

Limites: una cuenta/custodio; no habilitar nuevas operaciones reales; no cambios esteticos ni de producto. Tareas externas solo lecturas GET/OPTIONS en instancia simulada. Si la red del entorno impide validar el servicio, decirlo; cubrir contrato con servidor controlado local, sin afirmar prueba remota.
