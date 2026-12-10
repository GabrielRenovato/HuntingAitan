import json
import os
import sqlite3
import struct
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import Mock
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from drop_monitor import DropStore,decode_inventory,DropMonitor,ACCOUNTS,EQUIPMENT_SLOTS,summarize_wallet,open_character_reader,HASH_MULTI


def item(id_=10,quantity=1,name='Ágata'):
    return dict(id=id_,quantity=quantity,name=name)


class DropStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.path=Path(self.temp.name)/'drops.sqlite3'
        self.store=DropStore(self.path)

    def tearDown(self):self.temp.cleanup()

    def test_primeira_leitura_e_itens_existentes_nao_sao_drops(self):
        self.assertEqual(self.store.observe('erza','pid:1',[item(quantity=100)]),[])
        self.assertEqual(self.store.snapshot()['recent'],[])
        self.assertEqual(self.store.snapshot()['totals']['erza']['quantity'],100)

    def test_quantidade_aumentada_pilha_dividida_e_reorganizacao(self):
        self.store.observe('erza','pid:1',[item(quantity=100)])
        self.assertEqual(self.store.observe('erza','pid:1',[item(quantity=30),item(quantity=70)]),[])
        self.store.observe('erza','pid:1',[item(quantity=30),item(quantity=75)])
        self.assertEqual(self.store.snapshot()['totals']['erza']['quantity'],105)
        self.assertEqual(self.store.snapshot()['received_totals']['erza']['quantity'],5)

    def test_venda_ou_consumo_nao_apaga_historico_nem_conta_itens_que_sumiram(self):
        self.store.observe('erza','pid:1',[item(quantity=10)])
        self.store.observe('erza','pid:1',[item(quantity=12)])
        self.store.observe('erza','pid:1',[])
        self.store.observe('erza','pid:1',[item(quantity=1)])
        self.assertEqual(self.store.snapshot()['totals']['erza']['quantity'],1)
        self.assertEqual(self.store.snapshot()['received_totals']['erza']['quantity'],3)

    def test_outro_cliente_nao_reconta_toda_mochila(self):
        self.store.observe('erza','pid:1',[item(quantity=1)])
        self.store.observe('erza','pid:2',[item(quantity=1000)])
        self.assertEqual(self.store.snapshot()['recent'],[])
        self.assertEqual(self.store.snapshot()['totals']['erza']['quantity'],1000)

    def test_reinicio_do_servidor_nao_duplica_baseline(self):
        self.store.observe('erza','pid:1',[item(quantity=2)])
        self.store.observe('erza','pid:1',[item(quantity=3)])
        other=DropStore(self.path)
        other.observe('erza','pid:1',[item(quantity=3)])
        self.assertEqual(other.snapshot()['totals']['erza']['quantity'],3)
        self.assertEqual(other.snapshot()['received_totals']['erza']['quantity'],1)

    def test_vender_consumir_e_esvaziar_atualiza_valor_atual_sem_apagar_historico(self):
        self.store.observe('erza','pid:1',[item(4543,5,'Hira -Rango C-'),item(1,2,'Sem preço')])
        self.store.observe('erza','pid:1',[item(4543,7,'Hira -Rango C-')])
        self.assertEqual(self.store.snapshot()['valuation']['estimated_gold'],7*30875)
        self.store.observe('erza','pid:1',[item(4543,1,'Hira -Rango C-')])
        state=self.store.snapshot()
        self.assertEqual(state['valuation']['estimated_gold'],30875)
        self.assertEqual(state['received_totals']['erza']['quantity'],2)
        self.store.observe('erza','pid:1',[])
        state=self.store.snapshot()
        self.assertEqual(state['items'],[])
        self.assertEqual(state['totals']['erza']['quantity'],0)
        self.assertEqual(state['valuation']['estimated_gold'],0)
        self.assertEqual(len(state['recent']),1)

    def test_migracao_do_banco_antigo_nao_mostra_historico_como_mochila(self):
        self.store.observe('erza','pid:1',[item(quantity=10)])
        self.store.observe('erza','pid:1',[item(quantity=12)])
        with self.store.db() as db:db.execute('DROP TABLE inventory_snapshots')
        migrated=DropStore(self.path)
        self.assertEqual(migrated.snapshot()['items'],[])
        self.assertEqual(migrated.snapshot()['received_totals']['erza']['quantity'],2)
        migrated.observe('erza','pid:1',[item(quantity=12)])
        self.assertEqual(migrated.snapshot()['totals']['erza']['quantity'],12)
        self.assertEqual(migrated.snapshot()['received_totals']['erza']['quantity'],2)

    def test_cotacao_separada_por_conta_e_item_desconhecido_nao_tem_preco_zero(self):
        self.store.observe('erza','p1',[item(1147,1,'Silueta-T3 x2'),item(1,3,'Desconhecido')])
        self.store.observe('swethc','p2',[item(2117,2,'Zapatos Nebula')])
        state=self.store.snapshot()
        self.assertEqual(state['totals']['erza']['estimated_gold'],75924)
        self.assertEqual(state['totals']['swethc']['estimated_gold'],31212)
        self.assertEqual(state['valuation']['estimated_gold'],107136)
        self.assertEqual(state['valuation']['unpriced_quantity'],3)
        unknown=next(i for i in state['items'] if i['name']=='Desconhecido')
        self.assertIsNone(unknown['unit_gold']);self.assertIsNone(unknown['estimated_gold'])

    def test_quatro_contas_em_threads_mantem_historico_separado(self):
        def worker(account):
            self.store.observe(account,'pid:'+account,[])
            for i in range(1,6):self.store.observe(account,'pid:'+account,[item(quantity=i)])
        with ThreadPoolExecutor(max_workers=4) as pool:list(pool.map(worker,ACCOUNTS))
        state=self.store.snapshot()
        self.assertEqual(len(state['totals']),4)
        self.assertTrue(all(t['quantity']==5 for t in state['totals'].values()))
        self.assertEqual(len(self.store.export()),20)

    def test_erro_na_transacao_nao_avanca_baseline_sem_gravar_evento(self):
        self.store.observe('erza','pid:1',[])
        with self.assertRaises(ValueError):self.store.observe('erza','pid:1',[item(quantity=0)])
        self.store.observe('erza','pid:1',[item(quantity=1)])
        self.assertEqual(self.store.snapshot()['totals']['erza']['quantity'],1)

    def test_desequipar_reequipar_e_trocar_colar_nao_cria_drop(self):
        necklace=item(1586,1,'Collar del cazador de demonios')
        self.store.observe('erza','p1',[],equipped=[necklace])
        for _ in range(3):
            self.assertEqual(self.store.observe('erza','p1',[necklace],equipped=[]),[])
            self.assertEqual(self.store.snapshot()['totals']['erza']['quantity'],1)
            self.assertEqual(self.store.observe('erza','p1',[],equipped=[necklace]),[])
        self.assertEqual(self.store.snapshot()['recent'],[])
        self.assertEqual(self.store.snapshot()['totals']['erza']['quantity'],0)

    def test_drop_de_outro_colar_igual_ao_equipado_ainda_e_notificado(self):
        necklace=item(1586,1,'Collar del cazador de demonios')
        self.store.observe('erza','p1',[],equipped=[necklace])
        self.assertEqual(len(self.store.observe('erza','p1',[necklace],equipped=[necklace])),1)
        self.assertEqual(self.store.observe('erza','p1',[dict(necklace,quantity=2)],equipped=[]),[])
        self.assertEqual(self.store.snapshot()['received_totals']['erza']['quantity'],1)

    def test_equipar_item_entre_leituras_nao_esconde_novo_drop_igual(self):
        necklace=item(1586,1,'Collar del cazador de demonios')
        self.store.observe('erza','p1',[necklace],equipped=[])
        self.assertEqual(len(self.store.observe('erza','p1',[necklace],equipped=[necklace])),1)

    def test_reiniciar_e_migrar_preserva_protecao_sem_notificar_itens_antigos(self):
        necklace=item(1586,1,'Collar del cazador de demonios')
        self.store.observe('erza','p1',[],equipped=[necklace])
        other=DropStore(self.path)
        self.assertEqual(other.observe('erza','p1',[necklace],equipped=[]),[])
        # A primeira amostra com equipados migra a base antiga sem anunciar tudo.
        other.observe('swethc','p2',[])
        self.assertEqual(other.observe('swethc','p2',[necklace],equipped=[]),[])

    def test_outro_cliente_reinicia_referencia_de_equipados(self):
        necklace=item(1586,1,'Collar del cazador de demonios')
        self.store.observe('erza','p1',[],equipped=[])
        self.assertEqual(self.store.observe('erza','p2',[necklace],equipped=[]),[])
        self.assertEqual(self.store.snapshot()['totals']['erza']['quantity'],1)


