"""Alterna combate, saida, retorno ao portal e entrada Elite confirmada."""
import copy,math,threading,time
from huntingaitan.rotas.entrada_mina import EntradaMina,PORTAL,SAVE_MINA
from huntingaitan.rotas.mina_lenfer import dentro_mina


class CicloMina:
    def __init__(self,perfil,control,emitir,ler,executar,sair,entrar,criar_rota=EntradaMina,*,servico=None,criar_rota_npc=None,renovar=None):
        self.perfil=copy.deepcopy(perfil);self.control=control;self.emitir=emitir
        self.ler=ler;self.executar=executar;self.sair=sair;self.entrar=entrar;self.criar_rota=criar_rota
        self.concluidas=0;self.etapa='iniciar';self.abate_confirmado=False;self.reiniciar=False
        self.servico=servico;self.criar_rota_npc=criar_rota_npc;self.encerrar_apos_servico=False
        self.renovar=renovar;self.ausencias_bencao=0

    def evento(self,e):
        # Cada motor libera suas teclas ao terminar uma etapa; o painel so
        # recebe finished quando todo o ciclo realmente termina.
        if e.get('event')=='finished':return
        if e.get('event')=='dungeon_complete':self.abate_confirmado=True
        if e.get('event')=='mina_reset':self.reiniciar=True
        self.emitir(dict(e,cycles_completed=self.concluidas))

    def passo(self):
        contexto=self.ler();pos=contexto['position']
        if contexto['hp']<=0:
            self.control.reason='personagem_sem_vida';self.control.stop.set();return
        from huntingaitan.rotas.renovacao_giovanni import zona_cidade
        servico_inicial=self.servico and self.perfil.get('mina_servico_npc',True) and math.dist(pos,SAVE_MINA)<=8
        pode_renovar=self.etapa in ('retornar','entrar','liberar_entrada') or self.etapa=='iniciar' and not servico_inicial
        if self.renovar and self.perfil.get('renew_giovanni') and not self.encerrar_apos_servico and not dentro_mina(pos) and pode_renovar:
            if contexto.get('bencao_ativa') is False or zona_cidade(pos):
                self.ausencias_bencao+=1
                if self.ausencias_bencao<2:return
                self.etapa='mina_renovar_bencao';self.ausencias_bencao=0
            else:self.ausencias_bencao=0
        else:self.ausencias_bencao=0
        if self.etapa=='iniciar':self.etapa='dg' if dentro_mina(pos) else 'npc_reparar_rota' if servico_inicial else 'retornar'
        self.emitir(dict(event='cycle',state=self.etapa,cycles_completed=self.concluidas))
        if self.etapa=='mina_renovar_bencao':
            if dentro_mina(pos):self.etapa='dg';return
            if not zona_cidade(pos) and math.dist(pos,SAVE_MINA)>8:
                from huntingaitan.rotas.servico_mina import criar_rota as rota_padrao
                rota=(self.criar_rota_npc or rota_padrao)(contexto['pasta'],pos,'vender')
                self.control.reason='etapa_em_andamento'
                self.executar(dict(self.perfil,duration_minutes=0,mina_repeat=False),self.evento,self.control,percurso=rota)
                if self.control.reason!='entrada_alcancada' and not self.control.stop.is_set():self.control.stop.set()
                return
            if not self.renovar() or self.control.stop.is_set():
                if not self.control.stop.is_set():self.control.reason='mina_bencao_nao_confirmada';self.control.stop.set()
                return
            self.etapa='retornar'
        elif self.etapa=='dg':
            if not dentro_mina(pos):self.etapa='retornar';return
            self.abate_confirmado=False;self.reiniciar=False;self.control.reason='etapa_em_andamento'
            p=dict(self.perfil,duration_minutes=0,mina_repeat=False)
            self.executar(p,self.evento,self.control)
            if self.control.stop.is_set():return
            if self.abate_confirmado:
                self.concluidas+=1;self.etapa='sair'
                self.emitir(dict(event='cycle',state='dg_concluida',cycles_completed=self.concluidas,message='Malik confirmado; saindo do grupo para repetir no Elite.'))
            elif self.reiniciar:self.etapa='corrigir_entrada'
            elif not self.control.stop.is_set():
                # Um motor que encerrou por morte/cena invalida nao e uma DG
                # concluida e nao deve ser reiniciado silenciosamente.
                self.control.stop.set()
        elif self.etapa=='sair':
            if not dentro_mina(pos) or self.sair():
                limite=self.perfil.get('mina_cycles',0)
                if self.servico and self.perfil.get('mina_servico_npc',True):
                    self.encerrar_apos_servico=bool(not self.perfil.get('mina_repeat') or limite and self.concluidas>=limite)
                    self.etapa='npc_reparar_rota'
                elif limite and self.concluidas>=limite:
                    self.control.reason='ciclos_concluidos';self.control.stop.set()
                else:self.etapa='retornar'
        elif self.etapa in ('npc_reparar_rota','npc_vender_rota'):
            from huntingaitan.leitura.npc_mina import NPCS
            funcao='reparar' if self.etapa=='npc_reparar_rota' else 'vender'
            if dentro_mina(pos):self.etapa='sair';return
            if math.dist(pos,NPCS[funcao]['posicao'])<=5:
                self.etapa='npc_'+funcao;return
            from huntingaitan.rotas.servico_mina import criar_rota as rota_padrao
            rota=(self.criar_rota_npc or rota_padrao)(contexto['pasta'],pos,funcao)
            self.control.reason='etapa_em_andamento'
            self.executar(dict(self.perfil,duration_minutes=0,mina_repeat=False),self.evento,self.control,percurso=rota)
            if self.control.reason=='entrada_alcancada':self.etapa='npc_'+funcao
            elif not self.control.stop.is_set():self.control.stop.set()
        elif self.etapa in ('npc_reparar','npc_vender'):
            funcao='reparar' if self.etapa=='npc_reparar' else 'vender'
            if not self.servico or not self.servico(funcao):
                if not self.control.stop.is_set():self.control.reason='servico_npc_nao_confirmado';self.control.stop.set()
                return
            if self.control.stop.is_set():return
            if funcao=='reparar':self.etapa='npc_vender_rota'
            elif self.encerrar_apos_servico:self.control.reason='ciclos_concluidos';self.control.stop.set()
            else:self.etapa='retornar'
        elif self.etapa in ('retornar','liberar_entrada'):
            if dentro_mina(pos):self.etapa='corrigir_entrada';return
            liberar=self.etapa=='liberar_entrada'
            if not liberar and math.dist(pos,PORTAL)<=4:self.etapa='entrar';return
            if liberar:rota=self.criar_rota(contexto['pasta'],pos,bloqueadores=getattr(self.control,'bloqueadores_portal',()))
            else:rota=self.criar_rota(contexto['pasta'],pos)
            self.control.reason='etapa_em_andamento'
            self.executar(dict(self.perfil,duration_minutes=0,mina_repeat=False),self.evento,self.control,percurso=rota)
            if getattr(self.control,'reason',None)=='entrada_alcancada':self.etapa='entrar'
            elif not self.control.stop.is_set():self.control.stop.set()
        elif self.etapa=='entrar':
            if self.entrar():self.etapa='dg'
            elif dentro_mina(self.ler()['position']):self.etapa='corrigir_entrada'
            elif getattr(self.control,'bloqueadores_portal',None):self.etapa='liberar_entrada'
            else:self.etapa='retornar'
        elif self.etapa=='corrigir_entrada':
            # Posicao interna sem comprovacao de Elite: sai sem contar abate.
            if self.sair():self.etapa='retornar'


