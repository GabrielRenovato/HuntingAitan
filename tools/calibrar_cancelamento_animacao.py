"""Calibra o cancelamento do ataque normal por W, com gatilho pela animação.

Sem --execute só inspeciona: confere cliente, atalho e golpes e observa a
animação por alguns segundos, sem enviar nenhuma tecla.

Com --execute alterna blocos "controle" (só ataque normal) e candidatos
(W N ms depois do início do golpe), sempre com controle entre candidatos.
Cada bloco dura --segundos de luta válida: alvo em alcance e sem stun.
O resultado compara dano/s e golpes/s de cada candidato com a média dos
controles vizinhos. Não altera perfil, recargas nem o cliente.

Antes de rodar: pare o hunting do personagem, desligue a Pran e deixe o
personagem perto de mobs de HP alto. F12 ou o arquivo PARAR na pasta de saída
interrompem o teste.
"""
import argparse,ctypes,json,math,os,sys,time,traceback
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from huntingaitan.combate.cancelamento_animacao import GatilhoAnimacao,Medidor,planos_padrao

BASE=ROOT/'build/calibracao_cancelamento_animacao'
W_SEGURAR=.035
CONFIRMAR_W=.15
INTERVALO_ATAQUE=.15
RAIO_BUSCA=60
RAIO_TOTAL=150


def salvar(pasta,nome,obj):
    pasta.mkdir(parents=True,exist_ok=True)
    p=pasta/nome;tmp=p.with_suffix('.tmp')
    tmp.write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding='utf-8');tmp.replace(p)


