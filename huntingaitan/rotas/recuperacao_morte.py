"""Orquestra reviver normal e retomar, sem tela e sem limpar parada do usuário."""
import json
import math
import os
import threading
import time
from pathlib import Path


PLANOS={
 'leopold_ancioes':('circuito_leopold','plano_leopold'),
 'termes_penza':('circuito_termes','plano'),
 'termes_penza_leste':('circuito_penza_leste','plano_penza_leste'),
 'termes_verit':('circuito_verit','plano_verit'),
 'termes_verit_leste':('circuito_verit_leste','plano_leste'),
 'termes_verit_oeste':('circuito_verit_oeste','plano_oeste'),
 'termes_verit_misto':('circuito_verit_misto','plano_misto'),
 'cinzenta_croshu_trio':('circuito_cinzas','plano_cinzas'),
 'cinzenta_croshu_perto':('circuito_cinzas_perto','plano_cinzas_perto'),
 'cinzenta_croshu_sul':('circuito_cinzas_sul','plano_cinzas_sul'),
 'cinzenta_buto_todos':('circuito_butos','plano_butos'),
 'ungor_plantas':('circuito_plantas','plano_plantas'),
 'ungor_croshu':('circuito_croshu','plano_croshu'),
}


def destino_retomada(perfil,pos):
    modo=perfil['patrol_mode']
    if modo=='jardim_aereo':
        from huntingaitan.rotas.entrada_jardim import PORTAL
        return PORTAL
    if modo=='mina_lenfer':
        from huntingaitan.rotas.entrada_mina import PORTAL
        return PORTAL
    if modo in PLANOS:
        import importlib
        modulo,funcao=PLANOS[modo]
        plano=getattr(importlib.import_module('huntingaitan.rotas.'+modulo),funcao)()
        return tuple(min(plano['pontos'],key=lambda p:math.dist(pos,p['pos']))['pos'])
    return tuple(pos if perfil.get('auto_base') else perfil['base'])


def observar_contexto(perfil,control,evento):
    if evento.get('event')!='telemetry' or not evento.get('position') or evento.get('hp',0)<=0:return
    # Só a região normal de caça atualiza a retomada; NPC, cidade e retirada não.
    pos=evento['position'];modo=perfil['patrol_mode']
    if modo not in ('jardim_aereo','mina_lenfer','base','buto_trio'):
        from huntingaitan.combate.hunt_native import REGRAS_AREA
        regra=REGRAS_AREA.get(modo)
        if not regra or not regra(dict(position=pos),dict(position=pos)):return
    elif modo in ('base','buto_trio'):
        base=evento.get('base',perfil['base'])
        if math.dist(pos,base)>perfil['radius']+2:return
    control.revive_context=dict(pid=perfil['client_pid'],hwnd=perfil['client_hwnd'],modo=modo,
                               pos=list(destino_retomada(perfil,pos)))
    if time.monotonic()-getattr(control,'revive_salvo_em',-100)>=10:
        pasta=Path(os.environ.get('AIKA_DATA_DIR','.'))/'app_sessions';pasta.mkdir(parents=True,exist_ok=True)
        arquivo=pasta/('retomada_morte_'+str(perfil['client_pid'])+'.json')
        temporario=arquivo.with_suffix('.tmp')
        temporario.write_text(json.dumps(control.revive_context),encoding='utf-8');temporario.replace(arquivo)
        control.revive_salvo_em=time.monotonic()


def interrompido(control):
    import keyboard
    return bool(getattr(control,'user_stop_requested',False) or keyboard.is_pressed('f12'))


def confirmar_bencao(dados,control,emitir,relogio=time.monotonic,esperar=time.sleep):
    from huntingaitan.rotas.estado_bencao import EstadoBencao
    from huntingaitan.rotas.renovacao_giovanni import EFEITOS
    estado=EstadoBencao(EFEITOS,relogio=relogio,confirmar_s=1.,tolerancia_inicial_s=0.)
    prazo=relogio()+10
    emitir(dict(event='cycle',state='reviver_conferir_bencao',message='Conferindo a bênção em memória antes de sair da zona segura.'))
    while relogio()<prazo:
        if interrompido(control) or control.stop.is_set():raise InterruptedError('Recuperação interrompida antes da confirmação da bênção')
        if control.pause.is_set():
            estado.observar(None);esperar(.15);continue
        try:effects=dados.estados_controle().get('active_skill_ids')
        except RuntimeError:effects=None
        ausente=estado.observar(effects)
        if estado.estado=='presente':return True
        if ausente:return False
        esperar(.15)
    raise RuntimeError('Não foi possível confirmar a bênção após reviver; retorno à caça não iniciado')


