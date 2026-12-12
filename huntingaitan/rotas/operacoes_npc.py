"""Interacao visual com reparo confirmado pelo saldo e vendas verificadas."""
import math,time,re,sqlite3
from contextlib import contextmanager
from pathlib import Path
from huntingaitan.leitura.inventario import ler_inventario,equipamento_candidato,nome_item,precisa_reparar
from huntingaitan.rotas.servico_npc import NPC,TransacaoNPC,normalizar,durabilidade,nome_corresponde
from huntingaitan.rotas.validacao_menu_npc import GuardaMenuNPC,MenuNPCInterrompido

@contextmanager
def captura_servico(dados,segundo_plano,mss,normal):
    if segundo_plano:
        # Mesma captura usada pela Liola: callbacks nativos do WGC ficam
        # fora do processo que injeta e envia as ações para a thread do jogo.
        from huntingaitan.visao.captura_isolada import CapturaIsolada
        with CapturaIsolada(dados.hwnd,dados.pid) as cap:yield cap
    else:
        from huntingaitan.visao.captura_interface import captura_interface
        with captura_interface(dados,False,mss,normal) as cap:yield cap

@contextmanager
def ponte_servico(dados,segundo_plano):
    if not segundo_plano:
        yield None
        return
    from huntingaitan.entrada.ponte_camera import PonteCamera
    ponte=PonteCamera(dados)
    try:yield ponte
    finally:ponte.close()

# Itens cuja pergunta de venda nao foi lida em duas visitas (ex.: Varita Allencure
# no cliente de 25/11). Cada tentativa custava ~24 s por item em todo retorno a
# cidade. Guardado no controle da caca: vale enquanto ela durar.
LIMITE_FALHAS_VENDA=2

def _guardar_pergunta_ilegivel(item,imagem):
    """Uma imagem por item, para entender depois por que a pergunta nao foi lida."""
    try:
        import cv2,re
        from huntingaitan.recursos import RAIZ
        pasta=RAIZ/'app_sessions'/'venda_ilegivel';pasta.mkdir(parents=True,exist_ok=True)
        arquivo=pasta/(re.sub(r'[^\w-]+','_',item)[:60]+'.png')
        if imagem is not None and not arquivo.exists():cv2.imwrite(str(arquivo),imagem)
    except Exception:pass

def _falhas_venda(control):
    falhas=getattr(control,'venda_falhou',None)
    if falhas is None:
        falhas={}
        try:control.venda_falhou=falhas
        except AttributeError:pass
    return falhas

def reparar_e_vender(dados,control,emitir,limite=360,*,npc=None,modo='completo',todos_drops=False,equipamentos_por_memoria=False):
    if modo not in ('completo','reparar','vender'):raise ValueError('Etapa de serviço NPC desconhecida')
    nome_npc=npc['nome'] if npc else 'Luis Mandez'
    prazo=time.monotonic()+limite
    sessao={'vendidos':0,'reparado':modo=='vender'}
    for tentativa in range(4):
        try:return _reparar_e_vender(dados,control,emitir,prazo,sessao,npc=npc,modo=modo,todos_drops=todos_drops,equipamentos_por_memoria=equipamentos_por_memoria)
        except MenuNPCInterrompido:
            emitir(dict(event='log',message='Reabrindo '+nome_npc+' após interrupção; lendo novamente opções e mochila.',tentativa=tentativa+1))
    if not control.stop.is_set():control.reason='servico_npc_nao_confirmado'
    emitir(dict(event='log',message='Avisos repetidos impediram a reabertura de '+nome_npc+'; nenhuma confirmação reutilizada.'))
    return False


