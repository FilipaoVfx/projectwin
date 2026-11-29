/** Clave de acceso al sitio en Vercel (Routing Middleware), igual que en scripts/server.mjs:
 * se entra con /?acceso=CLAVE (queda una cookie HttpOnly por 7 días) o con el formulario. Sin BELO_ACCESO, el sitio es abierto.
 * Los archivos de la PWA (íconos, manifiesto, service worker) no la piden: no tienen datos. */
export const config = { matcher: ['/((?!assets/|manifest\\.webmanifest|sw\\.js|offline\\.html|version\\.json).*)'] };

const SEGUIR = () => new Response(null, { headers: { 'x-middleware-next': '1' } });

async function huella(valor) {
  const h = await crypto.subtle.digest('SHA-256', new TextEncoder().encode('belo-life:' + valor));
  return [...new Uint8Array(h)].map((b) => b.toString(16).padStart(2, '0')).join('');
}

function pagina(error) {
  return new Response(`<!doctype html><html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="theme-color" content="#151515"><title>Belo Life | Acceso</title><link rel="icon" href="/assets/favicon.svg"><style>:root{color-scheme:dark}body{margin:0;min-height:100vh;display:grid;place-items:center;background:#151515;color:#f4f4f4;font:16px/1.5 system-ui,sans-serif;padding:16px}form{width:100%;max-width:340px;display:grid;gap:12px}img{width:56px;height:56px}h1{font-size:1.4rem;margin:0}input,button{font:inherit;padding:12px 14px;border-radius:12px;border:1px solid #444;background:#222;color:inherit}button{background:#1cf0ac;color:#151515;border:0;font-weight:600;cursor:pointer}p{margin:0;color:#aaa;font-size:.9rem}.e{color:#ff8a80}</style></head><body><form method="post" action="/acceso"><img src="/assets/favicon.svg" alt=""><h1>Belo Life</h1><p>Prototipo del equipo para el Hackathon 30X. Ingresa la clave de acceso.</p>${error ? '<p class="e">Clave incorrecta.</p>' : ''}<input name="clave" type="password" autocomplete="current-password" required autofocus aria-label="Clave de acceso"><button>Entrar</button></form></body></html>`,
    { status: error ? 401 : 200, headers: { 'Content-Type': 'text/html; charset=utf-8', 'Cache-Control': 'no-store' } });
}

export default async function middleware(request) {
  const clave = process.env.BELO_ACCESO;
  if (!clave) return SEGUIR();
  const url = new URL(request.url);
  const esperada = await huella(clave);
  const galleta = `belo_acceso=${esperada}; Path=/; HttpOnly; Secure; SameSite=Lax; Max-Age=604800`;
  const entrar = (destino) => new Response(null, { status: 303, headers: { Location: destino, 'Set-Cookie': galleta, 'Cache-Control': 'no-store' } });
  if (url.searchParams.has('acceso')) {
    const ok = (await huella(url.searchParams.get('acceso') || '')) === esperada;
    url.searchParams.delete('acceso');
    return ok ? entrar(url.pathname + url.search) : pagina(true);
  }
  if (url.pathname === '/acceso' && request.method === 'POST') {
    const origen = request.headers.get('origin');
    if (origen && origen !== url.origin) return new Response('Origen no permitido', { status: 403 });
    const datos = await request.formData().catch(() => null);
    return (await huella(String(datos?.get('clave') || ''))) === esperada ? entrar('/') : pagina(true);
  }
  const cookie = /(?:^|;\s*)belo_acceso=([a-f0-9]{64})/.exec(request.headers.get('cookie') || '');
  if (cookie && cookie[1] === esperada) return SEGUIR();
  if (url.pathname.startsWith('/api/')) return new Response(JSON.stringify({ error: 'sin_acceso', mensaje: 'Ingresa la clave de acceso del sitio.' }), { status: 401, headers: { 'Content-Type': 'application/json' } });
  return pagina(false);
}