class NativeDecodeTests(unittest.TestCase):
    def raw(self,id_=10,quantity=1,slot=0):
        raw=bytearray(2800)
        struct.pack_into('<HH',raw,slot*20,id_,id_)
        struct.pack_into('<h',raw,slot*20+16,quantity)
        return bytes(raw)

    def test_pilhas_usam_word16_e_equipamento_ignora_uniao_de_refino(self):
        stack=lambda id_:dict(type=1,stack_limit=999,name='Ágata')
        gear=lambda id_:dict(type=0,stack_limit=0,name='Espada')
        self.assertEqual(decode_inventory(self.raw(quantity=55),stack)[0]['quantity'],55)
        self.assertEqual(decode_inventory(self.raw(quantity=240),gear)[0]['quantity'],1)

    def test_leitura_parcial_e_quantidade_invalida_nao_viram_drop(self):
        meta=lambda id_:dict(type=1,stack_limit=99,name='Ágata')
        for raw in (b'\0',self.raw(quantity=0),self.raw(quantity=100)):
            with self.assertRaises(RuntimeError):decode_inventory(raw,meta)

    def test_acessorios_alem_dos_seis_slots_de_reparo_e_segundo_word_diferente(self):
        raw=bytearray(EQUIPMENT_SLOTS*20)
        struct.pack_into('<HHI',raw,12*20,1586,42,12345)
        meta=lambda id_:dict(type=0,stack_limit=0,name='Colar Enterrada')
        result=decode_inventory(bytes(raw),meta,equipped=True)
        self.assertEqual(result,[dict(id=1586,name='Colar Enterrada',quantity=1)])
        with self.assertRaises(RuntimeError):decode_inventory(bytes(raw[:6*20]),meta,equipped=True)


