"""Lê a barra da Cami e aplica uma proposta validada ao perfil parado."""
import copy,hashlib,json,os,shutil,struct,subprocess,sys,time,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from huntingaitan.leitura.clientes import listar_clientes
from huntingaitan.leitura.janela_cliente import enumerar_clientes
from huntingaitan.leitura.dados_internos import DadosInternos
from huntingaitan.leitura.skills_cliente import ler_slots,descrever_barra
from huntingaitan.leitura.inventario import nome_item
from huntingaitan.configuracao.perfil_hunt import validar

NAME='camibernardes'
def write(path,data):path.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
def reader():
    clients=[c for c in listar_clientes() if c.get('ready') and str(c.get('name','')).casefold()==NAME]
    if len(clients)!=1:raise RuntimeError('Cami não encontrada de forma única no mapa')
    selected=clients[0]
    windows=[w for w in enumerar_clientes() if (w['pid'],w['hwnd'])==(selected['pid'],selected['hwnd'])]
    if len(windows)!=1:raise RuntimeError('A janela da Cami mudou durante a identificação')
    return DadosInternos(janela=windows[0])
def inspect(d):
    before=ler_slots(d);d.recargas_atalhos();cache=getattr(d,'_mapa_atalhos_cache',None)
    if cache is None:raise RuntimeError('Atalhos atuais não puderam ser confirmados')
    hotkeys=cache[0][1];keys=cache[1];slots=descrever_barra(d)
    for row in slots:
        row['key']=keys.get(row['slot'],'')
        if row['tipo_slot']==6 and row['skill_id']:
            row['item_name']=nome_item(d,dict(id=row['skill_id']))
            meta=d.read(d.base+0x199a290-0x400000+row['skill_id']*0x1d0,256)
            row['item_description']=meta[128:256].split(b'\0')[0].decode('cp1252',errors='replace')
    d.recargas_atalhos()
    if ler_slots(d)!=before or d._mapa_atalhos_cache[0][1]!=hotkeys:raise RuntimeError('Barra mudou durante a leitura; nenhuma configuração aplicada')
    fingerprint=hashlib.sha256(struct.pack('<40I',*before)+hotkeys).hexdigest()
    return dict(name=d.snapshot()['player']['name'],pid=d.pid,hwnd=d.hwnd,client_sha=d.sha256,fingerprint=fingerprint,slots=slots)

def main(folder,resume=False):
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=True);path=Path(os.environ['APPDATA'])/'HuntingAitan-camibernardes/profile.json'
    result=dict(ok=False,stage='reading');write(folder/'status.json',result)
    try:
        original_bytes=path.read_bytes();original=json.loads(original_bytes.decode('utf-8-sig'));profile_sha=hashlib.sha256(original_bytes).hexdigest()
        d=reader()
        try:bar=inspect(d)
        finally:d.close()
        write(folder/'read.json',dict(bar=bar,profile=original,profile_sha=profile_sha))
        result['stage']='waiting_proposal';write(folder/'status.json',result)
        deadline=time.monotonic()+600
        while not (folder/'proposal.json').exists():
            if time.monotonic()>deadline:raise RuntimeError('Proposta não chegou no prazo; perfil preservado')
            time.sleep(.2)
        proposal=json.loads((folder/'proposal.json').read_text(encoding='utf-8'))
        if proposal['fingerprint']!=bar['fingerprint'] or proposal['profile_sha']!=profile_sha:raise RuntimeError('Proposta não corresponde à leitura atual')
        if hashlib.sha256(path.read_bytes()).hexdigest()!=profile_sha:raise RuntimeError('Perfil foi editado durante o ajuste; alteração preservada')
        d=reader()
        try:current=inspect(d)
        finally:d.close()
        if any(current[k]!=bar[k] for k in ('pid','hwnd','name','client_sha','fingerprint')):raise RuntimeError('Cliente ou atalhos mudaram; refazer a leitura')
        configured=validar(proposal['profile'])
        allowed={'skills','items','reacoes','attack_key','hp_keys','mp_keys','heal_enabled','heal_key','hp_percent','mp_percent','buff_keys','buffs_enabled','buff_minutes','extra_buff_keys','extra_buffs_enabled','extra_buff_minutes','f3_enabled','f3_minutes','periodic_item_key','return_key','moving_target_key'}
        if any(configured.get(k)!=original.get(k) for k in original if k not in allowed):raise RuntimeError('A proposta tentou alterar circuito ou configuração fora das skills')
        mapped={r['key']:r for r in current['slots'] if r['key']}
        for skill in configured['skills']:
            if skill['enabled'] and (mapped.get(skill['key'],{}).get('tipo_slot')!=2 or mapped[skill['key']]['skill_id']!=skill['native_id']):raise RuntimeError('Skill da rotação não confere com a tecla')
        for rule in configured['reacoes']:
            if not rule['ativa']:continue
            row=mapped.get(rule['tecla'],{})
            if rule['tipo'] in ('item_hp','item_mp'):
                if row.get('tipo_slot')!=6:raise RuntimeError('Poção de reação fora da barra')
            elif row.get('tipo_slot')!=2 or row.get('skill_id')!=rule['skill_id']:raise RuntimeError('Skill de reação não confere com a tecla')
        for key in configured['hp_keys']+configured['mp_keys']:
            if key and mapped.get(key,{}).get('tipo_slot')!=6:raise RuntimeError('Atalho de poção inválido')
        if configured['f3_enabled'] and mapped.get(configured['periodic_item_key'],{}).get('tipo_slot')!=6:
            raise RuntimeError('Item periódico não corresponde a um item da barra')
        for item in configured['items']:
            if item['enabled'] and (mapped.get(item['key'],{}).get('tipo_slot')!=6 or mapped[item['key']]['skill_id']!=item['native_id']):
                raise RuntimeError('Item adicional não corresponde à barra atual')
        backup=path.with_name('profile.antes_skills_'+time.strftime('%Y%m%d_%H%M%S')+'.json');shutil.copy2(path,backup)
        temp=path.with_suffix('.tmp');write(temp,configured);temp.replace(path)
        env=os.environ.copy();env['AIKA_PYTHON']=str(ROOT/'.venv/Scripts/python.exe')
        args=[str(ROOT/'node_modules/electron/dist/electron.exe'),str(ROOT/'aika_hunt_app'),'--user-data-dir='+str(path.parent)]
        if resume:args.append('--resume-hunt')
        panel=subprocess.Popen(args,cwd=ROOT,env=env)
        result.update(ok=True,stage='opened',panel_pid=panel.pid,backup=str(backup),changes=[k for k in configured if configured[k]!=original.get(k)],hunt_started=False,resume_requested=resume)
    except Exception as exc:result.update(stage='error',error=str(exc),traceback=traceback.format_exc())
    finally:write(folder/'status.json',result)

if __name__=='__main__':main(sys.argv[1],resume='--resume' in sys.argv[2:])
