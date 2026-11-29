# Integracion del frontend con Pulso 0.2.0

Solicitud aprobada: conservar la web tipo Belo y sus autorizaciones; consumir las APIs reales del ZIP actualizado del companero. No modificar el backend ni habilitar dinero real.

## Enfoque
Conservar el simulador local y agregar un adaptador de contratos separado (`src/pulso.js`). La alternativa de reemplazar toda la UI duplicaria trabajo y la de alterar el backend romperia el alcance asignado al companero. Las vistas comparten modelos de presentacion, pero las capacidades y las leyendas reflejan la fuente.

## Reglas
- Modo API por defecto para esta entrega; el modo demo sigue disponible de forma explicita.
- Ningun fallo de API activa datos falsos. Secretos solo en memoria.
- Solo escrituras contra /salud modo=simulado; el servidor real es solo lectura.
- Nivel proponer/sugerir. Nunca solicitar autonomo ni aceptar recomendaciones sin confirmacion humana.
- Dinero decimal como texto. Moneda original en grupos, metas, obligaciones y cotizaciones.
- Perfil /perfil; saldo total separado del efectivo en COP.
- Custodia grupal = cuenta del custodio. Apartado, por_verificar y completado nunca se confunden.
- Una sola cuenta API. No anunciar multiusuario seguro ni autenticar por un selector local.
- Permisos muestran los campos realmente soportados; no inventar un limite diario del backend.
- Texto se interpreta con aplicar=false; facturas requieren consentimiento antes de guardar porque esa API persiste al procesar.
- Datos de precios se muestran segun los periodos/cobertura del backend; no fabricar cantidades de cesta ni IPC.

## Verificacion
Pruebas unitarias de contratos con respuestas del backend, pruebas HTTP en simulador aislado y pruebas de navegador movil/escritorio; no probar MCP real, OAuth real ni IA externa.