class WalletTests(unittest.TestCase):
    def test_saldo_64_bits_somado_uma_vez_por_conta_com_zero_valido(self):
        values=[2**32+123,0,45000000,55]
        accounts={a:dict(gold=g,status='online') for a,g in zip(ACCOUNTS,values)}
        accounts['outra_conta']=dict(gold=999999,status='online')
        wallet=summarize_wallet(accounts)
        self.assertEqual(wallet['gold'],sum(values));self.assertEqual(wallet['known_accounts'],4)
        self.assertEqual(wallet['missing_accounts'],[]);self.assertEqual(wallet['stale_accounts'],[])

    def test_saldo_ausente_e_offline_nao_fingem_total_completo(self):
        accounts={'erza':dict(gold=100,status='offline'),'swethc':dict(gold=0,status='online')}
        wallet=summarize_wallet(accounts)
        self.assertEqual(wallet['gold'],0);self.assertEqual(wallet['known_accounts'],1)
        self.assertEqual(wallet['missing_accounts'],['domination','erza','alfeim'])
        self.assertEqual(wallet['stale_accounts'],['erza'])
        self.assertIsNone(summarize_wallet({})['gold'])
        self.assertIsNone(summarize_wallet({'erza':dict(gold=100,status='offline')})['gold'])
        for invalid in (-1,True,'100',1.5,10**15+1):
            self.assertIsNone(summarize_wallet({'erza':dict(gold=invalid,status='online')})['gold'])

    def test_venda_aumenta_saldo_enquanto_cotacao_diminui_sem_somar_os_dois(self):
        with tempfile.TemporaryDirectory() as folder:
            store=DropStore(Path(folder)/'drops.sqlite3');monitor=DropMonitor(store)
            store.observe('erza','p1',[item(4543,5,'Hira -Rango C-')])
            monitor.states['erza'].update(gold=100000,status='online')
            before=monitor.snapshot()
            self.assertEqual(before['wallet']['gold'],100000)
            self.assertEqual(before['valuation']['estimated_gold'],154375)
            store.observe('erza','p1',[]);monitor.states['erza']['gold']=254375
            after=monitor.snapshot()
            self.assertEqual(after['wallet']['gold'],254375)
            self.assertEqual(after['valuation']['estimated_gold'],0)
            self.assertEqual(after['recent'],[])

    def test_reconexao_troca_saldo_anterior_pelo_novo_sem_soma_dupla(self):
        with tempfile.TemporaryDirectory() as folder:
            monitor=DropMonitor(DropStore(Path(folder)/'drops.sqlite3'))
            monitor.states['erza'].update(status='online',gold=20000000)
            monitor.states['alfeim'].update(status='offline',gold=4076471)
            state=monitor.snapshot()
            self.assertEqual(state['wallet']['gold'],20000000)
            self.assertNotIn('gold',state['accounts']['alfeim'])
            self.assertEqual(state['accounts']['alfeim']['last_known_gold'],4076471)
            monitor.states['alfeim'].update(status='online',gold=500000)
            self.assertEqual(monitor.snapshot()['wallet']['gold'],20500000)


