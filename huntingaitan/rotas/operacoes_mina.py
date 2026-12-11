"""Operacoes de interface da Mina com reconhecimento e confirmacao de transicoes."""
import ctypes,math,time
from ctypes import wintypes as w
from huntingaitan.rotas.interface_mina import InterfaceMina
from huntingaitan.rotas.mina_lenfer import dentro_mina,MAPA_MINA
from huntingaitan.entrada.entrada_segura import mover_cursor_fisico


def localizar_aviso(dados,avisos,tela):
    from huntingaitan.leitura.paineis_nativos import avisos_ausentes
    ausentes=avisos_ausentes(dados)
    return avisos.localizar(tela,ausentes=ausentes) if ausentes else avisos.localizar(tela)

def sair_grupo(dados,control,emitir,limite=120,dentro=dentro_mina,nome='Mina'):
    import keyboard,pydirectinput as entrada,mss
    from huntingaitan.visao.captura_aika import CapturaAika
    from huntingaitan.visao.avisos_hunt import DetectorAvisos,reconfirmar,reconfirmar_imagem
    segundo_plano=getattr(control,'background_keys',False)
    if segundo_plano:
        from huntingaitan.entrada.entrada_janela import EntradaJanela
        entrada=EntradaJanela(dados.hwnd,dados.pid)
    from huntingaitan.visao.captura_interface import captura_interface
    entrada.PAUSE=0;dados.u.GetForegroundWindow.restype=w.HWND
    detector=InterfaceMina();avisos=DetectorAvisos();inicio=time.monotonic();acao_em=0.;ultimo=None;ultimo_enviado=None;fora=0;erro_em=-100.
    reconfirmar_saida=detector.reconfirmar_saida if callable(getattr(type(detector),'reconfirmar_saida',None)) else detector.saida
    def ativo():return not control.stop.is_set() and not keyboard.is_pressed('f12') and (entrada.disponivel() if segundo_plano else dados.u.GetForegroundWindow()==dados.hwnd) and not control.pause.is_set()
    def clicar(p,botao='left'):
        if not ativo():return False
        if segundo_plano:return entrada.clique_sincrono(*p,time.sleep,button=botao)
        if not (entrada.mover_sem_cursor(*p) if segundo_plano else mover_cursor_fisico(entrada,*p)):return False
        time.sleep(.045)
        if not ativo():return False
        entrada.mouseDown(button=botao)
        try:time.sleep(.065)
        finally:entrada.mouseUp(button=botao)
        return True
    with captura_interface(dados,segundo_plano,mss,CapturaAika,isolada=segundo_plano) as cap:
        while not control.stop.is_set() and not keyboard.is_pressed('f12'):
            if time.monotonic()-inicio>limite:
                emitir(dict(event='log',message='Saida do grupo ainda nao confirmada; mantendo a etapa para nova tentativa.'));return False
            if not ativo():time.sleep(.1);continue
            try:
                s=dados.snapshot()
                detector.nome_personagem=s['player'].get('name','')
            except RuntimeError:time.sleep(.2);continue
            if s['player']['hp']<=0:
                control.reason='personagem_sem_vida';control.stop.set();return False
            if not dentro(s['player']['position']):
                fora+=1
                if fora>=3:
                    emitir(dict(event='cycle',state='save_confirmado',position=s['player']['position'],hp=s['player']['hp']/s['player']['hp_max'],segundos=round(time.monotonic()-inicio,3)));return True
                time.sleep(.15);continue
            fora=0
            try:
                tela=cap.capturar();aviso=localizar_aviso(dados,avisos,tela)
                if aviso and aviso['tipo'] in ['cte_elter','arena_elter','conversa_amigo','season_pass']:
                    ponto=reconfirmar_imagem(aviso,cap.capturar(),cap.area) if segundo_plano else reconfirmar(aviso)
                    if ponto and aviso['tipo']=='season_pass':
                        from huntingaitan.visao.season_pass import fechar_por_clique
                        fechar_por_clique(entrada,ponto,ativo,time.sleep)
                    elif ponto:clicar(ponto)
                    ultimo_enviado=None
                    time.sleep(.2);continue
                acao=detector.saida(tela)
                ordem={'abrir_menu_grupo':0,'sair_grupo':1,'confirmar_saida':2}
                if ultimo_enviado in ordem and acao['acao'] in ordem and ordem[acao['acao']]<ordem[ultimo_enviado]:
                    time.sleep(.05);continue
                # O menu seguinte já pode estar pronto. Contém repetição do
                # mesmo clique, sem impor 700 ms às mudanças confirmadas.
                if acao['acao']==ultimo_enviado and time.monotonic()<acao_em:
                    time.sleep(.05);continue
                if acao['acao']!=ultimo:
                    emitir(dict(event='cycle',state=acao['acao'],message='Saida do '+nome+': '+acao['acao']));ultimo=acao['acao']
                if 'ponto' in acao:
                    # Confirma o mesmo controle numa captura atual antes do clique.
                    atual=reconfirmar_saida(cap.capturar())
                    if atual['acao']!=acao['acao'] or 'ponto' not in atual or math.dist(atual['ponto'],acao['ponto'])>6:continue
                    p=atual['ponto'];absoluto=(cap.area['left']+p[0],cap.area['top']+p[1])
                    if clicar(absoluto,acao.get('botao','left')):
                        if callable(getattr(type(detector),'registrar_saida_enviada',None)):detector.registrar_saida_enviada(acao['acao'])
                        emitir(dict(event='cycle',state='clique_enviado',control=acao['acao'],point=absoluto,segundos=round(time.monotonic()-inicio,3)))
                        ultimo_enviado=acao['acao'];acao_em=time.monotonic()+.7
                else:time.sleep(.2)
            except (RuntimeError,OSError,ValueError) as e:
                if time.monotonic()-erro_em>=3:emitir(dict(event='log',message='Reconhecimento da saida indisponivel; aguardando sem clicar.',detail=str(e)));erro_em=time.monotonic()
                time.sleep(.2)
    return False