def main(perfil,emitir,control):
    control.auto_ui_scale=perfil.get('auto_ui_scale',True)
    control.background_keys=bool(perfil.get('background_keys'))
    import keyboard
    from huntingaitan.leitura.dados_internos import DadosInternos
    from huntingaitan.combate.hunt_native import main as executar
    inicio=time.monotonic();fim=threading.Event();control.cycle_context=True
    def evento(e):
        if e.get('event')=='telemetry':e=dict(e,elapsed=time.monotonic()-inicio)
        emitir(e)
    def contexto():
        d=DadosInternos()
        try:
            p=d.snapshot()['player']
            contexto=dict(position=p['position'],hp=p['hp']/p['hp_max'],pasta=d.caminho.parent)
            if perfil.get('renew_giovanni'):
                from huntingaitan.rotas.renovacao_giovanni import EFEITOS
                contexto['bencao_ativa']=bool(EFEITOS.intersection(d.estados_controle()['active_skill_ids']))
            return contexto
        finally:d.close()
    def operacao(nome):
        evento(dict(event='status',state='initializing',message='Preparando saida do grupo.' if nome=='sair_grupo' else 'Preparando entrada da Mina no Elite.'))
        # Carrega reconhecimento visual somente ao chegar a uma interface.
        # Importar OpenCV aqui no inicio atrasava a primeira navegacao.
        from huntingaitan.rotas.operacoes_mina import sair_grupo,entrar_elite
        fn=sair_grupo if nome=='sair_grupo' else entrar_elite
        d=DadosInternos()
        try:
            from huntingaitan.rotas.ciclo_jardim import aguardar_cliente_jardim
            if not aguardar_cliente_jardim(d,control,evento,nome='Mina'):return False
            return fn(d,control,evento)
        finally:d.close()
    def motor(p,e,c,percurso=None):
        d=DadosInternos()
        try:
            from huntingaitan.rotas.ciclo_jardim import aguardar_cliente_jardim
            pronto=aguardar_cliente_jardim(d,c,evento,nome='Mina')
        finally:d.close()
        if pronto:return executar(p,e,c,percurso=percurso)
    def vigiar():
        while not fim.wait(.05):
            if keyboard.is_pressed('f12'):control.reason='F12';control.stop.set();return
            if perfil['duration_minutes'] and time.monotonic()-inicio>=perfil['duration_minutes']*60:
                control.reason='tempo_encerrado';control.stop.set();return
    def servico(funcao):
        from huntingaitan.rotas.servico_mina import executar as atender
        d=DadosInternos()
        try:return atender(d,control,evento,funcao)
        finally:d.close()
    def renovar():
        resultado={}
        def tarefa():
            try:
                from huntingaitan.rotas.ciclo_giovanni import executar_ciclo
                from huntingaitan.rotas.ciclo_jardim import aguardar_cliente_jardim
                d=DadosInternos()
                try:pronto=aguardar_cliente_jardim(d,control,evento,nome='Mina')
                finally:d.close()
                resultado['ok']=bool(pronto and not control.stop.is_set() and executar_ciclo(perfil,control,evento))
            except Exception as erro:resultado['erro']=erro
        worker=threading.Thread(target=tarefa,name='giovanni-mina-'+str(perfil['client_pid']),daemon=False)
        worker.start()
        while worker.is_alive():worker.join(.1)
        if 'erro' in resultado:raise resultado['erro']
        return resultado.get('ok',False)
    ciclo=CicloMina(perfil,control,evento,contexto,motor,lambda:operacao('sair_grupo'),lambda:operacao('entrar_elite'),servico=servico,renovar=renovar)
    if not control.stop.is_set():
        from huntingaitan.visao.controle_avisos import preparar_runtime_visual
        preparar_runtime_visual()
    threading.Thread(target=vigiar,daemon=True).start()
    try:
        emitir(dict(event='status',state='initializing',message='Conferindo posicao para iniciar o ciclo da Mina.'))
        if perfil['minimize_on_start'] and not control.background_keys and not control.stop.is_set() and not control.pause.is_set():
            d=DadosInternos()
            try:
                import ctypes
                from ctypes import wintypes as w
                d.u.ShowWindow.argtypes=[w.HWND,ctypes.c_int];d.u.SetForegroundWindow.argtypes=[w.HWND]
                d.u.ShowWindow(d.hwnd,9);d.u.SetForegroundWindow(d.hwnd)
            finally:d.close()
        while not control.stop.is_set():
            if control.pause.is_set():control.stop.wait(.1);continue
            etapa_anterior=ciclo.etapa;ciclo.passo()
            # A operação anterior já confirmou e encerrou seus recursos.
            # Avança a etapa pronta; falha sem progresso conserva o recuo.
            if not control.stop.is_set():control.stop.wait(.02 if ciclo.etapa!=etapa_anterior else .5)
    finally:
        fim.set()
        emitir(dict(event='finished',message='Ciclo da Mina encerrado; teclas liberadas.',cycles_completed=ciclo.concluidas,reason=getattr(control,'reason','controle_de_parada')))