def recuperar(perfil,control,emitir,*,criar_leitor=None,criar_ponte=None,executar_motor=None,executar_renovacao=None,relogio=time.monotonic,esperar=time.sleep,janela_pronta=None,retomar_vivo=False):
    from huntingaitan.leitura.dados_internos import DadosInternos
    from huntingaitan.entrada.ponte_camera import PonteCamera
    from huntingaitan.combate.hunt_native import main as motor
    from huntingaitan.leitura.modal_morte import localizar_morte
    from huntingaitan.rotas.retomada_morte import RotaRetomada
    from huntingaitan.entrada.prontidao_janela import janela_responde
    criar_leitor=criar_leitor or DadosInternos;criar_ponte=criar_ponte or PonteCamera;executar_motor=executar_motor or motor
    janela_pronta=janela_pronta or janela_responde
    if not perfil.get('auto_revive',True) or not perfil.get('background_keys') or interrompido(control):return False
    contexto=getattr(control,'revive_context',None)
    if not contexto:
        arquivo=Path(os.environ.get('AIKA_DATA_DIR','.'))/'app_sessions'/('retomada_morte_'+str(perfil['client_pid'])+'.json')
        if arquivo.exists():contexto=json.loads(arquivo.read_text(encoding='utf-8'))
    if not contexto or (contexto['pid'],contexto['hwnd'],contexto['modo'])!=(perfil['client_pid'],perfil['client_hwnd'],perfil['patrol_mode']):
        if retomar_vivo:raise RuntimeError('Sem contexto de retomada correspondente ao cliente e circuito atuais')
        contexto=dict(pid=perfil['client_pid'],hwnd=perfil['client_hwnd'],modo=perfil['patrol_mode'],pos=list(destino_retomada(perfil,perfil['base'])))
    if (not isinstance(contexto['pos'],(list,tuple)) or len(contexto['pos'])!=2
            or not all(isinstance(v,(int,float)) and math.isfinite(v) and 0<=v<4096 for v in contexto['pos'])):
        raise RuntimeError('Ponto de retomada após morte inválido')
    d=criar_leitor();ponte=None
    try:
        if (d.pid,d.hwnd)!=(contexto['pid'],contexto['hwnd']):raise RuntimeError('Cliente de ressurreição não corresponde ao perfil')
        ja_vivo=d.snapshot()['player']['hp']>0
        if ja_vivo and not retomar_vivo:return False
        if interrompido(control):return False
        control.stop.clear();control.reason='revivendo'
        emitir(dict(event='cycle',state='reviver_aguardar',message='Personagem morreu; aguardando o modal normal para reviver no local salvo.'))
        prazo=relogio()+45;enviado=ja_vivo;estavel=None;n=0;pronto_desde=None;identidade=None;anunciado=False
        while relogio()<prazo:
            if interrompido(control) or control.stop.is_set():return False
            if control.pause.is_set():
                estavel=None;n=0;pronto_desde=None;esperar(.1);continue
            try:p=d.snapshot()['player']
            except RuntimeError:
                # Durante o renascimento, a cena pode ficar indisponível mesmo
                # depois de uma primeira leitura com vida. Só repetimos leitura.
                estavel=None;n=0;pronto_desde=None;esperar(.15);continue
            if p['hp']>0:
                if not anunciado:
                    emitir(dict(event='cycle',state='reviver_carregando',message='Personagem com vida; aguardando posição estável e resposta da janela antes de reconectar.'))
                    anunciado=True
                if janela_pronta(d):
                    # A sonda pode aguardar até 250 ms; não reutiliza uma vida
                    # ou posição lida antes dela sem conferir novamente.
                    try:p=d.snapshot()['player']
                    except RuntimeError:
                        estavel=None;n=0;pronto_desde=None;esperar(.15);continue
                    pos=tuple(p['position']);atual=p.get('ref')
                    if p['hp']>0:
                        if estavel is not None and math.dist(estavel,pos)<1 and atual==identidade:
                            n+=1
                        else:n=1;pronto_desde=relogio()
                        estavel=pos;identidade=atual
                        if n>=3 and relogio()-pronto_desde>=1.0:break
                    else:estavel=None;n=0;pronto_desde=None
                else:estavel=None;n=0;pronto_desde=None
            elif not enviado and localizar_morte(d):
                ponte=criar_ponte(d)
                try:enviado=ponte.reviver_local_salvo()
                finally:ponte.close();ponte=None
                emitir(dict(event='cycle',state='reviver_enviado',message='Ressurreição normal enviada uma vez; aguardando vida e posição estáveis.'))
            else:estavel=None;n=0;pronto_desde=None
            esperar(.15)
        else:raise RuntimeError('Vida, posição e resposta da janela após reviver não confirmadas em 45 segundos')
        # Chegada é conferida por vida e posição, sem presumir uma coordenada de base comum a todos.
        destino=tuple(contexto['pos']);pos=p['position'];pasta=d.caminho.parent
        control.buff_agenda=None;control.jardim_entrada_confirmada=None
        emitir(dict(event='cycle',state='reviver_confirmado',message='Personagem revivido; preparando retorno ao mesmo circuito.',position=pos,destination=destino))
        if interrompido(control) or control.stop.is_set():return False
        if perfil.get('renew_giovanni') and not confirmar_bencao(d,control,emitir,relogio,esperar):
            from huntingaitan.rotas.renovacao_giovanni import BASE_SEGURA_TERMES,zona_cidade
            from huntingaitan.rotas.renovacao_termes import base_segura,registrar_saida,MODOS
            base=base_segura(perfil)
            if math.dist(pos,BASE_SEGURA_TERMES)<=8:base=BASE_SEGURA_TERMES
            if not zona_cidade(pos) and math.dist(pos,base)>8:
                raise RuntimeError('Bênção ausente após reviver fora da base segura conhecida; renovação não iniciada em área não confirmada')
            if perfil['patrol_mode'] in MODOS:registrar_saida(perfil,control,destino,perfil['base'],d.pid)
            if executar_renovacao is None:
                from huntingaitan.rotas.ciclo_giovanni import executar_ciclo
                executar_renovacao=executar_ciclo
            emitir(dict(event='cycle',state='reviver_renovar_bencao',message='Sem bênção após reviver; renovando na Liola antes de voltar ao circuito.',destination=destino))
            d.close();d=None
            if not executar_renovacao(perfil,control,emitir,base_saida=base) or control.stop.is_set() or interrompido(control):return False
            d=criar_leitor()
            if (d.pid,d.hwnd)!=(contexto['pid'],contexto['hwnd']):raise RuntimeError('Cliente mudou durante a renovação após morte')
            if d.snapshot()['player']['hp']<=0 or not confirmar_bencao(d,control,emitir,relogio,esperar):
                raise RuntimeError('Renovação após morte não confirmou vida e bênção; caça não retomada')
            pos=d.snapshot()['player']['position']
        if math.dist(pos,destino)>8:
            from huntingaitan.rotas.renovacao_termes import acesso_retomada
            via=acesso_retomada(perfil,pos)
            rota=RotaRetomada(pasta,pos,destino,via=via)
            d.close();d=None
            control.reason='retomando_apos_morte'
            emitir(dict(event='cycle',state='reviver_retornar',message='Voltando ao setor salvo da caça pelo acesso configurado e com colisão validada.',destination=destino,via=via,patrol_mode=perfil['patrol_mode']))
            def emitir_retomada(e):
                if e.get('event')!='finished':emitir(e)
            executar_motor(dict(perfil,duration_minutes=0),emitir_retomada,control,percurso=rota)
            if control.stop.is_set() or interrompido(control) or control.reason!='entrada_alcancada':return False
        control.reason=None
        emitir(dict(event='cycle',state='reviver_concluido',message='Retorno ao circuito confirmado; retomando a caça.'))
        return True
    finally:
        if ponte:ponte.close()
        if d:d.close()


