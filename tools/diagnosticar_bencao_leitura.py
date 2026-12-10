"""Diagnóstico somente leitura: nomes dos efeitos e candidatos à bênção."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from huntingaitan.leitura.janela_cliente import enumerar_clientes
from huntingaitan.leitura.dados_internos import DadosInternos
from huntingaitan.leitura.skills_cliente import exportar, interpretar_exportacao
from huntingaitan.leitura.inventario import ler_inventario, nome_item
from huntingaitan.leitura.skills_cliente import ler_slots
from huntingaitan.leitura.recargas_barra import atalhos_slots
from huntingaitan.entrada.layout_teclado import caractere_do_vk


def main():
    output = ROOT / 'build/diagnostico_bencao_leitura'
    output.mkdir(parents=True, exist_ok=True)
    result = []
    table = None
    for window in enumerar_clientes():
        reader = None
        try:
            reader = DadosInternos(janela=window)
            snapshot = reader.snapshot()
            control = reader.estados_controle()
            if table is None:
                binary = output / 'skills.bin'
                exportar(reader, binary)
                table = binary.read_bytes()
            ids = control.get('active_skill_ids', [])
            entry = {'name': snapshot['player']['name'], 'hwnd': window['hwnd'],
                     'effects': [interpretar_exportacao(table, i) for i in ids],
                     'known': [interpretar_exportacao(table, i) for i in (8500, 8501, 9607)],
                     'candidates': []}
            inventory = ler_inventario(reader)
            entry['gold'] = inventory['ouro']
            entry['bag2'] = [dict(item, name=nome_item(reader, item) if item['id'] else '') for item in inventory['itens'][20:22]]
            manager = reader.u32(reader.base + reader.cfg('bar_manager_rva'))
            mapping = atalhos_slots(reader.read(manager + 0x430, 468), lambda vk: caractere_do_vk(reader.u, reader.hwnd, vk))
            slots = ler_slots(reader)
            entry['hotkeys'] = {key: {'type': slots[i] & 15, 'id': (slots[i] >> 4) & 0x1ffff} for i, key in mapping.items() if key in ('f5', 'i', 'b')}
            if not result:
                for i in range(1, 12000):
                    skill = interpretar_exportacao(table, i)
                    name = (skill['nome'] + ' ' + skill['nome_en']).lower()
                    if any(term in name for term in ('giovanni', 'mass bless', 'bendicion', 'blessing', 'favor de')):
                        entry['candidates'].append(skill)
            result.append(entry)
        except Exception as exc:
            result.append({'hwnd': window['hwnd'], 'error': str(exc)})
        finally:
            if reader:
                reader.close()
    (output / 'resultado.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')


if __name__ == '__main__':
    main()
