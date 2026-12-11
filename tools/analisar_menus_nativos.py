"""Rastreia menus no PE local, somente leitura; não chama funções do jogo."""
import argparse
import hashlib
import json
import re
from pathlib import Path

import capstone
import pefile


def analisar(cliente, destino):
    cliente, destino = Path(cliente), Path(destino)
    bruto = cliente.read_bytes()
    pe = pefile.PE(data=bruto)
    base = pe.OPTIONAL_HEADER.ImageBase
    sha = hashlib.sha256(bruto).hexdigest()
    # Este mapa veio do multi. O original tem instruções diferentes nos mesmos RVAs.
    if sha != 'e286c435100b7e03ec326fba6ae4ec94ea4f9ed17c3e473a2c37a2f3651834b3':
        raise ValueError('Binário diferente do multi mapeado; nenhum endereço será reaproveitado.')
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_32)
    md.skipdata = True
    secao = next(s for s in pe.sections if s.Name.rstrip(b'\0') == b'.text')
    instrucoes = list(md.disasm_lite(secao.get_data(), base + secao.VirtualAddress))
    cabecalho = (cliente.parent / 'UI/JResource.h').read_text(encoding='cp1252', errors='replace')
    recursos = {n: int(v, 16) for n, v in re.findall(r'^#define\s+(\w+)\s+(0x[\da-fA-F]+)', cabecalho, re.M)
                if any(t in n for t in ('DUNGEONINIT','FS_INDUN_','FS_DUN_AGREE_')) or n in ('AKB_FS_SEASON_PASS_CLOSE_BTN','AKP_FS_SEASON_PASS_BG') or ('REPAIR' in n and 'INTEGRATE_VER' in n)}
    por_id = {}
    for nome, valor in recursos.items():
        por_id.setdefault(hex(valor), []).append(nome)
    referencias = []
    for i, (endereco, tamanho, op, args) in enumerate(instrucoes):
        for operando in args.split(', '):
            if operando in por_id:
                referencias.append(dict(va=hex(endereco), recursos=por_id[operando],
                    contexto=[f'{a:08x} {m:8s} {o}' for a, _, m, o in instrucoes[max(0, i-7):i+12]]))
    rotinas = {}
    destino.mkdir(parents=True, exist_ok=True)
    for nome, rva, tamanho in [('selecionar_entidade', 0x107270, 0x360),
                               ('duplo_clique_cena', 0x10f640, 0xd3),
                               ('acao_geral', 0x10f720, 0xcd5),
                               ('confirmar_dg_selecao', 0xd51c0, 0xd5),
                               ('confirmar_dg_hellmod', 0xd52a0, 0xd5),
                               ('jardim_aba',0x132010,0x2c),('jardim_entrar',0x131e50,0xbf),
                               ('jardim_grupo',0xd4c20,0xb0),('fechar_passe',0x14d4c0,0x20),
                               ('reviver_normal',0xe60d0,0xb1),('despacho_modal_morte',0xe61d5,0x20)]:
        codigo = pe.get_data(rva, tamanho)
        texto = '\n'.join(f'{a:08x} {m:8s} {o}' for a, _, m, o in md.disasm_lite(codigo, base+rva))
        (destino / (nome+'.txt')).write_text(texto+'\n', encoding='utf-8')
        rotinas[nome] = dict(rva=hex(rva), sha256=hashlib.sha256(codigo).hexdigest())
    resultado = dict(arquivo=str(cliente), sha256=sha, image_base=hex(base), somente_leitura=True,
        execucao_no_cliente=False, rotinas=rotinas, recursos=recursos, referencias=referencias,
        candidatos_leitura=dict(painel_selecao=dict(offset_cena='0xe56cc', recurso='0x6501'),
            lista_selecao=dict(offset_cena='0xe56d0', recurso='0x6503', indice_selecionado='0x1d8'),
            painel_hellmod=dict(offset_cena='0xe577c', recurso='0x73c0'),
            lista_hellmod=dict(offset_cena='0xe5780', recurso='0x73c2', indice_selecionado='0x1d8'),
            limite='Dados estáticos; falta confirmar quais painéis o Jardim atual usa. Hellmod não equivale automaticamente a Elite.'),
        conclusoes=[
            'A ponte atual seleciona entidade e chama ação geral; retorno da função não comprova menu aberto.',
            'O duplo clique original também prepara a ação em RVA 0xf16f0 antes de chamar RVA 0x10f720; a ponte atual não reproduz essa etapa.',
            'A ação geral consulta painéis visíveis e possui retornos antecipados; requer diagnóstico de estado para atribuir uma falha real.',
            'IDs de recursos e referências são candidatos estáticos, ainda sem contrato de ponteiros/assinaturas para acionamento direto.',
            'Não remover esperas nem chamar handlers candidatos antes de confirmar proprietário, argumentos e estado no processo.'
        ])
    (destino/'mapa.json').write_text(json.dumps(resultado, ensure_ascii=False, indent=2), encoding='utf-8')
    return resultado


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cliente', default=r'C:\GoLevel\AikaOnline\AIKACL-multiinstancia-teste.exe')
    parser.add_argument('--out', default=str(Path(__file__).resolve().parents[1]/'build/analise_menus_nativos'))
    args = parser.parse_args()
    r = analisar(args.cliente, args.out)
    print(json.dumps(dict(somente_leitura=True, recursos=len(r['recursos']), referencias=len(r['referencias']),
                         mapa=str(Path(args.out)/'mapa.json')), ensure_ascii=False))
