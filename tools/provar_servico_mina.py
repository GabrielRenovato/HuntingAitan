"""Prova limitada de reparo/venda externa, sempre com Hunting parado."""
import json,math,os,sys,threading,time,traceback
from pathlib import Path
from types import SimpleNamespace
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
PERSONAGEM='SweThc' if '--swethc' in sys.argv else 'Domination'
SAIDA=ROOT/('build/prova_servico_mina_swethc_rapido.json' if '--swethc' in sys.argv else 'build/prova_servico_mina.json')


def main():
    from huntingaitan.leitura.dados_internos import DadosInternos
    from huntingaitan.leitura.janela_cliente import configurar_cliente
    from huntingaitan.leitura.npc_mina import localizar_npc_mina,NPCS
    from huntingaitan.leitura.inventario import ler_inventario,nome_item
    from huntingaitan.rotas.venda_mina import candidato_equipamento as candidato,ler_item
    from huntingaitan.rotas.servico_mina import executar
    resultado=dict(inicio=time.time(),eventos=[]);dados=None
    def gravar():SAIDA.write_text(json.dumps(resultado,ensure_ascii=False,indent=2),encoding='utf-8')
    def emitir(e):
        resultado['eventos'].append(dict(e,em=time.time()));gravar()
    def estado():
        inv=ler_inventario(dados);itens=[]
        for item in inv['itens']:
            if not item['id']:continue
            leitura=ler_item(dados,item['slot'])
            itens.append(dict(slot=item['slot'],id=item['id'],serial=item['serial'],nome=nome_item(dados,item),quantidade=leitura['quantidade'],protegido=not candidato(dados,item)))
        return dict(ouro=inv['ouro'],itens=itens,equipados=inv['equipados'])
    gravar()
    try:
        perfil=json.loads((Path(os.environ['APPDATA'])/('HuntingAitan-'+PERSONAGEM)/'profile.json').read_text(encoding='utf-8'))
        if perfil['patrol_mode']!='mina_lenfer':raise RuntimeError('Circuito de '+PERSONAGEM+' mudou; nenhum comando enviado')
        configurar_cliente(perfil);dados=DadosInternos();p=dados.snapshot()['player']
        if p['name']!=PERSONAGEM or p['hp']<=0:raise RuntimeError('Cliente/vida diferente do esperado; nenhum comando enviado')
        ultimo=None;rodando=False
        for linha in (ROOT/'app_sessions/painel.jsonl').read_text(encoding='utf-8').splitlines():
            try:e=json.loads(linha)
            except ValueError:continue
            if e.get('cliente_pid')!=dados.pid:continue
            if e.get('evento')=='motor-iniciado':ultimo=e.get('motor_pid');rodando=True
            if e.get('evento')=='motor-encerrado' and e.get('motor_pid')==ultimo:rodando=False
        if rodando:raise RuntimeError('Motor do Hunting ainda ativo; nenhum comando enviado')
        resultado.update(pid=dados.pid,hwnd=dados.hwnd,posicao=p['position'],npcs={})
        for funcao in NPCS:
            resultado['npcs'][funcao]=localizar_npc_mina(dados,funcao)
            if math.dist(p['position'],NPCS[funcao]['posicao'])>7:raise RuntimeError('Fora do alcance dos dois NPCs; nenhum comando enviado')
        resultado['antes']=estado();gravar()
        if '--executar' not in sys.argv:return
        control=SimpleNamespace(stop=threading.Event(),pause=threading.Event(),background_keys=True,auto_ui_scale=True,reason='')
        resultado['reparo_confirmado']=executar(dados,control,emitir,'reparar');gravar()
        if resultado['reparo_confirmado']:
            resultado['venda_confirmada']=executar(dados,control,emitir,'vender')
        resultado['depois']=estado();resultado['motivo']=control.reason
        protegidos=[i for i in resultado['antes']['itens'] if i['protegido']]
        novos={(i['id'],i['serial']):i['quantidade'] for i in resultado['depois']['itens']}
        # Entradas automáticas, como Aika Dallant, podem aumentar uma pilha
        # durante a prova. Preservação exige que nenhuma unidade desapareça.
        resultado['itens_de_uso_preservados']=all(novos.get((i['id'],i['serial']),0)>=i['quantidade'] for i in protegidos)
    except Exception as e:resultado.update(erro=str(e),traceback=traceback.format_exc())
    finally:
        if dados:dados.close()
        resultado['fim']=time.time();gravar()


if __name__=='__main__':main()
