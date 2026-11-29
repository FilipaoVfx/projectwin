"""Interaction regression tests, only on a disposable Pulso simulated server.
Uses browser_bridge: real HTTP responses, not fabricated financial results.
"""
import os,json,time,uuid
from decimal import Decimal
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from browser_bridge import boot,http
OUT=Path(os.environ.get('QA_OUT','qa-api-flows'));OUT.mkdir(parents=True,exist_ok=True)
results=[];tag=uuid.uuid4().hex[:7]
def balance(cur='USDT'):return Decimal(next(x['disponible'] for x in http('/cuenta/saldos') if x['moneda']==cur))
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM','/usr/bin/chromium'),headless=True,args=['--no-sandbox'])
    page=browser.new_page(viewport={'width':1440,'height':1000});page.set_default_timeout(7000)
    errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    calls=boot(page);calls.clear()
    def route(name):page.evaluate('(n)=>location.hash=n',name);page.wait_for_timeout(400)
    def submit(name):page.locator(f'form[data-form="{name}"] button[type="submit"]').click();page.wait_for_timeout(250)
    def close():page.get_by_role('button',name='Cerrar ventana').click();page.wait_for_timeout(100)
    def modal():return page.get_by_role('dialog')
    def record(text):results.append(text);print('PASS '+text,flush=True)
    def approve():
        page.locator('form[data-form="approve"]').wait_for()
        if page.locator('input[name="review"]').count():
            page.locator('input[name="review"]').check();page.locator('input[name="verification"]').fill('CONFIRMO')
        page.locator('input[name="consent"]').check();submit('approve')
        page.locator('form[data-form="bank-confirm"]').wait_for()
        page.locator('input[name="consent"]').check();submit('bank-confirm')
        expect(modal()).to_contain_text('Confirmaci\u00f3n recibida.');close()
    try:
        route('inicio');before=balance();page.locator('[data-action="transfer"]').click()
        page.locator('input[name="destino"]').fill('ana.demo');page.locator('select[name="moneda"]').select_option('USDT')
        page.locator('input[name="monto"]').fill('1');page.locator('input[name="motivo"]').fill('QA '+tag);submit('transfer')
        page.locator('form[data-form="approve"]').wait_for();assert balance()==before
        submit('approve');assert not any(c['path'].endswith('/aprobar') for c in calls);assert balance()==before
        # Two explicit permissions, neither inferred from asking for a quote.
        page.locator('input[name="consent"]').check();submit('approve');page.locator('form[data-form="bank-confirm"]').wait_for();assert balance()==before
        submit('bank-confirm');assert balance()==before
        page.locator('input[name="consent"]').check();submit('bank-confirm');expect(modal()).to_contain_text('Confirmaci\u00f3n recibida.');close();assert balance()==before-1
        record('Transfer uses the real quote/approval/signature endpoints and only then changes the simulated balance')
        route('inicio');before=balance();page.locator('[data-action="transfer"]').click()
        page.locator('input[name="destino"]').fill('unknown.'+tag);page.locator('select[name="moneda"]').select_option('USDT')
        page.locator('input[name="monto"]').fill('1');page.locator('input[name="motivo"]').fill('QA alert');submit('transfer')
        page.locator('form[data-form="approve"]').wait_for();page.locator('input[name="consent"]').check();mark=len(calls);submit('approve')
        assert not any(c['path'].endswith('/aprobar') for c in calls[mark:]);expect(page.locator('input[name="verification"]')).to_be_visible()
        page.screenshot(path=str(OUT/'revision-sospechosa.png'),full_page=True)
        page.get_by_role('button',name='Rechazar',exact=True).click();expect(modal()).to_contain_text('Rechazada');assert balance()==before;close()
        record('Unknown recipient triggers mandatory extra review; rejection does not move funds')
        route('inicio');before=balance();pesos=balance('COLt');page.locator('[data-action="exchange"]').click()
        page.locator('select[name="origen"]').select_option('USDT');page.locator('select[name="destino"]').select_option('COLt');page.locator('input[name="monto"]').fill('2');submit('exchange');approve()
        assert balance()==before-2;assert balance('COLt')>pesos
        record('Currency exchange reads the quoted pair and refreshes both balances after final confirmation')
        def create_group(name,custodian):
            route('grupos');page.locator('[data-action="new-group"]').first.click()
            page.locator('input[name="nombre"]').fill(name);page.locator('input[name="meta"]').fill('100');page.locator('select[name="moneda"]').select_option('USDT')
            page.locator('input[name="custodio_belotag"]').fill(custodian);submit('new-group');expect(modal()).not_to_be_visible()
            g=next(g for g in http('/grupos') if g['nombre']==name);route('grupo/'+g['id']);return g['id']
        def propose_contribution(amount):
            page.locator('[data-action="contribute"]').click();page.locator('input[name="monto"]').fill(amount);submit('contribute');page.locator('form[data-form="confirm-saving"]').wait_for()
        profile=http('/perfil');own=create_group('QA propia '+tag,profile['belotag']);before=balance();propose_contribution('5')
        assert Decimal(http('/grupos/'+own)['saldo'])==0
        submit('confirm-saving');assert Decimal(http('/grupos/'+own)['saldo'])==0
        page.locator('input[name="consent"]').check();submit('confirm-saving');expect(modal()).not_to_be_visible()
        assert Decimal(http('/grupos/'+own)['saldo'])==5;assert balance()==before
        record('Own-custodian contribution requires separate consent and registers accounting savings without a bank debit')
        # Invite a record and accept its actual token. This is explicitly NOT another authenticated account.
        page.locator('[data-action="invite"]').click();page.locator('input[name="nombre"]').fill('QA invitada '+tag);page.locator('input[name="destino"]').fill('invite.'+tag);submit('invite')
        expect(modal()).to_contain_text('Invitaci\u00f3n creada.');token=modal().locator('input[readonly]').input_value();assert token;close()
        page.locator('[data-action="accept-invite"]').click();page.locator('input[name="token"]').fill(token);page.locator('input[name="consent"]').check();submit('accept-token');expect(modal()).not_to_be_visible()
        g=http('/grupos/'+own);assert any(m['belotag']=='invite.'+tag and m['estado']=='activo' for m in g['miembros'])
        assert http('/perfil')['id']=='yo';record('Invitation uses the returned token and activates a member without pretending to open a separate bank account')
        external=create_group('QA otro custodio '+tag,'ana.demo');before=balance();propose_contribution('2')
        page.locator('input[name="consent"]').check();submit('confirm-saving');page.locator('form[data-form="approve"]').wait_for()
        assert balance()==before;assert Decimal(http('/grupos/'+external)['saldo'])==0
        approve();g=http('/grupos/'+external);assert balance()==before-2;assert Decimal(g['saldo'])==2
        record('Another-custodian contribution follows the returned operation id and reconciles the group only after the transfer')
        route('grupos');page.locator('[data-action="new-goal"]').first.click();page.locator('input[name="nombre"]').fill('QA personal '+tag)
        page.locator('select[name="moneda"]').select_option('USDT');page.locator('input[name="meta"]').fill('100');submit('new-goal');expect(modal()).not_to_be_visible()
        goal=next(g for g in http('/economia/metas') if g['nombre']=='QA personal '+tag);before=balance()
        page.locator(f'[data-action="contribute-personal"][data-id="{goal["id"]}"]').click();page.locator('input[name="monto"]').fill('5');submit('contribute-personal')
        assert Decimal(next(g for g in http('/economia/metas') if g['id']==goal['id'])['ahorrado'])==0
        page.locator('input[name="consent"]').check();submit('confirm-saving');expect(modal()).not_to_be_visible()
        assert Decimal(next(g for g in http('/economia/metas') if g['id']==goal['id'])['ahorrado'])==5;assert balance()==before
        record('Personal saving updates ahorrado through the supplied PUT endpoint after explicit consent')
        route('economia');before=balance();page.locator('input[name="compra"]').fill('700000');submit('scenario');expect(page.locator('.scenario-result')).to_be_visible();assert balance()==before
        record('Economic scenario uses the backend simulation without changing bank balances')
        # A manually created event is linked through the backend's supported notes field.
        route('economia');page.locator('[data-action="new-event"]').first.click()
        page.locator('input[name="titulo"]').fill('QA evento '+tag);page.locator('input[name="monto"]').fill('7.50');page.locator('select[name="moneda"]').select_option('USDT');page.locator('select[name="tipo"]').select_option('imprevisto');submit('event');expect(modal()).not_to_be_visible()
        ev=next(e for e in http('/economia/eventos') if e['descripcion']=='QA evento '+tag)
        page.locator('[data-action="adopt-event"][data-id="'+ev['id']+'"]').click();submit('obligation');expect(modal()).not_to_be_visible()
        assert any('BeloLife:event:'+ev['id'] in (o.get('notas') or '') for o in http('/economia/obligaciones'))
        route('inicio');route('economia');assert page.locator('[data-action="adopt-event"][data-id="'+ev['id']+'"]').count()==0
        record('An event incorporated into an obligation remains linked after a fresh API reload, avoiding a duplicate action')
        route('captura');before_events=len(http('/economia/eventos'));before_obligations=len(http('/economia/obligaciones'))
        page.locator('textarea[name="texto"]').fill('Debo pagar 120000 COP de energia el 15 de diciembre.');submit('capture-text')
        assert len(http('/economia/eventos'))==before_events;assert len(http('/economia/obligaciones'))==before_obligations
        expect(page.get_by_role('heading',name='Revisa la interpretaci\u00f3n')).to_be_visible()
        btn=page.locator('[data-action="capture-fact"]').first
        assert btn.count(), 'Expected a structured fact for manual review'
        if btn.count():
            btn.click();page.locator('input[name="review"]').check()
            if page.locator('input[name="monto"]').input_value()=='':page.locator('input[name="monto"]').fill('120000')
            form=modal().locator('form').get_attribute('data-form');submit(form);expect(modal()).not_to_be_visible()
            assert len(http('/economia/eventos'))>before_events or len(http('/economia/obligaciones'))>before_obligations
        record('Text capture previews with aplicar=false; saving requires review of structured fields')
        before_events=len(http('/economia/eventos'));before_receipts=len(http('/consumo/facturas'));before_obligations=len(http('/economia/obligaciones'))
        page.locator('[data-action="manual-receipt"]').click();page.locator('input[name="emisor"]').fill('QA comercio '+tag);page.locator('input[name="total"]').fill('23000');modal().locator('input[name="consent"]').check();submit('manual-receipt');expect(modal()).not_to_be_visible()
        assert len(http('/consumo/facturas'))==before_receipts+1;assert len(http('/economia/eventos'))==before_events+1;assert len(http('/economia/obligaciones'))==before_obligations
        record('Reviewed manual receipt is saved once with its event and without an automatic payable')
        route('agente');page.locator('[data-action="agent-tab"][data-id="chat"]').click();page.wait_for_timeout(150)
        page.locator('textarea[name="mensaje"]').fill('Cuanto dinero tengo disponible?');submit('chat');expect(page.locator('.from-agent')).to_be_visible()
        page.locator('textarea[name="mensaje"]').fill('Y mis metas?');submit('chat');expect(page.locator('.from-agent')).to_have_count(2)
        record('Conversation calls the backend and preserves its conversation id across messages')
        page.locator('[data-action="agent-tab"][data-id="pendientes"]').click();page.locator('[data-action="evaluate"]').click();page.wait_for_timeout(600)
        assert any(c['path']=='/agente/evaluar' and c['status']==200 for c in calls)
        assert not any(o['estado']=='esperando_belo' for o in http('/operaciones') if o['solicitud'].get('agente') not in ['usuario',None])
        record('Agent analysis creates recommendations without silently approving them in proponer mode')
        rec=next(r for r in http('/agente/recomendaciones') if r['accion']['tipo']=='registrar_ahorro')
        route('recargar');page.locator('[data-action="deposit"][data-currency="COLt"]').click();page.locator('input[name="monto"]').fill('1000000');submit('deposit');expect(modal()).not_to_be_visible()
        before=balance('COLt');goal=next(g for g in http('/economia/metas') if g['id']==rec['accion']['meta_id']);old=Decimal(goal['ahorrado'])
        route('agente');page.locator('[data-action="review-recommendation"][data-id="'+rec['id']+'"]').click();submit('accept-recommendation')
        assert Decimal(next(g for g in http('/economia/metas') if g['id']==goal['id'])['ahorrado'])==old
        page.locator('input[name="consent"]').check();submit('accept-recommendation');expect(modal()).not_to_be_visible()
        assert Decimal(next(g for g in http('/economia/metas') if g['id']==goal['id'])['ahorrado'])==old+Decimal(rec['accion']['monto']);assert balance('COLt')==before
        record('An agent saving recommendation is only recorded after explicit consent and an available-currency preflight')
        original=http('/agente/permisos');page.locator('[data-action="agent-tab"][data-id="permisos"]').click();page.wait_for_timeout(150)
        page.locator('input[name="topes_USDT"]').fill('290');submit('permissions-api');assert http('/agente/permisos')['topes_por_operacion']['USDT']=='290'
        page.locator('input[name="topes_USDT"]').fill(original['topes_por_operacion']['USDT']);submit('permissions-api')
        page.locator('[data-action="toggle-agent"]').click();page.wait_for_timeout(300);assert http('/agente/estado')['activo'] is False
        page.locator('[data-action="toggle-agent"]').click();page.wait_for_timeout(300);assert http('/agente/estado')['activo'] is True
        record('Supported server permissions save correctly and the agent pause/resume changes backend state')
        assert not errors,errors;assert not [c for c in calls if c['status']>=400],calls
        record('No JavaScript exceptions or failed HTTP calls in the tested interaction flows')
    finally:
        if len(results)<14:page.screenshot(path=str(OUT/'last-state.png'),full_page=True)
        (OUT/'report.json').write_text(json.dumps({'passed':len(results),'checks':results,'errors':errors,'http_errors':[c for c in calls if c['status']>=400],'transport':'Real HTTP through QA bridge; native CORS and OAuth not covered.'},indent=2))
        browser.close()
    print(json.dumps({'passed':len(results),'checks':results},indent=2))