class ReconnectTests(unittest.TestCase):
    def candidate(self,name,sha=HASH_MULTI):
        return SimpleNamespace(sha256=sha,snapshot=Mock(return_value=dict(player=dict(name=name))),close=Mock())

    def test_encontra_personagem_em_novo_pid_e_fecha_leitores_de_outras_contas(self):
        erza=self.candidate('ErzaSama');alfeim=self.candidate('alfeim')
        windows=[dict(pid=1,hwnd=10),dict(pid=2,hwnd=20)]
        factory=Mock(side_effect=[erza,alfeim])
        self.assertIs(open_character_reader('alfeim',windows,factory),alfeim)
        erza.close.assert_called_once();alfeim.close.assert_not_called()

    def test_login_nao_e_identificacao_de_personagem_e_tenta_novamente_apos_entrar(self):
        reader=self.candidate('');reader.snapshot.side_effect=RuntimeError('Tela de login')
        windows=[dict(pid=2,hwnd=20)]
        with self.assertRaisesRegex(RuntimeError,'entrar no mapa'):open_character_reader('alfeim',windows,lambda w:reader)
        reader.close.assert_called_once()
        online=self.candidate('alfeim')
        self.assertIs(open_character_reader('alfeim',windows,lambda w:online),online)

    def test_nome_duplicado_e_hash_desconhecido_nao_selecionam_cliente_errado(self):
        windows=[dict(pid=1,hwnd=10),dict(pid=2,hwnd=20)]
        readers=[self.candidate('alfeim'),self.candidate('alfeim')]
        with self.assertRaisesRegex(RuntimeError,'identificação única'):open_character_reader('alfeim',windows,Mock(side_effect=readers))
        for reader in readers:reader.close.assert_called_once()
        unknown=self.candidate('alfeim','outro-hash')
        with self.assertRaisesRegex(RuntimeError,'entrar no mapa'):open_character_reader('alfeim',windows[:1],lambda w:unknown)
        unknown.close.assert_called_once();unknown.snapshot.assert_not_called()


if __name__=='__main__':unittest.main()
