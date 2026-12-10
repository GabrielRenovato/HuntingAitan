import math,struct,unittest
from unittest.mock import Mock,patch
from huntingaitan.rotas.interacao_portal_mina import buscar_portal,conferir_portal
from huntingaitan.entrada.ponte_camera import PonteCamera,montar


class Dados:
    base=0x400000
    layout=dict(entity_manager_offset=0x20,entity_array_offset=0x30,entity_count_rva=0x40,entity_stride=0x39bc)
    def __init__(self):
        self.mem={};self.pos=(2716,1611);self.hp=100
        self.put(0x100020,0x110000);self.put(0x110030,0x200000);self.put(self.base+0x40,1)
        self.portal(0x200000)
    def cfg(self,nome):return dict(ent_nome=0x19ac,ent_pos=0x1c,ent_id=4)[nome]
    def cena_validada(self):return 0x100000
    def snapshot(self):return dict(player=dict(position=self.pos,hp=self.hp))
    def put(self,a,v):
        if isinstance(v,int):v=struct.pack('<I',v)
        self.mem.update({a+i:b for i,b in enumerate(v)})
    def read(self,a,n):return bytes(self.mem.get(a+i,0) for i in range(n))
    def u32(self,a):return struct.unpack('<I',self.read(a,4))[0]
    def portal(self,ref,nome="Entrada 1ª Área da Mina L'enfer",pos=(2716,1611,0),id_=2200):
        self.put(ref+0x19ac,nome.encode('cp1252')+b'\0');self.put(ref+0x1c,struct.pack('<3f',*pos));self.put(ref+4,id_)


class PortalMinaTeste(unittest.TestCase):
    def test_localiza_entidade_unica_sem_hover_ou_captura(self):
        d=Dados();p=buscar_portal(d)
        self.assertEqual(p['ref'],0x200000);self.assertEqual(p['id'],2200)
        self.assertEqual(p,conferir_portal(d,p['ref']))

    def test_rejeita_outro_npc_area_local_id_e_coordenadas_invalidas(self):
        for kw in [dict(nome='Lilola Hawn'),dict(nome="Entrada 2ª Área da Mina L'enfer"),dict(pos=(2716,1700,0)),dict(pos=(math.nan,1611,0)),dict(id_=0),dict(id_=0xffffffff)]:
            d=Dados();d.portal(0x200000,**kw);self.assertIsNone(buscar_portal(d))

    def test_nao_interage_se_player_distante_morto_ou_portal_ambiguo(self):
        d=Dados();d.hp=0;self.assertIsNone(buscar_portal(d))
        d.hp=100;d.pos=(2627,1792);self.assertIsNone(buscar_portal(d))
        d.pos=(2716,1611);d.put(d.base+0x40,2);d.portal(0x2039bc,id_=2201)
        self.assertIsNone(buscar_portal(d))

    def test_ponte_usa_operacao_especifica_e_assinatura_ja_validada(self):
        d=Dados();portal=buscar_portal(d);d.put(d.base+0x10f720,bytes.fromhex('558bec83ec28833d'))
        p=PonteCamera.__new__(PonteCamera);p.dados=d;p.pedir=Mock(return_value=dict(resultado=1))
        p.interagir_portal_mina(portal);p.pedir.assert_called_once_with(15,parametro=0x200000,alvo_id=2200)
        d.put(0x200004,2201)
        with self.assertRaises(ValueError):p.interagir_portal_mina(portal)
        self.assertEqual(p.pedir.call_count,1)

    def test_operacao15_nao_remove_guardas_do_altar_e_npc(self):
        d=Dados();p=PonteCamera.__new__(PonteCamera);p.dados=d
        with self.assertRaises(ValueError):p.pedir(15,parametro=0x200000,alvo_id=999)
        d.portal(0x200000,nome='Luis Mandez')
        with self.assertRaises(ValueError):p.pedir(15,parametro=0x200000,alvo_id=2200)
        self.assertGreater(len(montar(0x20000000,0x21000000,0x400000)),0)
