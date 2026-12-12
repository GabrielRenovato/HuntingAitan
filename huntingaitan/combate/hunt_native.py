"""Motor por dados internos validados; nao usa minimapa para posicao, vida ou alvo."""
import ctypes,os,time,math,threading,re,unicodedata
from ctypes import wintypes as w
from huntingaitan.leitura.dados_internos import DadosInternos
from huntingaitan.leitura.janela_cliente import janela_em_foco
from huntingaitan.configuracao.perfil_hunt import validar
from huntingaitan.combate.recuperacao_alvo import RecuperacaoAlvo
from huntingaitan.combate.selecao_regional import BuscaRegional,troca_direta_ativa
from huntingaitan.entrada.entrada_segura import liberar_tecla,liberar_mouse,preparar_pressao_sem_pausa
from huntingaitan.rotas.navegador_local import NavegadorLocal
from huntingaitan.combate.cancelamento_normal import CancelamentoNormal,executar_combo,perfil_combo,duracao_tecla
from huntingaitan.combate.cura_prioritaria import CuraPrioritaria
from huntingaitan.combate.reacoes import Reacoes,sangue_sagrado
from huntingaitan.combate.confirmacao_reacao import ConfirmacaoReacao
from huntingaitan.combate.confirmacao_buff import ConfirmacaoBuff
from huntingaitan.combate.identidade_mob import verit_mutante
from huntingaitan.combate.defesa_dg import DefesaDG
from huntingaitan.combate.ritmo_padrao import configurar_ritmo
from huntingaitan.combate.vigia_ataque import VigiaAtaque
from huntingaitan.combate.destravar_colisao import DestravarColisao
from huntingaitan.combate.alvo_movel import AlvoMovel
from huntingaitan.combate.limpeza_local import LimpezaLocal
from huntingaitan.combate.vigia_dg_vazia import VigiaDGVazia
from huntingaitan.visao.controle_avisos import ObservadorAvisos
from huntingaitan.rotas.circuito_termes import CircuitoTermes,dentro_regiao,conferir_arquivos,distancia_segmento
from huntingaitan.rotas.retirada_penza import RetiradaPenza
from huntingaitan.rotas.circuito_penza_leste import CircuitoPenzaLeste,dentro_penza_leste,conferir_penza_leste,plano_penza_leste
from huntingaitan.rotas.circuito_verit import CircuitoVerit,dentro_verit,conferir_verit
from huntingaitan.rotas.circuito_verit_leste import CircuitoVeritLeste,dentro_leste,conferir_leste
from huntingaitan.rotas.circuito_verit_oeste import CircuitoVeritOeste,dentro_oeste,conferir_oeste
from huntingaitan.rotas.circuito_verit_misto import CircuitoVeritMisto,dentro_misto,conferir_misto,verit_misto
from huntingaitan.rotas.circuito_leopold import CircuitoLeopold,dentro_leopold,conferir_leopold,hueron_permitido
from huntingaitan.rotas.circuito_plantas import CircuitoPlantas,dentro_plantas,conferir_plantas
from huntingaitan.rotas.circuito_croshu import CircuitoCroshu,dentro_croshu,longe_menores,conferir_croshu
from huntingaitan.rotas.circuito_cinzas import CircuitoCinzas,dentro_cinzas,conferir_cinzas
from huntingaitan.rotas.circuito_butos import CircuitoButos,dentro_butos,conferir_butos,plano_butos
from huntingaitan.rotas.circuito_cinzas_sul import CircuitoCinzasSul,dentro_cinzas_sul,conferir_cinzas_sul
from huntingaitan.rotas.circuito_cinzas_perto import CircuitoCinzasPerto,dentro_cinzas_perto,conferir_cinzas_perto
from huntingaitan.rotas.mina_lenfer import MinaLenfer,dentro_mina
from huntingaitan.rotas.jardim_aereo import JardimAereo,dentro_jardim,lazapa_protegido,eh_shiraz_infernal
from huntingaitan.rotas.jardim_seridunn import JardimSeridunn
from huntingaitan.combate.hunt_core import CadenciaCombate,erro_angular,VerificadorMovimento,AgendaBuffs,executar_buff
from huntingaitan.entrada.teclas_controladas import TeclasControladas

NOMES={'verit':'Verit Mutante','penza':'Penza Poderosa Mutante','croshu':'Croshu Mutante das Cinzas','tet':'Tet das Chamas','buto':'Buto Mutante','planta':'Planta Carnívora Mutante','croshu_ungor':'Cão Mutante Croshu'}
def _gravar_se_pedido(dados,log):
    """Com AIKA_GRAVAR_SESSAO definido, grava as leituras em app_sessions/ para reproducao offline."""
    if not os.environ.get('AIKA_GRAVAR_SESSAO'):return dados
    from huntingaitan.leitura.sessao import DadosGravador,caminho_gravacao
    arquivo=caminho_gravacao()
    log('Gravando leituras do cliente para reproducao offline.',arquivo=str(arquivo))
    return DadosGravador(dados,arquivo)

def nome_normal(s):return re.sub('[^a-z]','',unicodedata.normalize('NFKD',s.lower()))
# Regras de area por modo de patrulha. Modos fora da tabela usam o raio em torno da base.
REGRAS_AREA={
    'leopold_ancioes':lambda t,pl:dentro_leopold(t['position']),
    'cinzenta_buto_todos':lambda t,pl:dentro_butos(t['position']),
    'cinzenta_croshu_trio':lambda t,pl:dentro_cinzas(t['position']),
    'cinzenta_croshu_sul':lambda t,pl:dentro_cinzas_sul(t['position']),
    'cinzenta_croshu_perto':lambda t,pl:dentro_cinzas_perto(t['position']),
    'ungor_croshu':lambda t,pl:dentro_croshu(t['position']) and longe_menores(t['position']),
    'ungor_plantas':lambda t,pl:dentro_plantas(t['position']),
    'termes_penza':lambda t,pl:dentro_regiao(t['position']),
    'termes_penza_leste':lambda t,pl:dentro_penza_leste(t['position']),
    'termes_verit':lambda t,pl:dentro_verit(t['position']),
    'termes_verit_leste':lambda t,pl:dentro_leste(t['position']),
    'termes_verit_oeste':lambda t,pl:dentro_oeste(t['position']),
    'termes_verit_misto':lambda t,pl:dentro_misto(t['position']),
    'mina_lenfer':lambda t,pl:dentro_mina(t['position']),
    'jardim_aereo':lambda t,pl:dentro_jardim(t['position']) and nome_normal(t['name'])!='seridunn' and not eh_shiraz_infernal(t['name']) and not lazapa_protegido(t['name'],pl['position']),
}
def especie_da_caca(target,profile):
    if profile.get('patrol_mode')=='leopold_ancioes' and not hueron_permitido(target):return False
    if profile.get('patrol_mode')=='termes_penza_leste' and target.get('template_id')!=1377:return False
    if profile.get('patrol_mode')=='termes_verit_misto':return verit_misto(target)
    if profile['target']=='verit':return verit_mutante(target)
    return profile['target']=='qualquer' or nome_normal(target['name'])==nome_normal(NOMES[profile['target']])


def alvo_permitido(target,player,base,profile):
    if not target or not target['hostile'] or target['hp']<=0:return False
    # Floresta Cinzenta e campo aberto: subir num tronco caido deixa o personagem
    # ~5 m acima do Croshu; com limite 5 o alvo era solto e reselecionado (vai e volta).
    limite_altura=8 if str(profile.get('patrol_mode','')).startswith('cinzenta_') else 5
    if abs(target['height']-player['height'])>limite_altura:return False
    regra=REGRAS_AREA.get(profile.get('patrol_mode'))
    if profile.get('patrol_mode')=='jardim_aereo' and profile.get('jardim_goal','seridunn')=='seridunn':
        regra=lambda t,pl:dentro_jardim(t['position'])
    if regra is not None:
        if not regra(target,player):return False
    elif math.dist(target['position'],base)>profile['radius']:return False
    if math.dist(target['position'],player['position'])>profile['radius']:return False
    return especie_da_caca(target,profile)

def alvo_com_linha_livre(target,pos,navegador):
    """Evita selecionar entidade atrás de parede usando a grade de colisão."""
    grade=getattr(navegador,'grade',None)
    if grade is None:return True
    try:
        a=grade.celula(pos);b=grade.celula(target['position'])
        if grade.indice(a) is None or grade.indice(b) is None:return False
        return grade.linha_livre(a,b) or rota_curta(grade,a,b,pos,target['position'])
    except (AttributeError,TypeError,ValueError,IndexError):
        return True

_ROTAS_CURTAS={}
def rota_curta(grade,a,b,pos,destino):
    """Uma pedra ou arvore entre o personagem e o mob nao e parede: aceita o alvo
    quando ha caminho andavel pouco maior que a reta. No grupo de Butos o spawn
    de 2731,1297 fica atras de uma pedra vista da base e nunca era escolhido."""
    chave=(id(grade),a,b)
    if chave not in _ROTAS_CURTAS:
        if len(_ROTAS_CURTAS)>512:_ROTAS_CURTAS.clear()
        reta=math.dist(pos,destino)
        rota=grade.caminho(pos,destino,alcance=1.5,max_nos=4000)
        _ROTAS_CURTAS[chave]=bool(rota) and sum(math.dist(u,v) for u,v in zip([pos]+rota,rota))<=max(reta*1.6,reta+10)
    return _ROTAS_CURTAS[chave]

def observador_navegacao(percurso,circuito,jardim,chave):
    # Recuperar a rota da DG não pode trocar o destino da aproximação do mob.
    if chave[0] in ('mob','busca','recuperar_ataque'):return None
    return percurso if percurso is not None else circuito if jardim else None

class ProgressoNativo:
    def __init__(self,alvo,agora):
        self.ref=alvo['ref'];self.id=alvo['id'];self.nome=nome_normal(alvo['name']);self.hp=alvo['hp'];self.posicao=alvo.get('position');self.nome_original=alvo['name']
        self.template_id=alvo.get('template_id')
        self.ultimo_dano=agora;self.dano=False;self.zero_desde=None;self.leituras_zero=0
        self.abertura_enviada=False
        self.confirmacao_desde=None
        self.aproximacao_em=None;self.aproximacao_distancia=None

    def pausar_tempos(self,segundos):
        self.ultimo_dano+=segundos
        if self.aproximacao_em is not None:self.aproximacao_em+=segundos

    def aproximacao_estagnada(self,agora,distancia,limite=8.):
        # Entre 2,4 e 3 m sem dano recente o motor ainda se aproxima (precisa_aproximar).
        # Um mob atras de viga/pilar nessa faixa prendia o personagem por minutos.
        if distancia<=2.4:
            self.aproximacao_em=None;self.aproximacao_distancia=None;return False
        if (self.aproximacao_em is None or self.aproximacao_distancia-distancia>=.75
                or self.dano and agora-self.ultimo_dano<2):
            self.aproximacao_em=agora;self.aproximacao_distancia=distancia
        return agora-self.aproximacao_em>=limite

    def pausar_confirmacao(self,agora):
        if self.confirmacao_desde is None:self.confirmacao_desde=agora

    def retomar_confirmacao(self,agora):
        if self.confirmacao_desde is not None:
            self.pausar_tempos(max(0,agora-self.confirmacao_desde));self.confirmacao_desde=None
    def observar(self,alvo,agora):
        if alvo is None:return 'ausente'
        if alvo['id']!=self.id:return 'outro'
        if self.template_id is not None and alvo.get('template_id') is not None:
            if alvo['template_id']!=self.template_id:return 'outro'
        elif nome_normal(alvo['name'])!=self.nome:return 'outro'
        # O endereco pode mudar na atualizacao do cliente; o ID continua sendo
        # a identidade do mob. Aceita a nova referencia sem buscar com TAB.
        self.ref=alvo['ref'];self.posicao=alvo.get('position',self.posicao)
        if alvo['hp']<=0:
            if self.zero_desde is None:self.zero_desde=agora
            self.leituras_zero+=1
            return 'morto' if self.leituras_zero>=2 and agora-self.zero_desde>=.25 else 'confirmando_morte'
        self.zero_desde=None;self.leituras_zero=0
        if alvo['hp']<self.hp:self.ultimo_dano=agora;self.dano=True
        self.hp=alvo['hp']
        return 'mesmo'
    def precisa_aproximar(self,agora,distancia):
        # Tambem vale depois de acertar: stun, deslocamento do mob ou um toque
        # de cancelamento podem tirar o personagem do alcance novamente.
        return distancia>3. or (distancia>2.4 and (not self.dano or agora-self.ultimo_dano>=1.5))
    def aproximacao_falhou(self,agora,distancia,perfil):
        # Depois do primeiro dano, stun ou recarga nao autorizam abandonar o mob.
        return not self.dano and (agora-self.ultimo_dano>=perfil['no_damage_seconds'] or distancia>perfil['radius'])


def main(profile,event_sink,control,percurso=None):
    profile=validar(profile)
    if percurso is None:
        from huntingaitan.rotas.chegada_circuito import executar_chegada
        if not executar_chegada(profile,event_sink,control,_executar_motor,DadosInternos):return
    return _executar_motor(profile,event_sink,control,percurso=percurso)


