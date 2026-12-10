"""Executa o objetivo selecionado e repete a entrada no Jardim Dificil."""
import time,threading,math
from huntingaitan.rotas.jardim_aereo import dentro_jardim

def renovar_apos_carregamento(perfil,control,emitir,criar_leitor=None,executar=None):
    """Conecta a renovação após mapa e thread da janela responderem."""
    if criar_leitor is None:
        from huntingaitan.leitura.dados_internos import DadosInternos
        criar_leitor=DadosInternos
    if executar is None:
        from huntingaitan.rotas.ciclo_giovanni import executar_ciclo
        executar=executar_ciclo
    leitor=criar_leitor()
    try:
        if not aguardar_cliente_jardim(leitor,control,emitir):return False
    finally:leitor.close()
    if control.stop.is_set():return False
    return executar(perfil,control,emitir)

def aguardar_cliente_jardim(dados,control,emitir,limite=45,relogio=time.monotonic,dormir=time.sleep,nome='Jardim'):
    """A posicao muda antes de a thread da janela terminar o carregamento."""
    if not getattr(control,'background_keys',False):return True
    import ctypes
    from ctypes import wintypes as w
    u=dados.u;u.SendMessageTimeoutW.argtypes=[w.HWND,w.UINT,w.WPARAM,w.LPARAM,w.UINT,w.UINT,ctypes.POINTER(ctypes.c_size_t)]
    u.SendMessageTimeoutW.restype=w.LPARAM
    inicio=relogio();confirmacoes=0;mapa_anterior=None;avisou=False
    while not control.stop.is_set() and relogio()-inicio<limite:
        if control.pause.is_set():dormir(.1);continue
        try:
            s=dados.snapshot()['player'];mapa=dados.u32(dados.cena_validada()+0x38)
            if s['hp']<=0:control.reason='personagem_sem_vida';control.stop.set();return False
            resultado=ctypes.c_size_t()
            respondeu=bool(u.SendMessageTimeoutW(dados.hwnd,0,0,0,3,400,ctypes.byref(resultado)))
            confirmacoes=confirmacoes+1 if respondeu and mapa==mapa_anterior else (1 if respondeu else 0)
            mapa_anterior=mapa
            if confirmacoes>=2:return True
        except RuntimeError:confirmacoes=0;mapa_anterior=None
        if not avisou:
            emitir(dict(event='status',state='waiting',message='Aguardando o mapa e a thread da DG '+nome+' responderem antes de conectar o motor.'));avisou=True
        dormir(.2)
    if not control.stop.is_set():
        control.reason='jardim_carregamento_nao_confirmado' if nome=='Jardim' else 'mina_carregamento_nao_confirmado';control.stop.set()
        emitir(dict(event='error',message='O cliente ainda nao respondeu apos a troca de mapa; motor nao foi conectado.'))
    return False


def executar_trecho(perfil,emitir,control,motor,sair,parar=None):
    parar=parar or control.stop.is_set;limite=False
    def evento(e):
        nonlocal limite
        if e.get('event')=='jardim_limit':limite=True
        if e.get('event')!='finished':emitir(e)
    try:
        motor(perfil,evento,control)
        if parar() or not limite:return
        emitir(dict(event='cycle',state='jardim_sair',message='Trecho final alcancado; saindo antes dos Shiraz Infernais.'))
        while not parar():
            if sair():
                control.reason='jardim_trecho_encerrado'
                emitir(dict(event='cycle',state='jardim_saida_confirmada',message='Saida do Jardim confirmada; trecho encerrado sem enfrentar os Shiraz Infernais.'))
                return
            if not parar():
                emitir(dict(event='log',message='Saida do Jardim ainda nao confirmada; retomando a etapa de sair.'))
                time.sleep(.3)
    finally:
        emitir(dict(event='finished',reason=getattr(control,'reason','controle_de_parada'),message='Trecho do Jardim encerrado; teclas liberadas.'))


