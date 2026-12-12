"""Adaptador de entrada ao fundo com acoes na thread do cliente validado."""
import math,time
from huntingaitan.entrada.entrada_janela import EntradaJanela
from huntingaitan.combate.selecao_regional import erro_camera
from huntingaitan.entrada.ponte_camera import MovimentoDesatualizado,OperacaoPonteRecusada

class EntradaMotor(EntradaJanela):
    def __init__(self,hwnd,pid,u=None):
        super().__init__(hwnd,pid,u);self.ponte=None;self.dados=None;self.nativas=set();self.movendo=False;self.destino=None;self.movimento_em=-100.;self.pos_envio=None;self.permitido=lambda:True;self.ultima_resposta=None;self.replanejar_movimento=False

    def conectar(self,dados,fabrica=None):
        from huntingaitan.entrada.ponte_camera import PonteCamera
        if dados.pid!=self.pid or dados.hwnd!=self.hwnd:raise RuntimeError('Leitura e ponte apontam para clientes diferentes')
        self.dados=dados;self.ponte=(fabrica or PonteCamera)(dados)

    def validar_regras(self,perfil):
        barra=self.dados.recargas_atalhos();tipos=getattr(self.dados,'tipos_atalhos',{})
        if perfil['attack_key'] not in barra:raise ValueError('Ataque normal nao encontrado na barra: '+perfil['attack_key'])
        for regra in perfil['reacoes']:
            if not regra['ativa']:continue
            atual=barra.get(regra['tecla']);id_=regra['skill_id']
            if id_ and (not atual or (atual['skill']-1)//16!=(id_-1)//16):
                raise ValueError('Regra nao corresponde a habilidade da barra: '+regra['nome']+' em '+regra['tecla'])
            if id_ and atual:regra['skill_id']=atual['skill']
            if not id_ and regra['tecla'] in tipos and tipos[regra['tecla']]==0:
                raise ValueError('Item configurado em slot vazio: '+regra['tecla'])
        avisos=[]
        for i,tecla in enumerate(perfil['buff_keys']):
            if tecla and tipos.get(tecla)==0:
                perfil['buff_keys'][i]='';avisos.append('Buff por tempo ignorado nesta sessao: slot '+tecla+' vazio.')
        return avisos

    def keyDown(self,tecla,_pause=False):
        self.ultima_resposta=None
        self.validar()
        if self.fechar_bloqueadores():
            self.ultima_resposta=dict(tecla=tecla,ok=False,motivo='modal_fechado_repetir_comando')
            return False
        # O combate fica suspenso enquanto o passe esta aberto. O fechamento
        # autorizado usa a mensagem de teclado da janela, sem consultar skills.
        if tecla.lower()=='esc':return super().keyDown(tecla,_pause)
        if not self.ponte:raise RuntimeError('Motor interno ainda nao conectado')
        if not self.permitido():return False
        if not self.modificadores_livres():return False
        tecla=tecla.lower()
        if tecla=='tab':self.parar_movimento();self.ponte.selecionar();self.nativas.add(tecla);return True
        barra=self.dados.recargas_atalhos();skill=barra.get(tecla)
        if skill:
            if not skill['ready']:
                self.ultima_resposta=dict(tecla=tecla,skill=skill['skill'],ok=False,motivo='recarga_em_andamento');return False
            # Pedido dentro da trava de 500 ms do cliente e sempre recusado. Esperar o
            # instante exato evita repetir a recusa no mesmo compasso do ataque automatico.
            espera=getattr(self.dados,'espera_habilidade',lambda:None)()
            # A trava abre no maximo 500 ms apos o ultimo golpe. Se continuar
            # "fechada" por mais de 2 s, a leitura nao vale (ataque automatico
            # sem fim, relogio parado): envia como antes em vez de travar a caca.
            import time
            agora=time.monotonic()
            if espera:
                desde=self.__dict__.setdefault('_trava_desde',agora)
                if agora-desde<2.:
                    self.ultima_resposta=dict(tecla=tecla,skill=skill['skill'],ok=False,motivo='janela_do_cliente',espera=espera);return False
            else:self.__dict__.pop('_trava_desde',None)
            self.parar_movimento()
            resposta=self.ponte.usar(skill['skill'])
            self.ultima_resposta=dict(tecla=tecla,skill=skill['skill'],ok=bool(resposta.get('resultado')),motivo='aceito_pelo_cliente' if resposta.get('resultado') else 'recusado_pelo_cliente')
            if not resposta.get('resultado'):return False
            self.nativas.add(tecla);return True
        if getattr(self.dados,'tipos_atalhos',{}).get(tecla)==0:
            self.ultima_resposta=dict(tecla=tecla,ok=False,motivo='slot_vazio');return False
        return super().keyDown(tecla,_pause)

    def keyUp(self,tecla,_pause=False):
        if tecla in self.nativas:self.nativas.discard(tecla);return True
        return super().keyUp(tecla,_pause)

    def executar_w1(self,tecla,skill_id,alvo_id,esperar,ativo):
        """Pulso de movimento e ataque pela thread, sem tecla textual no chat."""
        self.w1_enviado=False
        self.ultima_resposta=None
        def conferir():
            if not ativo() or not self.permitido() or not self.modificadores_livres():return None
            s=self.dados.snapshot();t=s.get('target');p=s['player']
            barra=self.dados.recargas_atalhos().get(tecla)
            if not t or t['id']!=alvo_id or t['hp']<=0 or not t.get('hostile') or p['hp']<=0:return None
            distancia=math.dist(p['position'],t['position'])
            if distancia>2.4:return None
            if not barra or barra['skill']!=skill_id or not barra['ready']:return None
            return p,t,distancia
        conferido=conferir()
        if not conferido:return False
        player,alvo,distancia=conferido
        # Uma nova tentativa de W exige HP menor desde a anterior no mesmo
        # ID. Sem novo dano, o ataque continua sem repetir deslocamento.
        repetir=.05<distancia<=2.2 and (getattr(self,'_w1_id',None)!=alvo_id or alvo['hp']<getattr(self,'_w1_hp',alvo['hp']))
        if repetir:
            if self.fechar_bloqueadores():return False
            self.parar_movimento()
            # PostMessage(W) passa pelo teclado do chat. Usa o mesmo motor
            # nativo da caminhada, num trecho curto em direção ao alvo.
            pos=player['position'];passo=min(.35,distancia)
            ponto=tuple(a+(b-a)*passo/distancia for a,b in zip(pos,alvo['position']))
            try:
                if not self.mover_para(ponto,time.monotonic(),forcar=True):return False
                esperar(.035)
            finally:self.parar_movimento()
            if not conferir():return False
            self._w1_id=alvo_id;self._w1_hp=alvo['hp'];self.w1_enviado=True
        try:return self.keyDown(tecla)
        finally:self.keyUp(tecla)

    def orientar_para(self,ponto,ativo=lambda:True):
        if not self.ponte:return False
        for _ in range(24):
            if not ativo() or not self.permitido():return False
            erro=erro_camera(self.dados.camera_regional(),ponto)
            if abs(erro)<=8:return True
            self.ponte.girar(max(-.15,min(.15,math.radians(erro))))
            time.sleep(.005)
        return abs(erro_camera(self.dados.camera_regional(),ponto))<=8

    def recuperar_alvo(self,alvo):
        if not self.ponte or not self.permitido():return False
        if self.fechar_bloqueadores():return False
        # Selecionar uma identidade nao e um ataque. Preserva o destino
        # enquanto o alvo e conferido; a habilidade para o movimento depois.
        try:return bool(self.ponte.focar(alvo).get('resultado'))
        except OperacaoPonteRecusada:
            self.ultima_resposta=dict(ok=False,motivo='alvo_recusado_pela_ponte',target_id=alvo['id'])
            return False

    def _enviar_movimento(self,ponto):
        try:self.ponte.mover(*ponto)
        except MovimentoDesatualizado:
            self.replanejar_movimento=True
            self.destino=None;self.movimento_em=-100.
            return False
        return True

    def mover_para(self,ponto,agora,forcar=False):
        if not self.ponte:raise RuntimeError('Motor nao conectado')
        if not self.permitido():return False
        if self.fechar_bloqueadores():return False
        self.replanejar_movimento=False
        pos_atual=self.dados.snapshot()['player']['position']
        if math.dist(pos_atual,ponto)>11.5:
            self.replanejar_movimento=True
            self.destino=None;self.movimento_em=-100.
            return False
        # O cliente descarta a ordem entregue durante a animacao do golpe
        # final. Sem deslocamento desde o envio, ela nao esta ativa: reenviar
        # em .3s evita esperar o prazo de colisao (1.2s) e um bloqueio falso.
        descartada=(self.movendo and self.pos_envio is not None and agora-self.movimento_em>=.3
                    and math.dist(pos_atual,self.pos_envio)<.1)
        # O destino nativo continua ativo. Reenviar a mesma ordem durante
        # a caminhada pode reiniciar a animação sem acrescentar movimento.
        if not forcar and not descartada:
            if self.movendo and self.destino is not None and math.dist(ponto,self.destino)<.35:return False
            if agora-self.movimento_em<.3 and self.destino is not None and math.dist(ponto,self.destino)<1:return False
            if self.movendo and self.destino is not None and agora-self.movimento_em<1.5:
                if math.dist(pos_atual,self.destino)>2 and math.dist(ponto,self.destino)<5:return False
        if not self._enviar_movimento(ponto):return False
        self.destino=tuple(ponto);self.movimento_em=agora;self.movendo=True;self.pos_envio=tuple(pos_atual);return True

    def fechar_cte(self):
        cancelar=getattr(self.ponte,'cancelar_cte',None)
        return bool(cancelar()) if cancelar else False

    def fechar_bloqueadores(self):
        fechar=getattr(self.ponte,'fechar_passe',None)
        if fechar and fechar():
            self.geracao_modal=getattr(self,'geracao_modal',0)+1
            self.ultimo_modal_fechado='season_pass';return True
        if self.fechar_cte():
            self.geracao_modal=getattr(self,'geracao_modal',0)+1
            self.ultimo_modal_fechado='cte_elter';return True
        return False

    def parar_movimento(self):
        if self.ponte and self.movendo:
            pos=self.dados.snapshot()['player']['position'];self._enviar_movimento(pos)
        self.movendo=False;self.destino=None;self.movimento_em=-100.;self.pos_envio=None

    def finalizar(self):
        if self.ponte:
            ponte=self.ponte
            try:self.parar_movimento()
            finally:ponte.close();self.ponte=None
            if ponte.instalada or ponte.incerta:raise RuntimeError('Ponte sem confirmacao de remocao; reinicie esse cliente antes de outra caca')