def recuperar_em_thread(perfil,control,emitir,retomar_vivo=False):
    resultado={}
    def trabalho():
        try:resultado['ok']=recuperar(perfil,control,emitir,retomar_vivo=retomar_vivo)
        except Exception as exc:resultado['erro']=exc
    t=threading.Thread(target=trabalho,name='reviver-'+str(perfil['client_pid']),daemon=False)
    t.start()
    while t.is_alive():t.join(.1)
    if 'erro' in resultado:
        control.reason='recuperacao_morte_falhou';control.stop.set()
        emitir(dict(event='error',message='Recuperação após morte interrompida: '+str(resultado['erro'])))
        return False
    return resultado.get('ok',False)


def executar_recuperavel(perfil,control,emitir,rodada,recuperador=None,criar_leitor=None):
    """A morte volta ao supervisor; Parar/F12/fechar painel continuam definitivos."""
    from huntingaitan.leitura.dados_internos import DadosInternos
    recuperador=recuperador or recuperar_em_thread;criar_leitor=criar_leitor or DadosInternos
    while not control.stop.is_set():
        erro=None
        try:rodada()
        except Exception as exc:erro=exc
        morte=getattr(control,'reason',None)=='personagem_sem_vida'
        if erro and perfil.get('auto_revive',True) and perfil.get('background_keys') and not interrompido(control):
            d=criar_leitor()
            try:morte=d.snapshot()['player']['hp']<=0
            finally:d.close()
        if (morte and perfil.get('auto_revive',True) and perfil.get('background_keys')
                and not interrompido(control)):
            if recuperador(perfil,control,emitir):continue
            return
        if erro:raise erro
        return
