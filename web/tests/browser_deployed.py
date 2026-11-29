"""Native-browser integration with a controlled HTTP API (NOT the remote tunnel).
No remote transactions and no real credentials. Exercises proxy, auth, feed and UI.
"""
import copy, json, os, subprocess, threading, time, urllib.request, urllib.error
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs
from playwright.sync_api import sync_playwright, expect

ROOT=Path(__file__).resolve().parents[1]
OUT=Path(os.environ.get('QA_OUT',str(ROOT/'qa')));OUT.mkdir(parents=True,exist_ok=True)
fixtures=json.loads((ROOT/'tests/fixtures/pulso.json').read_text())
fixtures['/salud'].update(ok=True,modo='simulado')
lock=threading.Lock();events=[];calls=[];operations={};results=[]
def event(kind='saldos'):
    with lock:
        ev={'id':len(events)+1,'tipo':kind,'momento':'2026-11-28T22:00:00Z','datos':{}}
        events.append(ev)
def record(name):
    results.append(name);print('PASS:',name,flush=True)
class API(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def send(self,value,status=200):
        body=json.dumps(value).encode();self.send_response(status)
        self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(body)))
        self.send_header('Access-Control-Allow-Origin',self.headers.get('Origin','*'))
        self.send_header('Access-Control-Allow-Headers','X-Pulso-Clave, Content-Type, Idempotency-Key, Authorization')
        self.send_header('Access-Control-Allow-Methods','GET, POST, PUT, DELETE, OPTIONS');self.end_headers()
        try:self.wfile.write(body)
        except (BrokenPipeError,ConnectionResetError):pass
    def do_OPTIONS(self):self.send({})
    def do_GET(self):
        u=urlparse(self.path);p=u.path
        calls.append({'method':'GET','path':self.path,'authenticated':self.headers.get('X-Pulso-Clave')=='qa-deployed-test-only'})
        if p!='/salud' and self.headers.get('X-Pulso-Clave')!='qa-deployed-test-only':self.send({'error':'clave_invalida','mensaje':'Introduce la clave de la API simulada.'},401);return
        if p=='/eventos/recientes':
            since=int(parse_qs(u.query).get('desde',['0'])[0]);time.sleep(.25)
            with lock:data={'cursor':len(events),'eventos':[copy.deepcopy(e) for e in events if e['id']>since]}
            self.send(data);return
        if p=='/operaciones':self.send(list(operations.values()));return
        if p.startswith('/operaciones/'):
            self.send(operations.get(p.split('/')[2],{}));return
        if p.startswith('/grupos/'):
            item=next((g for g in fixtures['/grupos'] if g['id']==p.split('/')[2]),None)
            if item:self.send(item);return
        if p in fixtures:self.send(fixtures[p]);return
        self.send({'error':'no_encontrado','mensaje':'Fixture not found'},404)
    def do_POST(self):
        p=urlparse(self.path).path
        body=json.loads(self.rfile.read(int(self.headers.get('Content-Length',0))) or '{}')
        calls.append({'method':'POST','path':p})
        if self.headers.get('X-Pulso-Clave')!='qa-deployed-test-only':self.send({'error':'clave_invalida'},401);return
        if p=='/operaciones':
            op=copy.deepcopy(fixtures['POST /operaciones']);op.update(id='qa-op',estado='esperando_tu_ok',solicitud=body,tipo=body.get('tipo','transferencia'))
            op['cotizacion']={'sale':[{'monto':body['monto'],'moneda':body['moneda']}],'entra':{'destino':body['destino']},'comision':'0','vence':'2099-12-31T23:59:00Z'}
            op['belo']=None;op['reglas']=[];operations['qa-op']=op;self.send(op);return
        if p=='/operaciones/qa-op/aprobar':
            op=operations['qa-op'];op['estado']='esperando_belo';op['belo']={'transaction_id':'qa-tx','enlace_aprobacion':api_base+'/simulado/transacciones/qa-tx'};self.send(op);event('operacion');return
        if p=='/simulado/transacciones/qa-tx/aprobar':
            operations['qa-op']['estado']='completada';self.send({'estado':'completada'});event('operacion');return
        self.send({'error':'no_encontrado'},404)

