# Demostracion con el backend actualizado (solo simulacion)

## Preparacion

Iniciar el backend actualizado con `PULSO_MODO=simulado` y el frontend 2.0. En Mas > Conexion y demo, escoger API de mi equipo y la URL/clave correspondientes. Verificar el rotulo API simulada y el perfil del servidor. La opcion de sembrar datos NO borra ni reinicia una base existente.

Para una demostracion nueva, utilizar una carpeta de datos separada configurada por el responsable del backend. No borrar su carpeta habitual. Con IA desactivada, usar texto o comprobante manual; no prometer lectura de fotos.

## Recorrido principal

**Inicio:** mostrar el saldo de la moneda seleccionada y aclarar que la disponibilidad economica consolidada incluye varias monedas y compromisos. No confundir ambos importes.

**Mi agente:** activar Proponer si estuviera pausado, pulsar analizar y abrir una recomendacion. Explicar las razones y el cambio que solicita. Cerrar o rechazar no ejecuta nada. Si es ahorro contable, revisar disponibilidad de esa misma moneda; el agente no convierte dinero silenciosamente para financiarlo.

**Ahorro grupal:** crear un grupo de prueba en USDT con una meta sencilla, con el Belotag del perfil como custodio. Proponer un aporte pequeno, mostrar que el total no cambia hasta consentir y registrar. Identificarlo como apartado contable, no dinero bloqueado en Belo. Invitar un integrante genera un token; no representa una nueva sesion bancaria.

**Transferencia controlada:** proponer un monto pequeno a un contacto del simulador. Mostrar cotizacion, plazo y consentimiento. Confirmar despues en el simulador y esperar el resultado. Si el destinatario no es habitual, mostrar la revision adicional y rechazar: nada debe moverse.

**Acontecimiento:** cargar texto o registrar un evento. Revisarlo antes de convertirlo en compromiso. La simulacion de una compra no realiza pagos.

## Detalles que no se deben exagerar

- La cuenta conectada es una sola; los otros integrantes son registros del backend.
- El custodio conserva el dinero, no existe una cuenta conjunta creada por este frontend.
- La foto requiere IA configurada; el modo sin proveedor responde con un error visible.
- Las cotizaciones del simulador vencen pronto; no dejar la aprobacion abierta durante una explicacion larga. Rechazar y crear otra si vence.
- Los aportes no se suman dos veces: un apartado del custodio no se vuelve a registrar como transferencia.
- Si una solicitud pierde su respuesta, revisar actividad y libros mediante Resolver verificacion, no repetir a ciegas.

## Demo local alternativa

`belo-life-demo.html` funciona sin servidor y conserva cuatro personas ficticias. Esta variante muestra Demo local y se reinicia desde su configuracion. No usar sus capturas como prueba de autenticacion multiusuario del backend. El recorrido con API es el que demuestra la integracion nueva.
