"""Aplica ao perfil do Domination a barra binária revisada nesta sessão."""
import sys,os,json,copy,time,shutil
from pathlib import Path
root=Path(__file__).resolve().parents[1];sys.path.insert(0,str(root))

def main():
    from huntingaitan.configuracao.perfil_hunt import validar
    caminho=Path(os.environ['APPDATA'])/'HuntingAitan-Domination/profile.json'
    p=json.loads(caminho.read_text(encoding='utf-8'))
    barra=json.loads((root/'build/barra_domination_atual.json').read_text(encoding='utf-8'))
    if barra.get('personagem','').lower()!='domination' or barra.get('pid')!=p['client_pid'] or 'itens' not in barra:
        raise RuntimeError('Leitura atual completa do Domination não disponível; perfil não alterado.')
    ids={'1':961,'2':1442,'3':1146,'4':1259,'5':1321,'6':1396,'7':1337,'8':1381,"'":1057,'f2':1242,'f3':1136,'f4':1306}
    if any(barra['atalhos'].get(k,{}).get('skill')!=v for k,v in ids.items()):
        raise RuntimeError('A barra mudou desde a conferência; leia novamente antes de aplicar.')
    skills={s['skill_id']:s for s in barra['slots'] if s['tipo_slot']=='skill'}
    antes=copy.deepcopy(p)
    # F4 deixou de ser Remediar; Sangue Sagrado e Aegis ficam em regras próprias.
    p['heal_enabled']=False
    p['hp_keys']=['','',''];p['mp_keys']=['','','']
    for tecla,item in barra['itens'].items():
        nome=item['nome'].lower()
        if any(t in nome for t in ('poción de salud','pocion de salud','poção de hp','pocao de hp','health potion')):p['hp_keys'][0]=tecla
        if any(t in nome for t in ('poción de maná','pocion de mana','poção de mp','pocao de mp','mana potion')):p['mp_keys'][0]=tecla
    for s in p['skills']:
        s['enabled']=False
        if s['key'] in ('2','6'):
            skill=skills[ids[s['key']]]
            s.update(enabled=True,seconds=skill['recarga_s'],native_id=skill['skill_id'])
    p['buff_keys']=['f3','f2','','',''];p['buffs_enabled']=True
    p['reacoes']=[]
    for tecla,tipo,hp,alcance in [('3','cura',80,0),('4','ataque',100,4),('5','buff_combate',100,0),('7','buff_combate',100,0),('8','buff_combate',100,0),("'",'ataque',100,5),('f4','buff_combate',100,0)]:
        skill=skills[ids[tecla]]
        p['reacoes'].append(dict(nome=skill['nome'],tecla=tecla,tipo=tipo,ativa=True,skill_id=skill['skill_id'],hp_max_pct=hp,mp_min=skill['mana'],so_em_combate=True,intervalo_s=max(1.,skill['recarga_s']),alcance_m=alcance))
    p['unstuck_key']='4';p['moving_target_key']="'"
    p=validar(p)
    backup=caminho.with_name('profile.antes_skills_'+time.strftime('%Y%m%d_%H%M%S')+'.json')
    shutil.copy2(caminho,backup)
    caminho.write_text(json.dumps(p,ensure_ascii=False,indent=2),encoding='utf-8')
    r=dict(backup=str(backup),mudancas={k:dict(antes=antes.get(k),depois=p.get(k)) for k in ('heal_enabled','hp_keys','mp_keys','skills','reacoes','buff_keys') if antes.get(k)!=p.get(k)})
    (root/'build/ajuste_domination_skills.json').write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf-8')
    print('Perfil validado e atualizado; backup:',backup)

if __name__=='__main__':main()