def entrar_elite(dados,control,emitir,limite=120):
    return entrar_dungeon(dados,control,emitir,limite)


def entrar_jardim(dados,control,emitir,limite=120):
    from huntingaitan.rotas.entrada_jardim import PORTAL
    from huntingaitan.rotas.interface_jardim import InterfaceJardim
    from huntingaitan.rotas.jardim_aereo import dentro_jardim
    return entrar_dungeon(dados,control,emitir,limite,portal=PORTAL,dentro=dentro_jardim,
                          spawn=(3351,3295),dificuldade=getattr(control,'jardim_difficulty','dificil'),nome='Jardim',interface=InterfaceJardim)


def entrar_dungeon(dados,control,emitir,limite=120,*,portal=None,dentro=dentro_mina,
                   spawn=(2850,3344),dificuldade='elite',nome='Mina',interface=None):
    import keyboard,pydirectinput as entrada,mss
    from huntingaitan.visao.captura_aika import CapturaAika
    from huntingaitan.visao.avisos_hunt import DetectorAvisos,reconfirmar,reconfirmar_imagem
    from huntingaitan.rotas.interface_mina import VerificadorElite
    from huntingaitan.rotas.entrada_mina import PORTAL as portal_mina
    PORTAL=portal or portal_mina
    def bloqueadores_da_porta(mobs,pos):
        if math.dist(pos,PORTAL)>8:return set()
        return {m['id'] for m in mobs if m.get('hostile') and m.get('hp',0)>0 and math.dist(m['position'],PORTAL)<=6 and math.dist(m['position'],pos)<=3}
    segundo_plano=getattr(control,'background_keys',False)
    if segundo_plano:
        from huntingaitan.entrada.entrada_janela import EntradaJanela
        entrada=EntradaJanela(dados.hwnd,dados.pid)
    from huntingaitan.visao.captura_interface import captura_interface
    entrada.PAUSE=0;dados.u.GetForegroundWindow.restype=w.HWND
    detector=(interface or InterfaceMina)();detector.dificuldade=dificuldade;verificador=VerificadorElite(dificuldade=dificuldade,auto_escala=getattr(control,'auto_ui_scale',True));avisos=DetectorAvisos();inicio=time.monotonic();acao_em=0.;ultimo=None;elite=False;confirmacoes=0;erro_em=-100.
    progresso_em=inicio;ferido_em=-float('inf');hp_anterior=None;control.bloqueadores_portal=set();verificar_mob_em=0.;altar_falhas=0;ultimo_portal_ponto=None;portal_fallback_em=0.
    selecao_pendente=None;selecao_prazo=0.;selecao_frames=0
    avisos_em=0.
    altar_binario_em=0.;portal_mina_em=0.;menu_mina_visto=False
    identidade_mina=(dados.pid,dados.hwnd)
    estado_mina=getattr(control,'mina_entrada_estado',None)
    fase_mina=0
    if nome=='Mina' and isinstance(estado_mina,dict) and estado_mina.get('cliente')==identidade_mina:
        menu_mina_visto=bool(estado_mina.get('menu'));fase_mina=estado_mina.get('fase',0);elite=bool(estado_mina.get('elite'))
    if nome=='Mina':detector.portal_permitido=not menu_mina_visto
    def memorizar_mina():
        control.mina_entrada_estado=dict(cliente=identidade_mina,menu=menu_mina_visto,fase=fase_mina,elite=elite)
    def permitir_acao_mina(acao):
        nonlocal menu_mina_visto,fase_mina
        if nome!='Mina':return True
        etapa=acao['acao']
        nivel={'abrir_portal':0,'entrar_mina_1':1,'selecionar_elite':2,'aguardar_calabouco':2,
               'confirmar_calabouco':3,'entrar_grupo_mazmorra':4,'aguardar_mazmorra':4}.get(etapa)
        if nivel is not None and nivel>=1:
            menu_mina_visto=True;fase_mina=max(fase_mina,nivel)
            detector.portal_permitido=False;memorizar_mina()
        if etapa=='abrir_portal' and menu_mina_visto:return False
        return nivel is None or nivel>=fase_mina
    reconhecer=detector.entrada_rapida if callable(getattr(type(detector),'entrada_rapida',None)) else detector.entrada
    def ativo():return not control.stop.is_set() and not keyboard.is_pressed('f12') and (entrada.disponivel() if segundo_plano else dados.u.GetForegroundWindow()==dados.hwnd) and not control.pause.is_set()
    def clicar(p,duplo=False,confirmar=None):
        if not ativo():return False
        if segundo_plano and confirmar is None:
            return entrada.clique_sincrono(*p,time.sleep,duplo=True) if duplo else entrada.clique_sincrono(*p,time.sleep)
        if not (entrada.mover_sem_cursor(*p) if segundo_plano else mover_cursor_fisico(entrada,*p)):return False
        time.sleep(.045)
        for i in range(2 if duplo else 1):
            if not ativo() or confirmar is not None and not confirmar():return False
            # PostMessage nao sintetiza WM_LBUTTONDBLCLK a partir de dois downs.
            if segundo_plano and duplo and i==1:entrada.mouseDown(duplo=True)
            else:entrada.mouseDown()
            try:time.sleep(.065)
            finally:entrada.mouseUp()
            if duplo:time.sleep(.10)
        return True
    try:
        cena_inicial=dados.cena_validada();mapa_inicial=dados.u32(cena_inicial+0x38)
    except (RuntimeError,AttributeError):
        cena_inicial=None;mapa_inicial=None
    contexto=captura_interface(dados,segundo_plano,mss,CapturaAika,isolada=segundo_plano)
    nativa=None;confirmacoes_nativas=0;nativa_mina=None
    if nome=='Mina' and segundo_plano:
        from huntingaitan.rotas.entrada_mina_nativa import EntradaMinaNativa
        from huntingaitan.visao.captura_adiada import CapturaAdiada
        nativa_mina=EntradaMinaNativa(dados,emitir)
        contexto=CapturaAdiada(contexto)
    posicao_inicial=None
    if nome=='Jardim':control.jardim_entrada_confirmada=None
    def registrar_confirmacao(player,origem):
        if nome=='Jardim':
            from huntingaitan.rotas.confirmacao_entrada_jardim import registrar_entrada
            registrar_entrada(dados,control,dificuldade,player,origem=origem)
        elif nome=='Mina':control.mina_entrada_estado=None
    if nome=='Jardim' and segundo_plano:
        from huntingaitan.rotas.entrada_jardim_nativa import EntradaJardimNativa
        from huntingaitan.visao.captura_adiada import CapturaAdiada
        nativa=EntradaJardimNativa(dados,dificuldade,emitir)
        contexto=CapturaAdiada(contexto)
    with contexto as cap:
        while not control.stop.is_set() and not keyboard.is_pressed('f12'):
            if time.monotonic()-inicio>limite:
                emitir(dict(event='log',message='Entrada '+nome+' '+dificuldade+' ainda nao confirmada; tentando novamente sem registrar conclusao.'));return False
            if not ativo():time.sleep(.1);continue
            try:s=dados.snapshot()
            except RuntimeError:time.sleep(.2);continue
            if posicao_inicial is None:posicao_inicial=tuple(s['player']['position'])
            if s['player']['hp']<=0:
                control.reason='personagem_sem_vida';control.stop.set();return False
            try:
                if nativa_mina and nativa_mina.confirmada and dentro(s['player']['position']) and math.dist(s['player']['position'],spawn)<=15:
                    from huntingaitan.rotas.entrada_mina_nativa import transicao_confirmada
                    mapa_atual=dados.u32(dados.cena_validada()+0x38)
                    grupo_e_spawn=transicao_confirmada(nativa_mina,s['player']['position'],posicao_inicial,spawn)
                    if grupo_e_spawn or mapa_atual==MAPA_MINA and mapa_inicial is not None and mapa_atual!=mapa_inicial:
                        confirmacoes_nativas+=1
                        if confirmacoes_nativas>=2:
                            registrar_confirmacao(s['player'],'grupo_nativo_e_spawn' if grupo_e_spawn else 'selecao_nativa_e_mapa_mina')
                            emitir(dict(event='cycle',state='elite_confirmado',position=s['player']['position'],origem='memoria',message='Mina Elite confirmada por grupo nativo e duas posições no spawn.' if grupo_e_spawn else 'Mina Elite confirmada por seleção nativa, troca de mapa e duas posições no spawn.',segundos=round(time.monotonic()-inicio,3)))
                            return True
                        time.sleep(.1);continue
                    confirmacoes_nativas=0
                if nativa:
                    from huntingaitan.rotas.confirmacao_entrada_jardim import transicao_nativa_confirmada
                    if transicao_nativa_confirmada(nativa,s['player']['position'],posicao_inicial,spawn):
                        confirmacoes_nativas+=1
                        if confirmacoes_nativas>=2:
                            registrar_confirmacao(s['player'],'selecao_e_transicao_nativas')
                            emitir(dict(event='cycle',state='elite_confirmado' if dificuldade=='elite' else 'dificil_confirmado',position=s['player']['position'],message='Entrada do Jardim confirmada pela dificuldade nativa e duas posições no spawn, sem OCR.',segundos=round(time.monotonic()-inicio,3)))
                            return True
                        time.sleep(.1);continue
                    confirmacoes_nativas=0
                # A seleção já foi conferida em dois frames. Depois da troca
                # de mapa, duas posições no spawn confirmam a transição sem
                # esperar o WGC antigo nem inicializar outro OCR na carga.
                if nome=='Jardim' and elite and dentro(s['player']['position']) and math.dist(s['player']['position'],spawn)<=15:
                    mapa_atual=dados.u32(dados.cena_validada()+0x38) if mapa_inicial is not None else None
                    if mapa_atual is not None and mapa_atual!=mapa_inicial:
                        confirmacoes+=1
                        if confirmacoes>=2:
                            registrar_confirmacao(s['player'],'selecao_e_troca_mapa')
                            emitir(dict(event='cycle',state='elite_confirmado' if dificuldade=='elite' else 'dificil_confirmado',position=s['player']['position'],message='Entrada '+nome+' confirmada por seleção da dificuldade, troca de mapa e duas posições no spawn.',segundos=round(time.monotonic()-inicio,3)))
                            return True
                        time.sleep(.1);continue
                if nativa and not dentro(s['player']['position']):
                    if time.monotonic()>=verificar_mob_em:
                        verificar_mob_em=time.monotonic()+.4
                        perto=dados.listar_mobs(s['player']['position'],3,s['player'])
                        bloqueadores=bloqueadores_da_porta(perto,s['player']['position'])
                        if bloqueadores:
                            control.bloqueadores_portal=bloqueadores
                            emitir(dict(event='cycle',state='liberar_entrada',message='Hostil junto ao portal; entrada nativa interrompida.',target_ids=sorted(bloqueadores)))
                            return False
                    fase=nativa.passo()
                    if fase:
                        elite=nativa.confirmada
                        time.sleep(.08);continue
                if nativa_mina and not dentro(s['player']['position']):
                    if nativa_mina.passo():
                        menu_mina_visto=True;detector.portal_permitido=False
                        fase_mina=max(fase_mina,2);elite=nativa_mina.confirmada;memorizar_mina()
                        time.sleep(.08);continue
                tela=cap.capturar()
                if dentro(s['player']['position']):
                    try:mapa_atual=dados.u32(dados.cena_validada()+0x38)
                    except (RuntimeError,AttributeError):mapa_atual=None
                    mapa_trocou=mapa_inicial is not None and mapa_atual is not None and mapa_atual!=mapa_inicial
                    leitura_dificil=verificador.confirmar(tela)
                    # A posição dentro dos limites do Jardim + troca do mapa
                    # é uma confirmação mais forte que o OCR do indicador,
                    # que pode ficar ilegível em segundo plano.
                    perto_spawn=math.dist(s['player']['position'],spawn)<=15
                    correto=(leitura_dificil or mapa_trocou and perto_spawn) if nome=='Jardim' else perto_spawn and (leitura_dificil or mapa_trocou)
                    confirmacoes=confirmacoes+1 if correto else 0
                    if confirmacoes>=2:
                        registrar_confirmacao(s['player'],'indicador_e_posicao')
                        if mapa_trocou and not leitura_dificil:
                            emitir(dict(event='log',message='Jardim confirmado por troca de mapa e posição; mantendo a dificuldade selecionada apesar do OCR ilegível.',leitura_interface=verificador.diagnostico))
                        else:
                            emitir(dict(event='log',message='Indicador '+dificuldade+' reconhecido; leitura da escala ajustada.',leitura_interface=verificador.diagnostico))
                        emitir(dict(event='cycle',state='elite_confirmado' if dificuldade=='elite' else 'dificil_confirmado',position=s['player']['position'],message='Nova entrada '+nome+' '+dificuldade+' confirmada por posicao e indicador do jogo.'));return True
                    time.sleep(.2);continue
                # O altar pode deixar o personagem no centro da célula
                # vizinha (até ~5 unidades do ponto cadastrado). O ciclo já
                # confirmou essa chegada; não descarte a tentativa de clique
                # por ainda usar o limite antigo de 3,5.
                if math.dist(s['player']['position'],PORTAL)>(7 if nome=='Jardim' else 8):
                    if nome=='Mina' and math.dist(s['player']['position'],PORTAL)>12:
                        control.mina_entrada_estado=None
                    # Depois de enviar o duplo clique, o cliente pode corrigir
                    # a posição alguns metros enquanto abre o menu. Não
                    # abandone a tentativa nesse instante; aguarde a interface
                    # mudar e deixe o detector confirmar a entrada.
                    if nome=='Jardim' and ultimo in ('abrir_portal','selecionar_dificil','selecionar_elite','confirmar_calabouco','entrar_grupo_mazmorra'):
                        time.sleep(.2);continue
                    emitir(dict(event='log',message='Personagem fora do alcance do portal; retomando aproximacao por coordenadas.'));return False
                hp=s['player']['hp'];agora=time.monotonic()
                if agora>=verificar_mob_em:
                    verificar_mob_em=agora+.4
                    perto=dados.listar_mobs(s['player']['position'],3,s['player'])
                    bloqueadores=bloqueadores_da_porta(perto,s['player']['position'])
                    if bloqueadores:
                        control.bloqueadores_portal=bloqueadores
                        emitir(dict(event='cycle',state='liberar_entrada',message='Mob colado a porta; liberando o acesso antes de entrar na DG.',target_ids=sorted(bloqueadores)));return False
                if hp_anterior is not None and hp<hp_anterior:ferido_em=agora
                hp_anterior=hp
                if agora-progresso_em>=5 and agora-ferido_em<=3:
                    mobs=dados.listar_mobs(s['player']['position'],4,s['player'])
                    control.bloqueadores_portal={m['id'] for m in mobs if m['hostile'] and m['hp']>0 and math.dist(m['position'],PORTAL)<=8}
                    if control.bloqueadores_portal:
                        emitir(dict(event='cycle',state='liberar_entrada',message='Acesso ao portal sem progresso e recebendo dano; combatendo somente os hostis junto da entrada.'));return False
                if time.monotonic()<acao_em:time.sleep(.1);continue
                aviso=None
                if nome!='Jardim' or time.monotonic()>=avisos_em:
                    aviso=localizar_aviso(dados,avisos,tela)
                    avisos_em=time.monotonic()+2.
                if aviso and aviso['tipo'] in ['cte_elter','arena_elter','conversa_amigo','season_pass']:
                    ponto=reconfirmar_imagem(aviso,cap.capturar(),cap.area) if segundo_plano else reconfirmar(aviso)
                    if ponto and aviso['tipo']=='season_pass':
                        from huntingaitan.visao.season_pass import fechar_por_clique
                        fechar_por_clique(entrada,ponto,ativo,time.sleep)
                    elif ponto:clicar(ponto)
                    time.sleep(.2);continue
                if selecao_pendente is not None:
                    from huntingaitan.rotas.interface_jardim import estado_selecao_aba
                    estado_selecao,selecao_frames=estado_selecao_aba(detector.selecao_confirmada(tela,selecao_pendente),selecao_frames,time.monotonic(),selecao_prazo)
                    if estado_selecao=='confirmada':
                        elite=True;selecao_pendente=None
                        emitir(dict(event='log',message='Seleção da dificuldade confirmada pela aba em duas capturas.',dificuldade=dificuldade))
                    elif estado_selecao=='aguardar':
                        time.sleep(.15);continue
                    else:
                        elite=False;selecao_pendente=None
                        emitir(dict(event='log',message='Clique de dificuldade sem confirmação; repetindo somente a seleção.',dificuldade=dificuldade))
                acao=reconhecer(tela,elite)
                if not permitir_acao_mina(acao):time.sleep(.15);continue
                if segundo_plano and nome=='Mina' and not menu_mina_visto and acao['acao'] in ('aguardar_portal','abrir_portal') and time.monotonic()>=portal_mina_em:
                    from huntingaitan.rotas.interacao_portal_mina import buscar_portal
                    portal_mina_em=time.monotonic()+6.
                    try:
                        entidade_portal=buscar_portal(dados)
                        if entidade_portal:
                            from huntingaitan.entrada.ponte_camera import PonteCamera
                            ponte_portal=PonteCamera(dados)
                            try:resposta=ponte_portal.interagir_portal_mina(entidade_portal)
                            finally:ponte_portal.close()
                            detector.portal_interagido=True
                            elite=False
                            emitir(dict(event='cycle',state='portal_mina_interagido',npc_id=entidade_portal['id'],message='Interação enviada à entidade da primeira Mina pela thread do jogo.',resposta=resposta.get('resultado')))
                            acao_em=time.monotonic()+.3;continue
                    except (RuntimeError,OSError,ValueError) as e:
                        emitir(dict(event='log',message='Interação nativa da Mina indisponível; mantendo alternativa visual.',detail=str(e)))
                if segundo_plano and nome=='Jardim' and acao['acao']=='aguardar_portal' and time.monotonic()>=altar_binario_em:
                    # O nome do NPC pode ficar atrás do minimapa. A mesma
                    # interação já validada usa a entidade, não o pixel do
                    # cenário. O ponto central só compõe o LPARAM da janela.
                    from huntingaitan.rotas.interacao_altar import buscar_altar
                    altar=buscar_altar(dados)
                    if altar:
                        acao=dict(acao='abrir_portal',ponto=(round(cap.area['width']*.5),round(cap.area['height']*.45)),duplo=True,origem='binaria',altar=altar)
                        altar_binario_em=time.monotonic()+1.5
                if acao['acao']!=ultimo:
                    emitir(dict(event='cycle',state=acao['acao'],message='Entrada '+nome+': '+acao['acao']));ultimo=acao['acao'];progresso_em=time.monotonic()
                if 'ponto' not in acao:
                    texto_erro=getattr(detector,'texto_erro',None)
                    if isinstance(texto_erro,str) and texto_erro and time.monotonic()-erro_em>=3:
                        emitir(dict(event='log',message='OCR alternativo da entrada indisponivel; mantendo reconhecimento por modelos.',detail=texto_erro));erro_em=time.monotonic()
                    # Se o altar foi reconhecido em uma captura e sumiu na
                    # seguinte, reaproveita o último ponto validado enquanto
                    # o personagem continua junto ao portal.
                    agora_fallback=time.monotonic()
                    if nome=='Jardim' and acao['acao']=='aguardar_portal' and ultimo_portal_ponto is not None and agora_fallback>=portal_fallback_em and math.dist(s['player']['position'],PORTAL)<=10:
                        emitir(dict(event='log',message='Marcador do altar oscilou; repetindo o duplo clique no ultimo ponto visual valido.'))
                        if clicar(ultimo_portal_ponto,True):
                            portal_fallback_em=agora_fallback+.8;acao_em=agora_fallback+.7
                    time.sleep(.2);continue
                nova_tela=cap.capturar()
                if acao.get('origem')=='binaria':
                    # Um menu que surgiu entre frames tem prioridade. Não
                    # interage novamente para fechá-lo.
                    atual=reconhecer(nova_tela,elite)
                    if atual['acao'] not in ('aguardar_portal','abrir_portal'):continue
                    from huntingaitan.rotas.interacao_altar import buscar_altar
                    if buscar_altar(dados)!=acao['altar']:continue
                    atual=acao
                else:
                    atual=detector.reconfirmar(nova_tela,acao,elite) if hasattr(detector,'reconfirmar') else reconhecer(nova_tela,elite)
                if not permitir_acao_mina(atual):continue
                if atual['acao']!=acao['acao'] or 'ponto' not in atual or math.dist(atual['ponto'],acao['ponto'])>6:continue
                p=atual['ponto'];absoluto=(cap.area['left']+p[0],cap.area['top']+p[1])
                if nome=='Jardim' and acao['acao']=='abrir_portal':ultimo_portal_ponto=absoluto
                conferir_clique=None
                if segundo_plano and nome=='Jardim' and acao['acao']=='abrir_portal':
                    from huntingaitan.rotas.interacao_altar import buscar_altar,localizar_altar_clicavel,altar_sob_cursor
                    altar_mem=buscar_altar(dados)
                    if altar_mem and entrada._posicionar(absoluto[0],absoluto[1]):
                        try:
                            from huntingaitan.entrada.ponte_camera import PonteCamera
                            ponte_tmp=PonteCamera(dados)
                            try:
                                resposta_altar=ponte_tmp.interagir_altar(altar_mem)
                                altar_falhas=0;elite=False
                                emitir(dict(event='cycle',state='altar_interagido_ponte',point=absoluto,npc_id=altar_mem['id'],resposta=resposta_altar.get('resultado')))
                                acao_em=time.monotonic()+.2;continue
                            finally:ponte_tmp.close()
                        except (RuntimeError,OSError,ValueError) as e:
                            emitir(dict(event='log',message='Interacao via ponte indisponivel: '+str(e)))
                    achado=localizar_altar_clicavel(dados,entrada,cap,p,ativo)
                    if not achado:
                        altar_falhas+=1
                        if altar_falhas<3:
                            emitir(dict(event='log',message='Altar ainda nao confirmado sob o cursor; nenhum clique enviado.',tentativa=altar_falhas))
                            acao_em=time.monotonic()+.3;continue
                        emitir(dict(event='log',message='Confirmacao interna do altar indisponivel; usando ponto visual reconfirmado para abrir o portal.',tentativa=altar_falhas))
                        absoluto=(cap.area['left']+p[0],cap.area['top']+p[1])
                        conferir_clique=None
                    else:
                        altar_falhas=0
                        absoluto=achado['ponto']
                        confirmado=altar_sob_cursor(dados)
                        if not confirmado or confirmado['ref']!=achado['altar']['ref']:continue
                        emitir(dict(event='cycle',state='altar_clicavel_confirmado',point=absoluto,npc_id=confirmado['id']))
                        def conferir_clique():
                            alvo=altar_sob_cursor(dados)
                            return bool(alvo and alvo['ref']==confirmado['ref'] and alvo['id']==confirmado['id'])
                if clicar(absoluto,acao.get('duplo',False),conferir_clique):
                    if nome=='Jardim' and acao['acao']=='abrir_portal':altar_falhas=0
                    if acao['acao'] in ['selecionar_elite','selecionar_dificil']:
                        if nome=='Jardim' and hasattr(detector,'selecao_confirmada'):
                            selecao_pendente=dict(atual);selecao_prazo=time.monotonic()+2.5;selecao_frames=0
                        else:elite=True
                    elif acao['acao'] in ['abrir_portal','entrar_mina_1','entrar_jardim']:elite=False
                    if nome=='Mina':memorizar_mina()
                    emitir(dict(event='cycle',state='clique_enviado',control=acao['acao'],point=absoluto))
                    acao_em=time.monotonic()+(.2 if interface is not None else 1.)
            except (RuntimeError,OSError,ValueError) as e:
                if time.monotonic()-erro_em>=3:emitir(dict(event='log',message='Reconhecimento da entrada indisponivel; aguardando sem clicar.',detail=str(e)));erro_em=time.monotonic()
                time.sleep(.2)
    return False