class CicloJardim:
    def __init__(self,perfil,control,emitir,ler,motor,sair,entrar,criar_rota=None,*,servico=None,criar_rota_npc=None,renovar=None):
        from huntingaitan.rotas.entrada_jardim import EntradaJardim
        self.perfil=perfil;self.control=control;self.emitir=emitir;self.ler=ler
        self.motor=motor;self.sair=sair;self.entrar=entrar;self.criar_rota=criar_rota or EntradaJardim
        self.servico=servico;self.criar_rota_npc=criar_rota_npc;self.encerrar_apos_servico=False
        self.renovar=renovar
        self.etapa='iniciar';self.trechos=0;self.limite=False;self.reiniciar=False;self.chefe_confirmado=False

    def evento(self,e):
        if e.get('event')=='jardim_limit' and self.perfil.get('jardim_goal','seridunn')=='antes_shiraz':self.limite=True
        if e.get('event')=='dungeon_complete' and self.perfil.get('jardim_goal','seridunn')=='seridunn':
            abate=e.get('abates',{}).get('seridunn')
            if abate:self.limite=True;self.chefe_confirmado=True;self.emitir(e)
        if e.get('event')=='jardim_reset':self.reiniciar=True
        if e.get('event') not in ('finished','dungeon_complete'):self.emitir(e)

    def passo(self):
        from huntingaitan.rotas.entrada_jardim import PORTAL,ALCANCE_ENTRADA
        contexto=self.ler();pos=contexto['position']
        if contexto['hp']<=0:
            self.control.reason='personagem_sem_vida';self.control.stop.set();return
        # Dentro da DG a ausência da bênção nunca interrompe o circuito.
        # Só agenda a cidade depois de confirmar a saída para o exterior.
        if (self.renovar and self.perfil.get('renew_giovanni') and not self.encerrar_apos_servico and not dentro_jardim(pos)
                and contexto.get('bencao_ativa') is False
                and self.etapa in ('iniciar','jardim_retornar','jardim_entrar','jardim_npc_retornar')):
            self.etapa='jardim_renovar_bencao'
        if self.etapa=='iniciar':self.etapa='jardim_percurso' if dentro_jardim(pos) else 'jardim_npc_retornar' if self.servico and self.perfil.get('jardim_servico_npc',True) else 'jardim_retornar'
        self.emitir(dict(event='cycle',state=self.etapa,segments_completed=self.trechos))
        if self.etapa=='jardim_renovar_bencao':
            if dentro_jardim(pos):self.etapa='jardim_percurso';return
            if not self.renovar() or self.control.stop.is_set():
                if not self.control.stop.is_set():self.control.reason='jardim_bencao_nao_confirmada';self.control.stop.set()
                return
            self.etapa='jardim_npc_retornar' if self.servico and self.perfil.get('jardim_servico_npc',True) else 'jardim_retornar'
        elif self.etapa=='jardim_percurso':
            if not dentro_jardim(pos):self.etapa='jardim_retornar';return
            self.limite=False;self.reiniciar=False;self.chefe_confirmado=False;self.control.reason='etapa_em_andamento'
            self.motor(dict(self.perfil,duration_minutes=0),self.evento,self.control)
            if self.control.stop.is_set():return
            if self.limite:self.trechos+=1;self.etapa='jardim_sair'
            elif self.reiniciar:self.etapa='jardim_corrigir_entrada'
            else:self.control.stop.set()
        elif self.etapa in ('jardim_sair','jardim_corrigir_entrada'):
            corrigir=self.etapa=='jardim_corrigir_entrada'
            if not dentro_jardim(pos) or self.sair():
                self.emitir(dict(event='cycle',state='jardim_saida_confirmada',segments_completed=self.trechos))
                limite=self.perfil.get('jardim_cycles',0)
                encerrar=not corrigir and (not self.perfil.get('jardim_repeat',True) or limite and self.trechos>=limite)
                if self.servico and self.perfil.get('jardim_servico_npc',True):
                    self.encerrar_apos_servico=bool(encerrar);self.etapa='jardim_npc_retornar'
                elif encerrar:
                    self.control.reason='jardim_concluido' if self.chefe_confirmado else 'jardim_trecho_encerrado';self.control.stop.set()
                else:self.etapa='jardim_retornar'
        elif self.etapa=='jardim_npc_retornar':
            from huntingaitan.rotas.servico_npc import NPC,RotaLuis,ALCANCE_NPC
            if dentro_jardim(pos):self.etapa='jardim_corrigir_entrada';return
            if math.dist(pos,NPC)<=ALCANCE_NPC:self.etapa='jardim_npc_servico';return
            rota=(self.criar_rota_npc or RotaLuis)(contexto['pasta'],pos)
            self.control.reason='etapa_em_andamento'
            self.motor(dict(self.perfil,duration_minutes=0),self.evento,self.control,percurso=rota)
            if self.control.reason=='entrada_alcancada':self.etapa='jardim_npc_servico'
            elif not self.control.stop.is_set():self.control.stop.set()
        elif self.etapa=='jardim_npc_servico':
            if self.servico():
                if self.encerrar_apos_servico:
                    self.control.reason='jardim_concluido' if self.chefe_confirmado else 'jardim_trecho_encerrado';self.control.stop.set()
                else:self.etapa='jardim_retornar'
            elif not self.control.stop.is_set():
                self.control.reason='servico_npc_nao_confirmado';self.control.stop.set()
        elif self.etapa in ('jardim_retornar','jardim_liberar_entrada'):
            if dentro_jardim(pos):self.etapa='jardim_corrigir_entrada';return
            liberar=self.etapa=='jardim_liberar_entrada'
            # O personagem pode parar no centro da célula vizinha ao altar;
            # a entrada visual ainda funciona nessa margem de interação.
            if not liberar and math.dist(pos,PORTAL)<=5.5:self.etapa='jardim_entrar';return
            rota=self.criar_rota(contexto['pasta'],pos,bloqueadores=getattr(self.control,'bloqueadores_portal',()) if liberar else ())
            self.control.reason='etapa_em_andamento'
            self.motor(dict(self.perfil,duration_minutes=0),self.evento,self.control,percurso=rota)
            if self.control.reason=='entrada_alcancada':self.etapa='jardim_entrar'
            elif not self.control.stop.is_set():self.control.stop.set()
        elif self.etapa=='jardim_entrar':
            if self.entrar():self.etapa='jardim_percurso'
            elif dentro_jardim(self.ler()['position']):
                # O motor confirma a dificuldade em duas capturas antes de
                # combater. Timeout da tela de entrada não autoriza expulsar
                # o personagem de uma DG em que ele já entrou.
                self.emitir(dict(event='log',message='Personagem já dentro do Jardim; reconfirmando dificuldade no motor sem sair do grupo.'))
                self.etapa='jardim_percurso'
            elif getattr(self.control,'bloqueadores_portal',None):self.etapa='jardim_liberar_entrada'
            else:
                # Falha de OCR/tempo não autoriza sair do grupo: isso podia
                # expulsar o personagem logo após os cliques de entrada e
                # consumir uma tentativa. Mantém a etapa para repetir a
                # confirmação sem refazer o circuito nem clicar em sair.
                atual=self.ler()['position']
                afastado=math.dist(atual,PORTAL)>5.5
                self.emitir(dict(event='log',message='Fora do alcance do altar; retomando aproximação antes de abrir o Jardim.' if afastado else 'Entrada do Jardim não confirmada; mantendo o grupo e repetindo a confirmação.'))
                self.etapa='jardim_retornar' if afastado else 'jardim_entrar'


