"""Painel de drops independente do vídeo remoto e dos motores de caça."""
import argparse
import asyncio
import csv
import io
import json
import os
from contextlib import asynccontextmanager
from pathlib import Path
import uvicorn
from fastapi import FastAPI,WebSocket,WebSocketDisconnect,HTTPException,Request
from fastapi.responses import FileResponse,Response
from drop_monitor import DropStore,DropMonitor,ROOT,ACCOUNTS
from mobile_push import MobileRelay,write_firebase_config,PRIVATE
from chat_monitor import ChatMonitor,ChatStore


def create_app(monitor,mobile=None):
    mobile=mobile or MobileRelay(monitor)
    @asynccontextmanager
    async def lifespan(app):
        monitor.start()
        if mobile.chat:mobile.chat.start()
        mobile.start()
        try:yield
        finally:
            await asyncio.to_thread(mobile.close)
            if mobile.chat:await asyncio.to_thread(mobile.chat.close)
            await asyncio.to_thread(monitor.close)
    app=FastAPI(lifespan=lifespan,docs_url=None,redoc_url=None)

    @app.get('/api/health')
    async def health():
        return dict(app='aika-drops',pid=os.getpid(),version=8,inventory_mode='current',
                    drop_detection='bag_and_equipment',price_source='manual_and_confirmed_npc_sales',mobile=mobile.status())

    def local_only(request):
        if not request.client or request.client.host not in ('127.0.0.1','::1'):
            raise HTTPException(403,'Abra esta configuração no próprio PC: http://127.0.0.1:7891/mobile')
        origin=request.headers.get('origin')
        if origin and origin not in ('http://'+request.headers.get('host',''),'https://'+request.headers.get('host','')):
            raise HTTPException(403,'Origem da configuração não autorizada')

    async def body_json(request):
        raw=await request.body()
        if len(raw)>64000:raise HTTPException(413,'Configuração muito grande')
        try:
            value=json.loads(raw)
            if not isinstance(value,dict):raise ValueError()
            return value
        except (ValueError,UnicodeDecodeError):raise HTTPException(400,'JSON inválido')

    @app.get('/mobile')
    async def mobile_page(request:Request):
        local_only(request)
        return FileResponse(ROOT/'static/mobile_setup.html',headers={'Cache-Control':'no-store'})

    @app.api_route('/app.apk',methods=['GET','HEAD'])
    async def download_apk():
        path=ROOT/'downloads/AikaDrops.apk'
        if not path.exists():raise HTTPException(404,'O APK ainda está sendo compilado')
        return FileResponse(path,filename='AikaDrops.apk',media_type='application/vnd.android.package-archive',headers={'Cache-Control':'no-store'})

    @app.get('/api/mobile/rules')
    async def rules():
        return FileResponse(ROOT/'firebase/firestore.rules',media_type='text/plain')

    @app.get('/api/mobile/status')
    async def mobile_status():return mobile.status()

    @app.get('/api/mobile/setup')
    async def setup(request:Request):
        local_only(request)
        result=mobile.status();result['pairing']=mobile.pairing()
        try:result['urls']=json.loads((ROOT/'hunt_data/drops_started.json').read_text(encoding='utf-8-sig')).get('urls',[])
        except (ValueError,OSError):result['urls']=[]
        return result

    @app.post('/api/mobile/new-code')
    async def new_code(request:Request):
        local_only(request);return mobile.pairing(force=True)

    @app.post('/api/mobile/configure')
    async def configure(request:Request):
        local_only(request);body=await body_json(request)
        try:
            await asyncio.to_thread(write_firebase_config,body['app_config'],body['service_account'],mobile.folder)
            await asyncio.to_thread(mobile.reload)
            return dict(configured=True)
        except (KeyError,ValueError,TypeError) as error:raise HTTPException(400,str(error))

    @app.post('/api/mobile/bootstrap')
    async def bootstrap(request:Request):
        body=await body_json(request)
        try:
            mobile.check_code(body.get('code'),request.client.host)
            return dict(firebase=await asyncio.to_thread(mobile.public_config))
        except ValueError as error:raise HTTPException(400,str(error))

    @app.post('/api/mobile/register')
    async def register(request:Request):
        body=await body_json(request)
        try:return await asyncio.to_thread(mobile.register,body,request.client.host)
        except ValueError as error:raise HTTPException(400,str(error))

    @app.get('/')
    async def index():
        return FileResponse(ROOT/'static/drops.html',headers={'Cache-Control':'no-store'})

    @app.get('/api/drops')
    async def snapshot():
        return await asyncio.to_thread(monitor.snapshot)

    @app.get('/api/export.csv')
    async def export():
        rows=await asyncio.to_thread(monitor.store.export)
        output=io.StringIO();writer=csv.writer(output,delimiter=';')
        writer.writerow(['Horário UTC','Conta','Item','ID','Quantidade'])
        for r in rows:
            name=r['name']
            if name.startswith(('=','+','-','@')):name="'"+name
            writer.writerow([r['at'],ACCOUNTS.get(r['account'],r['account']),name,r['item_id'],r['quantity']])
        return Response('\ufeff'+output.getvalue(),media_type='text/csv; charset=utf-8',headers={'Content-Disposition':'attachment; filename="drops-aika.csv"'})

    @app.websocket('/ws')
    async def socket(websocket:WebSocket):
        origin=websocket.headers.get('origin')
        host=websocket.headers.get('host')
        if origin and origin not in (f'http://{host}',f'https://{host}'):
            await websocket.close(code=1008);return
        await websocket.accept()
        try:
            while True:
                await websocket.send_json(await asyncio.to_thread(monitor.snapshot))
                await asyncio.sleep(1)
        except (WebSocketDisconnect,RuntimeError,OSError):pass
    return app


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--host',default='127.0.0.1')
    parser.add_argument('--port',type=int,default=7891)
    parser.add_argument('--data',default=str(ROOT/'hunt_data/drops/drops.sqlite3'))
    args=parser.parse_args()
    store=DropStore(args.data)
    monitor=DropMonitor(store)
    print(f'Painel de drops: http://{args.host}:{args.port}',flush=True)
    chat=ChatMonitor(ChatStore(PRIVATE/'chat.sqlite3'))
    uvicorn.run(create_app(monitor,MobileRelay(monitor,chat=chat)),host=args.host,port=args.port,log_level='warning')