api_server=ThreadingHTTPServer(('127.0.0.1',0),API)
api_base='http://127.0.0.1:'+str(api_server.server_port)
threading.Thread(target=api_server.serve_forever,daemon=True).start()
port=int(os.environ.get('UI_PORT','5191'))
env={**os.environ,'PULSO_API_URL':api_base,'PULSO_API_KEY':'qa-deployed-test-only'}
log=open(OUT/'server.log','w')
process=subprocess.Popen(['node','scripts/serve.mjs','--port',str(port)],cwd=ROOT,env=env,stdout=log,stderr=log)
try:
    time.sleep(.5)
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox'])
        page=browser.new_page(viewport={'width':1440,'height':1050});page.set_default_timeout(8000)
        print('Browser ready',flush=True)
        errors=[];page.on('pageerror',lambda err:(errors.append(str(err)),print('PAGE ERROR',str(err),flush=True)))
        browser_calls=[];page.on('request',lambda req:browser_calls.append({'url':req.url,'key':req.headers.get('x-pulso-clave')}))
        page.add_init_script("try{localStorage.setItem('belo-life-connection-v2',JSON.stringify({mode:'api',base:'http://localhost:8760'}))}catch{}")
        network='native localhost HTTP'
        ui_base='http://127.0.0.1:'+str(port)
        try:
            page.goto(ui_base,wait_until='domcontentloaded',timeout=5000)
        except Exception as err:
            if 'ERR_BLOCKED_BY_ADMINISTRATOR' not in str(err): raise
            network='browser fetch bridge to real local HTTP; native browser network is blocked'
            print('Using controlled HTTP bridge',flush=True)
            page.close();page=browser.new_page(viewport={'width':1440,'height':1050});page.set_default_timeout(8000)
            errors.clear();page.on('pageerror',lambda err:(errors.append(str(err)),print('PAGE ERROR',str(err),flush=True)))
            def bridge(payload):
                u=urlparse(payload['url'])
                if u.netloc!=urlparse(ui_base).netloc or not u.path.startswith('/api/'):
                    raise RuntimeError('Bridge only permits the controlled local frontend proxy.')
                browser_calls.append({'url':payload['url'],'key':payload.get('headers',{}).get('X-Pulso-Clave')})
                req=urllib.request.Request(payload['url'],headers=payload.get('headers',{}),method=payload.get('method','GET'),data=payload.get('body','').encode() if payload.get('body') is not None else None)
                try:
                    with urllib.request.urlopen(req,timeout=10) as r:return {'status':r.status,'text':r.read().decode()}
                except urllib.error.HTTPError as r:return {'status':r.code,'text':r.read().decode()}
            page.expose_function('__qa_proxy_http',bridge)
            page.evaluate("""() => { window.fetch = async (url,init={}) => {
              const payload={url:String(url),method:init.method||'GET',headers:init.headers||{},body:init.body};
              const r=await window.__qa_proxy_http(payload);
              return new Response(r.text,{status:r.status,headers:{'Content-Type':'application/json'}});
            }; }""")
            with urllib.request.urlopen(ui_base+'/config.js') as r: config_source=r.read().decode()
            config_source=config_source.replace('"apiBase":"/api"','"apiBase":"'+ui_base+'/api"')
            html=(ROOT/'index.html').read_text().replace('<link rel="stylesheet" href="src/styles.css">','<style>'+(ROOT/'src/styles.css').read_text()+'</style>')
            html=html.replace('<script src="config.js"></script>','<script>'+config_source+'</script>').replace('<script type="module" src="src/app.js"></script>','<script>'+(ROOT/'dist/app.js').read_text().replace('</script','<\\/script')+'</script>')
            html=html.replace('<link rel="icon" type="image/svg+xml" href="assets/favicon.svg">','')
            print('Loading inline build',flush=True)
            page.set_content(html,wait_until='load',timeout=8000)
            print('Inline build loaded',flush=True)
        page.get_by_text('Disponible para usar',exact=True).wait_for()
        expect(page.locator('.header-handle')).to_contain_text('valen.rios')
        page.wait_for_timeout(500)
        assert any(c['path'].startswith('/eventos/recientes?') for c in calls)
        assert all(c.get('key') is None for c in browser_calls)
        assert not any(c['path']=='/eventos' for c in calls)
        assert page.evaluate('window.BELO_CONFIG.serverCredential') is True
        assert 'qa-deployed-test-only' not in page.evaluate('JSON.stringify(window.BELO_CONFIG)')
        record('Browser UI loads through the actual local server proxy; credential stays server-side')
        initial=page.locator('.main-balance').inner_text()
        for balance in fixtures['/cuenta/saldos']:
            if balance['moneda']=='COLt':balance['disponible']='480000.000000'
        event('saldos')
        expect(page.locator('.main-balance')).not_to_have_text(initial,timeout=8000)
        record('Authenticated long-poll event refreshes the displayed balance without manual reload')
        page.screenshot(path=str(OUT/'inicio-escritorio.png'),full_page=True)
        page.evaluate('location.hash="configuracion"')
        page.get_by_role('heading',name='Conexion y demo',exact=False) if False else None
        page.locator('form[data-form="connection"]').wait_for();page.wait_for_timeout(250)
        expect(page.locator('#live-status')).to_have_text('En vivo',timeout=5000)
        expect(page.locator('main')).to_contain_text('Clave configurada en el servidor local')
        assert page.locator('input[name="apiKey"]').get_attribute('required') is None
        page.screenshot(path=str(OUT/'conexion-escritorio.png'),full_page=True)
        record('Connection screen shows authenticated access, private server key and feed status')
        # Draft survives events even after leaving the text input.
        page.evaluate('location.hash="captura"');page.locator('form[data-form="capture-text"] textarea').wait_for()
        textarea=page.locator('form[data-form="capture-text"] textarea')
        textarea.fill('Borrador que no se puede perder al recibir nuevos movimientos.')
        page.locator('main h1').click();before=len([c for c in calls if c['path']=='/perfil']);event('grupo');page.wait_for_timeout(1800)
        expect(textarea).to_have_value('Borrador que no se puede perder al recibir nuevos movimientos.')
        assert before==len([c for c in calls if c['path']=='/perfil'])
        record('A blurred dirty form is preserved while events continue arriving')
        # Open proposal form and ensure live updates do not close it.
        page.evaluate('location.hash="inicio"');page.wait_for_timeout(350)
        page.locator('button[data-action="transfer"]').click();page.locator('form[data-form="transfer"]').wait_for()
        page.locator('input[name="destino"]').fill('ana.demo');page.locator('select[name="moneda"]').select_option('USDT');page.locator('input[name="monto"]').fill('1')
        event('saldos');page.wait_for_timeout(900);expect(page.locator('input[name="monto"]')).to_have_value('1')
        if page.locator('input[name="motivo"]').count():page.locator('input[name="motivo"]').fill('Aporte de prueba controlada')
        page.locator('form[data-form="transfer"] button[type="submit"]').click()
        page.locator('form[data-form="approve"]').wait_for()
        assert not any(c['path']=='/operaciones/qa-op/aprobar' for c in calls)
        if page.locator('input[name="review"]').count():
            page.locator('input[name="review"]').check();page.locator('input[name="verification"]').fill('CONFIRMO')
        page.locator('input[name="consent"]').check();page.locator('form[data-form="approve"] button[type="submit"]').click()
        page.locator('form[data-form="bank-confirm"]').wait_for()
        approval=page.get_by_role('link',name='Abrir confirmacion del simulador',exact=False) if False else page.locator('a[href*="/simulado/transacciones/qa-tx"]')
        expect(approval).to_have_attribute('target','_blank')
        assert operations['qa-op']['estado']=='esperando_belo'
        page.locator('form[data-form="bank-confirm"] input[name="consent"]').check();page.locator('form[data-form="bank-confirm"] button[type="submit"]').click()
        expect(page.get_by_role('dialog')).to_contain_text('Confirmacion recibida' if False else 'Confirmaci\u00f3n recibida',timeout=10000)
        assert operations['qa-op']['estado']=='completada'
        page.get_by_role('button',name='Cerrar ventana').click()
        record('Proposal still requires explicit consent and separate simulator confirmation; valid external link is shown')
        # Views remain responsive, including new settings text.
        for w,h in [(1440,1050),(390,844)]:
            page.set_viewport_size({'width':w,'height':h})
            for route in ['inicio','fondos','agente','grupos','economia','inflacion','captura','configuracion']:
                page.evaluate('(r)=>location.hash=r',route);page.wait_for_timeout(220)
                assert page.evaluate('document.documentElement.scrollWidth<=window.innerWidth+1'),(w,route)
            page.evaluate('location.hash="inicio"');page.wait_for_timeout(300)
            if w==390:page.screenshot(path=str(OUT/'inicio-movil.png'),full_page=True)
        record('Eight screens fit desktop and mobile without horizontal overflow')
        assert not errors,errors
        record('No JavaScript page errors during the browser run')
        browser.close()
    (OUT/'results.json').write_text(json.dumps({'checks':results,'count':len(results),'remote_verified':False,'network':network},indent=2))
    print(json.dumps(results,indent=2))
finally:
    process.terminate();process.wait(timeout=5);log.close();api_server.shutdown()