def main(perfil,emitir,control):
    import keyboard
    from huntingaitan.combate.hunt_native import main as executar_motor
    from huntingaitan.leitura.dados_internos import DadosInternos
    from huntingaitan.rotas.operacoes_mina import sair_grupo,entrar_jardim
    from huntingaitan.visao.controle_avisos import preparar_runtime_visual
    inicio=time.monotonic();fim=threading.Event();control.cycle_context=True
    control.auto_ui_scale=perfil.get('auto_ui_scale',True)
    control.background_keys=perfil.get('background_keys',False)
    control.jardim_difficulty=perfil.get('jardim_difficulty','dificil')
    def evento(e):
        if e.get('event')=='telemetry':e=dict(e,elapsed=time.monotonic()-inicio)
        emitir(e)
    def ler():
        dados=DadosInternos()
        try:
            p=dados.snapshot()['player']
            from huntingaitan.rotas.renovacao_giovanni import EFEITOS
            return dict(position=p['position'],hp=p['hp']/p['hp_max'],pasta=dados.caminho.parent,
                        bencao_ativa=bool(EFEITOS.intersection(dados.estados_controle()['active_skill_ids'])))
        finally:dados.close()
    def motor(p,emitir_motor,c,percurso=None):
        dados=DadosInternos()
        try:pronto=aguardar_cliente_jardim(dados,c,evento)
        finally:dados.close()
        if pronto:return executar_motor(p,emitir_motor,c,percurso=percurso)
    def operacao(entrada=False):
        dados=DadosInternos()
        try:
            if not aguardar_cliente_jardim(dados,control,evento):return False
            if dados.snapshot()['player']['hp']<=0:
                control.reason='personagem_sem_vida';control.stop.set();return False
            if entrada:return entrar_jardim(dados,control,evento)
            return sair_grupo(dados,control,evento,dentro=dentro_jardim,nome='Jardim')
        finally:dados.close()
    def vigiar():
        while not fim.wait(.05):
            if keyboard.is_pressed('f12'):control.reason='F12';control.stop.set();return
            if perfil.get('duration_minutes',0) and time.monotonic()-inicio>=perfil['duration_minutes']*60:
                control.reason='tempo_encerrado';control.stop.set();return
    def servico():
        from huntingaitan.rotas.servico_npc import executar_servico
        d=DadosInternos()
        try:return executar_servico(d,control,evento)
        finally:d.close()
    def renovar():
        from huntingaitan.rotas.ciclo_giovanni import executar_ciclo
        resultado={}
        def tarefa():
            try:resultado['ok']=renovar_apos_carregamento(perfil,control,evento)
            except Exception as erro:resultado['erro']=erro
        worker=threading.Thread(target=tarefa,name='giovanni-jardim-'+str(perfil['client_pid']),daemon=False)
        worker.start()
        while worker.is_alive():worker.join(.1)
        if 'erro' in resultado:raise resultado['erro']
        return resultado.get('ok',False)
    ciclo=CicloJardim(perfil,control,evento,ler,motor,operacao,lambda:operacao(True),servico=servico,renovar=renovar)
    preparar_runtime_visual();threading.Thread(target=vigiar,daemon=True).start()
    try:
        while not control.stop.is_set():
            if control.pause.is_set():control.stop.wait(.1);continue
            ciclo.passo()
            if not control.stop.is_set():control.stop.wait(.3)
    finally:
        fim.set()
        emitir(dict(event='finished',reason=getattr(control,'reason','controle_de_parada'),segments_completed=ciclo.trechos,message='Ciclo do Jardim encerrado; teclas liberadas.'))