def _executar_motor(profile,event_sink,control,percurso=None):
    if percurso is not None and getattr(percurso,'caminhada_giovanni',False):
        from huntingaitan.rotas.retorno_caca import executar
        return executar(profile,event_sink,control,percurso,DadosInternos)
    from huntingaitan.visao.controle_avisos import preparar_runtime_visual
    preparar_runtime_visual()
    import keyboard,pydirectinput as entrada
    p=validar(profile);entrada.PAUSE=0;pressionar_sem_pausa=preparar_pressao_sem_pausa(entrada)
    w1_ativo=bool(p['background_keys'] and p['cancel_normal'] and percurso is None)
    if percurso is not None:p.update(patrol_mode='base',target='qualquer',radius=min(12,p['radius']),buffs_enabled=False)
    if percurso is not None and getattr(percurso,'sem_combate',False):
        # Deslocamento até a caça não inicia uma rotação ofensiva pelo dano
        # recebido no caminho. Curas diretas e consumíveis permanecem ativos.
        p['reacoes']=[r for r in p['reacoes'] if r['tipo'] not in ('ataque','buff','buff_combate') and not sangue_sagrado(r)]
        for habilidade in p['skills']:habilidade['enabled']=False
    if p['background_keys']:
        from huntingaitan.entrada.entrada_motor import EntradaMotor
        entrada=EntradaMotor(p['client_hwnd'],p['client_pid']);pressionar_sem_pausa=preparar_pressao_sem_pausa(entrada)
        p['cancel_normal']=False
    u=ctypes.windll.user32;u.GetForegroundWindow.restype=w.HWND
    u.ShowWindow.argtypes=[w.HWND,ctypes.c_int];u.SetForegroundWindow.argtypes=[w.HWND]
    def foco():
        return dados is not None and (entrada.disponivel() if p['background_keys'] else janela_em_foco(u,dados.hwnd))
    def parar():return control.stop.is_set() or keyboard.is_pressed('f12')
    def ativo():return foco() and not parar() and not control.pause.is_set()
    fim=threading.Event();modal_bloqueia=threading.Event()
    ent=TeclasControladas(entrada,pressionar_sem_pausa,ativo,modal_bloqueia)
    confirmacao_buff=ConfirmacaoBuff()
    metricas=dict(abates=0,alvos_recuperados=0,buffs_confirmados=0,recusas=0,desvios=0)
    if p['background_keys']:entrada.permitido=lambda:ativo() and not modal_bloqueia.is_set()
    seg=ent.seg;ultima=ent.ultima;soltar=ent.soltar;liberar=ent.liberar;segurar=ent.segurar;esperar=ent.esperar;pulso=ent.pulso
    def log(msg,**d):event_sink(dict(event='log',message=msg,**d))
    dados=None;templa=None;seletor=None;monitor_thread=None
    try:
        dados=DadosInternos();dados=_gravar_se_pedido(dados,log);s=dados.snapshot();s2=dados.snapshot()
        if s['player']['hp']<=0:
            control.reason='personagem_sem_vida';control.stop.set();return
        if p['background_keys']:
            entrada.conectar(dados)
            for aviso in entrada.validar_regras(p):log(aviso)
            log('Ponte interna conectada na thread do cliente; camera, selecao, skills e movimento sem teclas globais.')
        log('Modo de envio de teclas.',segundo_plano=p['background_keys'])
        if w1_ativo:log('Combo de movimento + normal pela thread do cliente, sem W textual. Recarga real e novo dano exigidos; envio não comprova cancelamento da animação.')
        log('Leitura e controles vinculados a mesma janela do Aika.',janela=dados.hwnd,pid=getattr(dados,'pid',None),personagem=s['player'].get('name'))
        if math.dist(s['player']['position'],s2['player']['position'])>5:raise RuntimeError('Posicao interna instavel; tente novamente com o personagem parado.')
        event_sink(dict(event='status',state='waiting',message='Dados internos validados. Volte ao Aika para capturar a base e comecar.'))
        threading.Thread(target=ent.vigiar,args=(fim,),daemon=True).start()
        # Pedido normal de foco apos o usuario clicar em Comecar.
        if p['minimize_on_start'] and not p['background_keys'] and not control.pause.is_set() and not parar():
            u.ShowWindow(dados.hwnd,9)
            u.SetForegroundWindow(dados.hwnd)
        while not ativo():
            if parar():return
            time.sleep(.04)
        s=dados.snapshot();base=tuple(s['player']['position']) if p['auto_base'] else tuple(p['base'])
        if p['patrol_mode']=='buto_trio':
            if math.dist(s['player']['position'],base)>35:
                raise RuntimeError('Comece perto de 2711, 1292 na Floresta Cinzenta para cacar o grupo de Butos.')
            log('Grupo de Butos ativado: somente Buto Mutante a ate 30 unidades de 2711, 1292. Busca outro apos o abate; retorna quando a area estiver sem alvos acessiveis.')
        event_sink(dict(event='base',base=base));log('Base capturada por dados internos.',posicao=base)
        circuito=None;circuito_log=None;circuito_replanejar_em=0.;retirada_penza=None;regiao=dentro_regiao;verit=p['patrol_mode']=='termes_verit';plantas=p['patrol_mode']=='ungor_plantas';croshu=p['patrol_mode']=='ungor_croshu';cinzas=p['patrol_mode'] in ('cinzenta_croshu_trio','cinzenta_croshu_perto','cinzenta_croshu_sul','cinzenta_buto_todos');mina=p['patrol_mode'] in ('mina_lenfer','jardim_aereo');jardim=p['patrol_mode']=='jardim_aereo';mapa_mina=None
        troca_direta=troca_direta_ativa(p['patrol_mode'],p['background_keys'],percurso)
        if percurso is not None:
            circuito=percurso;regiao=percurso.contem
            log('Chegada ao ponto inicial da caça iniciada por coordenadas e colisão.' if getattr(percurso,'chegada_ao_circuito',False) else 'Retorno ao setor salvo após reviver iniciado por coordenadas e colisão.' if getattr(percurso,'retomada_apos_morte',False) else 'Retorno ao portal de '+getattr(percurso,'nome','Mina')+' iniciado por coordenadas e colisao; buffs aguardam a entrada na DG.')
            if getattr(percurso,'sem_combate',False):log('Caminhada até a caça sem selecionar ou atacar mobs; cura e parada permanecem ativas.')
        elif p['patrol_mode']=='termes_verit_misto':
            circuito=CircuitoVeritMisto(s['player']['position']);regiao=dentro_misto;verit=True
            conferir_misto(dados.caminho.parent)
            from huntingaitan.combate.escolha_por_caminho import EscolhaPorCaminho
            seletor=EscolhaPorCaminho();circuito.inteligente=True
            log('Circuito Verit misto ativado: 23 pontos normais e cinco mutantes perto de 2900,727; ambos os tipos são alvos.')
        elif p['patrol_mode'] in ('termes_verit_leste','termes_verit_oeste'):
            oeste=p['patrol_mode']=='termes_verit_oeste'
            circuito=(CircuitoVeritOeste if oeste else CircuitoVeritLeste)(s['player']['position']);regiao=dentro_oeste if oeste else dentro_leste;verit=True
            (conferir_oeste if oeste else conferir_leste)(dados.caminho.parent)
            log('Circuito Verit oeste ativado: oito pontos próximos de 2749, 876; sete Verits do leste excluídos.' if oeste else 'Circuito Verit leste ativado: sete pontos afastados dos Verits normais. Movimento por destinos e colisao.')
            normal=dados.recargas_atalhos().get(p['attack_key'],{}).get('skill',0) if p['background_keys'] else 0
            if 961<=normal<=976:
                from huntingaitan.combate.caca_templaria import CacaTemplaria
                templa=CacaTemplaria();seletor=templa;circuito.inteligente=True
                log('Templaria: selecao por custo de caminho, retomada local e visitas com leitura fresca ativadas.')
            elif oeste and p['background_keys']:
                from huntingaitan.combate.escolha_por_caminho import EscolhaPorCaminho
                seletor=EscolhaPorCaminho();circuito.inteligente=True
        elif verit:
            circuito=CircuitoVerit(s['player']['position']);regiao=dentro_verit
            conferir_verit(dados.caminho.parent)
            log('Circuito Verit ativado: 1, 5, 20, 18, 4, 19, 2, 3 e volta ao 1. Apenas Verit Mutante.')
        elif plantas:
            circuito=CircuitoPlantas(s['player']['position']);regiao=dentro_plantas
            conferir_plantas(dados.caminho.parent)
            log('Circuito de Plantas de Ungor ativado: 7, 8, 9, 10 e volta ao 7. Apenas Planta Carnivora Mutante.')
        elif croshu:
            circuito=CircuitoCroshu(s['player']['position']);regiao=dentro_croshu
            conferir_croshu(dados.caminho.parent)
            log('Circuito de Croshu de Ungor ativado: 6, 3, 7 e volta ao 6. Ponto 5 excluido; afastamento de 10 unidades dos Croshus menores.')
        elif cinzas:
            if p['patrol_mode']=='cinzenta_buto_todos':
                circuito=CircuitoButos(s['player']['position']);regiao=dentro_butos
                conferir_butos(dados.caminho.parent)
                log('Circuito dos dez Butos Mutantes ativado: visita todos os pontos e repete; somente Buto Mutante.')
            elif p['patrol_mode']=='cinzenta_croshu_sul':
                circuito=CircuitoCinzasSul(s['player']['position']);regiao=dentro_cinzas_sul
                conferir_cinzas_sul(dados.caminho.parent)
                log('Circuito sul dos seis Croshus das Cinzas: 6, 2, 1, 3, 5 e 4. Inicio perto de 2955, 1311; alcance de selecao 50.')
            elif p['patrol_mode']=='cinzenta_croshu_perto':
                circuito=CircuitoCinzasPerto(s['player']['position']);regiao=dentro_cinzas_perto
                conferir_cinzas_perto(dados.caminho.parent)
                log('Busca ativa dos tres Croshus das Cinzas proximos: visita 7, 8 e 9 e repete. Inicio perto de 2882, 1154; alcance de selecao 50.')
            else:
                circuito=CircuitoCinzas(s['player']['position']);regiao=dentro_cinzas
                conferir_cinzas(dados.caminho.parent)
                log('Busca ativa dos cinco Croshus das Cinzas: visita 7, 8, 9, 11 e 10 e repete. Alcance de selecao 50; inclui o grupo perto de 2697, 1106.')
            if p['background_keys']:
                from huntingaitan.combate.escolha_por_caminho import EscolhaPorCaminho
                seletor=EscolhaPorCaminho();circuito.inteligente=True
                log('Floresta Cinzenta: troca direta apos abate, confirmacao pelo cliente e revisitas continuas ativadas.')
        elif p['patrol_mode']=='leopold_ancioes':
            circuito=CircuitoLeopold(s['player']['position']);regiao=dentro_leopold
            conferir_leopold(dados.caminho.parent)
            from huntingaitan.combate.escolha_por_caminho import EscolhaPorCaminho
            seletor=EscolhaPorCaminho()
            log('Circuito Leopold ativado: oito pontos em volta de 679, 2677; Huerons próximos, troca direta e volta contínua.')
        elif p['patrol_mode']=='termes_penza_leste':
            circuito=CircuitoPenzaLeste(s['player']['position']);regiao=dentro_penza_leste
            conferir_penza_leste(dados.caminho.parent)
            from huntingaitan.rotas.renovacao_giovanni import EFEITOS as EFEITOS_GIOVANNI
            from huntingaitan.rotas.retirada_cinzas import carregar_grade,caminho_retirada
            base_retirada=tuple(plano_penza_leste()['base_segura'])
            grade_retirada=carregar_grade(dados.caminho.parent,[s['player']['position'],base_retirada,*[v['pos'] for v in plano_penza_leste()['pontos']]])
            retirada_penza=RetiradaPenza(efeitos=EFEITOS_GIOVANNI if p.get('renew_giovanni') else None,direta=True,
                base_segura=base_retirada,planejador=lambda pos,base:caminho_retirada(grade_retirada,pos,base))
            from huntingaitan.combate.escolha_por_caminho import EscolhaPorCaminho
            seletor=EscolhaPorCaminho();circuito.inteligente=True
            log('Circuito Penza leste ativado: cinco mutantes perto de 2723,723; volta fechada e retirada própria por colisão.')
        elif p['patrol_mode']=='termes_penza':
            circuito=CircuitoTermes(s['player']['position'])
            conferir_arquivos(dados.caminho.parent)
            from huntingaitan.rotas.renovacao_giovanni import EFEITOS as EFEITOS_GIOVANNI
            retirada_penza=RetiradaPenza(efeitos=EFEITOS_GIOVANNI if p.get('renew_giovanni') else None)
            log('Circuito Termes ativado: 6, 5, 4, 7, 8, 9 e volta pelo mesmo corredor. Apenas Penza Poderosa Mutante. Retirada automatica por Bendicao ativa.')
            if p['background_keys']:
                from huntingaitan.combate.escolha_por_caminho import EscolhaPorCaminho
                seletor=EscolhaPorCaminho()
                log('Penza: troca direta apos abate e confirmacao pelo cliente ativadas.')
        elif mina:
            if jardim:
                from huntingaitan.rotas.jardim_aereo import conferir_dificil
                opcoes_jardim={'janela':(dados.hwnd,dados.pid)} if p['background_keys'] else {}
                if p['jardim_difficulty']=='elite':opcoes_jardim['dificuldade']='elite'
                from huntingaitan.rotas.confirmacao_entrada_jardim import consumir_entrada
                if consumir_entrada(dados,control,p['jardim_difficulty']):
                    log('Entrada do Jardim já confirmada neste cliente; iniciando percurso sem repetir captura/OCR da dificuldade.')
                elif not conferir_dificil(auto_escala=p['auto_ui_scale'],emitir=event_sink,ativo=ativo,parar=parar,**opcoes_jardim):return
            classe_jardim=JardimSeridunn if p['jardim_goal']=='seridunn' else JardimAereo
            circuito=(classe_jardim if jardim else MinaLenfer)(s['player']['position']);circuito.conferir(dados.caminho.parent);regiao=circuito.contem
            mapa_mina=dados.u32(dados.cena_validada()+0x38)
            log(('Jardim: seguindo para Seridunn; combate apenas por bloqueio ou defesa.' if p['jardim_goal']=='seridunn' else 'Jardim Aereo: percurso ate antes dos Shiraz Infernais iniciado.') if jardim else 'Mina LEnfer: caminho direto para Malik iniciado.',entrada=s['player']['position'],mapa=mapa_mina)
        if p.get('renew_giovanni') and p['patrol_mode'] in ('termes_verit','termes_verit_leste','termes_verit_oeste','termes_verit_misto'):
            from huntingaitan.rotas.renovacao_giovanni import EFEITOS as EFEITOS_GIOVANNI
            retirada_penza=RetiradaPenza(efeitos=EFEITOS_GIOVANNI, direta=True, via=((2821,854),))
            log('Renovacao de Verit integrada: retirada com colisao ate o mesmo ponto seguro de Termes e retomada do circuito selecionado.')
        if p.get('renew_giovanni') and cinzas:
            from huntingaitan.rotas.renovacao_giovanni import EFEITOS as EFEITOS_GIOVANNI
            from huntingaitan.rotas.renovacao_termes import base_segura
            from huntingaitan.rotas.retirada_cinzas import carregar_grade, caminho_retirada
            from huntingaitan.rotas.circuito_cinzas import plano_cinzas
            from huntingaitan.rotas.circuito_cinzas_sul import plano_cinzas_sul
            from huntingaitan.rotas.circuito_cinzas_perto import plano_cinzas_perto
            pontos_retirada=[s['player']['position'],base_segura(p)]+[v['pos'] for v in (plano_butos() if p['patrol_mode']=='cinzenta_buto_todos' else plano_cinzas_sul() if p['patrol_mode']=='cinzenta_croshu_sul' else plano_cinzas_perto() if p['patrol_mode']=='cinzenta_croshu_perto' else plano_cinzas())['pontos']]
            grade_retirada=carregar_grade(dados.caminho.parent,pontos_retirada)
            retirada_penza=RetiradaPenza(efeitos=EFEITOS_GIOVANNI,direta=True,base_segura=base_segura(p),
                planejador=lambda pos,base:caminho_retirada(grade_retirada,pos,base))
            log('Renovação da Floresta Cinzenta integrada à base segura configurada.',base_segura=base_segura(p),circuito=p['patrol_mode'])
        fuga=None;fuga_lida_em=-100.
        if retirada_penza is not None and retirada_penza.direta and retirada_penza.planejador is not None and hasattr(dados,'jogadores_proximos'):
            from huntingaitan.combate.fuga_jogadores import FugaJogadores
            fuga=FugaJogadores(retirada_penza.base_segura,retirada_penza.planejador)
            log('Proteção contra PK: outro jogador a menos de %d m leva o personagem ao ponto seguro e a caça para lá.'%fuga.raio,base_segura=fuga.base_segura)
        limpeza=templa if templa else LimpezaLocal()
        trilha=[base];volta=[];estado='buscar';progresso=None;ultima_tab=0.;fim_busca=0.;ultima_telemetria=0.;inicio=time.monotonic();heading=None;origem_mov=None;falhas_desde=None;espera_na_base=False
        alvo_movel=AlvoMovel()
        # Uma reação só assume a cura prioritária se configurar a MESMA tecla.
        # Cura lenta em outra tecla não pode desligar o F4 de emergência habilitado.
        reacoes=Reacoes(p['reacoes']);confirmacao_reacao=ConfirmacaoReacao();mobs_perto=None;mobs_reacao_em=0.;reacoes_log_em=0.
        tecla_cura=p['heal_key'] if p['heal_enabled'] and not reacoes.tem_cura(p['heal_key']) else ''
        cadencia=CadenciaCombate({'intervalo_skills':p['action_gap'],'recargas':{v['key']:v['seconds'] for v in p['skills'] if v['enabled'] and v['key']!=tecla_cura}})
        cura=CuraPrioritaria(tecla_cura,p['hp_percent']/100,next((v['seconds'] for v in p['skills'] if v['key']==tecla_cura),15.))
        vigia_ataque=VigiaAtaque()
        ultimo_hp=s['player']['hp'];ultimo_ferimento=-float('inf')
        defesa=DefesaDG(hp_retomada=max(.7,p['hp_percent']/100));defesa_log_em=-100.
        if mina:defesa.observar(inicio,s['player']['hp']/s['player']['hp_max'],{})
        if mina:
            from huntingaitan.rotas.navegacao_grade import ler_grade
            navegador=NavegadorLocal(leitor=lambda leitor,posicao:circuito.aplicar_grade(ler_grade(leitor,posicao),posicao))
        elif percurso is not None and hasattr(percurso,'geometria'):
            from huntingaitan.rotas.navegacao_grade import ler_grade
            navegador=NavegadorLocal(leitor=lambda leitor,posicao:percurso.geometria.aplicar(ler_grade(leitor,posicao),saida=posicao))
        elif p['patrol_mode']=='termes_verit_leste':
            from huntingaitan.rotas.navegacao_grade import ler_grade
            navegador=NavegadorLocal(leitor=lambda leitor,posicao:ler_grade(leitor,posicao) if limpeza.limpeza_centro is not None else circuito.aplicar_grade(ler_grade(leitor,posicao),posicao))
        elif croshu:
            from huntingaitan.rotas.navegacao_grade import ler_grade
            navegador=NavegadorLocal(leitor=lambda leitor,posicao:ler_grade(leitor,posicao) if limpeza.limpeza_centro is not None else circuito.aplicar_grade(ler_grade(leitor,posicao),leitor,posicao))
        else:navegador=NavegadorLocal()
        lista_recente=None;lista_recente_em=-100.;lista_recente_raio=0.;lista_recente_centro=None
        cc={};cc_em=0.;cc_desde=None;cc_log=False;cc_motivo=None;nav_log_em=-100.;aprox_pos=None;reaprox_id=None
        regional=BuscaRegional(prazo_aproximar=2.5,prazo_trocar=2.,intervalo_tab=.2,intervalo_giro=.35) if mina else BuscaRegional()
        indisponiveis={};ignorados_selecao=set();mobs_regiao=None;pool_em=0.;nativo_em=0.;nativo_pausou=False;pool_erro_em=-100.
        busca_destino=None;busca_ate=0.;reconhecer_buff_ate=0.;retorno_busca=False;buff_pausa_desde=None
        # Revalidacao de alvo curta: evita deixar o guerreiro parado por
        # varios segundos quando o cliente perde a selecao durante um stun,
        # sem aumentar a frequencia de TAB alem do limite de tentativas.
        recuperacao=RecuperacaoAlvo(intervalo=float(p.get('target_recovery_interval',.5)))
        cancelamento=CancelamentoNormal(p['cancel_normal'])
        ritmo=configurar_ritmo(p);repetindo_id=None
        log('Ritmo do padrao configurado.',ativo=p['cancel_normal'],**ritmo)
        log('Cancelamento de ataque normal experimental.',ativo=p['cancel_normal'])
        # A aproximacao nao cria nem consome a agenda compartilhada da DG.
        # Ao entrar, os buffs iniciais/vencidos continuam pendentes.
        buffs=getattr(control,'buff_agenda',None) if getattr(control,'cycle_context',False) and percurso is None else None
        if buffs is None:
            extras=p['extra_buff_keys'] if p['extra_buffs_enabled'] else []
            teclas_buffs=[k for k in p['buff_keys'] if k]+extras+([p['periodic_item_key']] if p['f3_enabled'] else [])
            if p.get('renew_giovanni'):
                teclas_buffs=[k for k in teclas_buffs if k!=p['return_key']]
                log('Atalho da cidade reservado ao ciclo; removido da agenda de buffs.',tecla=p['return_key'])
            periodos_buffs={k:p['extra_buff_minutes']*60 for k in extras}
            if p['f3_enabled']:periodos_buffs[p['periodic_item_key']]=p['f3_minutes']*60
            buffs=AgendaBuffs(inicio,teclas_buffs,p['buff_minutes']*60,p['buff_gap'],p['buffs_enabled'],periodos_buffs)
        if getattr(control,'cycle_context',False) and percurso is None:control.buff_agenda=buffs
        log('Rebuff programado.',ativo=p['buffs_enabled'],minutos=p['buff_minutes'],atalhos=buffs.teclas,periodos_segundos=buffs.periodos)
        log('Habilidades ativas nesta sessao.',atalhos=list(cadencia.recargas))
        log('Motor com recargas reais e cura prioritaria.',versao='mina-lenfer-9',cura=tecla_cura,hp_percent=p['hp_percent'])
        verificador=VerificadorMovimento(p['stationary_seconds']);suprimento_em={};item_em={};janela_pausa=None
        destravar_colisao=DestravarColisao()
        vigia_dg_vazia=VigiaDGVazia()
        monitor=ObservadorAvisos(fim,ativo,log,bloqueio=modal_bloqueia,janela=(dados.hwnd,dados.pid) if p['background_keys'] else None,falha_bloqueia=not p['background_keys'])
        if p['background_keys']:
            from huntingaitan.leitura.paineis_nativos import avisos_ausentes
            monitor.ausentes_nativos=lambda:avisos_ausentes(dados)
            log('Otimização de CPU: ausência binária de passe/CTE evita buscas visuais redundantes; falha de leitura preserva o detector completo.')
        if p['background_keys']:modal_bloqueia.set()
        log('Preparando reconhecimento de janelas antes de iniciar o monitor.')
        monitor_thread=monitor.iniciar()
        log('Monitor CTE e Arena Elter: prioridade de fechamento ativa.')
        modal_desde=None;clique_modal_em=0.;cliques_modal=0;modal_log_em=-100.;season_pass_clique_enviado=False
        abrir_normal=None
        acao=None
        anterior=None
        atalho=None
        camera=None
        candidato=None
        chefe=None
        combo=None
        depois=None
        destino=None
        dx=None
        dy=None
        em_alcance=None
        enviada=None
        erro=None
        inicio_envio=None
        item=None
        m=None
        marca=None
        msg=None
        nav=None
        normal_repetido=None
        passo=None
        perfil_normal=None
        r=None
        real=None
        reentrar=None
        repetir_normal=None
        restante=None
        resultado=None
        skill_id=None
        tecla=None
        tempo=None
        timing=None
        v=None
        valor=None
        # Estados da caca. Cada funcao executa um estado do laco principal e devolve
        # 'continuar' ou 'interromper' (ou None, para seguir a iteracao). O laco decide o
        # que fazer; as variaveis compartilhadas sao declaradas com nonlocal.
        def permitido_na_sessao(t,pl):
            if not t or not alvo_com_linha_livre(t,pl['position'],navegador):return False
            if limpeza.limpeza_centro is not None:return limpeza.permite_limpeza(t,pl['position'],pl)
            if isinstance(circuito,JardimSeridunn) and estado!='combater':
                return bool(alvo_permitido(t,pl,base,p) and circuito.filtrar_mobs([t],pl['position'],p['radius'],defendendo))
            return alvo_permitido(t,pl,base,p)

        def atualizar_transicoes(lista,instante,planejar=True):
            candidatos=[m for m in lista if (indisponiveis.get(m['id'],0)<=instante or defendendo and m['id'] in ignorados_selecao) and alvo_permitido(m,player,base,p) and alvo_com_linha_livre(m,pos,navegador)]
            if mina:candidatos=circuito.filtrar_mobs(candidatos,pos,p['radius'],defendendo)
            if croshu:
                circuito.atualizar_menores(lista)
                candidatos=[m for m in candidatos if circuito.permite(m['position'])]
            if defendendo:candidatos=defesa.candidatos(candidatos,pos)
            if percurso is not None:candidatos=percurso.filtrar_mobs(candidatos,pos,instante)
            # Respawn e pontos do circuito consideram apenas a espécie da caça.
            observar_spawn=getattr(circuito,'observar',None)
            for reaparecimento in (observar_spawn(candidatos,pos,instante) if observar_spawn else ()):event_sink(dict(event='spawn_observed',**reaparecimento))
            if percurso is None and not mina and not em_retirada:
                principais={m['id'] for m in lista if especie_da_caca(m,p) and limpeza.perto(m,pos,player)}
                transicao=limpeza.atualizar_limpeza(lista,pos,player,instante,principais=principais)
                if transicao:
                    navegador.grade=None;navegador.invalidar()
                    if seletor:seletor.assinatura=None;seletor.ate=0.
                    log('Limpeza curta '+transicao+'.',raio=5,hostis=len(limpeza.limpeza_ids),centro=limpeza.limpeza_centro)
                if limpeza.limpeza_centro is not None:
                    if navegador.grade is None:
                        navegador.grade=navegador.leitor(dados,pos);navegador.grade_em=instante
                    candidatos=[m for m in lista if indisponiveis.get(m['id'],0)<=instante and limpeza.permite_limpeza(m,pos,player) and alvo_com_linha_livre(m,pos,navegador)]
            elif limpeza.limpeza_centro is not None:
                limpeza.cancelar_limpeza();navegador.grade=None;navegador.invalidar()
            if planejar and seletor:
                limite_local=(lambda q:math.dist(q,limpeza.limpeza_centro)<=5 and math.dist(q,pos)<=5) if limpeza.limpeza_centro is not None else regiao
                ordenados=seletor.ordenar(dados,navegador,pos,candidatos,instante,limite_local)
                for m in candidatos:
                    if m['id'] not in seletor.cache:indisponiveis[m['id']]=instante+3
                candidatos=ordenados
            regional.preferido=candidatos[0]['id'] if candidatos else None
            return candidatos

        def _estado_circuito():
            nonlocal circuito_log,circuito_replanejar_em,defesa_log_em,estado,marca,msg,nav,passo,reentrar,retorno_busca
            if circuito:
                if estado!='combater' and limpeza.aguardar_limpeza(agora,bool(mobs_regiao)):
                    soltar()
                    if p['background_keys']:entrada.parar_movimento()
                    esperar(.03);return 'continuar'
                if not regiao(pos,margem=50):
                    soltar();raise RuntimeError('Personagem saiu da regiao do percurso; reposicione antes de retomar.')
                if mina and circuito.recuperacao.reiniciar:
                    soltar()
                    if p['background_keys']:entrada.parar_movimento()
                    control.reason='jardim_reiniciar_bloqueio' if jardim else 'mina_reiniciar_bloqueio'
                    event_sink(dict(event='jardim_reset' if jardim else 'mina_reset',position=pos,message='Bloqueio persistente na DG; saindo e repetindo a entrada sem contar conclusao.'))
                    return 'interromper'
                if estado=='retornar':estado='percorrer'
                reentrar=not regiao(pos)
                if reentrar or (estado!='combater' and not mobs_regiao):
                    if defendendo:
                        soltar();navegador.suspender(pos,agora);circuito.combate_ativo()
                        if agora-defesa_log_em>=3:
                            log('Defesa da DG: rota suspensa; aguardando inimigo proximo ou recuperacao de vida.',hp=player['hp']/player['hp_max'],controle=cc)
                            defesa_log_em=agora
                        esperar(.03);return 'continuar'
                    if mobs_regiao is None and not reentrar:
                        soltar();esperar(.03);return 'continuar'
                    if estado!='combater':estado='percorrer'
                    vigia_ataque.suspender(agora);verificador.observar(None,agora,False)
                    if agora<circuito_replanejar_em:soltar();esperar(.03);return 'continuar'
                    # A célula de interação do altar não coincide exatamente
                    # com o ponto de colisão. Quando o percurso de retorno já
                    # chegou à vizinhança segura do portal, finalize a etapa
                    # mesmo que a rota ainda esteja a poucos décimos do alvo.
                    if percurso is not None and hasattr(percurso,'portal') and (percurso.chegou(pos) if hasattr(percurso,'chegou') else math.dist(pos,percurso.portal)<=5.5):
                        soltar();control.reason='entrada_alcancada';event_sink(dict(event='cycle',state='entrada_confirmada',position=pos));return 'interromper'
                    passo=circuito.destino(pos,agora)
                    marca=(circuito.trecho,passo['estado'])
                    if passo['estado']=='concluido':
                        if percurso is not None:
                            soltar();control.reason='entrada_alcancada';event_sink(dict(event='cycle',state='entrada_confirmada',position=pos));return 'interromper'
                        soltar();control.reason='jardim_finalizado' if jardim else 'mina_finalizada'
                        event_sink(dict(event='dungeon_complete',abates=passo['abates'],message='Seridunn abatido com vida zero confirmada.' if jardim else 'Malik abatido com vida zero confirmada e area final limpa.'))
                        log('Jardim finalizado: abate de Seridunn confirmado.' if jardim else 'Mina finalizada: Malik confirmado e area final limpa.');return 'interromper'
                    if marca!=circuito_log:
                        if mina:
                            msg='Aguardando confirmacao do chefe da sala.' if passo['estado']=='aguardar_chefe' else 'Verificando sala limpa.' if passo['estado'].startswith('aguardar') else 'Percorrendo Jardim Aereo por caminho validado.' if jardim else 'Percorrendo Mina LEnfer por caminho validado.'
                        elif percurso is not None:msg='Caminhando ao ponto inicial da caça.' if getattr(percurso,'chegada_ao_circuito',False) else 'Voltando ao setor salvo da caça após reviver.' if getattr(percurso,'retomada_apos_morte',False) else 'Seguindo caminho ate a entrada de '+getattr(percurso,'nome','Mina')+'.'
                        else:msg=('Conferindo Croshu das Cinzas por 5s no ponto.' if cinzas else 'Procurando Croshus Mutantes por 5s no ponto.' if croshu else 'Procurando Plantas por 5s no ponto.' if plantas else 'Procurando Verits por 5s no ponto.' if verit else 'Procurando Penzas por 5s no ponto.') if passo['estado']=='aguardar' else ('Buscando o proximo Croshu das Cinzas do circuito.' if cinzas else 'Percorrendo 6, 3 e 7 com desvio dos Croshus menores.' if croshu else 'Percorrendo as quatro Plantas de Ungor por caminho validado.' if plantas else 'Percorrendo circuito Verit de Termes por caminho validado.' if verit else 'Percorrendo circuito de Termes por caminho validado.')
                        if troca_direta and passo['estado']=='aguardar':msg='Conferindo duas leituras da área antes de continuar o circuito.'
                        if p['patrol_mode']=='leopold_ancioes':msg='Percorrendo a volta de Leopold junto à Cidade dos Anciões.'
                        log(msg,ponto=passo['ponto'],voltas=passo['voltas'],chefe=passo.get('chefe'));circuito_log=marca
                    if passo['estado'].startswith('aguardar'):soltar();esperar(.03);return 'continuar'
                    nav=seguir_grade(passo['destino'],passo['chave'],.9)
                    if nav in ['sem_caminho','bloqueado','aguardar_grade']:
                        if mina and nav in ['sem_caminho','bloqueado'] and circuito.replanejar_passagem(pos):
                            navegador.invalidar();log('Passagem da DG recalculada; aproximando o proximo ponto da rota.',posicao=pos)
                        circuito_replanejar_em=agora+(.15 if seletor else .25 if mina else 2)
                        log('Passagem do circuito indisponivel na grade atual; aguardando nova leitura sem avancar o ponto.',ponto=passo['ponto'])
                    esperar(.015);return 'continuar'
                if estado=='percorrer':
                    soltar();estado='buscar';regional.confirmar_alvo();retorno_busca=False
                    log('Mob bloqueando a entrada; liberando o acesso ao portal.' if percurso is not None else 'Hostil proximo; percurso pausado para combate.' if mina else ('Hueron próximo em Leopold; giro pausado para combate.' if p['patrol_mode']=='leopold_ancioes' else 'Croshu das Cinzas encontrado; busca pausada para combate.' if cinzas else 'Croshu Mutante acessivel; percurso pausado para combate.' if croshu else 'Planta encontrada no circuito; percurso pausado para combate.' if plantas else 'Verit encontrado no corredor; percurso pausado para combate.' if verit else 'Penza encontrado no corredor; percurso pausado para combate.'))
        def _estado_buscar():
            nonlocal estado,fim_busca,ultima_tab
            if estado=='buscar':
                soltar()
                if mobs_regiao is None:pulso('tab');ultima_tab=agora
                fim_busca=agora+p['no_damage_seconds'];estado='selecionar';return 'continuar'
        def _estado_selecionar():
            nonlocal acao,busca_ate,busca_destino,camera,candidato,espera_na_base,estado,fim_busca,heading,m,mobs_regiao,origem_mov,pool_em,progresso,retorno_busca,target,tecla,tempo,trilha,ultima_tab,valor,volta
            if estado=='selecionar':
                # A selecao atual e uma leitura direta; a lista regional pode
                # estar atrasada ou excluir transitoriamente o mesmo ID.
                if permitido_na_sessao(target,player) and indisponiveis.get(target['id'],0)<=agora and (not templa or verit_mutante(target) or not any(verit_mutante(m) for m in mobs_regiao or [])):
                    soltar();regional.confirmar_alvo()
                    if seletor:seletor.selecao_id=None
                    progresso=ProgressoNativo(target,agora);recuperacao.reiniciar();espera_na_base=False;estado='combater'
                    log('Alvo selecionado valido; busca encerrada sem novo TAB.',alvo=target['name'],alvo_id=target['id'])
                    return 'continuar'
                if troca_direta and seletor is None and mobs_regiao:
                    candidato=regional.selecionar_direto(agora,pos,entrada.recuperar_alvo)
                    if candidato:
                        soltar();progresso=ProgressoNativo(candidato,time.monotonic());recuperacao.reiniciar()
                        espera_na_base=False;estado='combater'
                        event_sink(dict(event='target_handoff',target_id=candidato['id'],source='jardim_native' if jardim else 'circuit_native',patrol_mode=p['patrol_mode']))
                        log('Próximo alvo do circuito confirmado por ID, sem giro de câmera ou TAB.',alvo_id=candidato['id'])
                        return 'continuar'
                if seletor and mobs_regiao:
                    if agora>=seletor.selecionar_em:
                        candidato=mobs_regiao[0];seletor.selecionar_em=agora+.35
                        if not seletor.tentar_selecao(candidato['id'],agora):
                            indisponiveis[candidato['id']]=agora+3;pool_em=0.;mobs_regiao=[]
                            esperar(.015);return 'continuar'
                        try:confirmado=entrada.recuperar_alvo(candidato)
                        except ValueError:confirmado=False
                        event_sink(dict(event='selection',method='id_caminho',candidate_id=candidato['id'],confirmed=confirmado,custo=seletor.cache.get(candidato['id'])))
                        if not confirmado:pool_em=0.
                    esperar(.015);return 'continuar'
                if mobs_regiao is not None:
                    try:camera=dados.camera_regional() if hasattr(dados,'camera_regional') else None
                    except RuntimeError:camera=None
                    acao,valor=regional.decidir(agora,target,camera,pos=pos)
                    if defendendo and acao in ['retornar','aproximar']:
                        candidato=defesa.proximo(mobs_regiao,pos)
                        if candidato:
                            acao,valor='aproximar',candidato
                            regional.reiniciar_busca(agora)
                        else:
                            soltar();pool_em=0.;esperar(.03);return 'continuar'
                    if acao=='retornar':
                        if circuito:
                            soltar();navegador.invalidar()
                            for m in mobs_regiao:indisponiveis[m['id']]=agora+15
                            ignorados_selecao.update(m['id'] for m in mobs_regiao)
                            mobs_regiao=[];pool_em=0.;estado='percorrer';regional.confirmar_alvo()
                            log('Alvos sem selecao confirmada; seguindo o percurso sem registrar abate.');return 'continuar'
                        soltar();pulso('s',.06);navegador.invalidar()
                        retorno_busca=True;estado='retornar'
                        log('Tres aproximacoes sem alvo; voltando a base para recomecar a busca.')
                        return 'continuar'
                    if acao=='aproximar':
                        if mina and not defendendo and not any(circuito.eh_chefe(m['name']) for m in mobs_regiao):
                            for m in mobs_regiao:indisponiveis[m['id']]=agora+6
                            ignorados_selecao.update(m['id'] for m in mobs_regiao)
                            mobs_regiao=[];pool_em=0.;estado='percorrer';regional.confirmar_alvo();navegador.invalidar()
                            log('Sem selecao em 2.5s; seguindo a rota antes de tentar esses IDs novamente.');return 'continuar'
                        soltar();busca_destino=valor;busca_ate=agora+3
                        navegador.invalidar();estado='aproximar_busca'
                        log('Busca sem alvo; aproximando de candidato por caminho validado.',alvo_id=valor['id'])
                        return 'continuar'
                    if acao=='orientar':
                        soltar();tecla,tempo=valor
                        if p['background_keys']:
                            candidato=next((m for m in mobs_regiao if m['id']==regional.preferido),None)
                            orientou=bool(candidato and entrada.orientar_para(candidato['position'],ativo))
                        else:orientou=pulso(tecla,tempo)
                        if orientou:log('Orientando para mob identificado na regiao.',alvo_id=regional.preferido)
                        return 'continuar'
                    if acao=='tab':
                        if pulso('tab'):event_sink(dict(event='selection',key='tab',candidate_id=valor))
                        ultima_tab=agora;esperar(.015);return 'continuar'
                    if acao!='aceitar':
                        # Nenhum candidato: aguarda ou volta apenas se estiver distante.
                        if mobs_regiao or math.dist(pos,base)<=3:
                            soltar();esperar(.03);return 'continuar'
                    target=valor if acao=='aceitar' else None
                if permitido_na_sessao(target,player) and indisponiveis.get(target['id'],0)<=agora:
                    progresso=ProgressoNativo(target,agora);recuperacao.reiniciar();espera_na_base=False;estado='combater';log('Alvo confirmado por dados internos.',alvo=target['name']);return 'continuar'
                if agora>=fim_busca:
                    if math.dist(pos,base)<=3:
                        soltar();trilha=[base];heading=None;origem_mov=None
                        if not espera_na_base:log('Na base sem alvo valido; aguardando novos mobs.')
                        espera_na_base=True;fim_busca=agora+p['no_damage_seconds'];ultima_tab=agora
                        esperar(.1);return 'continuar'
                    estado='retornar';volta=list(reversed(trilha));heading=None;origem_mov=None
                    pulso('s',.06);log('Sem alvo proximo; retornando a base.');return 'continuar'
                # Com a leitura de mobs, lista vazia significa que nao ha alvo vivo por perto: o TAB so
                # serve para selecionar um candidato existente. Sem a leitura (None) ele e a unica busca.
                if mobs_regiao is None and agora-ultima_tab>=.25:pulso('tab');ultima_tab=agora
                esperar(.015);return 'continuar'
        def _estado_aproximar_busca():
            nonlocal candidato,estado,nav,pool_em,progresso,fim_busca,ultima_tab
            if estado=='aproximar_busca':
                if permitido_na_sessao(target,player) and indisponiveis.get(target['id'],0)<=agora:
                    soltar();progresso=ProgressoNativo(target,agora);recuperacao.reiniciar()
                    estado='combater';regional.confirmar_alvo()
                    log('Alvo confirmado apos aproximacao de busca.',alvo=target['name'],alvo_id=target['id']);return 'continuar'
                candidato=next((m for m in mobs_regiao or [] if m['id']==busca_destino['id']),None)
                if candidato is None:
                    soltar();estado='selecionar';regional.reiniciar_busca(agora);fim_busca=agora+p['no_damage_seconds'];pool_em=0.;return 'continuar'
                nav=seguir_grade(candidato['position'],('busca',candidato['id']),2.)
                if nav=='andando' and agora<busca_ate:esperar(.015);return 'continuar'
                soltar();estado='selecionar';regional.reiniciar_busca(agora);fim_busca=agora+p['no_damage_seconds'];pool_em=0.
                if nav in ['bloqueado','sem_caminho']:
                    indisponiveis[candidato['id']]=agora+20;pool_em=0.
                    log('Candidato sem passagem; buscando outro ID.',alvo_id=candidato['id'])
                else:
                    if pulso('tab'):event_sink(dict(event='selection',key='tab',candidate_id=candidato['id'],apos_aproximacao=True));ultima_tab=agora
                    log('Aproximacao de busca concluida; reconfirmando alvo.',alvo_id=candidato['id'])
                return 'continuar'
        def _estado_combater():
            nonlocal abrir_normal,acao,anterior,aprox_pos,atalho,cancelamento,chefe,combo,dx,dy,em_alcance,enviada,erro,estado,fim_busca,inicio_envio,item,nav,normal_repetido,perfil_normal,pool_em,progresso,r,real,reaprox_id,repetindo_id,repetir_normal,restante,resultado,skill_id,tecla,timing,ultima_tab,v,mobs_regiao
            if estado=='combater':
                if isinstance(circuito,JardimSeridunn) and target and not circuito.permite_perseguir(target,pos,defendendo):
                    soltar();estado='percorrer';progresso=None;pool_em=0.
                    log('Hostil deixou de bloquear a passagem; retomando caminho para Seridunn.');return 'continuar'
                if target and target['hp']>0 and not alvo_permitido(target,player,base,p) and not limpeza.permite_limpeza(target,pos,player):
                    soltar();estado='buscar';progresso=None;pool_em=0.
                    log('Hostil saiu do raio curto da limpeza; sem perseguir para fora do grupo.');return 'continuar'
                if target is None or math.dist(pos,target['position'])<=2.4:soltar()
                resultado=progresso.observar(target,agora)
                if resultado in ['ausente','outro']:
                    soltar();navegador.suspender(pos,agora)
                    anterior=None
                    try:anterior=templa.recuperar(dados,progresso,pos,p['radius'],player) if templa else dados.entidade(progresso.ref)
                    except RuntimeError:pass
                    r=progresso.observar(anterior,agora)
                    if r=='morto':resultado='morto'
                    elif r=='confirmando_morte':
                        esperar(.03);return 'continuar'
                    else:
                        acao=recuperacao.decidir(agora)
                        if acao=='indisponivel' and templa and r=='mesmo' and templa.reter_verit(anterior,player):
                            recuperacao.reiniciar();acao=recuperacao.decidir(agora)
                            log('Verit proximo ainda vivo; renovando recuperacao do mesmo ID.',alvo_id=progresso.id)
                        if acao=='indisponivel':
                            log('Alvo nao recuperado; encerrando busca desse ID sem registrar abate.',id_esperado=progresso.id,tentativas=recuperacao.tentativas)
                            indisponiveis[progresso.id]=agora+15
                            recuperacao.reiniciar();pool_em=0.;cancelamento=CancelamentoNormal(p['cancel_normal'])
                            verificador.observar(None,agora,False)
                            if permitido_na_sessao(target,player) and indisponiveis.get(target['id'],0)<=agora:
                                progresso=ProgressoNativo(target,agora)
                                log('Atacando o alvo proximo ja selecionado.',alvo=target['name'],alvo_id=target['id'])
                            else:
                                progresso=None;estado='selecionar';fim_busca=agora+p['no_damage_seconds'];ultima_tab=agora
                            return 'continuar'
                        if acao=='tab':
                            log('Recuperando somente o alvo travado.',id_esperado=progresso.id,id_atual=target['id'] if target else None,tentativa=recuperacao.tentativas)
                            if p['background_keys']:
                                if r=='mesmo' and permitido_na_sessao(anterior,player):
                                    try:restaurado=entrada.recuperar_alvo(anterior)
                                    except ValueError:restaurado=False
                                    log('Recuperacao por ID conferida no cliente.',alvo_id=progresso.id,restaurado=restaurado)
                                    if restaurado:metricas['alvos_recuperados']+=1
                            else:pulso('tab')
                            ultima_tab=agora
                        esperar(.03);return 'continuar'
                if resultado=='mesmo':
                    recuperacao.reiniciar()
                    if not progresso.precisa_aproximar(agora,math.dist(pos,target['position'])):soltar()
                if resultado=='confirmando_morte':soltar();esperar(.03);return 'continuar'
                if resultado=='morto':
                    metricas['abates']+=1
                    if mina:circuito.recuperacao.abate_confirmado()
                    if templa and (progresso.template_id==1378 or progresso.template_id is None and progresso.nome=='veritmutante'):
                        circuito.abate(dict(position=progresso.posicao or pos),pos,agora)
                    elif seletor and not templa and especie_da_caca(dict(name=progresso.nome_original,template_id=progresso.template_id),p):circuito.abate(dict(position=progresso.posicao or pos),pos,agora)
                    if mina:
                        chefe=circuito.registrar_abate(progresso.id,progresso.nome_original,progresso.posicao or pos,agora)
                        if chefe:log('Chefe do Jardim abatido com vida zero confirmada.' if jardim else 'Chefe da Mina abatido com vida zero confirmada.',chefe=chefe,alvo_id=progresso.id)
                    soltar();reaprox_id=None;estado='buscar';pool_em=0.;log('Mob abatido; procurando o proximo.')
                    if troca_direta:
                        estado='selecionar';fim_busca=agora+p['no_damage_seconds']
                    if seletor:
                        confirmado_em=time.monotonic()
                        try:
                            lista_proxima=dados.listar_mobs(pos,p['radius'],player)
                            mobs_regiao=atualizar_transicoes(lista_proxima,confirmado_em)
                            regional.atualizar(mobs_regiao);pool_em=confirmado_em+.4
                            for proximo in mobs_regiao[:2]:
                                try:adotado=entrada.recuperar_alvo(proximo)
                                except ValueError:adotado=False
                                if adotado:
                                    progresso=ProgressoNativo(proximo,time.monotonic());recuperacao.reiniciar();regional.confirmar_alvo()
                                    seletor.selecao_id=None;estado='combater'
                                    event_sink(dict(event='target_handoff',target_id=proximo['id'],latencia_ms=round((time.monotonic()-confirmado_em)*1000,2)))
                                    break
                        except RuntimeError as e:
                            pool_em=0.;log('Reconfirmando candidatos apos abate.',detail=str(e))
                    return 'continuar'
                tecla_alvo_movel=p.get('moving_target_key','')
                if resultado=='mesmo' and alvo_movel.pronta(tecla_alvo_movel,target,pos,agora,cc,cadencia.livre_em):
                    alvo_movel.tentar(agora)
                    soltar()
                    real_movel=(cc.get('recargas_atalhos') or {}).get(tecla_alvo_movel) or {}
                    if pulso(tecla_alvo_movel,duracao_tecla(real_movel.get('skill'))):
                        depois_movel=time.monotonic()
                        cadencia.livre_em=max(cadencia.livre_em,depois_movel+p['action_gap'])
                        cadencia.skills_desde_normal+=1
                        cancelamento.acao(False,depois_movel,cadencia.livre_em)
                        vigia_ataque.observar(target,agora);vigia_ataque.enviado()
                        if templa:templa.normal.apos_conjuracao(depois_movel)
                        event_sink(dict(event='action',key=tecla_alvo_movel,kind='alvo_movel',target_id=progresso.id,skill_state=real_movel))
                        log('Tecla do alvo em movimento enviada.',tecla=tecla_alvo_movel,alvo_id=progresso.id)
                        esperar(.015);return 'continuar'
                    log('Tecla do alvo em movimento recusada; nova tentativa limitada.',tecla=tecla_alvo_movel,alvo_id=progresso.id,motivo=(getattr(entrada,'ultima_resposta',None) or {}).get('motivo'))
                if progresso.precisa_aproximar(agora,math.dist(pos,target['position'])) and player.get('heading') is not None and hasattr(dados,'cena_validada'):
                    if mina and progresso.aproximacao_estagnada(agora,math.dist(pos,target['position'])) and not (templa and templa.reter_verit(target,player)):
                        alvo_preservado=progresso.id
                        indisponiveis[alvo_preservado]=agora+15;pool_em=0.
                        soltar()
                        if p['background_keys']:entrada.parar_movimento()
                        navegador.invalidar();estado='buscar';progresso=None;aprox_pos=None
                        log('Aproximação sem avanço por 8s; procurando alvo acessível sem registrar abate.',alvo_id=alvo_preservado)
                        return 'continuar'
                    if progresso.dano and reaprox_id!=progresso.id:
                        reaprox_id=progresso.id;cancelamento.suspender_alvo(progresso.id);navegador.invalidar()
                        log('Alvo saiu do alcance; reaproximando e suspendendo cancelamento nesta luta.',alvo_id=progresso.id,distancia=round(math.dist(pos,target['position']),2))
                    if aprox_pos is None or math.dist(pos,aprox_pos)>=.6:
                        aprox_pos=pos
                        if not progresso.dano:progresso.ultimo_dano=agora
                    nav=seguir_grade(target['position'],('mob',progresso.id),2.)
                    if nav in ['sem_caminho','bloqueado']:
                        if templa and templa.reter_verit(target,player):
                            soltar();entrada.parar_movimento();navegador.invalidar()
                            log('Verit proximo mantido; passagem sera reconferida sem descartar o alvo.',alvo_id=progresso.id)
                            esperar(.15);return 'continuar'
                        indisponiveis[progresso.id]=agora+15;pool_em=0.;estado='buscar';progresso=None;aprox_pos=None
                        log('Alvo sem passagem; procurando outro na regiao.');return 'continuar'
                    if nav!='chegou':esperar(.015);return 'continuar'
                else:
                    aprox_pos=None;reaprox_id=None
                    progresso.aproximacao_estagnada(agora,0)
                if progresso.aproximacao_falhou(agora,math.dist(pos,target['position']) if circuito else math.dist(pos,base),p) and not (templa and templa.reter_verit(target,player)):
                    indisponiveis[progresso.id]=agora+15;pool_em=0.
                    soltar();estado='buscar';progresso=None;aprox_pos=None
                    log('Alvo sem dano; procurando outro mob antes de retornar.');return 'continuar'
                if resultado!='mesmo':esperar(.01);return 'continuar'
                vigia_ataque.observar(target,agora)
                if templa and templa.reter_verit(target,player) and not vigia_ataque.recuperar_ate and templa.pode_reparar(agora) and agora-progresso.ultimo_dano>=3:
                    vigia_ataque.forcar(agora)
                if not vigia_ataque.recuperar_ate and vigia_ataque.esgotado(agora,math.dist(pos,target['position'])):
                    if templa and templa.reter_verit(target,player):
                        vigia_ataque.recuperacoes=0
                        log('Verit vivo e proximo; novas tentativas no mesmo ID, sem lista de ignorados.',alvo_id=progresso.id)
                    else:
                        indisponiveis[progresso.id]=agora+30;pool_em=0.
                        log('Alvo sem dano apos tres recuperacoes; ignorado por 30s sem registrar abate.',alvo_id=progresso.id,hp_alvo=target['hp'],hp=hp_atual)
                        soltar();estado='buscar';progresso=None;aprox_pos=None;return 'continuar'
                if not vigia_ataque.recuperar_ate and (not templa or templa.pode_reparar(agora)) and vigia_ataque.iniciar(agora,math.dist(pos,target['position'])):
                    if templa:
                        templa.ultimo_reparo=agora
                        try:entrada.recuperar_alvo(target)
                        except ValueError:pass
                    soltar();navegador.invalidar();cancelamento.suspender_alvo(progresso.id)
                    # Parado perto do mob sem causar dano: a skill da tecla de destravar (' no guerreiro, 4 na templaria) desbuga o personagem.
                    destravou=bool(p['unstuck_key']) and bool(pulso(p['unstuck_key']))
                    log('Ataques sem dano por 3s; corrigindo aproximacao e orientacao sem trocar alvo.',alvo_id=progresso.id,hp_alvo=target['hp'],distancia=math.dist(pos,target['position']),envios=vigia_ataque.envios,tecla_destravar_enviada=destravou)
                if vigia_ataque.recuperar_ate:
                    if agora>=vigia_ataque.recuperar_ate:
                        soltar();vigia_ataque.suspender(agora)
                        log('Reposicionamento curto encerrado; verificando dano no mesmo alvo.',alvo_id=progresso.id)
                    else:
                        if math.dist(pos,target['position'])>1.3 and player.get('heading') is not None and hasattr(dados,'cena_validada'):
                            nav=seguir_grade(target['position'],('recuperar_ataque',progresso.id),1.3)
                            if nav=='andando':esperar(.015);return 'continuar'
                        soltar()
                        if player.get('heading') is not None:
                            dx,dy=target['position'][0]-pos[0],target['position'][1]-pos[1]
                            erro=erro_angular(math.degrees(math.atan2(dx,dy)),player['heading'])
                            if math.hypot(dx,dy)>.1 and abs(erro)>15:
                                if not p['background_keys']:
                                    pulso('d' if erro>0 else 'a',min(.08,max(.015,abs(erro)/150)))
                                    return 'continuar'
                        vigia_ataque.suspender(agora)
                    cadencia.normal_em=min(cadencia.normal_em,agora)
                if verificador.observar(pos,agora,not progresso.dano and math.dist(pos,target['position'])>3):pulso(p['unstuck_key']);log('Sem deslocamento; tecla de recuperacao enviada.')
                em_alcance=math.dist(pos,target['position'])<=2.4
                abrir_normal=mina and not progresso.abertura_enviada and cc.get('normal_ready') is not False
                if abrir_normal and em_alcance and cc.get('normal_ready') is True:cadencia.normal_em=min(cadencia.normal_em,agora)
                perfil_normal=perfil_combo('1',True,cc.get('normal_skill'))
                repetir_normal=bool(perfil_normal and perfil_normal.get('sequencia') and cancelamento.permitir_combo(target,pos,progresso.id,progresso.dano))
                if repetir_normal and repetindo_id!=progresso.id:
                    cadencia.normal_em=min(cadencia.normal_em,agora);repetindo_id=progresso.id
                elif not repetir_normal:repetindo_id=None
                tecla=cadencia.escolher(agora,True,progresso.dano and agora-progresso.ultimo_dano<2.5,target['hp']/target['hp_max'],em_alcance=em_alcance,recargas_reais=cc.get('recargas_atalhos'),iniciar_normal=abrir_normal,normal_disponivel=(cc.get('normal_ready') is not False or repetir_normal) and (not templa or templa.normal.permitir(agora)))
                if tecla=='1' and cc.get('normal_ready') is False and not repetir_normal:tecla=None
                # Skills prontas podem abrir a luta; exigir dano anterior
                # impedia o primeiro ataque em área contra um alvo móvel.
                item=False
                if agora>=cadencia.livre_em:
                    for v in p['items']:
                        if v['enabled'] and agora>=item_em.get(v['key'],0):
                            if pulso(v['key']):item_em[v['key']]=agora+v['seconds'];cadencia.registrar('8',agora);cancelamento.acao(False,agora,agora+1.4);item=True
                            break
                real=cc.get('recargas_atalhos',{}).get(tecla)
                skill_id=cc.get('normal_skill') if tecla=='1' else (real or {}).get('skill')
                timing=perfil_combo(tecla,tecla=='1',skill_id)
                combo=bool(tecla and not item and timing and cancelamento.permitir_combo(target,pos,progresso.id,progresso.dano))
                if cc.get('tipos_atalhos',{}).get(tecla,2)!=2:combo=False
                enviada=False
                inicio_envio=time.monotonic()
                if tecla and not item:
                    atalho=p['attack_key'] if tecla=='1' else tecla
                    if templa and tecla=='1':templa.normal.solicitado(agora)
                    if combo:enviada,combo=executar_combo(segurar,liberar,esperar,ativo,atalho,tecla=='1',skill_id=skill_id,intervalo_teclas=ritmo['pausa_teclas'] if tecla=='1' else 0.)
                    elif w1_ativo and tecla=='1' and progresso.dano:
                        enviada=entrada.executar_w1(atalho,skill_id,progresso.id,esperar,ativo)
                    else:enviada=pulso(atalho,duracao_tecla(skill_id))
                if enviada:
                    real=cc.get('recargas_atalhos',{}).get(tecla)
                    event_sink(dict(event='action',key=p['attack_key'] if tecla=='1' else tecla,kind='normal' if tecla=='1' else 'skill',target_id=target['id'],normal_cooldown=cc.get('normal_cooldown'),skill_state=real,combo_w=timing['ordem'] if combo else 'w+1' if w1_ativo and tecla=='1' and getattr(entrada,'w1_enviado',False) else None,combo_timing=timing if combo else None,combo_repeticao_ms=round(ritmo['intervalo_repeticao']*1000,3) if combo and tecla=='1' else None,combo_pausa_teclas_ms=ritmo['pausa_teclas']*1000 if combo and tecla=='1' else None))
                    normal_repetido=bool(combo and tecla=='1')
                    cadencia.registrar(tecla,time.monotonic(),intervalo_normal=ritmo['intervalo_repeticao'] if normal_repetido else None,normal_repetido=normal_repetido)
                    vigia_ataque.enviado()
                    if tecla=='1':progresso.abertura_enviada=True
                    cancelamento.acao(tecla=='1',time.monotonic(),cadencia.livre_em)
                    if tecla!='1':log('Tecla de habilidade enviada.',tecla=tecla,intervalo=cadencia.recargas[tecla],recarga_real=real)
                elif tecla and not item and p['background_keys']:
                    resposta=entrada.ultima_resposta or {}
                    if resposta.get('motivo')=='janela_do_cliente':
                        # Sem pedido enviado: volta a tentar quando a trava do cliente abrir.
                        metricas['janela_cliente']=metricas.get('janela_cliente',0)+1
                        cadencia.livre_em=max(cadencia.livre_em,agora+resposta['espera'])
                    elif resposta.get('motivo')=='recusado_pelo_cliente':
                        metricas['recusas']+=1;vigia_ataque.enviado()
                        cadencia.recusada(tecla,agora)
                        event_sink(dict(event='action_rejected',**resposta,target_id=target['id']))
                if repetir_normal:
                    restante=max(cadencia.normal_em,cadencia.livre_em)-time.monotonic()
                    esperar(max(.001,min(.015,restante)))
                else:esperar(.015)
                return 'continuar'
        def _estado_cauda_retorno():
            nonlocal antes,depois,destino,dx,dy,erro,estado,heading,origem_mov,progresso,retorno_busca,tempo,trilha
            if math.dist(pos,base)<=3:
                soltar();log('Retornou a base.');trilha=[base];estado='buscar';progresso=None;heading=None;origem_mov=None;retorno_busca=False;regional.reiniciar_busca(agora);verificador.observar(None,agora,False);return 'continuar'
            if player.get('heading') is not None and hasattr(dados,'cena_validada'):
                seguir_grade(base,('base',base),2.)
                esperar(.015);return 'continuar'
            while len(volta)>1 and math.dist(pos,volta[0])<2:volta.pop(0)
            destino=volta[0] if volta else base
            if origem_mov is not None:
                dx,dy=pos[0]-origem_mov[0],pos[1]-origem_mov[1]
                if math.hypot(dx,dy)>=1.5:heading=math.degrees(math.atan2(dx,dy))%360;origem_mov=pos
            if heading is None:
                antes=pos;pulso('w',.16);depois=dados.snapshot()['player']['position'];dx,dy=depois[0]-antes[0],depois[1]-antes[1]
                if math.hypot(dx,dy)>.5:heading=math.degrees(math.atan2(dx,dy))%360
                else:pulso('d',.2)
                return 'continuar'
            dx,dy=destino[0]-pos[0],destino[1]-pos[1];erro=erro_angular(math.degrees(math.atan2(dx,dy))%360,heading)
            if abs(erro)<=28:
                segurar('w')
                if origem_mov is None:origem_mov=pos
            else:liberar('w');origem_mov=None
            if abs(erro)>12:
                tempo=min(.45,max(.025,abs(erro)/107.85*.7))
                if pulso('d' if erro>0 else 'a',tempo):heading=(heading+(1 if erro>0 else -1)*tempo*107.85)%360
                origem_mov=None
            if verificador.observar(pos,agora,'w' in seg):soltar();pulso(p['unstuck_key']);pulso('d',.25);heading=(heading+27)%360
            esperar(.015)
        while not parar():
            if not ativo():
                vigia_dg_vazia.suspender()
                soltar();antes=time.monotonic();event_sink(dict(event='status',state='paused',message='Pausado pelo painel.' if control.pause.is_set() else ((entrada.motivo_indisponivel() or 'Reconfirmando disponibilidade do Aika.') if p['background_keys'] else 'Aika sem foco; volte ao jogo para retomar.')))
                if p['background_keys']:entrada.parar_movimento()
                while not ativo() and not parar():time.sleep(.04)
                decorrido=time.monotonic()-antes
                confirmacao_buff.pausar(decorrido)
                navegador.suspender(s['player']['position'],time.monotonic())
                if not parar():log('Aika disponivel novamente; retomando apos a pausa.',segundos=round(decorrido,2),segundo_plano=p['background_keys'])
                if modal_desde is not None:modal_desde+=decorrido
                if buff_pausa_desde is not None:buff_pausa_desde+=decorrido
                if circuito:circuito.pausar(decorrido)
                vigia_ataque.suspender(time.monotonic())
                if progresso:progresso.pausar_tempos(decorrido)
                cancelamento=CancelamentoNormal(p['cancel_normal'])
                confirmacao_reacao.pausar(decorrido)
                recuperacao.pausar(decorrido);fim_busca+=decorrido;busca_ate+=decorrido;verificador.observar(None,0,False);continue
            # Fecha o aviso antes de teclado, movimento, cura ou ataque. Um
            # clique sozinho nao e prova de fechamento: aguarda duas capturas.
            fechar_bloqueadores=getattr(entrada,'fechar_bloqueadores',None) or getattr(entrada,'fechar_cte',None)
            if p['background_keys'] and fechar_bloqueadores and fechar_bloqueadores():
                tipo=getattr(entrada,'ultimo_modal_fechado','cte_elter')
                monitor.confirmar_fechamento_nativo(tipo)
                log('Modal fechado pela rotina nativa na thread do cliente; ausência confirmada em memória.',tipo=tipo)
            # Um frame atrasado do WGC não pode mandar clicar no cenário após
            # o fechamento nativo. A leitura atual do painel tem prioridade.
            aviso_atual=monitor.atual()
            if p['background_keys'] and aviso_atual and aviso_atual['tipo']=='season_pass':
                from huntingaitan.leitura.paineis_nativos import com_paineis,controle_visivel
                if com_paineis(dados) and controle_visivel(dados,0x7578) is None:
                    monitor.confirmar_fechamento_nativo('season_pass')
            aviso=monitor.atual();agora_modal=time.monotonic()
            if modal_bloqueia.is_set():
                vigia_dg_vazia.suspender()
                soltar();navegador.suspender(s['player']['position'],agora_modal)
                if p['background_keys']:entrada.parar_movimento()
                verificador.observar(None,agora_modal,False)
                if modal_desde is None:
                    modal_desde=agora_modal;cliques_modal=0
                    log('Janela bloqueando o jogo; combate suspenso para fechar o aviso.' if aviso else 'Aguardando captura válida do jogo; nenhum aviso identificado.',tipo=(aviso or {}).get('tipo'),ponto=(aviso or {}).get('ponto'))
                if agora_modal-ultima_telemetria>=.2:
                    try:leitura_modal=dados.snapshot()
                    except RuntimeError:leitura_modal=None
                    if leitura_modal:
                        s=leitura_modal;pm=s['player'];tm=s['target'];ultima[0]=time.monotonic()
                        event_sink(dict(event='telemetry',source='native',state='aviso' if aviso else 'aguardando_captura',aviso_tipo=(aviso or {}).get('tipo'),position=pm['position'],base=base,hp=pm['hp']/pm['hp_max'],mp=pm['mp']/pm['mp_max'] if pm['mp_max'] else None,elapsed=agora_modal-inicio,target=tm['name'] if tm else None,target_id=tm['id'] if tm else None,target_hp=tm['hp'] if tm else None,target_hp_max=tm['hp_max'] if tm else None))
                        ultima_telemetria=agora_modal
                        if pm['hp']<=0:
                            control.reason='personagem_sem_vida';log('Personagem sem vida com janela bloqueante aberta; caca encerrada.');break
                conhecido=aviso and aviso['tipo'] in ('cte_elter','arena_elter','conversa_amigo','season_pass')
                if conhecido and agora_modal-aviso['capturado']<=1. and agora_modal>=clique_modal_em:
                    from huntingaitan.visao.avisos_hunt import reconfirmar
                    try:ponto=monitor.reconfirmar(aviso) if p['background_keys'] else reconfirmar(aviso)
                    except Exception as e:
                        log('Nao consegui reconfirmar o aviso.',detail=str(e));ponto=None
                    clique_modal_em=agora_modal+.6
                    if ponto and ativo() and aviso['tipo']=='season_pass' and not season_pass_clique_enviado:
                        from huntingaitan.visao.season_pass import fechar_por_clique
                        if fechar_por_clique(entrada,ponto,ativo,esperar):
                            season_pass_clique_enviado=True
                            cliques_modal+=1
                            log('Season Pass: X fechado pela thread; aguardando desaparecimento.',tentativa=cliques_modal)
                    elif ponto and ativo() and p['background_keys']:
                        if entrada.clique_sincrono(*ponto,esperar):
                            cliques_modal+=1
                            log('Aviso: fechamento entregue na thread da janela; aguardando desaparecer.',tipo=aviso['tipo'],tentativa=cliques_modal)
                        else:
                            log('Aviso: clique nao confirmado; reconfirmando antes de tentar novamente.',tipo=aviso['tipo'])
                    elif ponto and ativo():
                        entrada.moveTo(*ponto)
                        if ativo():
                            entrada.mouseDown()
                            try:esperar(.045)
                            finally:liberar_mouse(entrada)
                            cliques_modal+=1
                            log('Aviso: clique de fechamento enviado; aguardando desaparecer.',tipo=aviso['tipo'],tentativa=cliques_modal)
                elif aviso and aviso['tipo']=='janela_desconhecida' and agora_modal-modal_log_em>=5:
                    log('Janela com Confirmar/Cancelar nao reconhecida; entradas pausadas para evitar clique incorreto.');modal_log_em=agora_modal
                esperar(.025);continue
            if modal_desde is not None:
                duracao=agora_modal-modal_desde
                confirmacao_buff.pausar(duracao)
                if buff_pausa_desde is not None:buff_pausa_desde+=duracao
                if circuito:circuito.pausar(duracao)
                if progresso:progresso.pausar_tempos(duracao)
                confirmacao_reacao.pausar(duracao)
                recuperacao.pausar(duracao);fim_busca+=duracao;busca_ate+=duracao
                vigia_ataque.suspender(agora_modal)
                cancelamento=CancelamentoNormal(p['cancel_normal'])
                log('Fechamento confirmado em duas capturas; retomando combate.',cliques=cliques_modal,segundos=round(duracao,2))
                modal_desde=None
                season_pass_clique_enviado=False
            agora=time.monotonic()
            try:s=dados.snapshot();ultima[0]=time.monotonic();falhas_desde=None
            except RuntimeError:
                soltar()
                if falhas_desde is None:falhas_desde=agora
                if agora-falhas_desde>5:raise
                esperar(.1);continue
            player=s['player'];pos=tuple(player['position']);target=s['target']
            alvo_movel.observar(target,agora)
            if percurso is not None:base=pos
            if percurso is not None and hasattr(percurso,'validar_cena') and agora>=cc_em:percurso.validar_cena(dados)
            if percurso is not None and target and not percurso.permite_combate(target['id'],pos,target):target=None
            if mina and dados.u32(dados.cena_validada()+0x38)!=mapa_mina:
                soltar();raise RuntimeError('A cena da DG mudou; percurso interrompido sem registrar conclusao.')
            if jardim and circuito.atingiu_limite(pos):
                soltar();control.reason='jardim_limite_shiraz'
                event_sink(dict(event='jardim_limit',position=pos,message='Limite anterior aos Shiraz Infernais alcancado; preparando saida sem ataca-los.'));break
            if player['hp']<ultimo_hp:ultimo_ferimento=agora
            ultimo_hp=player['hp']
            if hasattr(dados,'caca_original_ativa') and agora>=nativo_em:
                nativo_em=agora+.5
                if dados.caca_original_ativa():
                    soltar()
                    if not nativo_pausou:log('O F12 original esta ativo; aguardando ele ser finalizado para evitar dois controles.')
                    nativo_pausou=True;esperar(.1);continue
                if nativo_pausou:
                    nativo_pausou=False;estado='buscar';progresso=None;heading=None;origem_mov=None
                    if p['auto_base']:base=pos;event_sink(dict(event='base',base=base))
                    trilha=[base];pool_em=0.;log('Controle independente retomado; F12 original finalizado.')
            elif nativo_pausou:
                soltar();esperar(.04);continue
            if hasattr(dados,'estados_controle') and agora>=cc_em:
                try:
                    cc=dados.estados_controle();cc_em=agora+.1
                    if hasattr(dados,'recargas_atalhos'):
                        try:
                            cc['recargas_atalhos']=dados.recargas_atalhos()
                            cc['tipos_atalhos']=getattr(dados,'tipos_atalhos',{})
                        except RuntimeError as e:
                            cc['recargas_atalhos']={}
                            if agora-pool_erro_em>=3:log('Recarga da barra indisponivel; usando intervalos configurados.',detail=str(e));pool_erro_em=agora
                    if reacoes and hasattr(dados,'recargas_grupos'):
                        # Recarga real de qualquer skill (inclusive fora da linha 1-8), por grupo do cliente.
                        try:cc['recargas_grupos']=dados.recargas_grupos()
                        except RuntimeError:cc['recargas_grupos']=None
                except RuntimeError as e:
                    soltar()
                    if agora-pool_erro_em>=3:log('Aguardando estados do personagem.',detail=str(e));pool_erro_em=agora
                    esperar(.1);continue
            if retirada_penza is not None and not retirada_penza.ativa:
                if retirada_penza.observar(cc.get('active_skill_ids')):
                    if p.get('renew_giovanni'):
                        from huntingaitan.rotas.renovacao_termes import registrar_saida
                        registrar_saida(p,control,pos,base,dados.pid)
                    retirada_penza.iniciar(pos)
                    soltar();navegador.invalidar();estado='percorrer';progresso=None
                    motivo=retirada_penza.bencao.estado
                    log('Bencao ausente desde o inicio; retirada ate a base segura iniciada.' if motivo=='ausente_desde_inicio' else 'Bencao expirou; retirada ate a base segura iniciada.',posicao=pos,motivo=motivo,efeitos_lidos=cc.get('active_skill_ids'),efeitos_esperados=sorted(retirada_penza.bencao.ids))
                    event_sink(dict(event='retirada_buff',state='iniciada',position=pos,reason=motivo))
                elif not retirada_penza.bencao.viu_presenca:
                    soltar();navegador.suspender(pos,agora);estado='verificar_bencao'
                    if agora-pool_erro_em>=3:
                        log('Conferindo Bless/Mass Bless antes de iniciar combate e buffs.',estado_bencao=retirada_penza.bencao.estado,efeitos_lidos=cc.get('active_skill_ids'));pool_erro_em=agora
                    esperar(.05);continue
                elif estado=='verificar_bencao':
                    estado='buscar'
            if fuga is not None and agora-fuga_lida_em>=.5 and not (retirada_penza is not None and retirada_penza.ativa):
                fuga_lida_em=agora
                try:jogadores=dados.jogadores_proximos(player)
                except RuntimeError:jogadores=None
                if jogadores is not None:
                    mudanca=fuga.observar(jogadores,pos,agora)
                    if mudanca=='iniciar':
                        soltar()
                        if p['background_keys']:entrada.parar_movimento()
                        navegador.invalidar();estado='percorrer';progresso=None
                        log('Jogador perto; voltando ao ponto seguro para evitar PK.',jogadores=[j['name'] for j in fuga.perto],posicao=pos)
                        event_sink(dict(event='fuga_jogador',state='iniciada',position=pos,players=[j['name'] for j in fuga.perto]))
                    elif mudanca=='retomar':
                        navegador.invalidar();estado='percorrer';progresso=None;pool_em=0.
                        log('Nenhum jogador perto há %d s; retomando a caça.'%fuga.calma,posicao=pos)
                        event_sink(dict(event='fuga_jogador',state='retomada',position=pos))
            em_retirada=(retirada_penza is not None and retirada_penza.ativa) or (fuga is not None and fuga.ativa)
            if templa and target and (progresso is None or target['id']==progresso.id):templa.normal.observar(target,agora,cc)
            defesa_anterior=defesa.ativa
            defendendo=mina and defesa.observar(agora,player['hp']/player['hp_max'],cc)
            if defendendo!=defesa_anterior:
                pool_em=0.
                log('Defesa da DG ativada: limpar hostis proximos antes de avancar.' if defendendo else 'Pressao encerrada e vida recuperada; percurso liberado.')
            if (estado!='combater' or jardim or templa or not mina and percurso is None or mina and (not target or target.get('hp',0)<=0 or not target.get('hostile'))) and hasattr(dados,'listar_mobs') and agora>=pool_em:
                try:
                    centro_lista=pos if circuito or estado=='combater' else base
                    raio_lista=max(35,p['radius']) if jardim else max(5,reacoes.raio_mobs()) if estado=='combater' and not templa else p['radius']
                    if mina and (not target or target.get('hp',0)<=0 or not target.get('hostile')):raio_lista=max(14.,raio_lista)
                    lista=dados.listar_mobs(centro_lista,raio_lista,player)
                    lista_recente=lista;lista_recente_em=agora;lista_recente_raio=raio_lista;lista_recente_centro=centro_lista
                    lazapa=circuito.limite_proximo(lista,pos) if jardim else None
                    if lazapa:
                        soltar();control.reason='jardim_limite_shiraz'
                        event_sink(dict(event='jardim_limit',position=pos,target=lazapa['name'],target_id=lazapa['id'],message='Shiraz Infernal proximo; interrompendo antes de selecionar ou atacar.'));break
                    indisponiveis={id_:ate for id_,ate in indisponiveis.items() if ate>agora}
                    ignorados_selecao.intersection_update(indisponiveis)
                    mobs_regiao=atualizar_transicoes(lista,agora,planejar=estado!='combater')
                    regional.atualizar(mobs_regiao);pool_em=agora+(.2 if mina else .4)
                    if troca_direta and isinstance(circuito,CircuitoTermes):circuito.observar_area(mobs_regiao,pos,agora)
                except RuntimeError as e:
                    soltar();mobs_regiao=None
                    if agora-pool_erro_em>=5:log('Aguardando lista de mobs valida.',detail=str(e));pool_erro_em=agora
                    esperar(.1);continue
            if estado=='combater' and target and target.get('hp',0)>0 and limpeza.limpeza_centro is not None and not limpeza.permite_limpeza(target,pos,player) and mobs_regiao:
                soltar();progresso=None;estado='selecionar';regional.confirmar_alvo();fim_busca=agora+p['no_damage_seconds']
                log('Hostis próximos priorizados; interrompendo busca do alvo distante para defender o personagem.',quantidade=len(mobs_regiao))
            if percurso is not None and estado=='combater' and not percurso.permite_combate(progresso.id,pos,target):
                soltar();progresso=None;estado='percorrer';pool_em=0.;mobs_regiao=[]
                log('Mob deixou de bloquear a entrada; retomando acesso ao portal.');continue
            if mina and (estado=='combater' or mobs_regiao):circuito.combate_ativo()
            if mina and percurso is None:
                suspenso=bool(player['hp']<=0 or cc.get('casting') or cc.get('stunned') or cc.get('paralyzed') or cc.get('frozen')
                              or confirmacao_buff.pendente or confirmacao_reacao.pendente or buffs.em_andamento or buff_pausa_desde is not None
                              or cc_desde is not None or agora-lista_recente_em>1.)
                if vigia_dg_vazia.observar(pos,agora,lista_recente,target,suspenso=suspenso):
                    soltar()
                    if p['background_keys']:entrada.parar_movimento()
                    control.reason='jardim_reiniciar_sem_mobs' if jardim else 'mina_reiniciar_sem_mobs'
                    event_sink(dict(event='jardim_reset' if jardim else 'mina_reset',position=pos,motivo='dg_vazia_sem_progresso',segundos=vigia_dg_vazia.prazo,message='DG sem mobs próximos e sem deslocamento por 30 segundos; saindo sem contar conclusão.'))
                    break
            if not circuito and estado=='retornar' and not retorno_busca and mobs_regiao and math.dist(pos,base)<=p['radius']+2:
                soltar();heading=None;origem_mov=None;estado='selecionar';fim_busca=agora+p['no_damage_seconds']
                log('Mobs validos na regiao; priorizando combate antes de retornar.',quantidade=len(mobs_regiao))
            if agora-ultima_telemetria>.15:
                event_sink(dict(event='telemetry',controle=cc,heading=player.get('heading'),mobs_regiao=len(mobs_regiao) if mobs_regiao is not None else None,source='native',dungeon=mina,patrol_point=circuito.trechos[circuito.trecho]['ate'] if circuito else None,patrol_laps=circuito.voltas if circuito else None,input_guard=confirmacao_reacao.telemetria(),state=confirmacao_reacao.telemetria()['state'] or ('rebufar' if buffs.em_andamento or buff_pausa_desde is not None else estado),position=pos,base=base,hp=player['hp']/player['hp_max'],mp=player['mp']/player['mp_max'] if player['mp_max'] else None,elapsed=agora-inicio,next_buff_seconds=max(0,buffs.vencimento-agora) if p['buffs_enabled'] else None,next_buffs_seconds={k:round(max(0,v-agora),2) for k,v in buffs.vencimentos.items()} if p['buffs_enabled'] else {},target=target['name'] if target else None,target_id=target['id'] if target else None,target_hostile=target['hostile'] if target else None,target_distance=round(math.dist(target['position'],player['position']),2) if target else None,target_position=target['position'] if target else None,target_height=target.get('height') if target else None,player_height=player.get('height'),target_base_distance=round(math.dist(target['position'],base),2) if target else None,target_hp=target['hp'] if target else None,target_hp_max=target['hp_max'] if target else None));ultima_telemetria=agora
            if p['duration_minutes'] and agora-inicio>=p['duration_minutes']*60:
                soltar();
                if p['return_key'] and not p.get('renew_giovanni'):pulso(p['return_key'])
                control.reason='tempo_encerrado';log('Tempo de caca encerrado.');break
            if player['hp']<=0:soltar();control.reason='personagem_sem_vida';log('Personagem sem vida; caca encerrada.');break
            # Um consumivel de emergencia configurado pode salvar durante uma
            # conjuracao. Nao substitui a confirmacao da habilidade em andamento.
            if reacoes and (confirmacao_buff.pendente or confirmacao_reacao.pendente or cc.get('casting')):
                emergencia=next((r for r in reacoes.regras if r['skill_id']==0 and r['tipo'] in ('item_hp','emergencia') and reacoes.avaliar(r,agora,player['hp']/player['hp_max'],player['mp']/player['mp_max'] if player['mp_max'] else 1.,player['mp'],estado=='combater',mobs_perto,cc.get('recargas_grupos'),None,False,False)['pronta']),None)
                if emergencia and pulso(emergencia['tecla']):
                    reacoes.enviada(emergencia,time.monotonic());cadencia.livre_em=max(cadencia.livre_em,time.monotonic()+p['action_gap'])
                    log('Consumivel de emergencia priorizado durante confirmacao.',tecla=emergencia['tecla'],hp=player['hp']/player['hp_max'])
                    esperar(.03);continue
            if confirmacao_buff.pendente:
                if player['hp']/player['hp_max']<=.35 and not cc.get('casting'):veredito_buff=confirmacao_buff.interromper_por_cura()
                else:veredito_buff=confirmacao_buff.observar(agora,player,cc)
                if veredito_buff:
                    if veredito_buff['ok']:buffs.confirmar(agora);metricas['buffs_confirmados']+=1
                    else:buffs.adiar(agora,veredito_buff['repetir_em'])
                    event_sink(dict(event='buff_result',**veredito_buff))
                    log('Resposta do buff da agenda conferida.',**veredito_buff)
                if confirmacao_buff.pendente:
                    if progresso:progresso.pausar_confirmacao(agora)
                    soltar();navegador.suspender(pos,agora);esperar(.015);continue
            if reacoes:
                reacoes.atualizar_efeitos(cc.get('active_skill_ids'))
                veredito=confirmacao_reacao.interromper_por_emergencia(player,cc) or confirmacao_reacao.observar(agora,player,cc,**({'resposta_cliente':True} if seletor else {}))
                if veredito:
                    regra_v=veredito['regra']
                    if regra_v is not None and veredito['ok'] is not None:reacoes.resultado(regra_v,veredito['ok'],agora)
                    event_sink(dict(event='reaction_result',key=regra_v['tecla'] if regra_v else None,ok=veredito['ok'],reason=veredito['motivo'],hp=player['hp']/player['hp_max']))
                    log('Resposta da reacao conferida.',tecla=regra_v['tecla'] if regra_v else None,resultado=veredito['motivo'],confirmada=veredito['ok'])
                    if veredito['ok'] and not confirmacao_reacao.recuperando:
                        navegador.suspender(pos,agora)
                recuperacao_controle=confirmacao_reacao.recuperacao()
                if recuperacao_controle:
                    soltar();navegador.invalidar();navegador.suspender(pos,agora)
                    if recuperacao_controle=='revalidar':
                        destravar_enviado=False
                        if foco() and not any(cc.get(k,False) for k in ('casting','stunned','paralyzed','frozen')):
                            if not p['background_keys']:u.SetForegroundWindow(dados.hwnd)
                            if p['unstuck_key']:destravar_enviado=pulso(p['unstuck_key'])
                        log('Tentativa de recuperar comandos; aguardando resposta da cura.',tentativa=confirmacao_reacao.recuperacoes,foco_confirmado=foco(),tecla_enviada=destravar_enviado)
                    else:
                        log('Comandos continuam sem resposta; movimento e ataques suspensos. Assuma o personagem e confirme uma cura para retomar.')
                    event_sink(dict(event='input_recovery',state='waiting' if recuperacao_controle=='manual' else 'attempt',attempt=confirmacao_reacao.recuperacoes))
                    if hasattr(monitor,'salvar_diagnostico'):
                        from pathlib import Path
                        pasta=Path(os.environ.get('AIKA_DATA_DIR',str(Path(__file__).resolve().parents[2])))/'app_sessions'
                        try:
                            arquivo=pasta/('bloqueio_controle_'+time.strftime('%Y%m%d_%H%M%S')+'.png')
                            if monitor.salvar_diagnostico(arquivo):log('Captura do bloqueio salva para diagnostico.',arquivo=str(arquivo))
                        except Exception as e:log('Captura do bloqueio indisponivel.',detail=str(e))
                if confirmacao_reacao.manual:
                    soltar();navegador.suspender(pos,agora);esperar(.03);continue
                if confirmacao_reacao.pendente:
                    if progresso:progresso.pausar_confirmacao(agora)
                    soltar();navegador.suspender(pos,agora);esperar(.015);continue
            if progresso and progresso.confirmacao_desde is not None:
                progresso.retomar_confirmacao(agora);vigia_ataque.suspender(agora)
                if templa:templa.normal.apos_conjuracao(agora)
            usou=False
            for tipo in ['hp','mp']:
                maxi=player[tipo+'_max'];fracao=player[tipo]/maxi if maxi else 1
                keys=[] if reacoes.tem_item('item_'+tipo) else [k for k in p[tipo+'_keys'] if k]
                if fracao<p[tipo+'_percent']/100 and keys and agora>=suprimento_em.get(tipo,0):
                    if pulso(keys[0]):suprimento_em[tipo]=agora+3;cadencia.registrar('8',agora);usou=True;break
            if usou:
                cancelamento.acao(False,agora,agora+1.4);continue
            bloqueado_cc=any(cc.get(k,False) for k in ('stunned','paralyzed','frozen'))
            motivo_cc='controle' if bloqueado_cc else ('execucao' if cc.get('casting',False) else None)
            if motivo_cc:
                # A animacao do proprio ataque nao confirma dano. Reiniciar
                # aqui fazia cada cast esconder indefinidamente ataques sem
                # efeito, como no terceiro Croshu do circuito das Cinzas.
                if bloqueado_cc:vigia_ataque.suspender(agora)
                soltar();navegador.suspender(pos,agora);verificador.observar(None,agora,False)
                if cc_desde is None:cc_desde=agora
                if cc_motivo!=motivo_cc:
                    log('Controle temporario detectado; aguardando sem trocar alvo.' if motivo_cc=='controle' else 'Cliente executando habilidade; aguardando finalizar.',efeitos=cc)
                    cc_log=True;cc_motivo=motivo_cc
                esperar(.03);continue
            if cc_desde is not None:
                if buff_pausa_desde is not None:buff_pausa_desde+=agora-cc_desde
                if circuito:circuito.pausar(agora-cc_desde)
                if progresso:progresso.pausar_tempos(agora-cc_desde)
                recuperacao.pausar(agora-cc_desde);cc_desde=None;cc_log=False
                # Preserva a suspensao de cancelamento aplicada a este alvo
                # durante a recuperacao; uma animacao nao libera o combo.
                cancelamento.acao(False,agora,agora);navegador.suspender(pos,agora)
                log('Controle temporario terminou; retomando o mesmo alvo.' if cc_motivo=='controle' else 'Execucao do cliente finalizada; retomando o mesmo alvo.');cc_motivo=None
            hp_atual=player['hp']/player['hp_max']
            recarga_cura=cc.get('recargas_atalhos',{}).get(tecla_cura)
            confirmacao=cura.observar(agora,hp_atual,recarga_cura)
            if confirmacao in ('hp_recuperado','recarga_confirmada'):
                confirmacao_reacao.reiniciar()
            if confirmacao:
                log('Verificacao da cura.',resultado=confirmacao,tecla=tecla_cura,hp=hp_atual,recarga=recarga_cura)
            if cura.recuperar:
                cura.recuperar=False
                if target and target.get('hostile') and target.get('hp',0)>0 and math.dist(pos,target['position'])<=3:
                    vigia_ataque.forcar(agora)
                log('Cura sem efeito confirmado em tentativas consecutivas; recuperando combate antes de repetir.',falhas=cura.falhas,hp=hp_atual)
            alvo_sustento=(dict(hp_pct=100.*target['hp']/target['hp_max'],dist=math.dist(pos,target['position']))
                           if target and target.get('hostile') and target.get('hp',0)>0 and target.get('hp_max') else None)
            reservar_cura=(1073<=((recarga_cura or {}).get('skill') or 0)<=1088 and
                reacoes.reservar_remediar(agora,hp_atual,player['mp']/player['mp_max'] if player['mp_max'] else 1.,player['mp'],
                    estado=='combater',mobs_perto,cc.get('recargas_grupos'),alvo_sustento))
            if not reservar_cura and cura.necessaria(agora,hp_atual,recarga_cura):
                # Independente de mob, dano recente, alcance e fila ofensiva.
                # Os bloqueios reais de stun e casting ja foram respeitados acima.
                soltar();navegador.suspender(pos,agora)
                if pulso(tecla_cura,duracao_tecla((recarga_cura or {}).get('skill'))):
                    cura.enviada(time.monotonic(),hp_atual)
                    cadencia.livre_em=max(cadencia.livre_em,time.monotonic()+p['action_gap'])
                    cancelamento.acao(False,agora,cadencia.livre_em)
                    event_sink(dict(event='action',key=tecla_cura,kind='heal',hp=hp_atual,skill_state=recarga_cura,target_id=target['id'] if target else None))
                    log('Cura prioritaria enviada; aguardando confirmacao.',tecla=tecla_cura,hp=hp_atual)
                    esperar(.015);continue
                resposta=getattr(entrada,'ultima_resposta',None) or dict(tecla=tecla_cura,ok=False,motivo='envio_nao_confirmado')
                if resposta.get('motivo')=='janela_do_cliente':
                    # Nada foi enviado: a cura sai assim que a trava de 500 ms abrir,
                    # sem contar falha nem adiar 3 s pela recuperacao de combate.
                    cura.tentar_em=time.monotonic()+resposta['espera'];esperar(min(.05,resposta['espera']));continue
                cura.recusada(time.monotonic())
                metricas['recusas']+=1
                event_sink(dict(event='heal_rejected',hp=hp_atual,**resposta))
                log('Cura recusada; liberando recuperacao de combate e repetindo apos intervalo curto.',tecla=tecla_cura,hp=hp_atual,falhas=cura.falhas,motivo=resposta.get('motivo'))
            if cura.aguardando_inicio(agora):
                soltar();esperar(.015);continue
            if reacoes:
                mp_max=player.get('mp_max') or 0
                if reacoes.raio_mobs() and hasattr(dados,'listar_mobs') and agora>=mobs_reacao_em:
                    # Reutiliza a leitura nativa fresca quando ela cobre a área;
                    # evita duas varreduras no mesmo ciclo para seleção e área.
                    mobs_reacao_em=agora+.4
                    try:
                        fonte=(lista_recente if lista_recente is not None and 0<=agora-lista_recente_em<.15 and math.dist(pos,lista_recente_centro)+reacoes.raio_mobs()<=lista_recente_raio else dados.listar_mobs(pos,reacoes.raio_mobs(),player))
                        mobs_perto=[math.dist(pos,m['position']) for m in fonte if m.get('hostile') and m.get('hp',0)>0 and math.dist(pos,m['position'])<=reacoes.raio_mobs()]
                    except RuntimeError:mobs_perto=None
                alvo_reacao=(dict(hp_pct=100.*target['hp']/target['hp_max'],dist=math.dist(target['position'],player['position']))
                             if estado=='combater' and progresso and target and target['id']==progresso.id and target.get('hostile') and target.get('hp',0)>0 and target.get('hp_max') else None)
                # Reacoes ofensivas compartilham a agenda do ataque normal.
                # Cura/defesa continuam prioritarias; nao furam o intervalo
                # para despejar todas as skills ou interromper os buffs.
                proteger_cura=confirmacao_reacao.proteger(hp_atual) and not tecla_cura
                normal_devido=(cadencia.skills_desde_normal>=2 and cc.get('normal_ready') is not False and agora>=cadencia.normal_em and (not templa or templa.normal.permitir(agora)))
                liberar_ofensivas=(not em_retirada and not proteger_cura and alvo_reacao is not None and agora>=cadencia.livre_em and not normal_devido
                                   and (not templa or alvo_reacao['dist']<=2.4)
                                   and not buffs.em_andamento and buff_pausa_desde is None and agora>=reconhecer_buff_ate)
                liberar_buffs=(not em_retirada and percurso is None and not proteger_cura and agora>=cadencia.livre_em and not buffs.em_andamento and buff_pausa_desde is None and agora>=reconhecer_buff_ate
                               and (not templa or estado!='combater' or not progresso or progresso.dano))
                escolhida=reacoes.escolher(agora,hp_atual,player['mp']/mp_max if mp_max else 1.,player['mp'],
                                           estado=='combater' or agora-ultimo_ferimento<5,
                                           mobs_perto,cc.get('recargas_grupos'),alvo=alvo_reacao,ofensivas_liberadas=liberar_ofensivas,buffs_liberados=liberar_buffs,alvo_sustento=alvo_sustento)
                if proteger_cura:
                    escolhida=next((r for r in reacoes.regras if (confirmacao_reacao.cura(r) or sangue_sagrado(r)) and reacoes.avaliar(r,agora,hp_atual,player['mp']/mp_max if mp_max else 1.,player['mp'],estado=='combater' or agora-ultimo_ferimento<5,mobs_perto,cc.get('recargas_grupos'),alvo_reacao,liberar_ofensivas,liberar_buffs,alvo_sustento=alvo_sustento)['pronta']),None)
                if agora>=reacoes_log_em:
                    event_sink(dict(event='reaction_state',regras=reacoes.diagnostico(agora,hp_atual,player['mp']/mp_max if mp_max else 1.,player['mp'],
                        estado=='combater' or agora-ultimo_ferimento<5,mobs_perto,cc.get('recargas_grupos'),alvo=alvo_reacao,ofensivas_liberadas=liberar_ofensivas,buffs_liberados=liberar_buffs,alvo_sustento=alvo_sustento,escolhida=escolhida)))
                    reacoes_log_em=agora+.4
                if escolhida:
                    # Sobrevivencia tem prioridade sobre ataque, selecao, movimento e buffs.
                    soltar();navegador.suspender(pos,agora);tecla_r=escolhida['tecla']
                    if executar_buff(tecla_r,segurar,liberar,esperar,ativo) if '+' in tecla_r else pulso(tecla_r,duracao_tecla(escolhida['skill_id'] or None)):
                        reacoes.enviada(escolhida,time.monotonic());confirmacao_reacao.enviada(escolhida,time.monotonic(),player,cc)
                        cadencia.livre_em=max(cadencia.livre_em,time.monotonic()+p['action_gap'])
                        if escolhida['tipo'] in ('ataque','buff_combate'):cadencia.skills_desde_normal+=1
                        if escolhida['tipo']=='ataque' and target:
                            vigia_ataque.observar(target,agora);vigia_ataque.enviado()
                        cancelamento.acao(False,agora,cadencia.livre_em)
                        event_sink(dict(event='action',key=tecla_r,kind='reacao',rule_index=reacoes.indices[id(escolhida)],nome=escolhida['nome'],tipo=escolhida['tipo'],hp=hp_atual,mp=player['mp'],target_id=target['id'] if target else None))
                        log('Reacao de sobrevivencia enviada.',nome=escolhida['nome'],tecla=tecla_r,tipo=escolhida['tipo'],hp=round(hp_atual,3))
                    else:
                        resposta=getattr(entrada,'ultima_resposta',None) or {}
                        if resposta.get('motivo')=='janela_do_cliente':
                            chave_r=escolhida['nome'] or escolhida['tecla']
                            reacoes.proximo_em[chave_r]=time.monotonic()+resposta['espera']
                        else:reacoes.recusada(escolhida,time.monotonic())
                        if resposta.get('motivo')=='recusado_pelo_cliente':
                            metricas['recusas']+=1;event_sink(dict(event='action_rejected',**resposta,target_id=target['id'] if target else None))
                    esperar(.015);continue
                if proteger_cura:
                    soltar();navegador.suspender(pos,agora);esperar(.015);continue
            if agora<reconhecer_buff_ate:
                soltar();esperar(.015);continue
            tranquilo=estado in ['buscar','percorrer'] and agora-ultimo_ferimento>=3
            # Um buff vencido nao pode depender de toda a regiao ficar sem dano.
            # Inicia a sequencia entre acoes, com HP suficiente e fora de stun/cast.
            janela_curta=(estado=='combater' and target is not None and progresso is not None
                          and target['id']==progresso.id and hp_atual>=.5
                          and agora-ultimo_ferimento>=.5 and agora>=cadencia.livre_em
                          and agora>=buffs.vencimento+5)
            seguro_buff=buffs.em_andamento or tranquilo or janela_curta
            buff=None if em_retirada else buffs.proximo(agora,seguro_buff,cc.get('tipos_atalhos'),cc.get('recargas_atalhos'))
            if not em_retirada and (buffs.em_andamento or agora<reconhecer_buff_ate) and buff_pausa_desde is None:
                buff_pausa_desde=agora
                log('Ciclo de buffs iniciado; ataque, TAB e movimento suspensos.')
            if buff_pausa_desde is not None:
                vigia_ataque.suspender(agora);navegador.suspender(pos,agora)
                verificador.observar(None,agora,False)
            if buff is not None:
                soltar()
                if executar_buff(buff,segurar,liberar,esperar,ativo):
                    log('Atalho de buff enviado.',atalho=buff)
                    skill_buff=cc.get('recargas_atalhos',{}).get(buff,{}).get('skill')
                    if p['background_keys'] and skill_buff:confirmacao_buff.iniciar(buff,skill_buff,time.monotonic(),player,cc)
                    else:buffs.confirmar(time.monotonic())
                    reconhecer_buff_ate=time.monotonic()+.4
                    cadencia.livre_em=max(cadencia.livre_em,reconhecer_buff_ate)
                    log('Agenda individual de buffs atualizada.',vencimentos=buffs.vencimentos)
                    if not buffs.em_andamento:log('Buffs vencidos enviados; renovacao individual por atalho.',periodos_segundos=buffs.periodos)
                else:
                    resposta=getattr(entrada,'ultima_resposta',None) or {}
                    motivo=resposta.get('motivo') or 'entrada_nao_confirmada'
                    buffs.adiar(agora,30 if motivo=='slot_vazio' else .5 if motivo=='recarga_em_andamento' else 2)
                    log('Buff nao enviado; atalho adiado e agenda liberada para as outras acoes.',tecla=buff,motivo=motivo)
                    esperar(.05)
                continue
            if buffs.em_andamento and not em_retirada:
                soltar();esperar(.02);continue
            if buff_pausa_desde is not None:
                decorrido=agora-buff_pausa_desde
                if circuito:circuito.pausar(decorrido)
                if progresso:progresso.pausar_tempos(decorrido)
                confirmacao_reacao.pausar(decorrido)
                recuperacao.pausar(decorrido);fim_busca+=decorrido;busca_ate+=decorrido
                cancelamento=CancelamentoNormal(p['cancel_normal']);buff_pausa_desde=None
                log('Ciclo de buffs concluido; combate liberado com a selecao preservada.')
            if math.dist(pos,trilha[-1])>=1.5 and estado!='retornar':trilha.append(pos)
            def seguir_grade(destino,chave,alcance):
                nonlocal nav_log_em
                from huntingaitan.rotas.caminhos_alternados import variacao_no_circuito
                variacao=variacao_no_circuito(p,circuito,chave,pos,regiao,percurso)
                if variacao:destino,contexto_variacao=variacao
                retorno=chave[0] in ('base','retirada')
                # O limite de caca nao pode impedir a propria reentrada.
                raio=max(p['radius']+2,math.dist(pos,base)+2) if retorno else p['radius']+2
                limite=(base,raio)
                if circuito:
                    if chave[0]=='retirada':
                        from huntingaitan.rotas.renovacao_giovanni import BASE_SEGURA_TERMES
                        limite=lambda q:math.dist(q,destino)<=math.dist(pos,destino)+20
                    else:
                        # Ao ser empurrado para fora da faixa, permite somente
                        # uma passagem estreita de reentrada, com colisao validada.
                        reentrada=chave[0]=='circuito' and not regiao(pos)
                        limite=lambda q:regiao(q) or (reentrada and distancia_segmento(q,pos,destino)<=2)
                        if limpeza.limpeza_centro is not None and chave[0] in ('mob','busca','recuperar_ataque'):
                            limite=lambda q:math.dist(q,limpeza.limpeza_centro)<=5 and math.dist(q,pos)<=5
                        if croshu and limpeza.limpeza_centro is None:
                            faixa=limite
                            limite=lambda q:circuito.permite(q,pos) and faixa(q)
                        if percurso is not None and hasattr(percurso,'geometria'):
                            faixa=limite
                            limite=lambda q:percurso.geometria.permite_saida(q,pos) and faixa(q)
                            if not percurso.geometria.livre(pos) and agora-nav_log_em>=2:
                                log('Saindo da borda da mascara de objetos pela celula ja ocupada.',posicao=pos)
                                nav_log_em=agora
                try:
                    opcoes=dict(alcance=alcance,limite=limite,parcial=retorno or bool(circuito))
                    if variacao:opcoes['alternativa']=contexto_variacao
                    if p['background_keys']:opcoes['controle_interno']=True
                    if mina and p['background_keys']:opcoes['prazo_sem_avanco']=1.2
                    plano=navegador.planejar(dados,pos,player.get('heading'),destino,chave,agora,**opcoes)
                    if mina and plano.get('passagem_bloqueada'):
                        registrar=getattr(circuito,'registrar_passagem_bloqueada',None)
                        if registrar and registrar(navegador.grade,plano['passagem_bloqueada'],pos,agora):
                            log('Colisao confirmada guardada durante esta DG, inclusive na aproximacao do mob.',passagem=plano['passagem_bloqueada'])
                    if destravar_colisao.observar(pos):
                        log('Deslocamento confirmado apos tentativa de destravar colisao.',posicao=pos)
                    if seletor and plano.get('passagem_bloqueada'):
                        tentativa=destravar_colisao.tentar(agora,pos,p['unstuck_key'],cc,pulso)
                        if tentativa is not None:
                            log('Colisao sem deslocamento; skill de recuperacao solicitada sem trocar alvo.',**tentativa)
                            event_sink(dict(event='collision_recovery',position=pos,**tentativa))
                    if (seletor or mina) and plano.get('passagem_bloqueada'):
                        plano=navegador.replanejar_agora(dados,pos,player.get('heading'),destino,chave,agora,plano,**opcoes)
                        metricas['desvios']+=1
                        log('Passagem excluida e alternativa recalculada no mesmo ciclo.',passagem=plano['passagem_recalculada'],resultado=plano['estado'])
                except RuntimeError as e:
                    soltar()
                    if agora-nav_log_em>=3:log('Aguardando grade valida antes de mover.',detail=str(e));nav_log_em=agora
                    observador=observador_navegacao(percurso,circuito,mina,chave)
                    if observador is not None:observador.observar_navegacao(pos,agora,dict(estado='aguardar_grade'))
                    return 'aguardar_grade'
                observador=observador_navegacao(percurso,circuito,mina,chave)
                if observador is not None and observador.observar_navegacao(pos,agora,plano):
                    soltar();navegador.invalidar()
                    if mina:navegador.grade=None
                    log('Passagem da DG abandonada apos bloqueio; seguindo rota diferente.' if mina else 'Bloqueio fisico no retorno; recuando por passagem validada e seguindo novo caminho.',posicao=pos,revisao=getattr(observador,'revisao',None),bloqueios=len(circuito.recuperacao.bloqueios) if mina else None)
                    return 'replanejar'
                if plano['estado']!='andando':
                    soltar()
                    if p['background_keys']:entrada.parar_movimento()
                    if plano['estado'] in ['sem_caminho','bloqueado','replanejar'] and agora-nav_log_em>=1:
                        log('Navegacao: '+plano['estado']+'.',destino=destino);nav_log_em=agora
                    if plano.get('passagem_bloqueada'):
                        metricas['desvios']+=1;log('Passagem sem avanco excluida temporariamente do planejamento.',passagem=plano['passagem_bloqueada'])
                    return plano['estado']
                if agora-nav_log_em>=2:
                    log('Seguindo rota com colisao validada.',pontos=plano['pontos'],destino=destino,erro=round(plano['erro'],1),andando=plano['w'],giro=plano.get('giro'),pulso_giro=plano.get('tempo'),caminho=plano.get('rota_variante'));nav_log_em=agora
                if p['background_keys']:
                    if plano.get('replanejado_imediato'):entrada.mover_para(plano['ponto'],agora,forcar=True)
                    else:entrada.mover_para(plano['ponto'],agora)
                    if entrada.replanejar_movimento:
                        entrada.parar_movimento()
                        navegador.invalidar();navegador.grade=None
                        log('Posição mudou desde o planejamento; recalculando movimento sem encerrar a caça.',posicao=pos,destino=plano['ponto'])
                        return 'replanejar'
                    return 'andando'
                if plano['w']:segurar('w')
                else:liberar('w')
                if plano.get('giro'):pulso(plano['giro'],plano['tempo'])
                return 'andando'
            if fuga is not None and fuga.ativa:
                passo_fuga=fuga.destino(pos)
                if passo_fuga['estado']=='chegou':
                    # Pedido do usuario: no save ele fica parado, sem voltar a cacar.
                    soltar();control.reason='fuga_jogador'
                    log('Ponto seguro alcançado após jogador perto; caça encerrada, personagem parado no save.',posicao=pos)
                    event_sink(dict(event='fuga_jogador',state='parado',position=pos))
                    break
                nav=seguir_grade(passo_fuga['destino'],passo_fuga['chave'],.9)
                if nav in ('sem_caminho','bloqueado','aguardar_grade') and agora-nav_log_em>=2:
                    log('Fuga de jogador: passagem indisponivel; aguardando nova leitura.',posicao=pos);nav_log_em=agora
                esperar(.015);continue
            if retirada_penza is not None:
                if retirada_penza.ativa:
                    passo_ret=retirada_penza.destino(pos)
                    if passo_ret['estado']=='chegou':
                        soltar()
                        if p['return_key'] and not p.get('renew_giovanni'):pulso(p['return_key'])
                        control.reason='retirada_buff'
                        log('Base segura alcancada; pergaminho de retorno enviado.' if p['return_key'] and not p.get('renew_giovanni') else 'Base segura alcancada; caca encerrada sem usar pergaminho.',posicao=pos)
                        break
                    nav=seguir_grade(passo_ret['destino'],passo_ret['chave'],.9)
                    if nav in ('sem_caminho','bloqueado','aguardar_grade') and agora-nav_log_em>=2:
                        log('Retirada: passagem indisponivel; aguardando nova leitura.',posicao=pos)
                    esperar(.015);continue
            _saida=_estado_circuito()
            if _saida=='continuar':continue
            if _saida=='interromper':break
            if not circuito and math.dist(pos,base)>p['radius']+2 and estado!='retornar':
                soltar();pulso('s',.06)
                navegador.invalidar();estado='retornar';progresso=None;pool_em=0.
                log('Fora da area de caca; interrompendo perseguicao e retornando por trechos.',distancia=math.dist(pos,base),raio=p['radius'])
            _saida=_estado_buscar()
            if _saida=='continuar':continue
            _saida=_estado_selecionar()
            if _saida=='continuar':continue
            _saida=_estado_aproximar_busca()
            if _saida=='continuar':continue
            _saida=_estado_combater()
            if _saida=='continuar':continue
            # Retorno sem cone de camera: deriva orientacao do deslocamento real.
            _saida=_estado_cauda_retorno()
            if _saida=='continuar':continue
    finally:
        fim.set();soltar()
        if monitor_thread is not None:
            monitor_thread.join(timeout=10)
        if p['background_keys']:
            try:entrada.finalizar()
            except Exception as e:log('Ponte interna: falha na remocao; nao iniciar outra sessao neste cliente.',detail=str(e))
        if dados:dados.close()
        if monitor_thread is not None and monitor_thread.is_alive():
            raise RuntimeError('Monitor de captura não encerrou; transição suspensa para evitar capturas sobrepostas.')
        event_sink(dict(event='session_summary',**metricas))
        event_sink(dict(event='finished',message='Caca encerrada; teclas liberadas.',reason='F12' if keyboard.is_pressed('f12') else getattr(control,'reason','controle_de_parada')))
