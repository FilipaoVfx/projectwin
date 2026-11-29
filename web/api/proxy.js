/** Puente de Belo Life en Vercel: la versión en función del proxy de scripts/server.mjs.
 * - La clave de la API (PULSO_API_KEY) vive solo aquí, en el servidor; el navegador nunca la ve.
 * - Solo pasan las rutas conocidas de Pulso; nunca se siguen redirecciones (no se reenvía la clave a otro sitio).
 * - Con la API en modo real se bloquean las escrituras, salvo las del radar que no mueven dinero.
 * - Defensa en profundidad: exige la cookie de acceso (la pone middleware.js) y que la llamada venga del mismo sitio.
 * Variables: PULSO_API_URL (https), PULSO_API_KEY, BELO_ACCESO (opcional), BELO_ESCRITURAS_REALES=1 (opcional). */
const PERMITIDAS = /^\/(?:salud|perfil|cuenta|economia|agente|grupos|consumo|captura|operaciones|simulado|stack|natilleras|eventos\/recientes|auth\/estado|belo\/herramientas|belo\/consultar)(?:\/|$)/;
const SIN_DINERO = /^\/(stack\/(lector\/(revisar|reconstruir)|suscripciones\/[^/]+\/decision)|agente\/(analisis|pulso|pulso\/feedback))$/;
const METODOS = ['GET', 'HEAD', 'POST', 'PUT', 'PATCH', 'DELETE'];
const MAX_CUERPO = 4 * 1024 * 1024; // límite de Vercel para el cuerpo de una solicitud

const json = (status, valor) => new Response(JSON.stringify(valor), { status, headers: { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store' } });

async function huella(valor) {
  const h = await crypto.subtle.digest('SHA-256', new TextEncoder().encode('belo-life:' + valor));
  return [...new Uint8Array(h)].map((b) => b.toString(16).padStart(2, '0')).join('');
}

function base(valor) {
  const u = new URL(valor);
  const local = u.protocol === 'http:' && ['localhost', '127.0.0.1', '[::1]'].includes(u.hostname);
  if (u.username || u.password || u.search || u.hash || !(u.protocol === 'https:' || local)) throw new Error('PULSO_API_URL debe ser HTTPS y sin credenciales.');
  return u.href.replace(/\/$/, '');
}

export async function manejar(request, env = process.env, transporte = fetch) {
  const url = new URL(request.url);
  const metodo = request.method.toUpperCase();
  if (!METODOS.includes(metodo)) return json(405, { error: 'metodo_no_permitido', mensaje: 'Método no permitido.' });
  if (!env.PULSO_API_URL || !env.PULSO_API_KEY) return json(503, { error: 'sin_configurar', mensaje: 'Falta configurar PULSO_API_URL y PULSO_API_KEY en Vercel.' });
  if (env.BELO_ACCESO) {
    const cookie = /(?:^|;\s*)belo_acceso=([a-f0-9]{64})/.exec(request.headers.get('cookie') || '');
    if (!cookie || cookie[1] !== (await huella(env.BELO_ACCESO))) return json(401, { error: 'sin_acceso', mensaje: 'Ingresa la clave de acceso del sitio.' });
  }
  const origen = request.headers.get('origin');
  if ((origen && origen !== url.origin) || request.headers.get('sec-fetch-site') === 'cross-site') return json(403, { error: 'origen_no_permitido', mensaje: 'Usa la interfaz de Belo Life.' });
  // La ruta llega por la reescritura de vercel.json (/api/:ruta* → /api/proxy?__ruta=…); el resto de la consulta se conserva.
  const ruta = '/' + (url.searchParams.get('__ruta') || '').replace(/^\/+/, '');
  url.searchParams.delete('__ruta');
  if (/[\\\u0000-\u001f]|\/\.\.?(\/|$)/.test(ruta) || !PERMITIDAS.test(ruta)) return json(404, { error: 'ruta_no_permitida', mensaje: 'Esta ruta no está expuesta por el puente.' });
  const destino = base(env.PULSO_API_URL);
  const cabeceras = { Accept: 'application/json', 'X-Pulso-Clave': env.PULSO_API_KEY };
  for (const k of ['content-type', 'idempotency-key']) if (request.headers.get(k)) cabeceras[k] = request.headers.get(k);
  const espera = ruta.startsWith('/eventos/recientes') ? 40000 : ruta.startsWith('/captura/') || ruta === '/agente/conversar' || ruta === '/agente/analisis' ? 280000 : 30000;
  try {
    let cuerpo;
    if (!['GET', 'HEAD'].includes(metodo)) {
      cuerpo = await request.arrayBuffer();
      if (cuerpo.byteLength > MAX_CUERPO) return json(413, { error: 'archivo_grande', mensaje: 'El archivo supera 4 MB.' });
      const escribe = !ruta.startsWith('/belo/consultar/') && !SIN_DINERO.test(ruta);
      if (escribe) {
        const salud = await transporte(destino + '/salud', { headers: cabeceras, redirect: 'manual', signal: AbortSignal.timeout(15000) });
        if (salud.status >= 300 && salud.status < 400) return json(502, { error: 'redireccion_bloqueada', mensaje: 'La API devolvió una redirección. Revisa PULSO_API_URL.' });
        const s = await salud.json().catch(() => null);
        const real = s?.modo === 'real' && env.BELO_ESCRITURAS_REALES === '1';
        if (s?.modo !== 'simulado' && !real) return json(403, { error: 'solo_lectura', mensaje: 'El puente bloquea escrituras en modo real o desconocido.' });
      }
    }
    const r = await transporte(destino + ruta + url.search, { method: metodo, headers: cabeceras, body: cuerpo, redirect: 'manual', signal: AbortSignal.timeout(espera) });
    if (r.status >= 300 && r.status < 400) return json(502, { error: 'redireccion_bloqueada', mensaje: 'Se bloqueó una redirección de la API para no reenviar la clave.' });
    return new Response(metodo === 'HEAD' ? null : await r.arrayBuffer(), { status: r.status, headers: { 'Content-Type': r.headers.get('content-type') || 'application/json', 'Cache-Control': 'no-store' } });
  } catch {
    return json(502, { error: 'proxy_sin_respuesta', mensaje: 'No se pudo consultar la API. No repitas movimientos con resultado incierto.' });
  }
}

const h = (req) => manejar(req);
export { h as GET, h as HEAD, h as POST, h as PUT, h as PATCH, h as DELETE };
