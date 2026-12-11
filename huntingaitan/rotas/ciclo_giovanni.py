"""Renovação transacional por HWND, sem entrada global e sem repetir compras incertas."""
import json
import math
import os
import struct
import time
import unicodedata
from pathlib import Path

import cv2
from huntingaitan.leitura.inventario import ler_inventario, nome_item
from huntingaitan.leitura.skills_cliente import ler_slots
from huntingaitan.leitura.recargas_barra import atalhos_slots
from huntingaitan.entrada.layout_teclado import caractere_do_vk
from huntingaitan.rotas.renovacao_giovanni import (
    NPC, CIDADE, TERMES, BASE_SEGURA_TERMES, EFEITOS, CUSTO, CompraGiovanni, opcao_favor, pode_usar_cidade,
)
from huntingaitan.rotas.navegador_local import NavegadorLocal
from huntingaitan.rotas.navegacao_grade import ler_grade
from huntingaitan.rotas.interface_npc import InterfaceNPC
from huntingaitan.visao.captura_isolada import CapturaIsolada as CapturaJanela
from huntingaitan.recursos import DADOS
from huntingaitan.leitura.estado_inventario import estado_inventario
from huntingaitan.rotas.validacao_menu_npc import GuardaMenuNPC,MenuNPCInterrompido


class VidaRenovacaoError(RuntimeError):
    """Falha de sobrevivência que não pode ser tratada como atraso de teleporte."""




def conferir_cidade(dados, tecla):
    manager = dados.u32(dados.base + dados.cfg('bar_manager_rva'))
    mapping = atalhos_slots(dados.read(manager + 0x430, 468),
                            lambda vk: caractere_do_vk(dados.u, dados.hwnd, vk))
    slots = ler_slots(dados)
    matches = [slots[i] for i, key in mapping.items() if key == tecla]
    if len(matches) != 1 or matches[0] & 15 != 6 or (matches[0] >> 4) & 0x1ffff != 15521:
        raise RuntimeError('O atalho da cidade não corresponde ao item 15521: ' + tecla)


def conferir_retorno(dados):
    item = ler_inventario(dados, incluir_equipados=False)['itens'][21]
    if item['id'] != 4521:
        raise RuntimeError('Mochila 2, slot 2 não contém o pergaminho de retorno 4521; nenhum item será usado.')
    name = nome_item(dados, item).lower()
    if 'retorno' not in name and 'return' not in name:
        raise RuntimeError('Nome do pergaminho de retorno não confirmado.')
    return item