def comparar(blocos):
    """Ganho de cada candidato contra a média dos controles imediatamente vizinhos."""
    saida=[]
    for i,b in enumerate(blocos):
        if b['modo']=='controle' or not b.get('resumo',{}).get('dano_s'):continue
        vizinhos=[blocos[j]['resumo'] for j in (i-1,i+1) if 0<=j<len(blocos) and blocos[j]['modo']=='controle' and blocos[j].get('resumo',{}).get('dano_s')]
        if not vizinhos:continue
        base_dano=sum(v['dano_s'] for v in vizinhos)/len(vizinhos)
        base_golpes=sum(v['golpes_s'] for v in vizinhos)/len(vizinhos)
        r=b['resumo']
        saida.append(dict(modo=b['modo'],dano_s=r['dano_s'],controle_dano_s=round(base_dano,1),
                          ganho_dano_pct=round((r['dano_s']/base_dano-1)*100,1),
                          golpes_s=r['golpes_s'],ganho_golpes_pct=round((r['golpes_s']/base_golpes-1)*100,1) if base_golpes else None,
                          ws=r['ws'],ws_confirmados=r['ws_confirmados']))
    return saida


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--execute',action='store_true')
    ap.add_argument('--personagem',default='alfeim')
    ap.add_argument('--mob',default='',help='prefixo do nome dos mobs aceitos; vazio aceita qualquer hostil')
    ap.add_argument('--golpes',default='5,6,7,8',help='animações da sequência do ataque normal, em ordem')
    ap.add_argument('--segundos',type=float,default=30.,help='luta válida por bloco')
    ap.add_argument('--observar',type=float,default=4.,help='segundos de observação passiva na inspeção')
    args=ap.parse_args()
    golpes=tuple(int(x) for x in args.golpes.split(','))
    pasta=BASE/time.strftime('%Y%m%d_%H%M%S')
    from huntingaitan.leitura.escolha_cliente import abrir_leitor
    from huntingaitan.entrada.entrada_motor import EntradaMotor
    from huntingaitan.entrada.entrada_janela import EntradaJanela
    from huntingaitan.rotas.navegacao_grade import ler_grade
    from huntingaitan.rotas.navegador_local import NavegadorLocal
    import keyboard
    perfil=json.loads((Path(os.environ['APPDATA'])/('HuntingAitan-'+args.personagem)/'profile.json').read_text(encoding='utf-8-sig'))
    tecla=perfil['attack_key']
    d=None;e=None;winmm=None
    r=dict(inicio=time.time(),golpes=golpes,segundos_por_bloco=args.segundos,concluido=False)
    try:
        d=abrir_leitor(perfil['client_pid']);s=d.snapshot();p=s['player'];cc=d.estados_controle()
        if p.get('name','').casefold()!=args.personagem.casefold():raise RuntimeError('Cliente não é o '+args.personagem)
        normal=d.recargas_atalhos().get(tecla)
        if not normal or normal['skill']!=cc.get('normal_skill'):raise RuntimeError('Atalho não corresponde ao ataque normal do cliente')
        r.update(pid=d.pid,hwnd=d.hwnd,player=p,normal=normal,caca_original=d.caca_original_ativa())
        r['proximos']=[dict(id=m['id'],nome=m['name'],hp=m['hp'],hostil=m.get('hostile'),distancia=round(math.dist(m['position'],p['position']),2),altura=round(m['height']-p['height'],2)) for m in d.listar_mobs(p['position'],20,p)[:10]]
        if not args.execute:
            # Observação passiva: ataque manualmente para ver a sequência de animações.
            trocas=[];anterior=None;t0=time.monotonic();fim=t0+args.observar
            while time.monotonic()<fim:
                a=d.estados_controle().get('animation')
                if a!=anterior:trocas.append((round(time.monotonic()-t0,3),a));anterior=a
                time.sleep(.005)
            r['animacoes_observadas']=trocas;salvar(pasta,'inspecao.json',r)
            print(json.dumps(dict(pasta=str(pasta),proximos=r['proximos'],animacoes=trocas),ensure_ascii=False));return
        if r['caca_original']:raise RuntimeError('F12 original ativo; teste não iniciado')
        if p['hp']/p['hp_max']<.60:raise RuntimeError('HP abaixo de 60%; teste não iniciado')
        try:winmm=ctypes.WinDLL('winmm');winmm.timeBeginPeriod(1)  # sleep de ~1 ms em vez de ~15 ms
        except OSError:winmm=None
        e=EntradaMotor(d.hwnd,d.pid);e.conectar(d)
        origem=tuple(p['position'])
        e.permitido=lambda:not keyboard.is_pressed('f12') and not (pasta/'PARAR').exists()

        def conferir():
            if not e.permitido():raise InterruptedError('Teste parado por F12/arquivo PARAR')
            s=d.snapshot();p=s['player']
            if p['hp']/p['hp_max']<.45:raise InterruptedError('HP abaixo de 45%; teste interrompido sem usar cura')
            if math.dist(p['position'],origem)>RAIO_TOTAL:raise InterruptedError('Personagem a mais de %d unidades do início; teste interrompido'%RAIO_TOTAL)
            c=d.estados_controle()
            return s,c

        def valido(m,p):
            return bool(m and m.get('hostile') and m['hp']>0 and m['name'].casefold().startswith(args.mob.casefold())
                        and abs(m['height']-p['height'])<=3 and math.dist(m['position'],origem)<=RAIO_TOTAL-10)

        def novo_alvo(p):
            # Perto e com linha livre primeiro; sem isso, o mais próximo até RAIO_BUSCA (área rala).
            grade=ler_grade(d,p['position'])
            perto=[m for m in d.listar_mobs(p['position'],20,p) if valido(m,p) and grade.linha_livre(grade.celula(p['position']),grade.celula(m['position']))]
            if perto:return perto[0]
            longe=sorted((m for m in d.listar_mobs(p['position'],RAIO_BUSCA,p) if valido(m,p)),key=lambda m:math.dist(m['position'],p['position']))
            return longe[0] if longe else None

        def aproximar(t):
            nav=NavegadorLocal();ate=time.monotonic()+20
            while time.monotonic()<ate:
                s,_=conferir();p=s['player'];fresco=d.entidade(t['ref'])
                if not valido(fresco,p) or fresco['id']!=t['id']:return None
                t=fresco
                if math.dist(t['position'],p['position'])<=2.2:break
                plano=nav.planejar(d,p['position'],p.get('heading'),t['position'],('teste_cancelamento',t['id']),time.monotonic(),alcance=2.,controle_interno=True,limite=(origem,RAIO_TOTAL))
                if plano['estado']!='andando':return None
                e.mover_para(plano['ponto'],time.monotonic());time.sleep(.04)
            e.parar_movimento()
            if math.dist(d.snapshot()['player']['position'],t['position'])>2.4:return None
            return t if e.recuperar_alvo(t) else None

        def pulso_w():
            try:
                if not EntradaJanela.keyDown(e,'w'):raise RuntimeError('W recusado pela janela')
                time.sleep(W_SEGURAR)
            finally:EntradaJanela.keyUp(e,'w')

        r['blocos']=[];salvar(pasta,'resultado.json',r)
        with (pasta/'amostras.jsonl').open('w',encoding='utf-8',buffering=1) as diario:
            inicio_teste=time.monotonic()
            for indice,(modo,atrasos) in enumerate(planos_padrao(golpes)):
                gat=GatilhoAnimacao(golpes,atrasos);med=Medidor()
                bloco=dict(indice=indice,modo=modo,atrasos_ms={str(k):round(v*1000) for k,v in atrasos.items()},inicio=time.time(),eventos=[])
                r['blocos'].append(bloco);salvar(pasta,'resultado.json',r)
                ultimo_ataque=-100.;limite=time.monotonic()+args.segundos*4;sem_alvo=0
                while med.tempo<args.segundos and time.monotonic()<limite:
                    s,c=conferir();agora=time.monotonic();p=s['player'];t=s.get('target')
                    if not valido(t,p) or math.dist(t['position'],p['position'])>2.4:
                        med.pausar();gat.observar(agora,None)
                        alvo=t if valido(t,p) else novo_alvo(p)
                        alvo=alvo and aproximar(alvo)
                        if not alvo:
                            # Sem mob livre: espera o respawn no lugar, até o prazo do bloco.
                            sem_alvo+=1;bloco['espera_respawn_s']=bloco.get('espera_respawn_s',0)+1
                            time.sleep(1.)
                        continue
                    sem_alvo=0
                    if any(c.get(k) for k in ('stunned','frozen','paralyzed')):
                        med.pausar();gat.observar(agora,None);time.sleep(.01);continue
                    if c.get('casting') and c.get('casting_skill')!=normal['skill']:
                        # Outra habilidade (buff, poção, efeito do jogo): pausa a medição sem enviar nada.
                        outras=bloco.setdefault('outras_habilidades',{});k=str(c.get('casting_skill'));outras[k]=outras.get(k,0)+1
                        med.pausar();gat.observar(agora,None);time.sleep(.01);continue
                    med.amostra(agora,t['id'],t['hp'])
                    anim=c.get('animation')
                    if gat.observar(agora,anim):med.golpe(agora,anim)
                    diario.write(json.dumps(dict(t=round(agora-inicio_teste,4),bloco=indice,anim=anim,pronto=c.get('normal_ready'),hp_mob=t['hp'],alvo=t['id']))+'\n')
                    if gat.deve_cancelar(agora):
                        atraso_real=agora-gat.inicio;golpe=gat.anim
                        pulso_w();gat.marcar_cancelado();med.ws+=1
                        confirmado=False;ate=time.monotonic()+CONFIRMAR_W
                        while time.monotonic()<ate:
                            c2=d.estados_controle()
                            if c2.get('animation')!=golpe:confirmado=True;break
                            time.sleep(.003)
                        med.ws_confirmados+=confirmado
                        bloco['eventos'].append(dict(t=round(agora-inicio_teste,4),acao='w',golpe=golpe,atraso_ms=round(atraso_real*1000,1),confirmado=confirmado))
                        continue
                    if gat.pode_atacar() and c.get('normal_ready') is True and agora-ultimo_ataque>=INTERVALO_ATAQUE:
                        if e.keyDown(tecla):
                            e.keyUp(tecla);ultimo_ataque=time.monotonic()
                            bloco['eventos'].append(dict(t=round(ultimo_ataque-inicio_teste,4),acao='normal',anim=anim))
                        else:
                            ultimo_ataque=time.monotonic()
                            bloco['eventos'].append(dict(t=round(ultimo_ataque-inicio_teste,4),acao='normal_recusado',anim=anim,motivo=(e.ultima_resposta or {}).get('motivo')))
                    time.sleep(.003)
                bloco['resumo']=med.resumo();bloco['duracao_s']=round(time.time()-bloco['inicio'],2)
                r['comparacao']=comparar(r['blocos']);salvar(pasta,'resultado.json',r)
                print(json.dumps(dict(bloco=indice,modo=modo,**bloco['resumo']),ensure_ascii=False),flush=True)
                if med.tempo<args.segundos*.5:
                    # Bloco curto não compara com nada; parar evita resultado enganoso.
                    bloco['fim_motivo']='pouca_luta_no_prazo';salvar(pasta,'resultado.json',r);break
        r['concluido']=len(r['blocos'])==len(planos_padrao(golpes)) and not r['blocos'][-1].get('fim_motivo')
        r['limite_evidencia']='Dano por queda de HP inclui Pran e outros jogadores. Ganho só vale com controles vizinhos estáveis e W confirmado.'
    except Exception as exc:r['erro']=repr(exc);r['traceback']=traceback.format_exc()
    finally:
        if e:
            try:
                EntradaJanela.keyUp(e,'w')
                if e.ponte and e.ponte.instalada and not e.ponte.incerta:e.ponte.mover(*d.snapshot()['player']['position'])
            except Exception as exc:r['erro_parada']=str(exc)
            try:e.finalizar()
            except Exception as exc:r['erro_finalizacao']=str(exc)
        if winmm:winmm.timeEndPeriod(1)
        if d:d.close()
        r['fim']=time.time()
        if args.execute:
            r['comparacao']=comparar(r.get('blocos',[]));salvar(pasta,'resultado.json',r)
            print(json.dumps(dict(pasta=str(pasta),erro=r.get('erro'),proximos=r.get('proximos'),comparacao=r['comparacao']),ensure_ascii=False,indent=1))
        elif r.get('erro'):
            salvar(pasta,'inspecao.json',r);print(json.dumps(dict(pasta=str(pasta),erro=r['erro']),ensure_ascii=False))


if __name__=='__main__':main()
