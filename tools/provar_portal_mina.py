"""Prova limitada à entrada da Mina no Domination; não inicia combate."""
import json,os,sys,threading,time,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
SAIDA=ROOT/'build/prova_portal_mina.json'


def main():
    from huntingaitan.leitura.dados_internos import DadosInternos
    from huntingaitan.leitura.janela_cliente import configurar_cliente
    from huntingaitan.rotas.interacao_portal_mina import buscar_portal
    from huntingaitan.rotas.operacoes_mina import entrar_elite
    from types import SimpleNamespace
    resultado=dict(inicio=time.time(),eventos=[]);dados=None
    def gravar():SAIDA.write_text(json.dumps(resultado,ensure_ascii=False,indent=2),encoding='utf-8')
    gravar()
    try:
        perfil=json.loads((Path(os.environ['APPDATA'])/'HuntingAitan-Domination/profile.json').read_text(encoding='utf-8'))
        if perfil['patrol_mode']!='mina_lenfer':raise RuntimeError('O perfil do Domination mudou de circuito; teste não executado')
        configurar_cliente(perfil);dados=DadosInternos();snapshot=dados.snapshot()
        if snapshot['player']['name'].lower()!='domination':raise RuntimeError('O cliente selecionado não é o Domination')
        resultado.update(pid=dados.pid,hwnd=dados.hwnd,posicao=snapshot['player']['position'],portal=buscar_portal(dados));gravar()
        if '--entrar' not in sys.argv:return
        # O usuário deve parar o motor anterior para não haver dois controladores.
        ultimo_motor=None;rodando=False
        for linha in (ROOT/'app_sessions/painel.jsonl').read_text(encoding='utf-8').splitlines():
            try:e=json.loads(linha)
            except ValueError:continue
            if e.get('cliente_pid')!=dados.pid:continue
            if e.get('evento')=='motor-iniciado':ultimo_motor=e.get('motor_pid');rodando=True
            if e.get('evento')=='motor-encerrado' and e.get('motor_pid')==ultimo_motor:rodando=False
        if rodando:raise RuntimeError('Clique Parar no Hunting do Domination antes da prova; nenhum comando enviado')
        if not resultado['portal']:raise RuntimeError('Portal da primeira Mina não identificado de forma única; nenhum comando enviado')
        if '--fechar-dialogo' in sys.argv:
            from huntingaitan.entrada.entrada_janela import EntradaJanela
            entrada=EntradaJanela(dados.hwnd,dados.pid)
            resultado['esc_dialogo']=entrada.tecla_sincrona('esc',time.sleep);time.sleep(.2);gravar()
        control=SimpleNamespace(stop=threading.Event(),pause=threading.Event(),background_keys=True,auto_ui_scale=True)
        def emitir(evento):
            detalhe={}
            try:
                cena=dados.cena_validada();paineis={}
                for nome,off in [('dialogo',0x69c),('indun',0xc9c1c),('grupo',0xd8a70)]:
                    ref=dados.u32(cena+off)
                    if ref:
                        raw=dados.read(ref,0x38)
                        paineis[nome]=dict(ref=ref,visivel=raw[0x29],recurso=int.from_bytes(raw[0x34:0x38],'little'))
                detalhe=dict(paineis=paineis,dg=dados.u32(cena+0xd8a44),dificuldade=dados.u32(cena+0xd8a48))
            except RuntimeError:detalhe=dict(carregando=True)
            resultado['eventos'].append(dict(evento,em=time.time(),**detalhe));gravar()
        resultado['entrada_confirmada']=entrar_elite(dados,control,emitir,limite=90)
        resultado['posicao_final']=dados.snapshot()['player']['position']
    except Exception as e:resultado.update(erro=str(e),traceback=traceback.format_exc())
    finally:
        if dados:dados.close()
        resultado['fim']=time.time();gravar()


if __name__=='__main__':main()