class CicloGiovanni:
    def __init__(self, dados, motor, control, perfil, emitir,base_saida=None):
        self.dados, self.motor, self.control = dados, motor, control
        self.perfil, self.emitir = perfil, emitir
        from huntingaitan.rotas.renovacao_termes import base_segura
        self.base_segura = base_segura(perfil)
        self.base_saida=base_saida
        self._convites_fechados = 0
        self.detector_elter = None
        self._fechando_convite = False
        self._entrada_ativa = False
        self._navegando = False
        self._aguardando_destino = False
        self._convite_em = 0.
        self._recuperando_vida = False
        self._tentar_cura_em = 0.
        self._tentar_pocao_em = 0.
        self.captura = None
        self.ui = None
        self._menu_npc = None
        self._origem_retorno = None
        self.deadline = time.monotonic() + 600
        folder = Path(os.environ.get('AIKA_DATA_DIR', '.')) / 'app_sessions'
        folder.mkdir(parents=True, exist_ok=True)
        self.journal = folder / ('giovanni_' + str(dados.pid) + '.json')

    def evento(self, state, message, **details):
        self.emitir(dict(event='cycle', state=state, message=message, **details))

    def verificar(self):
        import keyboard
        if self.control.stop.is_set() or keyboard.is_pressed('f12'):
            raise InterruptedError('Ciclo interrompido pelo usuário.')
        while self.control.pause.is_set():
            self.motor.parar_movimento()
            if self.control.stop.wait(.1):
                raise InterruptedError('Ciclo interrompido durante pausa.')
        if time.monotonic() > self.deadline:
            raise TimeoutError('O ciclo de renovação excedeu dez minutos.')
        p = self.dados.snapshot()['player']
        fechar_cte=getattr(self.motor,'fechar_bloqueadores',None) or getattr(self.motor,'fechar_cte',None)
        if not self._entrada_ativa and self._menu_npc is not None:
            visual=time.monotonic()>=self._convite_em
            if visual:self._convite_em=time.monotonic()+.5
            self._menu_npc.conferir(visual=visual)
        elif not self._entrada_ativa and callable(fechar_cte):
            if fechar_cte():
                self.evento('giovanni_cte_nativo','Modal bloqueante fechado na thread do cliente e confirmado em memória.')
        if p['hp'] <= 0:
            raise VidaRenovacaoError('Personagem sem vida; renovação interrompida.')
        na_base = math.dist(p['position'],self.base_segura)<=8
        if p['hp'] / p['hp_max'] < .6 and not na_base and not self._recuperando_vida and not self._entrada_ativa and not self._fechando_convite and time.monotonic()>=self._tentar_cura_em:
            p = self.recuperar_vida()
        # Na caminhada, CTE continua sendo verificado na thread do cliente
        # acima. A captura/modelo visual não pode bloquear o envio do próximo
        # trecho. Antes de interagir/comprar, a conferência visual volta.
        visual=not (self._navegando or self._aguardando_destino) or not callable(getattr(self.motor,'fechar_cte',None))
        if self._menu_npc is None and visual and self.captura is not None and not self._fechando_convite and not self._entrada_ativa and time.monotonic() >= self._convite_em:
            self._convite_em = time.monotonic() + (1. if self._navegando else .5)
            self.fechar_convite_elter()
            p = self.dados.snapshot()['player']
        return p

    def pocao_vida_na_barra(self):
        """Alternativa somente para item de HP confirmado na barra atual."""
        try:
            manager=self.dados.u32(self.dados.base+self.dados.cfg('bar_manager_rva'))
            mapping=atalhos_slots(self.dados.read(manager+0x430,468),lambda vk:caractere_do_vk(self.dados.u,self.dados.hwnd,vk))
            slots=ler_slots(self.dados)
            preferidas=[k for k in self.perfil.get('hp_keys',[]) if k]
            candidatos=sorted(mapping.items(),key=lambda kv:kv[1] not in preferidas)
            for indice,tecla in candidatos:
                if tecla==self.perfil.get('return_key') or '+' in tecla or tecla in ('f12','esc','enter') or indice>=len(slots):continue
                raw=slots[indice];item=(raw>>4)&0x1ffff
                if raw&15!=6 or not 0<item<31000:continue
                nome=nome_item(self.dados,dict(id=item))
                normal=''.join(c for c in unicodedata.normalize('NFKD',nome.casefold()) if c.isalnum())
                if not any(n in normal for n in ('healthpotion','hppotion','pocaodehp','pocaodevida','pocaodesaude','pociondesalud','pociondevida')):continue
                fresh=ler_slots(self.dados)
                if indice<len(fresh) and fresh[indice]==raw and self.dados.u32(self.dados.base+self.dados.cfg('bar_manager_rva'))==manager:return tecla
        except (RuntimeError,OSError,TypeError,ValueError,AttributeError,struct.error):
            # Falha desta alternativa não autoriza usar um item desconhecido
            # e também não transforma falta de poção em erro fatal do Hunting.
            return None
        return None

    def tentar_pocao_vida(self):
        agora=time.monotonic()
        if agora<self._tentar_pocao_em:return False
        self._tentar_pocao_em=agora+3
        key=self.pocao_vida_na_barra()
        if not key:return False
        cc=self.dados.estados_controle()
        if any(cc.get(k) for k in ('casting','stunned','paralyzed','frozen')):return False
        if self.motor.keyDown(key) is False:return False
        try:self.esperar(.12)
        finally:self.motor.keyUp(key)
        self.evento('giovanni_pocao_vida','Poção de HP confirmada na barra enviada como alternativa à cura.',tecla=key)
        return True

    def adiar_cura(self,motivo):
        player=self.dados.snapshot()['player']
        if player['hp']<=0:raise VidaRenovacaoError('Personagem sem vida; iniciando recuperação após morte.')
        self._tentar_cura_em=time.monotonic()+3
        self.evento('giovanni_cura_fallback','Cura indisponível; continuando o fluxo e reconferindo a vida.',motivo=motivo,hp=player['hp']/player['hp_max'])
        return player

    def recuperar_vida(self, timeout=4):
        """Tenta cura/poção sem encerrar o fluxo quando a alternativa falha."""
        key = self.perfil.get('heal_key') if self.perfil.get('heal_enabled') else None
        from huntingaitan.combate.cura_prioritaria import CuraPrioritaria
        cura = CuraPrioritaria(key,.8,2.)
        self._recuperando_vida = True
        end = time.monotonic()+timeout
        try:
            if not key:
                self.tentar_pocao_vida()
                return self.adiar_cura('cura_automatica_desativada')
            self.motor.parar_movimento()
            self.evento('giovanni_recuperar_vida','Tentando recuperar vida antes de continuar o fluxo.',tecla=key)
            while time.monotonic()<end:
                player = self.verificar()
                hp = player['hp']/player['hp_max']
                if hp>=.8:
                    self.evento('giovanni_vida_recuperada','Vida acima de 80%; reconferindo segurança para continuar.',hp=hp)
                    return player
                cc = self.dados.estados_controle()
                real = self.dados.recargas_atalhos().get(key)
                now = time.monotonic()
                cura.observar(now,hp,real)
                if not any(cc.get(k) for k in ('casting','stunned','paralyzed','frozen')) and cura.necessaria(now,hp,real):
                    if self.motor.keyDown(key) is not False:
                        try:self.esperar(.12)
                        finally:self.motor.keyUp(key)
                        cura.enviada(time.monotonic(),hp)
                        self.evento('giovanni_cura_enviada','Cura enviada; aguardando recuperação real do HP.',tecla=key,hp=hp)
                    else:
                        cura.recusada(now)
                        self.evento('giovanni_cura_recusada','Cura recusada; nova tentativa após intervalo.',tecla=key,hp=hp)
                self.esperar(.15)
            self.tentar_pocao_vida()
            return self.adiar_cura('cura_sem_confirmacao_no_prazo')
        finally:
            self._recuperando_vida = False

    def esperar(self, seconds):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            self.verificar()
            time.sleep(min(.05, max(0, end - time.monotonic())))

    def tecla(self, key):
        self.verificar()
        previous = self._entrada_ativa
        self._entrada_ativa = True
        try:return self._tecla_sem_monitor(key)
        finally:self._entrada_ativa = previous

    def _tecla_sem_monitor(self, key):
        self.verificar()
        if self.motor.keyDown(key) is False:
            resposta=getattr(self.motor,'ultima_resposta',None) or {}
            if resposta.get('motivo') not in ('cte_cancelado_repetir_comando','modal_fechado_repetir_comando') or self.motor.keyDown(key) is False:
                raise RuntimeError('A janela recusou a tecla ' + key)
        try:
            self.esperar(.12)
        finally:
            self.motor.keyUp(key)

    def tela(self):
        self.verificar()
        return self.captura.capturar()

    def mover_cursor(self, point):
        self.verificar()
        area = self.captura.area
        if not self.motor.moveTo(area['left'] + point[0], area['top'] + point[1]):
            raise RuntimeError('Cursor virtual recusado pela janela.')

    def clicar(self, point, button='left', double=False):
        self.verificar()
        if self._menu_npc is not None and not self._entrada_ativa:
            self._menu_npc.conferir(visual=True)
        previous = self._entrada_ativa
        self._entrada_ativa = True
        try:return self._clicar_sem_monitor(point,button,double)
        finally:self._entrada_ativa = previous

    def _clicar_sem_monitor(self, point, button='left', double=False):
        self.mover_cursor(point)
        for index in range(2 if double else 1):
            self.verificar()
            if double and index == 1:
                self.motor.mouseDown(button=button, duplo=True)
            else:
                self.motor.mouseDown(button=button)
            try:
                self.esperar(.1)
            finally:
                self.motor.mouseUp(button=button)
            self.esperar(.15)

    def fechar_convite_elter(self):
        if self._menu_npc is not None:
            self._menu_npc.conferir(visual=True)
            return
        if self.captura is None or self._fechando_convite:
            return
        self._fechando_convite = True
        try:
            if self.detector_elter is None:
                from huntingaitan.visao.aviso_elter import DetectorElter
                self.detector_elter = DetectorElter()
            for _ in range(3):
                point = self.detector_elter.localizar(self.captura.capturar())
                if point is None:
                    return
                self.motor.parar_movimento()
                # Confirma título e botão Cancelar numa segunda captura.
                fresh = self.detector_elter.localizar(self.captura.capturar())
                if fresh is None:
                    return
                self.evento('giovanni_fechar_convite','Cancelando convite da escola de Elter para continuar a renovação.')
                area = self.captura.area
                if not self.motor.clique_sincrono(area['left']+fresh[0],area['top']+fresh[1],self.esperar):
                    raise RuntimeError('Não foi possível cancelar o convite Elter nesta janela; ações suspensas.')
                self.esperar(.2)
                if self.detector_elter.localizar(self.captura.capturar()) is None:
                    self.esperar(.2)
                    if self.detector_elter.localizar(self.captura.capturar()) is None:
                        self._convites_fechados += 1
                        self.evento('giovanni_convite_fechado','Convite fechado; retomando a renovação.')
                        return
            raise RuntimeError('Convite Elter continua aberto; ações de compra suspensas.')
        finally:
            self._fechando_convite = False

    def aguardar_destino(self, target, radius=20, timeout=40, regiao=None):
        anterior=getattr(self,'_aguardando_destino',False)
        self._aguardando_destino=True
        try:return self._aguardar_destino_nativo(target,radius,timeout,regiao)
        finally:self._aguardando_destino=anterior

    def _aguardar_destino_nativo(self, target, radius=20, timeout=40, regiao=None):
        end = time.monotonic() + timeout
        stable = None
        ultima_posicao=None;ultimo_erro=None;log_em=-float('inf')
        while time.monotonic() < end:
            self.verificar_parada()
            try:
                player = self.verificar()
                ultima_posicao=player['position']
                if (regiao(player['position']) if regiao is not None else math.dist(player['position'], target) <= radius):
                    ler_grade(self.dados, player['position'])
                    ultimo_erro=None
                    if stable is None:
                        stable = time.monotonic()
                    if time.monotonic() - stable >= 2:
                        return player
                else:
                    stable = None
                    ultimo_erro='Posição fora do destino ou sem caminho completo até o circuito.'
            except RuntimeError as exc:
                if isinstance(exc,VidaRenovacaoError) or 'Vida insuficiente' in str(exc):
                    raise
                stable = None
                ultimo_erro=str(exc)
            if time.monotonic()-log_em>=5:
                self.evento('giovanni_aguardar_destino','Confirmando chegada do pergaminho antes de caminhar.',
                            position=ultima_posicao,detail=ultimo_erro)
                log_em=time.monotonic()
            time.sleep(.1)
        raise RuntimeError('Destino do pergaminho não confirmado; o uso não será repetido. '
                           +'Última posição: '+str(ultima_posicao)+'. Detalhe: '+str(ultimo_erro))

    def verificar_parada(self):
        if self.control.stop.is_set():
            raise InterruptedError('Ciclo interrompido.')
        if time.monotonic() > self.deadline:
            raise TimeoutError('Prazo do ciclo excedido.')

    def caminhar(self, target, radius=3, regiao=None, timeout=130):
        previous = getattr(self,'_navegando',False)
        self._navegando = True
        try:return self._caminhar_continuo(target,radius,regiao,timeout)
        finally:
            # Caminhada interrompida por erro/parada também solta o destino;
            # não deixa o cliente seguindo sozinho enquanto o ciclo termina.
            try:self.motor.parar_movimento()
            finally:self._navegando = previous

    def _caminhar_continuo(self, target, radius=3, regiao=None, timeout=130):
        nav = NavegadorLocal()
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            player = self.verificar()
            pos = player['position']
            now = time.monotonic()
            if math.dist(pos, target) <= radius and (regiao is None or regiao(pos)):
                return
            cc = self.dados.estados_controle()
            if any(cc.get(k) for k in ('casting', 'stunned', 'paralyzed', 'frozen')):
                self.motor.parar_movimento()
                self.esperar(.1)
                continue
            options = dict(alcance=min(radius,2) if regiao else radius, parcial=True, controle_interno=True, avanco=10.5)
            plan = nav.planejar(self.dados, pos, player.get('heading'), target, ('giovanni', target), now, **options)
            if plan.get('passagem_bloqueada'):
                plan = nav.replanejar_agora(self.dados, pos, player.get('heading'), target, ('giovanni', target), now, plan, **options)
            if plan['estado'] == 'andando':
                self.motor.mover_para(plan['ponto'], now, forcar=bool(plan.get('replanejado_imediato')))
                if self.motor.replanejar_movimento:
                    self.motor.parar_movimento();nav.invalidar();nav.grade=None
            else:
                self.motor.parar_movimento()
            self.esperar(.08)
        raise RuntimeError('Não foi possível concluir o caminho até a Liola.')

    def reconfirmar_opcao(self, initial, option):
        x0, y0, x1, y1 = map(round, option['caixa'])
        template = cv2.cvtColor(initial[max(0,y0-2):y1+2, max(0,x0-2):x1+2], cv2.COLOR_BGR2GRAY)
        current = cv2.cvtColor(self.tela(), cv2.COLOR_BGR2GRAY)
        if not template.size or template.shape[0] > current.shape[0] or template.shape[1] > current.shape[1]:
            raise RuntimeError('Opção de compra sem recorte válido.')
        _, score, _, point = cv2.minMaxLoc(cv2.matchTemplate(current, template, cv2.TM_CCOEFF_NORMED))
        if score < .95:
            raise RuntimeError('O menu mudou antes da compra; nenhum clique enviado.')
        return point[0] + template.shape[1] // 2, point[1] + template.shape[0] // 2



    def abrir_dialogo(self):
        from huntingaitan.leitura.npc_liola import localizar_liola
        self.motor.parar_movimento()
        npc=localizar_liola(self.dados)
        if math.dist(self.dados.snapshot()['player']['position'],npc['posicao'])>7:
            self.evento('giovanni_ajustar_alcance','Ajustando alcance da Liola pela posição binária.')
            self.caminhar(npc['posicao'],radius=6.5,timeout=12)
            npc=localizar_liola(self.dados)
        self.fechar_convite_elter()
        self.evento('giovanni_interagir_npc','Enviando interação à thread da Liola.',npc_id=npc['id'])
        self.motor.ponte.interagir_liola(npc)
        self.evento('giovanni_interacao_binaria','Interação com a Liola enviada pela identidade binária na thread do cliente.',npc_id=npc['id'])
        for _ in range(4):
            self.esperar(.2)
            image=self.tela()
            lines=self.ui.ler(image)
            if any(opcao_favor(line['texto']) for line in lines):return image,lines
        self.salvar_diagnostico_dialogo(image,lines,'menu_apos_interacao_binaria_ausente')
        raise RuntimeError('Interação binária enviada à Liola, mas abertura do menu não confirmada; nenhuma compra.')


    def salvar_diagnostico_dialogo(self, image, lines, reason):
        folder = self.journal.parent
        stem = 'liola_dialogo_' + str(self.dados.pid)
        cv2.imwrite(str(folder / (stem + '.png')), image)
        details = dict(reason=reason, pid=self.dados.pid, hwnd=self.dados.hwnd,
                       position=self.dados.snapshot()['player']['position'],
                       probes=getattr(self,'_liola_probes',0), clicks=getattr(self,'_liola_clicks',0),
                       texts=[line['texto'] for line in lines])
        (folder / (stem + '.json')).write_text(json.dumps(details, ensure_ascii=False), encoding='utf-8')
        self.evento('giovanni_diagnostico', 'Falha de identificação da Liola.', **details)

    def comprar(self):
        self.evento('giovanni_npc', 'Localizando Lilola Hawn e a opção de 50.000.')
        self.caminhar(NPC, radius=5)
        self.evento('giovanni_abrir_dialogo','Perto da Liola; abrindo o diálogo.',position=self.dados.snapshot()['player']['position'])
        self.motor.orientar_para(NPC)
        guarda=None
        if self.captura is not None:
            from huntingaitan.visao.avisos_hunt import DetectorAvisos
            def geracao():
                n=getattr(self.motor,'geracao_modal',0)
                return n if type(n) is int else 0
            guarda=GuardaMenuNPC(self.captura,self.ui,DetectorAvisos(),self.motor.fechar_bloqueadores,
                lambda p:self.motor.clique_sincrono(*p,time.sleep),self._verificar_menu_npc,
                lambda m,**kw:self.evento('giovanni_menu_invalidado',m,**kw),geracao=geracao)
        self._menu_npc=guarda
        try:
            for tentativa in range(4):
                try:return self._comprar_no_menu()
                except MenuNPCInterrompido:
                    if guarda is None or guarda.transacao_enviada:raise
                    guarda.reabrir()
                    self.evento('giovanni_reabrir_npc','Aviso e menu fechados; reabrindo Liola com uma nova leitura.',tentativa=tentativa+1)
            raise RuntimeError('Avisos repetidos impediram abrir a Liola; nenhuma compra enviada.')
        finally:
            self._menu_npc=None

    def _comprar_no_menu(self):
        if self._menu_npc is not None:self._menu_npc.conferir(visual=True)
        image, lines = self.abrir_dialogo()
        options = [line for line in lines if opcao_favor(line['texto'])]
        if len(options) != 1:
            raise RuntimeError('Opção exata Favor de Giovanni [50000 Oro] não identificada; nenhuma compra.')
        inventory = ler_inventario(self.dados, incluir_equipados=False)
        active = self.dados.estados_controle()['active_skill_ids']
        if EFEITOS.intersection(active):
            self.evento('giovanni_ja_ativo', 'Giovanni já está ativo; compra não repetida.')
            return
        if self.journal.exists():
            previous = json.loads(self.journal.read_text(encoding='utf-8'))
            if previous.get('phase') == 'pending':
                raise RuntimeError('Há uma compra anterior sem confirmação. Confira o saldo/buff antes de tentar novamente.')
        transaction = CompraGiovanni(inventory['ouro'], active, custo=CUSTO)
        point = self.reconfirmar_opcao(image, options[0])
        # A última conferência acontece antes de gravar pending e antes de
        # enviar o clique. Uma interrupção aqui pode reabrir sem criar compra.
        self.verificar()
        if self._menu_npc is not None:self._menu_npc.conferir(visual=True)
        record = dict(phase='pending', gold_before=inventory['ouro'], expected_cost=CUSTO, hwnd=self.dados.hwnd, effects_before=active)
        self.journal.write_text(json.dumps(record), encoding='utf-8')
        self.evento('giovanni_compra', 'Compra de 50.000 enviada uma vez; aguardando saldo e efeito.')
        if self._menu_npc is not None:self._menu_npc.transacao_enviada=True
        # Não executar outra limpeza entre pending e mouseDown. A proteção
        # normal volta após mouseUp para conferir o débito e o efeito.
        anterior=self._entrada_ativa
        self._entrada_ativa=True
        try:self.clicar(point)
        finally:self._entrada_ativa=anterior
        end = time.monotonic() + 12
        while time.monotonic() < end:
            self.verificar()
            inventory = ler_inventario(self.dados, incluir_equipados=False)
            effects = self.dados.estados_controle()['active_skill_ids']
            effect = transaction.conferir(inventory['ouro'], effects)
            if effect:
                record.update(phase='confirmed', gold_after=inventory['ouro'], effect=effect)
                self.journal.write_text(json.dumps(record), encoding='utf-8')
                if self._menu_npc is not None:self._menu_npc.transacao_enviada=False
                self.evento('giovanni_confirmado', 'Bênção confirmada por efeito novo e débito de 50.000.', effect=effect, gold=inventory['ouro'])
                return
            self.esperar(.2)
        record.update(last_gold=inventory['ouro'], last_effects=effects)
        self.journal.write_text(json.dumps(record), encoding='utf-8')
        self.evento('giovanni_compra_pendente', 'Compra ainda sem confirmação.',
                    gold_before=record['gold_before'], gold_after=inventory['ouro'], effects=effects)
        raise RuntimeError('Compra sem confirmação de saldo e efeito; não comprar novamente nem retornar ao farm.')

    def _verificar_menu_npc(self):
        import keyboard
        self.verificar_parada()
        if keyboard.is_pressed('f12'):raise InterruptedError('Ciclo interrompido pelo usuário.')
        while self.control.pause.is_set():
            if self.control.stop.wait(.1):raise InterruptedError('Ciclo interrompido durante pausa.')
            self.verificar_parada()
            if keyboard.is_pressed('f12'):raise InterruptedError('Ciclo interrompido pelo usuário.')
        if self.dados.snapshot()['player']['hp']<=0:raise VidaRenovacaoError('Personagem sem vida durante interação com NPC.')


    def abrir_mochila_dois(self):
        anchor = estado_inventario(self.dados)
        if not anchor['aberto']:
            self.verificar()
            if not self.motor.tecla_sincrona(self.perfil['giovanni_inventory_key'],self.esperar):
                raise RuntimeError('Tecla de inventário não confirmada pela thread da janela.')
            for _ in range(20):
                self.esperar(.15)
                anchor = estado_inventario(self.dados)
                if anchor['aberto']:break
        if not anchor['aberto']:
            raise RuntimeError('Inventário não abriu após o atalho; estado confirmado em memória.')
        x,y=anchor['ponto'];scale=anchor['escala']
        self.clicar((round(x+125*scale),round(y+81*scale)))
        self.esperar(.25)
        fresh=estado_inventario(self.dados)
        if not fresh['aberto']:
            raise RuntimeError('Inventário fechou ao selecionar a bolsa 2.')
        return fresh

    def usar_retorno(self):
        if not EFEITOS.intersection(self.dados.estados_controle()['active_skill_ids']):
            raise RuntimeError('Bênção não confirmada antes do retorno.')
        if self.perfil['patrol_mode'] not in ('jardim_aereo','mina_lenfer'):
            from huntingaitan.rotas.renovacao_termes import origem_retomada
            origin=self._origem_retorno or origem_retomada(self.perfil,self.control,self.dados.pid)
        item = conferir_retorno(self.dados)
        anchor = self.abrir_mochila_dois()
        x, y = anchor['ponto']
        scale = anchor['escala']
        point = (round(x - 67*scale), round(y + 72*scale))
        current = conferir_retorno(self.dados)
        if current['serial'] != item['serial']:
            raise RuntimeError('O item mudou antes do uso; pergaminho não enviado.')
        if self.perfil['patrol_mode'] in ('jardim_aereo','mina_lenfer'):
            mina=self.perfil['patrol_mode']=='mina_lenfer'
            if mina:
                from huntingaitan.rotas.entrada_mina import SAVE_MINA as PORTAL
                from huntingaitan.rotas.mina_lenfer import dentro_mina as dentro_jardim
            else:
                from huntingaitan.rotas.entrada_jardim import PORTAL
                from huntingaitan.rotas.jardim_aereo import dentro_jardim
            self.evento('giovanni_retorno','Usando o retorno para o save da entrada '+('da Mina.' if mina else 'do Jardim.'))
            self.clicar(point,button='right')
            self.aguardar_destino(PORTAL,regiao=lambda pos:not dentro_jardim(pos) and math.dist(pos,PORTAL)<=(30 if mina else 60))
            if estado_inventario(self.dados)['aberto']:self.tecla(self.perfil['giovanni_inventory_key'])
            self.evento('giovanni_concluido','Retorno à entrada '+('da Mina' if mina else 'do Jardim')+' confirmado; retomando a repetição.')
            return
        self.evento('giovanni_retorno', 'Usando uma vez o pergaminho da mochila 2, slot 2.')
        self.clicar(point, button='right')
        from huntingaitan.rotas.renovacao_termes import MODOS_CINZAS, dentro_circuito
        if self.perfil['patrol_mode'] in MODOS_CINZAS:
            from huntingaitan.rotas.chegada_cinzas import ChegadaCinzas
            chegada=ChegadaCinzas(self.perfil,origin,self.dados.caminho.parent)
            self.aguardar_destino(None,regiao=chegada.aceita)
            self.evento('giovanni_save_confirmado','Save de retorno confirmado; seguindo ao setor salvo.',
                        position=self.dados.snapshot()['player']['position'],destination=origin)
        else:
            self.aguardar_destino(TERMES)
        self.voltar_ao_setor(origin)
        self.evento('giovanni_concluido', 'Chegada ao ponto salvo confirmada; retomando o circuito selecionado.', patrol_mode=self.perfil['patrol_mode'])

    def voltar_ao_setor(self,origin,*,via=None,regiao=None):
        """Único trajeto usado após bênção, ao iniciar e depois de reviver."""
        from huntingaitan.rotas.renovacao_termes import acesso_retomada,MODOS,dentro_circuito
        if via is None:via=acesso_retomada(self.perfil,self.dados.snapshot()['player']['position'])
        for passagem in via:
            self.evento('giovanni_acesso_circuito','Voltando pelo acesso dos Verits antes de seguir ao setor salvo.',destination=passagem)
            self.caminhar(passagem,radius=4)
        self.evento('giovanni_voltar_setor', 'Retornando ao setor da caça por caminho com colisão.', destination=origin, patrol_mode=self.perfil['patrol_mode'])
        if regiao is None and self.perfil['patrol_mode'] in MODOS:
            regiao=lambda pos:dentro_circuito(self.perfil['patrol_mode'],pos)
        self.caminhar(tuple(origin), radius=8, regiao=regiao)

    def confirmar_compra_pendente(self):
        if not self.journal.exists():
            return
        record = json.loads(self.journal.read_text(encoding='utf-8'))
        if record.get('phase') != 'pending':
            return
        if record.get('hwnd') != self.dados.hwnd:
            raise RuntimeError('Compra pendente pertence a outra janela.')
        inventory = ler_inventario(self.dados, incluir_equipados=False)
        active = self.dados.estados_controle()['active_skill_ids']
        transaction = CompraGiovanni(record['gold_before'], record['effects_before'], custo=CUSTO)
        effect = transaction.conferir(inventory['ouro'], active)
        if not effect:
            raise RuntimeError('Compra pendente ainda sem débito exato e bênção nova; nenhum novo gasto.')
        record.update(phase='confirmed', gold_after=inventory['ouro'], effect=effect, reconciled=True)
        self.journal.write_text(json.dumps(record), encoding='utf-8')
        self.evento('giovanni_confirmado', 'Compra anterior confirmada; retomando sem nova compra.',
                    effect=effect, gold=inventory['ouro'])

    @staticmethod
    def inimigos_da_base(player, mobs, base=BASE_SEGURA_TERMES):
        if mobs is None:
            return None
        na_base = math.dist(player['position'],base) <= 8
        # Já na base, não busca novamente mobs que ficaram fora da defesa local.
        return [m for m in mobs if m.get('hostile',True) and m['hp']>0
                and (not na_base or (math.dist(m['position'],base)<=40
                                    and math.dist(m['position'],player['position'])<=10))]

    def defender_base(self, timeout=120):
        """Defesa local pela mesma ponte, sem perseguir alvos para fora da base."""
        nav = NavegadorLocal()
        end = time.monotonic() + timeout
        empty = 0
        last_attack = -100.
        target_id = None
        last_hp = None
        last_damage = time.monotonic()
        while time.monotonic() < end:
            player = self.verificar()
            if math.dist(player['position'],self.base_segura) > 8:
                self.motor.parar_movimento()
                self.evento('giovanni_recuar_base','Voltando à base; seleção de inimigos distante suspensa.')
                self.caminhar(self.base_segura,radius=8)
                target_id = None
                empty = 0
                continue
            cc = self.dados.estados_controle()
            mobs = self.dados.listar_mobs(player['position'],70,player)
            if mobs is None:
                raise RuntimeError('Leitura dos inimigos indisponível durante defesa da base.')
            mobs = self.inimigos_da_base(player,mobs,self.base_segura)
            nearby = [m for m in mobs if m.get('hostile',True) and m['hp'] > 0
                      and math.dist(player['position'],m['position']) < 35]
            if not nearby:
                if math.dist(player['position'],self.base_segura) > 8:
                    self.motor.parar_movimento()
                    self.evento('giovanni_recuar_base','Inimigo se afastou ou foi eliminado; voltando à base segura.')
                    self.caminhar(self.base_segura,radius=8)
                    target_id = None
                    empty = 0
                    continue
                empty += 1
                self.motor.parar_movimento()
                if empty >= 3:
                    self.evento('giovanni_defesa_concluida','Inimigos eliminados; conferindo segurança antes do pergaminho.')
                    return
                self.esperar(.2)
                continue
            empty = 0
            candidates = [m for m in nearby if math.dist(m['position'],self.base_segura) <= 40]
            if not candidates:
                self.motor.parar_movimento()
                self.evento('giovanni_recuar_base','Inimigo fora da defesa local; voltando à base sem perseguir.')
                self.caminhar(self.base_segura,radius=8)
                target_id = None
                last_hp = None
                empty = 0
                self.esperar(.2)
                continue
            target = next((m for m in candidates if m['id']==target_id), min(candidates,key=lambda m:math.dist(m['position'],player['position'])))
            now = time.monotonic()
            if target['id'] != target_id:
                target_id = target['id'];last_hp = target['hp'];last_damage = now
                self.evento('giovanni_defender_base','Eliminando inimigo próximo antes de ir à cidade.', target=target.get('name'),target_id=target_id)
            if target['hp'] < last_hp:
                last_damage = now
            last_hp = target['hp']
            if now-last_damage > 20:
                raise RuntimeError('Defesa da base sem dano confirmado por 20 segundos; pergaminho não usado.')
            if any(cc.get(k) for k in ('casting','stunned','paralyzed','frozen')):
                self.motor.parar_movimento();self.esperar(.15);continue
            # Na base, termina a defesa e parte para a cidade sem esperar cura.
            heal = self.perfil.get('heal_key')
            if not self.motor.recuperar_alvo(target):
                self.esperar(.15);continue
            fresh = self.dados.snapshot().get('target')
            if not fresh or fresh['id'] != target_id or fresh['hp'] <= 0 or not fresh.get('hostile',False):
                self.esperar(.15);continue
            if math.dist(player['position'],target['position']) > 4:
                plan = nav.planejar(self.dados,player['position'],player.get('heading'),target['position'],
                    ('defesa_base',target_id),now,alcance=3,parcial=True,controle_interno=True,
                    limite=lambda pos:math.dist(pos,self.base_segura)<=12)
                if plan.get('passagem_bloqueada'):
                    nav.invalidar()
                if plan['estado']=='andando':self.motor.mover_para(plan['ponto'],now)
                else:self.motor.parar_movimento()
            elif now-last_attack >= self.perfil.get('action_gap',.7):
                self.motor.parar_movimento()
                keys = [skill['key'] for skill in self.perfil.get('skills',[]) if skill.get('enabled') and skill.get('key')]
                keys.append(self.perfil.get('attack_key','1'))
                for key in dict.fromkeys(keys):
                    if key in (heal,self.perfil.get('return_key')):continue
                    if self.motor.keyDown(key):
                        try:self.esperar(.1)
                        finally:self.motor.keyUp(key)
                        last_attack = now
                        break
            self.esperar(.15)
        raise RuntimeError('Defesa da base excedeu dois minutos; pergaminho não usado.')

    def aguardar_area_segura(self, timeout=30):
        end = time.monotonic() + timeout
        stable = 0
        adjusted = False
        self.motor.parar_movimento()
        reason = 'Aguardando leitura da área.'
        while time.monotonic() < end:
            player = self.verificar()
            try:
                mobs = self.inimigos_da_base(player,self.dados.listar_mobs(player['position'], 70, player),self.base_segura)
                cc = self.dados.estados_controle()
            except RuntimeError:
                stable = 0
                self.esperar(.2)
                continue
            na_base = math.dist(player['position'],self.base_segura)<=8
            if pode_usar_cidade(player, mobs, cc,vida_minima=0 if na_base else .8):
                stable += 1
                if stable >= 3:
                    return
            else:
                stable = 0
                if not na_base and player['hp']/player['hp_max']<.8:
                    self.recuperar_vida()
                    end = time.monotonic()+timeout
                    continue
                nearby = [m for m in mobs or [] if m['hp'] > 0 and math.dist(player['position'], m['position']) < 35]
                effects = [key for key in ('casting','stunned','paralyzed','frozen') if cc.get(key)]
                reason = ('Inimigos próximos: ' + str(len(nearby)) if nearby else
                          'Efeito de controle/conjuração: ' + ', '.join(effects) if effects else
                          'Aguardando leitura válida e área liberada.')
                self.evento('giovanni_aguardar_seguro', reason, position=player['position'],
                            hp=player['hp']/player['hp_max'], nearby_mobs=len(nearby), effects=effects)
                if nearby:
                    self.defender_base()
                    end = time.monotonic() + timeout
                    continue
                if not adjusted and math.dist(player['position'], self.base_segura) > 8:
                    adjusted = True
                    self.caminhar(self.base_segura, radius=8)
            self.esperar(.2)
        raise RuntimeError('Pergaminho não usado após aguardar área segura. ' + reason)

    def usar_pergaminho_cidade(self):
        if self.perfil.get('return_key'):conferir_cidade(self.dados,self.perfil['return_key'])
        inventory = ler_inventario(self.dados,incluir_equipados=False)
        item = inventory['itens'][20]
        if item['id'] != 15521:
            raise RuntimeError('Pergaminho da cidade não está na mochila 2, slot 1; nenhum item usado.')
        self.motor.parar_movimento()
        anchor = self.abrir_mochila_dois()
        x,y = anchor['ponto'];scale=anchor['escala']
        point=(round(x-114*scale),round(y+72*scale))
        current=ler_inventario(self.dados,incluir_equipados=False)['itens'][20]
        if current['id']!=15521 or current['serial']!=item['serial']:
            raise RuntimeError('Pergaminho da cidade mudou antes do uso; nenhum clique enviado.')
        self.evento('giovanni_tecla_cidade','Usando o pergaminho da cidade pelo inventário.',hwnd=self.dados.hwnd)
        self.clicar(point,button='right')
        self.aguardar_destino(CIDADE)
        # Não procura título na imagem, inclusive depois do teleporte.
        if estado_inventario(self.dados)['aberto']:
            self.tecla(self.perfil['giovanni_inventory_key'])

    def executar(self):
        from huntingaitan.rotas.renovacao_termes import MODOS,origem_retomada
        if self.perfil.get('patrol_mode') in MODOS:
            self._origem_retorno=origem_retomada(self.perfil,self.control,self.dados.pid)
            self.evento('giovanni_destino_validado','Destino do retorno validado antes de renovar a bênção.',
                        destination=self._origem_retorno,patrol_mode=self.perfil['patrol_mode'])
        self.confirmar_compra_pendente()
        conferir_retorno(self.dados)
        with CapturaJanela(self.dados.hwnd, self.dados.pid) as capture:
            self.captura = capture
            self.ui = InterfaceNPC()
            player = self.verificar()
            if math.dist(player['position'], CIDADE) > 260:
                self.evento('giovanni_cidade', 'Conferindo área segura e pergaminho da cidade.')
                original_base=self.base_segura
                if self.base_saida is not None:
                    if tuple(self.base_saida) not in (tuple(BASE_SEGURA_TERMES),tuple(original_base)) or math.dist(player['position'],self.base_saida)>8:
                        raise RuntimeError('Base de saída após reviver não corresponde à posição e às bases conhecidas')
                    self.base_segura=tuple(self.base_saida)
                try:
                    self.aguardar_area_segura()
                    self.usar_pergaminho_cidade()
                finally:self.base_segura=original_base
            if not EFEITOS.intersection(self.dados.estados_controle()['active_skill_ids']):
                self.comprar()
            self.usar_retorno()


def executar_ciclo(perfil, control, emitir,*,base_saida=None):
    from huntingaitan.leitura.dados_internos import DadosInternos
    from huntingaitan.entrada.entrada_motor import EntradaMotor
    reader = motor = None
    try:
        reader = DadosInternos()
        motor = EntradaMotor(reader.hwnd, reader.pid)
        motor.conectar(reader)
        motor.permitido = lambda: not control.stop.is_set() and not control.pause.is_set()
        CicloGiovanni(reader, motor, control, perfil, emitir,base_saida=base_saida).executar()
        return True
    finally:
        if motor:
            motor.finalizar()
        if reader:
            reader.close()
