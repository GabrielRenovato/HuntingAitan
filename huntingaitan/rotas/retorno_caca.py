"""Executa somente a caminhada do ciclo Giovanni, sem compra ou teleporte."""
import copy
from huntingaitan.rotas.ciclo_giovanni import CicloGiovanni,VidaRenovacaoError


def executar(perfil,emitir,control,percurso,criar_leitor):
    from huntingaitan.entrada.entrada_motor import EntradaMotor
    if not perfil.get('background_keys'):
        raise RuntimeError('O retorno pelo caminho da bênção exige o modo segundo plano')
    d=motor=None
    try:
        if control.stop.is_set():return
        d=criar_leitor()
        if perfil.get('client_pid') and (d.pid,d.hwnd)!=(perfil['client_pid'],perfil['client_hwnd']):
            raise RuntimeError('Cliente da caminhada não corresponde ao personagem selecionado')
        percurso.validar_cena(d)
        percurso.vincular(d)
        motor=EntradaMotor(d.hwnd,d.pid);motor.conectar(d)
        motor.permitido=lambda:not control.stop.is_set() and not control.pause.is_set()
        ciclo=CicloGiovanni(d,motor,control,copy.deepcopy(perfil),emitir)
        verificar=ciclo.verificar
        def conferir():
            percurso.validar_cena(d)
            return verificar()
        ciclo.verificar=conferir
        emitir(dict(event='log',message='Caminhada compartilhada com a volta da bênção; sem caça no trajeto.',destination=percurso.portal,via=percurso.pontos[:-1]))
        ciclo.voltar_ao_setor(percurso.portal,via=percurso.pontos[:-1],regiao=percurso.regiao)
        if not control.stop.is_set():
            control.reason='entrada_alcancada'
            emitir(dict(event='cycle',state='entrada_confirmada',position=d.snapshot()['player']['position']))
    except InterruptedError:
        if not control.stop.is_set():control.reason='F12'
        control.stop.set()
    except VidaRenovacaoError:
        if d is None or d.snapshot()['player']['hp']>0:raise
        control.reason='personagem_sem_vida';control.stop.set()
    finally:
        try:
            if motor:
                try:motor.parar_movimento()
                finally:motor.finalizar()
        finally:
            if d:d.close()
    emitir(dict(event='finished',message='Caminhada encerrada; controles liberados.',reason=getattr(control,'reason',None)))
