"""Browser QA helper for a sandbox that blocks native browser networking.
JavaScript fetch is bridged to real local HTTP requests; it does not fabricate API responses.
Native CORS/OAuth redirects are NOT covered by this harness.
"""
import base64, json, os, uuid
import urllib.request, urllib.error
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
API = os.environ.get('TEST_API_BASE', 'http://127.0.0.1:8760').rstrip('/')
KEY = os.environ.get('TEST_API_KEY', 'qa-integration-key')

def http(path, method='GET', data=None):
    headers={'X-Pulso-Clave': KEY, 'Content-Type':'application/json'}
    req=urllib.request.Request(API+path,data=None if data is None else json.dumps(data).encode(),headers=headers,method=method)
    with urllib.request.urlopen(req, timeout=30) as r:return json.load(r)

def boot(page, mode='api'):
    if mode=='api':
        health=http('/salud')
        if health.get('modo')!='simulado':raise RuntimeError('QA only permits a simulated backend.')
    calls=[]
    def bridge(payload):
        original=urlparse(payload['url']); configured=urlparse(API)
        if original.hostname not in {'localhost','127.0.0.1'} or original.port!=configured.port:
            raise RuntimeError('QA bridge only permits this local test backend.')
        path=original.path+('?' + original.query if original.query else '')
        headers=payload.get('headers') or {}
        body=payload.get('body')
        if payload.get('form') is not None:
            boundary='qa-'+uuid.uuid4().hex;parts=[]
            for item in payload['form']:
                parts.append(('--'+boundary+'\r\n').encode())
                if 'base64' in item:
                    parts.append(('Content-Disposition: form-data; name="'+item['name']+'"; filename="'+item['filename']+'"\r\nContent-Type: '+item['type']+'\r\n\r\n').encode())
                    parts.append(base64.b64decode(item['base64']))
                else:
                    parts.append(('Content-Disposition: form-data; name="'+item['name']+'"\r\n\r\n'+item['value']).encode())
                parts.append(b'\r\n')
            parts.append(('--'+boundary+'--\r\n').encode());body=b''.join(parts)
            headers['Content-Type']='multipart/form-data; boundary='+boundary
        elif body is not None:body=body.encode()
        req=urllib.request.Request(API+path,data=body,method=payload.get('method','GET'),headers=headers)
        try:
            with urllib.request.urlopen(req,timeout=30) as r:status=r.status;text=r.read().decode()
        except urllib.error.HTTPError as r:status=r.code;text=r.read().decode()
        calls.append({'path':path,'method':payload.get('method','GET'),'status':status})
        return {'status':status,'text':text}
    page.expose_function('__qa_local_http',bridge)
    page.evaluate('''() => { window.fetch = async (url,init={}) => {
      const payload={url:String(url),method:init.method||'GET',headers:init.headers||{}};
      if(init.body instanceof FormData){payload.form=[];for(const [name,value] of init.body.entries()){
        if(value instanceof Blob){const bytes=new Uint8Array(await value.arrayBuffer());let binary='';for(const byte of bytes)binary+=String.fromCharCode(byte);payload.form.push({name,filename:value.name||'file',type:value.type,base64:btoa(binary)});}
        else payload.form.push({name,value:String(value)});
      }} else if(init.body!==undefined)payload.body=init.body;
      const r=await window.__qa_local_http(payload);return new Response(r.text,{status:r.status,headers:{'Content-Type':'application/json'}});
    }; }''')
    html=(ROOT/'belo-life-demo.html').read_text()
    if mode=='api':html=html.replace('mode:"demo",forceDemo:true','mode:"api",forceDemo:false')
    page.set_content(html,wait_until='load');page.wait_for_timeout(500)
    if mode=='api':
        page.evaluate('location.hash="configuracion"');page.wait_for_timeout(350)
        page.locator('input[name="apiKey"]').fill(KEY)
        page.locator('form[data-form="connection"] button[type="submit"]').click();page.wait_for_timeout(500)
    return calls