def _reparar_e_vender(dados,control,emitir,prazo,sessao,*,npc=None,modo='completo',todos_drops=False,equipamentos_por_memoria=False):
    import keyboard,mss,pydirectinput as entrada
    from huntingaitan.visao.captura_aika import CapturaAika
    from huntingaitan.rotas.interface_npc import InterfaceNPC
    from huntingaitan.entrada.entrada_segura import mover_cursor_fisico,liberar_tecla
    from huntingaitan.visao.avisos_hunt import DetectorAvisos
    segundo_plano=getattr(control,'background_keys',False)
    if segundo_plano:
        from huntingaitan.entrada.entrada_janela import EntradaJanela
        entrada=EntradaJanela(dados.hwnd,dados.pid)
    fase='inicio';ultima_imagem=None;ultima_verificacao=-10
    nome_npc=npc['nome'] if npc else 'Luis Mandez';posicao_npc=npc['posicao'] if npc else NPC
    prefixo='mina' if npc else 'jardim'
    ui=InterfaceNPC();ui.nome_npc=nome_npc;avisos=DetectorAvisos();tx=TransacaoNPC();tx.vendidos=sessao['vendidos'];entrada.PAUSE=0
    if todos_drops:
        from huntingaitan.rotas.venda_mina import candidato,ler_item,diminuiu
    elif npc or equipamentos_por_memoria:
        from huntingaitan.rotas.venda_mina import candidato_equipamento as candidato
    else:candidato=equipamento_candidato
    def ativo():return not control.stop.is_set() and not keyboard.is_pressed('f12') and not control.pause.is_set() and (entrada.disponivel() if segundo_plano else dados.u.GetForegroundWindow()==dados.hwnd)
    def log(m,**kw):emitir(dict(event='log',message=m,**kw))
    catalogo=None
    if equipamentos_por_memoria and modo!='reparar':
        try:
            from huntingaitan.rotas.catalogo_vendas import CatalogoVendas
            catalogo=CatalogoVendas()
        except (sqlite3.Error,OSError) as e:log('Histórico indisponível; identificação por memória continua ativa.',detail=str(e))
    with captura_servico(dados,segundo_plano,mss,CapturaAika) as cap, ponte_servico(dados,segundo_plano) as ponte:
        def validar():
            nonlocal prazo
            pausa_log=0.
            while not ativo():
                if control.stop.is_set() or keyboard.is_pressed('f12'):raise InterruptedError('Operacao interrompida')
                if time.monotonic()-pausa_log>=5:
                    motivo=getattr(entrada,'motivo_indisponivel',lambda:None)() if segundo_plano else None
                    log('Serviço do NPC pausado; aguardando o Aika ficar disponível.',motivo=motivo);pausa_log=time.monotonic()
                time.sleep(.1);prazo+=.1
            if time.monotonic()>prazo:raise TimeoutError('Servico do NPC excedeu o prazo sem confirmacao')
            p=dados.snapshot()['player']
            if p['hp']<=0:raise RuntimeError('Personagem sem vida durante servico do NPC')
            if math.dist(p['position'],posicao_npc)>10:raise RuntimeError('Personagem saiu do alcance de '+nome_npc)
        def fechar_nativo():
            if not ponte:return False
            fechar=getattr(ponte,'fechar_passe',None)
            if fechar and fechar() is True:return True
            return ponte.cancelar_cte() is True
        def clicar_absoluto(p):
            validar()
            if segundo_plano:return entrada.clique_sincrono(*p,time.sleep)
            if not mover_cursor_fisico(entrada,*p):return False
            entrada.mouseDown()
            try:time.sleep(.06)
            finally:entrada.mouseUp()
            return True
        from huntingaitan.leitura.paineis_nativos import avisos_ausentes
        guarda=GuardaMenuNPC(cap,ui,avisos,fechar_nativo,clicar_absoluto,validar,log,esperar=time.sleep,ausentes_nativos=lambda:avisos_ausentes(dados))
        def tela(forcar_avisos=False,verificar_avisos=True):
            nonlocal ultima_imagem,ultima_verificacao
            visual=forcar_avisos or (verificar_avisos and time.monotonic()-ultima_verificacao>=2.5)
            ultima_imagem=guarda.conferir(visual)
            # Sondagem nativa sem aviso retorna None de propósito. Os controles
            # da loja ainda precisam de quadro novo, sem repetir OCR de avisos
            # nem reaproveitar uma imagem anterior ao clique/transação.
            if ultima_imagem is None:ultima_imagem=cap.capturar()
            if visual:ultima_verificacao=time.monotonic()
            return ultima_imagem
        def mover(p):
            if not ativo():raise RuntimeError('Aika perdeu o foco antes do movimento do cursor')
            if not (entrada.mover_sem_cursor(cap.area['left']+p[0],cap.area['top']+p[1]) if segundo_plano else mover_cursor_fisico(entrada,cap.area['left']+p[0],cap.area['top']+p[1])):
                raise RuntimeError('Windows nao confirmou a posicao fisica do cursor')
            return True
        def clicar(p,botao='left',duplo=False,transacao=False,conferir=None):
            # Alt/Shift, pausa ou minimização podem começar após a captura.
            # Ainda não enviamos nada: espera e obtém outro quadro em vez de
            # retornar False e encerrar todo o ciclo sem uma causa registrada.
            while True:
                imagem=tela(True)
                if conferir and conferir(imagem) is False:return False
                if ativo():break
            if transacao:guarda.transacao_enviada=True
            if segundo_plano:
                ok=entrada.clique_sincrono(cap.area['left']+p[0],cap.area['top']+p[1],time.sleep,button=botao)
                if not ok:raise RuntimeError('Thread da janela não confirmou o clique do serviço NPC.')
                return True
            if not mover(p):return False
            time.sleep(.04)
            for _ in range(2 if duplo else 1):
                if not ativo():raise RuntimeError('Aika perdeu o foco antes do clique')
                entrada.mouseDown(button=botao)
                try:time.sleep(.06)
                finally:entrada.mouseUp(button=botao)
                time.sleep(.07)
            return True
        def buscar(fn,segundos=12,verificar_avisos=True):
            fim=time.monotonic()+segundos;ultima_leitura=False
            while True:
                im=tela(verificar_avisos=verificar_avisos);r=fn(im)
                if r:return r
                # O OCR do primeiro quadro ainda em animação pode consumir
                # o prazo inteiro. Uma última imagem nova evita declarar
                # ausente o controle que já apareceu enquanto a leitura rodava.
                if time.monotonic()>=fim:
                    if ultima_leitura:return None
                    ultima_leitura=True
                time.sleep(.1)
        def afastar_tooltip():
            # O hover do equipamento cobre preço/botões da pergunta, inclusive
            # em segundo plano. Só move na janela; não confirma nem fecha nada.
            if ultima_imagem is not None:
                validar()
                mover((ultima_imagem.shape[1]//2,8))
                time.sleep(.04)
        def abrir_menu(opcao):
            inicio_menu=time.monotonic()
            # O realce da opção muda o fundo do modelo. Confere também o texto
            # antes de interagir: repetir a interação fecha um menu já aberto.
            im=tela();p=ui.menu(im,opcao,'existente' if npc else True)
            log('Conferência inicial do menu de '+nome_npc+'.',opcao=opcao,ponto=p,segundos=round(time.monotonic()-inicio_menu,3))
            if not p:
                if segundo_plano:
                    from huntingaitan.leitura.npc_luis import localizar_luis
                    # Interação aceita não significa menu aberto. O Luis pode
                    # consumir a primeira ação apenas selecionando o NPC.
                    # Reconsulta a tela entre ações, sem repetir transações.
                    for tentativa in range(5):
                        # O menu pode aparecer logo depois do último frame da
                        # espera. Interagir de novo nesse caso o fecharia.
                        p=ui.menu(tela(verificar_avisos=False),opcao,False)
                        if p:break
                        if npc:
                            from huntingaitan.leitura.npc_mina import localizar_npc_mina
                            entidade_npc=localizar_npc_mina(dados,npc['funcao'])
                        else:entidade_npc=localizar_luis(dados)
                        inicio_interacao=time.monotonic()
                        resposta=ponte.interagir_npc_mina(entidade_npc) if npc else ponte.interagir_luis(entidade_npc)
                        log('Interação com '+nome_npc+' enviada pela identidade na thread do cliente.',npc_id=entidade_npc['id'],resposta=resposta,tentativa=tentativa+1)
                        # Aqui apenas observamos: uma varredura de avisos de
                        # vários segundos não deve consumir o prazo do menu.
                        # CTE nativo segue ativo; antes do clique há uma nova
                        # captura com verificação visual obrigatória.
                        p=buscar(lambda t:ui.menu(t,opcao,bool(npc)),segundos=3.5 if npc else 2.5,verificar_avisos=False)
                        log('Resposta visual da abertura de '+nome_npc+'.',opcao=opcao,tentativa=tentativa+1,encontrado=bool(p),segundos=round(time.monotonic()-inicio_interacao,3))
                        if p:break
                else:
                    p=ui.npc(im)
                    if not p:raise RuntimeError(nome_npc+' não reconhecido na tela')
                    if not clicar(p,duplo=True):return False
                    p=buscar(lambda t:ui.menu(t,opcao))
            if not p:raise RuntimeError('Opcao do NPC nao reconhecida: '+opcao)
            # A conversa desliza durante a abertura. Uma opção que mudou de
            # posição ainda não autoriza clicar, mas também não é falha fatal.
            # Exige estabilidade em quadros novos e reconfirma no clique final.
            anterior=p;fim_menu=time.monotonic()+3
            while time.monotonic()<fim_menu:
                atual=ui.menu(tela(True),opcao)
                if atual and anterior and math.dist(atual,anterior)<=3:
                    def mesmo_menu(im):
                        ponto=ui.menu(im,opcao)
                        return bool(ponto and math.dist(ponto,atual)<=3)
                    if clicar(atual,conferir=mesmo_menu):
                        log('Opção estável do NPC acionada.',npc=nome_npc,opcao=opcao,ponto=atual,segundos=round(time.monotonic()-inicio_menu,3))
                        return True
                anterior=atual
                time.sleep(.04)
            raise RuntimeError('Menu do NPC não estabilizou para o clique; nenhuma opção acionada')
        def loja():
            atual=ui.loja(tela(),False)
            if atual:return atual
            if not abrir_menu('loja'):raise RuntimeError('Nao foi possivel abrir a Tienda')
            atual=buscar(lambda t:ui.loja(t,False))
            if not atual:raise RuntimeError('Tienda e saldo do inventario nao confirmados')
            return atual
        def cancelar_pergunta():
            anterior=None;fim_cancelar=time.monotonic()+4
            while time.monotonic()<fim_cancelar:
                ponto=ui.cancelar_venda_pendente(tela(True))
                if ponto and anterior and math.dist(ponto,anterior)<=3:
                    def mesmo_cancelar(im):
                        novo=ui.cancelar_venda_pendente(im)
                        return bool(novo and math.dist(novo,ponto)<=3)
                    if clicar(ponto,conferir=mesmo_cancelar):
                        def cancelada(im):
                            titulo=getattr(ui,'pergunta_venda_presente',None)
                            if titulo and titulo(im):return None
                            return ui.loja(im,False) if ui.cancelar_venda_pendente(im) is None else None
                        return buscar(cancelada,3)
                anterior=ponto;time.sleep(.04)
            return None
        try:
            emitir(dict(event='cycle',state=prefixo+('_npc_vender' if modo=='vender' else '_npc_reparar'),message=('Preparando venda em ' if modo=='vender' else 'Conferindo reparo em ')+nome_npc+'.'))
            if modo=='reparar':
                # Durabilidade vem da memoria. Sem nada a reparar, nenhuma janela e
                # aberta nem clicada; as conferencias de tela (OCR no Wine, ~25 s
                # cada) so atrasariam o retorno a DG.
                estado_inicial=ler_inventario(dados)
                if sessao['reparado'] or not precisa_reparar(dados,estado_inicial):
                    tx.preparar_reparo(estado_inicial['ouro'],0);tx.confirmar_reparo(estado_inicial['ouro'],True)
                    sessao['reparado']=True
                    log('Equipamentos já reparados; etapa de reparo dispensada.')
                    emitir(dict(event='cycle',state='mina_reparo_concluido',message='Reparo confirmado em '+nome_npc+'.'));return True
            inicial=tela()
            afastar_tooltip()
            inicial=tela()
            # Sem nenhuma janela do NPC aberta, as conferencias de pergunta pendente
            # e de loja aberta (cada uma um OCR de tela no Wine) sao dispensadas.
            limpo=bool(getattr(ui,'nada_aberto',lambda t:False)(inicial))
            pendente=None if limpo else ui.dialogo(inicial,'venda')
            if not limpo and not pendente and hasattr(ui,'cancelar_venda_pendente'):
                cancelar=ui.cancelar_venda_pendente(inicial)
                if cancelar:pendente=dict(cancelar=cancelar)
            if pendente:
                if not cancelar_pergunta():raise RuntimeError('Pergunta anterior não fechou; nenhuma nova venda enviada')
                inicial=tela()
                log('Pergunta de venda anterior cancelada; conferindo novamente a mochila.')
            reparo_pendente=None if limpo else ui.dialogo(inicial,'reparo')
            if reparo_pendente:
                clicar(reparo_pendente['cancelar'])
                time.sleep(.2)
                log('Pergunta de reparo anterior cancelada; conferindo novamente custo e equipamentos.')
            fase='abrir_reparo';estado_inicial=ler_inventario(dados);saldo=estado_inicial['ouro']
            if sessao['reparado'] or not precisa_reparar(dados,estado_inicial):
                tx.preparar_reparo(saldo,0);tx.confirmar_reparo(saldo,True)
                log('Equipamentos já reparados; etapa de reparo dispensada.')
            else:
                # Se a loja ja estava aberta, fecha uma vez para acessar Reparar Todo.
                aberta=None if limpo else ui.loja(tela(),False)
                if aberta:
                    clicar(aberta['fechar']);time.sleep(.2)
                if not abrir_menu('reparar'):return False
                reparo=buscar(lambda t:ui.dialogo(t,'reparo'))
                if not reparo:raise RuntimeError('Pergunta e custo do reparo nao reconhecidos')
                anterior=reparo;ate_reparo=time.monotonic()+4;enviado=False
                while time.monotonic()<ate_reparo:
                    atual=ui.dialogo(tela(True),'reparo')
                    if atual and anterior and atual['custo']==anterior['custo'] and math.dist(atual['confirmar'],anterior['confirmar'])<=3:
                        custo=atual['custo']
                        if not tx.preparar_reparo(saldo,custo):
                            clicar(atual['cancelar']);raise RuntimeError('Saldo insuficiente ou custo de reparo invalido')
                        def mesmo_reparo(im):
                            novo=ui.dialogo(im,'reparo')
                            if not novo or novo['custo']!=custo or math.dist(novo['confirmar'],atual['confirmar'])>3:return False
                            if ler_inventario(dados)['ouro']!=saldo:raise RuntimeError('Saldo mudou antes de confirmar o reparo; nenhuma confirmação enviada')
                            return True
                        if clicar(atual['confirmar'],transacao=True,conferir=mesmo_reparo):enviado=True;break
                    anterior=atual
                    time.sleep(.04)
                if not enviado:raise RuntimeError('Pergunta do reparo não estabilizou; nenhuma confirmação enviada')
                fase='confirmar_reparo'
                def reparo_concluido(im):
                    l=ler_inventario(dados)
                    if (npc or equipamentos_por_memoria) and precisa_reparar(dados,l):return None
                    return l if tx.confirmar_reparo(l['ouro'],ui.dialogo(im,'reparo') is None) else None
                apos=buscar(reparo_concluido,6)
                if not apos:raise RuntimeError('Reparo nao confirmado pelo custo e pela alteracao do saldo; venda bloqueada')
                guarda.transacao_enviada=False
                log('Reparar Todo confirmado pelo saldo.',custo=tx.custo,saldo=apos['ouro'])
            sessao['reparado']=True
            if modo=='reparar':
                fechar=ui.fechamento_menu(tela())
                if fechar and not clicar(fechar['ponto']):return False
                if fechar and not buscar(lambda im:ui.fechamento_menu(im) is None,3):raise RuntimeError('Menu do reparo não fechou; deslocamento ao vendedor suspenso')
                emitir(dict(event='cycle',state='mina_reparo_concluido',message='Reparo confirmado em '+nome_npc+'.'));return True
            emitir(dict(event='cycle',state=prefixo+'_npc_vender',message='Vendendo drops da mochila.' if todos_drops else 'Vendendo equipamentos identificados da mochila.'))
            fase='abrir_loja';atual=loja();inventario=ler_inventario(dados)
            bolsas=inventario['bolsas']
            ignorados=sorted({nome_item(dados,i) for i in inventario['itens'] if candidato(dados,i) and not _falhas_venda(control).get(nome_item(dados,i),0)<LIMITE_FALHAS_VENDA})
            if ignorados:log('Equipamentos que a loja não mostrou para venda em duas visitas ficam na mochila.',itens=ignorados)
            equipamentos=[i for i in inventario['itens'] if candidato(dados,i) and _falhas_venda(control).get(nome_item(dados,i),0)<LIMITE_FALHAS_VENDA]
            slots_equipamento={i['slot'] for i in equipamentos}
            ui.nomes_inventario=tuple({nome_item(dados,i) for i in equipamentos})
            log('Analisando drops e preservando os itens de uso do bot.' if todos_drops else 'Analisando somente equipamentos para venda; demais drops ignorados.',equipamentos=len(equipamentos))
            nao_confirmados=[]
            if len(atual['paginas'])!=len(bolsas):raise RuntimeError('Icones de bolsas nao correspondem as bolsas internas')
            for pagina,bolsa in enumerate(bolsas):
                if not any(bolsa*20<=slot<(bolsa+1)*20 for slot in slots_equipamento):continue
                fase='bolsa_'+str(bolsa)
                clicar(atual['paginas'][pagina]);time.sleep(.2)
                log('Bolsa selecionada.',bolsa=bolsa)
                pendentes=list(range(len(atual['slots'])))
                while pendentes:
                    indice=pendentes.pop(0);p=atual['slots'][indice]
                    if bolsa*20+indice not in slots_equipamento:continue
                    estado=ler_inventario(dados);slot=bolsa*20+indice
                    item_nativo=estado['itens'][slot]
                    if not candidato(dados,item_nativo) or not _falhas_venda(control).get(nome_item(dados,item_nativo),0)<LIMITE_FALHAS_VENDA:continue
                    conferido=ler_item(dados,slot) if todos_drops else None
                    if conferido and conferido['item']!=item_nativo:raise RuntimeError('Drop mudou antes da venda')
                    fase='equipamento_'+str(slot);inicio_item=time.monotonic()
                    imagem_item=None
                    if not equipamentos_por_memoria:
                        tela()
                        if not mover(p):return False
                        time.sleep(.3)
                        imagem_item=tela()
                    esperado=nome_item(dados,item_nativo)
                    # Abrir a pergunta e reversivel. A leitura da captura pode
                    # acontecer com a pergunta aberta; Enter continua bloqueado.
                    antes=ler_inventario(dados)
                    if antes['itens'][slot]!=item_nativo:raise RuntimeError('Item mudou antes de abrir a venda')
                    if not clicar(p,'right'):return False
                    afastar_tooltip()
                    ate_clique=time.monotonic()-inicio_item
                    log('Janela de venda solicitada.',item=esperado,slot=slot,ate_clique_segundos=round(ate_clique,3))
                    venda=buscar(lambda t:ui.dialogo(t,'venda'),4)
                    if not venda:
                        estado=ler_inventario(dados)
                        if estado['itens'][slot]!=item_nativo or estado['ouro']!=antes['ouro']:
                            raise RuntimeError('Item ou saldo mudou sem confirmação; nenhuma nova venda será enviada')
                        cancelar=ui.cancelar_venda_pendente(tela()) if hasattr(ui,'cancelar_venda_pendente') else None
                        if not cancelar:
                            # Repetir apenas a abertura é reversível. Nenhuma
                            # confirmação foi enviada; o mesmo registro e saldo
                            # continuam obrigatórios para a tentativa limitada.
                            log('Pergunta não abriu; repetindo uma vez o clique do mesmo equipamento.',item=esperado,slot=slot)
                            if not clicar(p,'right'):return False
                            afastar_tooltip()
                            venda=buscar(lambda t:ui.dialogo(t,'venda'),3)
                    if not venda:
                        estado=ler_inventario(dados)
                        if estado['itens'][slot]!=item_nativo or estado['ouro']!=antes['ouro']:
                            raise RuntimeError('Item ou saldo mudou sem confirmação; nenhuma nova venda será enviada')
                        cancelar=ui.cancelar_venda_pendente(tela()) if hasattr(ui,'cancelar_venda_pendente') else None
                        if not cancelar:
                            if not ativo():raise InterruptedError('Operação interrompida antes de limpar a loja')
                            if segundo_plano:
                                if not entrada.tecla_sincrona('esc',time.sleep):raise RuntimeError('Thread não confirmou o cancelamento; nenhuma venda enviada')
                            else:
                                entrada.keyDown('esc')
                                try:time.sleep(.035)
                                finally:liberar_tecla(entrada,'esc')
                            aberta=ui.loja(tela(True),False)
                            if aberta and not clicar(aberta['fechar']):return False
                            if not buscar(lambda im:ui.loja(im,False) is None,3):
                                raise RuntimeError('Loja anterior não fechou após cancelamento; nenhuma confirmação enviada')
                            estado=ler_inventario(dados)
                            if estado['itens'][slot]!=item_nativo or estado['ouro']!=antes['ouro']:
                                raise RuntimeError('Item ou saldo mudou durante limpeza; nenhuma nova venda enviada')
                            # Reabrir o menu da entidade e a loja prova a
                            # recuperação; não reaproveita coordenadas antigas.
                            atual=loja()
                            if len(atual['paginas'])!=len(bolsas):raise RuntimeError('Bolsas mudaram na reabertura da loja')
                            clicar(atual['paginas'][pagina]);time.sleep(.2)
                            nao_confirmados.append(esperado)
                            _falhas_venda(control)[esperado]=_falhas_venda(control).get(esperado,0)+1
                            log('Equipamento mantido: venda não abriu; loja recuperada e ciclo continua.',item=esperado,slot=slot)
                            continue
                        _guardar_pergunta_ilegivel(esperado,ultima_imagem)
                        if not cancelar_pergunta():raise RuntimeError('Cancelamento da venda não confirmado; demais vendas suspensas')
                        estado=ler_inventario(dados)
                        if estado['itens'][slot]!=item_nativo or estado['ouro']!=antes['ouro']:
                            raise RuntimeError('Item ou saldo mudou durante cancelamento; nenhuma nova venda será enviada')
                        nao_confirmados.append(esperado)
                        _falhas_venda(control)[esperado]=_falhas_venda(control).get(esperado,0)+1
                        log('Equipamento mantido: pergunta ilegível cancelada sem venda; seguindo o circuito.',item=esperado,slot=slot)
                        continue
                    if nome_corresponde(venda['nome'],esperado,ui.nomes_inventario):
                        log('Preço de venda identificado para cotação.',item=esperado,preco=venda['preco'],quantidade=conferido['quantidade'] if conferido else 1)
                    inicio_leitura=time.monotonic()
                    if equipamentos_por_memoria:
                        conhecido=None
                        if catalogo:
                            try:conhecido=catalogo.consultar(dados.sha256,item_nativo['id'])
                            except (sqlite3.Error,OSError) as e:log('Consulta ao histórico falhou; mantendo identificação nativa.',detail=str(e))
                        item=(esperado,[]) if candidato(dados,item_nativo) else None
                        log('Equipamento da mochila identificado sem OCR de tooltip.',item=esperado,item_id=item_nativo['id'],historico=bool(conhecido and normalizar(conhecido['nome'])==normalizar(esperado)))
                    else:item=(esperado,[]) if todos_drops else ui.equipamento_sob_cursor(imagem_item,p,atual['escala'],esperado)
                    if not item and not equipamentos_por_memoria and getattr(ui,'motivo_descricao','leitura')=='leitura':
                        if ler_inventario(dados)['itens'][slot]!=item_nativo:raise RuntimeError('Item mudou durante a releitura')
                        item=ui.equipamento_sob_cursor(imagem_item,p,atual['escala'],esperado,True)
                    if not item:
                        clicar(venda['cancelar'])
                        if equipamentos_por_memoria:
                            log('Item mantido: deixou de ser equipamento liberado da mochila.',item=esperado,slot=slot)
                            continue
                        motivo=getattr(ui,'motivo_descricao','leitura')
                        if motivo=='leitura':
                            nao_confirmados.append(esperado)
                            try:
                                import cv2,os
                                destino=Path(os.environ.get('APPDATA',str(Path.home())))/'aika-caca-automatica'/'app_sessions'
                                destino.mkdir(parents=True,exist_ok=True)
                                cv2.imwrite(str(destino/('item_npc_'+time.strftime('%Y%m%d_%H%M%S')+'_'+str(slot)+'.png')),imagem_item)
                            except OSError:pass
                        log('Item mantido: descricao nao confirmada.',item=esperado,slot=slot,motivo=motivo)
                        continue
                    leitura_segundos=time.monotonic()-inicio_leitura
                    nome,descricao=item
                    dur=durabilidade(descricao)
                    if normalizar(nome)!=normalizar(esperado) or not (todos_drops or equipamentos_por_memoria) and dur!=(item_nativo['atual'],item_nativo['maxima']):
                        raise RuntimeError(f'Bolsa/slot visual divergiu do inventario interno: nome={nome!r}, esperado={esperado!r}, durabilidade={dur}, interna={(item_nativo["atual"],item_nativo["maxima"])}')
                    if ler_inventario(dados)['itens'][slot]!=item_nativo:raise RuntimeError('Item mudou durante a leitura da descricao')
                    if not nome_corresponde(venda['nome'],esperado,ui.nomes_inventario):
                        clicar(venda['cancelar']);nao_confirmados.append(esperado);log('Item mantido: nome da venda divergiu da descricao.',item=venda['nome'],esperado=esperado);continue
                    if todos_drops:
                        ok,motivo=tx.preparar_drop(esperado,venda['preco'],antes['ouro'],quantidade=conferido['quantidade'],protegido=not candidato(dados,item_nativo))
                    elif equipamentos_por_memoria:ok,motivo=tx.preparar_equipamento_mochila(esperado,venda['preco'],antes['ouro'],validado=candidato(dados,item_nativo))
                    else:ok,motivo=tx.preparar_venda(esperado,venda['preco'],descricao,antes['ouro'])
                    if not ok:
                        clicar(venda['cancelar']);log('Item mantido.',item=venda['nome'],motivo=motivo);continue
                    # Confere a mesma janela por pixels, sem repetir OCR por item.
                    def conferir_venda(conferencia):
                        if not ui.confirmacao_estavel(conferencia,venda):
                            confirmar=ui.dialogo(conferencia,'venda')
                            if not confirmar or confirmar['preco']!=venda['preco'] or not nome_corresponde(confirmar['nome'],esperado,ui.nomes_inventario):
                                raise RuntimeError('Venda mudou antes de confirmar')
                        estado=ler_inventario(dados)
                        if estado['itens'][slot]!=item_nativo or estado['ouro']!=antes['ouro']:raise RuntimeError('Item ou saldo mudou antes de confirmar')
                        if (npc or equipamentos_por_memoria) and not candidato(dados,item_nativo):raise RuntimeError('Equipamento protegido antes da confirmação')
                        if todos_drops and (ler_item(dados,slot)['raw']!=conferido['raw'] or not candidato(dados,item_nativo)):
                            raise RuntimeError('Drop ou proteção mudou antes da confirmação')
                        if not ativo():raise RuntimeError('Aika perdeu foco antes de confirmar')
                    if segundo_plano:
                        if (npc or equipamentos_por_memoria) and not todos_drops:
                            # Enter pode ser despachado sem
                            # acionar a pergunta. Usa o botão recém-conferido,
                            # uma única vez, na mesma thread e sem foco global.
                            if not clicar(venda['confirmar'],transacao=True,conferir=conferir_venda):return False
                        else:
                            conferir_venda(tela(True));guarda.transacao_enviada=True
                            if not entrada.tecla_sincrona('enter',time.sleep):
                                raise RuntimeError('Thread da janela não confirmou Enter; conferir venda antes de repetir.')
                    else:
                        conferir_venda(tela(True));guarda.transacao_enviada=True
                        entrada.keyDown('enter')
                        try:time.sleep(.035)
                        finally:liberar_tecla(entrada,'enter')
                    depois=None;fim=time.monotonic()+6;ultima_tela=time.monotonic()
                    while time.monotonic()<fim:
                        if control.stop.is_set() or keyboard.is_pressed('f12'):raise InterruptedError('Operacao interrompida')
                        if not ativo():tela()
                        estado=ler_inventario(dados)
                        removido=diminuiu(conferido,ler_item(dados,slot)) if todos_drops else not any(i['id']==item_nativo['id'] and i['serial']==item_nativo['serial'] for i in estado['itens'])
                        if removido and estado['ouro']==tx.ouro_antes+tx.preco:
                            depois=estado;break
                        if time.monotonic()-ultima_tela>=.5:tela();ultima_tela=time.monotonic()
                        time.sleep(.04)
                    if not depois or not tx.confirmar_venda(depois['ouro'],True):raise RuntimeError('Venda nao confirmada pelo saldo e pela remocao do item')
                    if catalogo:
                        try:catalogo.registrar(dados.sha256,item_nativo['id'],esperado,venda['preco'])
                        except (sqlite3.Error,OSError,ValueError) as e:log('Venda confirmada; histórico não pôde ser atualizado.',detail=str(e))
                    sessao['vendidos']=tx.vendidos
                    guarda.transacao_enviada=False
                    log('Drop vendido e transação conferida.' if todos_drops else 'Equipamento vendido e transacao conferida.',item=venda['nome'],preco=venda['preco'],vendidos=tx.vendidos,pagina=pagina+1,slot=indice,segundos=round(time.monotonic()-inicio_item,3),ate_clique_segundos=round(ate_clique,3),leitura_segundos=round(leitura_segundos,3))
                    if todos_drops and depois['itens'][slot]['id'] and candidato(dados,depois['itens'][slot]):
                        pendentes.insert(0,indice)
            if nao_confirmados:
                log('Equipamentos não confirmados foram mantidos; serviço continua sem vendê-los.',itens=nao_confirmados)
            if not clicar(atual['fechar']):return False
            emitir(dict(event='cycle',state=prefixo+'_npc_concluido',message='Serviço de '+nome_npc+' concluído.',vendidos=tx.vendidos))
            return True
        except MenuNPCInterrompido:
            if not guarda.transacao_enviada:raise
            log('Interrupção após confirmação enviada; serviço suspenso sem repetir a transação.',fase=fase)
            if not control.stop.is_set():control.reason='servico_npc_nao_confirmado'
            return False
        except (RuntimeError,ValueError,OSError,TimeoutError,InterruptedError) as e:
            log('Servico do NPC nao confirmado; aguardando intervencao sem novas vendas.',detail=str(e),fase=fase,vendidos=tx.vendidos)
            try:
                import cv2,os
                destino=Path(os.environ.get('APPDATA',str(Path.home())))/'aika-caca-automatica'/'app_sessions'
                destino.mkdir(parents=True,exist_ok=True)
                if ultima_imagem is not None:cv2.imwrite(str(destino/('falha_npc_'+time.strftime('%Y%m%d_%H%M%S')+'.png')),ultima_imagem)
            except OSError:pass
            if not control.stop.is_set():control.reason='servico_npc_nao_confirmado'
            return False
