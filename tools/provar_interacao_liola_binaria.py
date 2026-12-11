"""Teste de interação por identidade; não seleciona opções nem compra."""
import sys,json,time
from pathlib import Path
root=Path(__file__).resolve().parents[1];sys.path.insert(0,str(root))
from huntingaitan.leitura.janela_cliente import enumerar_clientes
from huntingaitan.leitura.dados_internos import DadosInternos
from huntingaitan.leitura.npc_liola import localizar_liola
from huntingaitan.entrada.ponte_camera import PonteCamera

def main():
    reader=bridge=None;result={}
    try:
        window=next(w for w in enumerar_clientes() if w['hwnd']==20318418 and w['pid']==14764)
        reader=DadosInternos(window);npc=localizar_liola(reader)
        bridge=PonteCamera(reader)
        result={'npc':npc,'dispatch':bridge.interagir_liola(npc)}
        time.sleep(.3)
        result['scene_target_ref']=reader.u32(reader.cena_validada()+0x90)
        result['dispatch_ok']=True
        # Somente prova de abertura; não seleciona nenhuma opção.
        from huntingaitan.visao.captura_isolada import CapturaIsolada
        from huntingaitan.rotas.interface_npc import InterfaceNPC
        from huntingaitan.rotas.renovacao_giovanni import opcao_favor
        with CapturaIsolada(reader.hwnd,reader.pid) as capture:
            lines=InterfaceNPC().ler(capture.capturar())
            result['menu_oferta_50000']=any(opcao_favor(line['texto']) for line in lines)
            result['menu_texts']=[line['texto'] for line in lines if 'giovanni' in line['nome']]

    except Exception as error:result.update(error=str(error),dispatch_ok=False)
    finally:
        if bridge:
            try:bridge.close()
            except Exception as error:result['close_error']=str(error)
        if reader:reader.close()
    (root/'build/interacao_liola_binaria.json').write_text(json.dumps(result),encoding='utf-8')
if __name__=='__main__':main()
