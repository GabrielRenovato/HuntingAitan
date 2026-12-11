"""Teste limitado de autoataque no Alfeim; não altera recargas nem o perfil."""
import argparse,json,math,os,statistics,sys,time,traceback,shutil
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
OUT=ROOT/'build/calibracao_autoataque_alfeim'


def salvar(nome,obj):
    OUT.mkdir(parents=True,exist_ok=True)
    p=OUT/nome;tmp=p.with_suffix('.tmp')
    tmp.write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding='utf-8');tmp.replace(p)


def resumo(intervalos):
    return dict(n=len(intervalos),mediana_ms=round(statistics.median(intervalos)*1000,2) if intervalos else None)


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--execute',action='store_true');args=ap.parse_args()
    OUT.mkdir(parents=True,exist_ok=True)
    if (OUT/'resultado.json').exists():
        arquivo=OUT/('rodada_'+str(time.time_ns()));arquivo.mkdir()
        for nome in ('resultado.json','amostras.jsonl','inspecao.json'):
            if (OUT/nome).exists():shutil.copy2(OUT/nome,arquivo/nome)
    from huntingaitan.leitura.escolha_cliente import abrir_leitor
    from huntingaitan.entrada.entrada_motor import EntradaMotor
    from huntingaitan.entrada.entrada_janela import EntradaJanela
    from huntingaitan.rotas.navegacao_grade import ler_grade
    from huntingaitan.rotas.navegador_local import NavegadorLocal
    import keyboard
    perfil=json.loads((Path(os.environ['APPDATA'])/'HuntingAitan-alfeim/profile.json').read_text(encoding='utf-8-sig'))
    d=None;e=None;r=dict(inicio=time.time(),somente_autoataque=True,concluido=False)
    try:
        d=abrir_leitor(perfil['client_pid']);s=d.snapshot();p=s['player'];cc=d.estados_controle()
        if p.get('name','').casefold()!='alfeim':raise RuntimeError('Cliente não é o Alfeim')
        barra=d.recargas_atalhos();normal=barra.get(perfil['attack_key'])
        if not normal or normal['skill']!=cc.get('normal_skill'):raise RuntimeError('Atalho não corresponde ao autoataque do cliente')
        mobs=d.listar_mobs(p['position'],20,p)
        r.update(pid=d.pid,hwnd=d.hwnd,player=p,target=s.get('target'),normal=normal,controle={k:cc.get(k) for k in ('animation','casting','casting_skill','normal_ready','normal_cooldown')},caca_original=d.caca_original_ativa(),proximos=[dict(id=m['id'],nome=m['name'],hp=m['hp'],distancia=round(math.dist(m['position'],p['position']),2)) for m in mobs[:6]])
        salvar('inspecao.json',r)
        if not args.execute:return
        if r['caca_original']:raise RuntimeError('F12 original ativo; teste não iniciado')
        if p['hp']/p['hp_max']<.70:raise RuntimeError('HP abaixo de70%; teste não iniciado')
        e=EntradaMotor(d.hwnd,d.pid);e.conectar(d)
        inicio=time.monotonic();origem=tuple(p['position']);fim=inicio+100
        e.permitido=lambda:time.monotonic()<fim and not keyboard.is_pressed('f12') and not (OUT/'PARAR').exists()
        def conferir():
            if not e.permitido():raise InterruptedError('Teste parado por prazo/F12/arquivo PARAR')
            s=d.snapshot();p=s['player'];c=d.estados_controle()
            if p['hp']/p['hp_max']<.60:raise InterruptedError('HP abaixo de60%; teste interrompido sem usar cura')
            if math.dist(p['position'],origem)>20:raise InterruptedError('Deslocamento acima de20 unidades; teste interrompido')
            if c.get('casting') and c.get('casting_skill')!=normal['skill']:raise InterruptedError('Habilidade diferente do autoataque em execução; teste interrompido')
            return s,c
        r['blocos']=[];salvar('resultado.json',r)
        with (OUT/'amostras.jsonl').open('w',encoding='utf-8',buffering=1) as diario:
            # Controle antes/depois de cada candidato para reduzir deriva.
            planos=[None,(0.,.02),None,(.04,.02),None,(.08,.02),None,(0.,.05),None,(.04,.05),None,(.08,.05)]
            for indice,plano in enumerate(planos):
                s,c=conferir();p=s['player'];t=s.get('target')
                def valido(m):return bool(m and m.get('hostile') and m['hp']>0 and m['name'].casefold().startswith('penza') and abs(m['height']-p['height'])<=3 and math.dist(m['position'],origem)<=20)
                if not valido(t):
                    grade=ler_grade(d,p['position'])
                    candidatos=[m for m in d.listar_mobs(p['position'],20,p) if valido(m) and grade.linha_livre(grade.celula(p['position']),grade.celula(m['position']))]
                    if not candidatos:
                        r['interrupcao']='Sem Penza com caminho livre no raio local de20 unidades.';break
                    t=candidatos[0]
                if math.dist(t['position'],p['position'])>2.2:
                    nav=NavegadorLocal();ate=min(fim,time.monotonic()+6)
                    while time.monotonic()<ate:
                        s,c=conferir();p=s['player'];fresh=d.entidade(t['ref'])
                        if not valido(fresh) or fresh['id']!=t['id']:raise RuntimeError('Alvo mudou durante aproximação')
                        t=fresh
                        if math.dist(t['position'],p['position'])<=2.2:break
                        plano=nav.planejar(d,p['position'],p.get('heading'),t['position'],('teste_normal',t['id']),time.monotonic(),alcance=2.,controle_interno=True,limite=(origem,20))
                        if plano['estado']!='andando':raise RuntimeError('Passagem local indisponível no teste')
                        e.mover_para(plano['ponto'],time.monotonic());time.sleep(.04)
                    e.parar_movimento()
                    if math.dist(d.snapshot()['player']['position'],t['position'])>2.4:raise RuntimeError('Aproximação excedeu seis segundos')
                if not e.recuperar_alvo(t):raise RuntimeError('Seleção do alvo não confirmada')
                bloco=dict(indice=indice,modo='controle' if plano is None else 'cancelamento',atraso_apos_dano_ms=None if plano is None else plano[0]*1000,hold_w_ms=None if plano is None else plano[1]*1000,alvo_id=t['id'],alvo=t['name'],inicio=time.time(),danos=[],envios=[],animacoes=[])
                r['blocos'].append(bloco);salvar('resultado.json',r)
                hp=t['hp'];ultimo_dano=None;ultimo_envio=-100.;w_ate=None;w_due=None;anterior_anim=None;amostras=0;fim_bloco=min(fim,time.monotonic()+6.)
                pausado_em=None
                try:
                    while time.monotonic()<fim_bloco:
                        s,c=conferir();agora=time.monotonic();p=s['player'];atual=s.get('target')
                        if not atual or atual['id']!=t['id']:bloco['fim_motivo']='alvo_trocado';break
                        if any(c.get(k) for k in ('stunned','frozen','paralyzed')):
                            if w_ate is not None:EntradaJanela.keyUp(e,'w');w_ate=None
                            w_due=None;ultimo_dano=None;hp=atual['hp']
                            if pausado_em is None:pausado_em=agora
                            bloco['quadros_controle_descartados']=bloco.get('quadros_controle_descartados',0)+1
                            time.sleep(.01);continue
                        if pausado_em is not None:
                            bloco['pausa_controle_s']=bloco.get('pausa_controle_s',0)+agora-pausado_em
                            pausado_em=None;ultimo_dano=None;hp=atual['hp'];ultimo_envio=agora
                        distancia=math.dist(atual['position'],p['position'])
                        if atual['hp']<hp:
                            queda=dict(t=agora-inicio,hp_antes=hp,hp_depois=atual['hp'],animation=c.get('animation'))
                            if ultimo_dano is not None:queda['intervalo']=agora-ultimo_dano
                            bloco['danos'].append(queda);ultimo_dano=agora
                            if plano is not None and atual['hp']>0:w_due=agora+plano[0]
                        hp=atual['hp']
                        anim=c.get('animation')
                        if anim!=anterior_anim:bloco['animacoes'].append(dict(t=agora-inicio,animation=anim));anterior_anim=anim
                        diario.write(json.dumps(dict(t=agora-inicio,bloco=indice,animation=anim,casting=c.get('casting'),normal_cd=c.get('normal_cooldown'),normal_ready=c.get('normal_ready'),hp_mob=hp,hp_player=p['hp'],pos=p['position']),ensure_ascii=False)+'\n');amostras+=1
                        if hp<=0:bloco['fim_motivo']='mob_morto';break
                        if distancia>2.4:bloco['fim_motivo']='fora_de_alcance';break
                        if w_ate is not None and agora>=w_ate:
                            EntradaJanela.keyUp(e,'w');bloco['envios'].append(dict(t=agora-inicio,acao='w_up'));w_ate=None
                        if w_due is not None and agora>=w_due and w_ate is None and distancia<=2.2:
                            if not EntradaJanela.keyDown(e,'w'):raise RuntimeError('W recusado pela janela')
                            bloco['envios'].append(dict(t=agora-inicio,acao='w_down'));w_ate=agora+plano[1];w_due=None
                        if w_ate is None and c.get('normal_ready') is True and agora-ultimo_envio>=.2:
                            if e.keyDown(perfil['attack_key']):
                                e.keyUp(perfil['attack_key']);ultimo_envio=time.monotonic();bloco['envios'].append(dict(t=ultimo_envio-inicio,acao='normal_aceito'))
                        time.sleep(.01)
                finally:
                    if w_ate is not None:EntradaJanela.keyUp(e,'w')
                    bloco['amostras']=amostras;bloco['duracao_s']=round(time.time()-bloco['inicio'],3)
                    bloco['intervalos_dano']=resumo([x['intervalo'] for x in bloco['danos'] if 'intervalo' in x])
                    salvar('resultado.json',r)
                if bloco['amostras']<5:break
        r['concluido']=len(r.get('blocos',[]))==len(planos)
        r['limite_evidencia']='HP observado pode incluir dano da Pran/outros jogadores. Envio de W não prova cancelamento. Não foi aplicado timing ao perfil.'
    except Exception as exc:r['erro']=repr(exc);r['traceback']=traceback.format_exc()
    finally:
        if e:
            try:
                EntradaJanela.keyUp(e,'w')
                if e.ponte and e.ponte.instalada and not e.ponte.incerta:e.ponte.mover(*d.snapshot()['player']['position'])
            except Exception as exc:r['erro_parada']=str(exc)
            try:e.finalizar()
            except Exception as exc:r['erro_finalizacao']=str(exc)
        if d:d.close()
        r['fim']=time.time();salvar('resultado.json' if args.execute else 'inspecao.json',r)


if __name__=='__main__':main()
