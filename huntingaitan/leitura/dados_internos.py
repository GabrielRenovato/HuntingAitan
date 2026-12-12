"""Leitor somente leitura, limitado ao layout de AIKACL.exe verificado por hash."""
from huntingaitan.recursos import DADOS
from huntingaitan.leitura.janela_cliente import localizar_cliente
import ctypes,struct,math,hashlib,json
from ctypes import wintypes as w
from pathlib import Path
P=DADOS

# Valores do cliente validado. O native_layout.json pode sobrescrever qualquer um deles,
# entao uma nova versao do jogo vira uma nova entrada de layout, sem editar o codigo.
PADROES={
    'context_rva':0x2f9b1e0-0x400000,'bar_manager_rva':0x322669c-0x400000,
    'effect_table_rva':0xf9c1f4-0x400000,'mob_flag_rva':0x2f9e08c-0x400000,
    'cursor_manager_rva':0x2f4cd90,'hover_entity_offset':0x108,
    'ent_id':4,'ent_rot':0x28,'ent_pos':0x1c,'ent_status':0x134,'ent_hpmp':0x498,'ent_nome':0x19ac,'ent_template':0x474,
}

def escolher_layout(conteudo,sha):
    """Aceita um layout unico ou {"layouts":[...]} e devolve o que corresponde ao hash do cliente."""
    dados=json.loads(conteudo) if isinstance(conteudo,(str,bytes)) else conteudo
    candidatos=dados['layouts'] if 'layouts' in dados else [dados]
    for layout in candidatos:
        if layout['sha256']==sha:return layout
    conhecidos=', '.join(l['sha256'][:12] for l in candidatos)
    raise RuntimeError(f'O cliente Aika mudou de versao (SHA-256 {sha}). Versoes validadas: {conhecidos}. O layout interno precisa ser validado novamente.')

class MODULEENTRY32W(ctypes.Structure):
    _fields_=[('dwSize',w.DWORD),('th32ModuleID',w.DWORD),('th32ProcessID',w.DWORD),('GlblcntUsage',w.DWORD),('ProccntUsage',w.DWORD),('modBaseAddr',ctypes.POINTER(ctypes.c_ubyte)),('modBaseSize',w.DWORD),('hModule',w.HMODULE),('szModule',w.WCHAR*256),('szExePath',w.WCHAR*260)]

class DadosInternos:
    def __init__(self,janela=None):
        self.k=ctypes.WinDLL('kernel32',use_last_error=True);self.u=ctypes.WinDLL('user32',use_last_error=True);self.handle=None
        self.u.FindWindowW.argtypes=[w.LPCWSTR,w.LPCWSTR];self.u.FindWindowW.restype=w.HWND
        self.u.GetWindowThreadProcessId.argtypes=[w.HWND,ctypes.POINTER(w.DWORD)]
        self.k.OpenProcess.argtypes=[w.DWORD,w.BOOL,w.DWORD];self.k.OpenProcess.restype=w.HANDLE
        self.k.ReadProcessMemory.argtypes=[w.HANDLE,ctypes.c_void_p,ctypes.c_void_p,ctypes.c_size_t,ctypes.POINTER(ctypes.c_size_t)];self.k.ReadProcessMemory.restype=w.BOOL
        self.k.CloseHandle.argtypes=[w.HANDLE];self.k.CloseHandle.restype=w.BOOL
        self.k.CreateToolhelp32Snapshot.argtypes=[w.DWORD,w.DWORD];self.k.CreateToolhelp32Snapshot.restype=w.HANDLE
        self.k.Module32FirstW.argtypes=[w.HANDLE,ctypes.POINTER(MODULEENTRY32W)];self.k.Module32NextW.argtypes=self.k.Module32FirstW.argtypes
        janela=janela or localizar_cliente(self.u,self.k)
        self.hwnd=janela['hwnd'];self.pid=janela['pid'];pid=w.DWORD(self.pid)
        self.handle=self.k.OpenProcess(0x410,False,self.pid)
        if not self.handle:raise RuntimeError('Leitura interna: acesso negado. Abra este aplicativo como administrador.')
        try:
            self.base,self.caminho=self._modulo_principal(Path(janela['caminho']).name.lower())
            if self.base is None:raise RuntimeError('Modulo do cliente selecionado nao encontrado.')
            self.sha256=hashlib.sha256(self.caminho.read_bytes()).hexdigest()
            self.layout=escolher_layout((P/'native_layout.json').read_text(),self.sha256)
        except Exception:self.close();raise
    def _modulo_principal(self,nome):
        """Base e caminho do exe do cliente. No Wine, o Toolhelp nao lista modulos de
        processo 32 bits a partir do Python 64 bits; o psapi lista, entao fica de reserva."""
        snap=self.k.CreateToolhelp32Snapshot(0x18,self.pid)
        if snap!=ctypes.c_void_p(-1).value:
            try:
                e=MODULEENTRY32W();e.dwSize=ctypes.sizeof(e);ok=self.k.Module32FirstW(snap,ctypes.byref(e))
                while ok:
                    if e.szModule.lower()==nome:return ctypes.cast(e.modBaseAddr,ctypes.c_void_p).value,Path(e.szExePath)
                    ok=self.k.Module32NextW(snap,ctypes.byref(e))
            finally:self.k.CloseHandle(snap)
        ps=ctypes.WinDLL('psapi',use_last_error=True)
        ps.EnumProcessModulesEx.argtypes=[w.HANDLE,ctypes.c_void_p,w.DWORD,ctypes.POINTER(w.DWORD),w.DWORD];ps.EnumProcessModulesEx.restype=w.BOOL
        ps.GetModuleFileNameExW.argtypes=[w.HANDLE,ctypes.c_void_p,w.LPWSTR,w.DWORD];ps.GetModuleFileNameExW.restype=w.DWORD
        mods=(ctypes.c_void_p*1024)();n=w.DWORD()
        if not ps.EnumProcessModulesEx(self.handle,mods,ctypes.sizeof(mods),ctypes.byref(n),3):  # LIST_MODULES_ALL
            raise RuntimeError('Nao foi possivel identificar o modulo do Aika.')
        buf=ctypes.create_unicode_buffer(520)
        for base in mods[:n.value//ctypes.sizeof(ctypes.c_void_p)]:
            if base and ps.GetModuleFileNameExW(self.handle,base,buf,520) and Path(buf.value.replace('\\','/')).name.lower()==nome:
                return base,Path(buf.value)
        return None,None
    def close(self):
        if self.handle:self.k.CloseHandle(self.handle);self.handle=None
    def cfg(self,nome):
        return getattr(self,'layout',{}).get(nome,PADROES[nome])
    def read(self,address,size):
        if not 0x10000<=address<=0xffff0000 or not 1<=size<=8192:raise RuntimeError('Endereco interno fora dos limites esperados.')
        buf=ctypes.create_string_buffer(size);n=ctypes.c_size_t()
        if not self.k.ReadProcessMemory(self.handle,address,buf,size,ctypes.byref(n)) or n.value!=size:raise RuntimeError('Dado interno indisponivel. O personagem pode estar carregando o mapa.')
        return buf.raw
    def u32(self,a):return struct.unpack('<I',self.read(a,4))[0]
    def espera_habilidade(self):
        """Segundos ate o cliente aceitar uma habilidade (trava de 500 ms apos o ultimo
        golpe ou skill). None quando o contrato desta versao nao tem o relogio."""
        from huntingaitan.leitura.contrato_cliente import rvas_de
        relogio=rvas_de(self).get('relogio')
        if not relogio:return None
        try:
            cena=self.u32(self.base+self.layout['active_scene_rva']);agora=self.u32(self.u32(self.base+relogio)+0x84)
            ultimo=self.u32(cena+0xd8dc0)
        except RuntimeError:return None
        decorrido=(agora-ultimo)&0xffffffff
        if decorrido>=0x80000000:return None
        return max(0.,(500-decorrido)/1000) if decorrido<500 else 0.
    def entidade(self,ptr):
        if not ptr:return None
        # Campos usados pela validacao de alvo e pelo calculo de HP/MP do assistente.
        id_=self.u32(ptr+self.cfg('ent_id'));pos=struct.unpack('<3f',self.read(ptr+self.cfg('ent_pos'),12));hp,hpmax,mp,mpmax=struct.unpack('<4i',self.read(ptr+self.cfg('ent_hpmp'),16))
        if not all(math.isfinite(v) and abs(v)<100000 for v in pos):raise RuntimeError('Coordenadas internas nao passaram na validacao.')
        if not 0<=hp<=hpmax<=100000000 or hpmax==0 or not 0<=mp<=mpmax<=100000000:raise RuntimeError('HP/MP internos nao passaram na validacao.')
        nome=self.read(ptr+self.cfg('ent_nome'),128).split(b'\0')[0].decode('cp1252',errors='replace')
        status=struct.unpack('<H',self.read(ptr+self.cfg('ent_status'),2))[0]
        hostil=0x800<=id_<0x2800 and status==0
        rotacao=struct.unpack('<f',self.read(ptr+self.cfg('ent_rot'),4))[0]
        heading=math.degrees(rotacao)%360 if math.isfinite(rotacao) and abs(rotacao)<100000 else None
        # 0x47d433 le int16 +0x474 para identificar a especie do alvo.
        template=struct.unpack('<h',self.read(ptr+self.cfg('ent_template'),2))[0] if hostil else None
        if template is not None and not 0<template<4096:template=None
        return dict(ref=ptr,id=id_,name=nome,template_id=template,position=pos[:2],height=pos[2],heading=heading,hp=hp,hp_max=hpmax,mp=mp,mp_max=mpmax,hostile=hostil)
    def cena_validada(self):
        cena=self.u32(self.base+self.layout['active_scene_rva'])
        if not cena or self.u32(cena)!=self.base+self.layout['scene_vtable_rva']:
            raise RuntimeError('Cena indisponivel para leitura')
        return cena
    def estados_controle(self):
        # 0x4f2125..4f21e3: consulta efeitos 73/219/235 antes da skill.
        contexto=self.u32(self.base+self.cfg('context_rva'));raiz=contexto+0x7fea0
        ids=set()
        for offset in (0xd4,0x11b8,0x1230):
            ids.update(v for v in struct.unpack('<20h',self.read(raiz+offset,40)) if 0<v<12000)
        cache=getattr(self,'_efeitos_cache',{})
        ativos={73:0,219:0,235:0};causas=[]
        for skill in ids:
            if skill not in cache:
                # 0x428830: quatro tipos e quatro magnitudes, stride 0x2d0.
                raw=self.read(self.base+self.cfg('effect_table_rva')+skill*0x2d0,32)
                cache[skill]=struct.unpack('<8i',raw)
            valores=cache[skill];relevante=False
            for tipo,valor in zip(valores[:4],valores[4:]):
                if tipo in ativos and valor>0:ativos[tipo]=max(ativos[tipo],valor);relevante=True
            if relevante:causas.append(skill)
        self._efeitos_cache=cache
        cena=self.cena_validada();player=self.u32(cena+0x104)
        skill,tick=self.u32(cena+0xdb1a8),self.u32(cena+0xdb1bc)
        barra=self.u32(cena+0x4170);item=self.u32(barra+0x1f4) if barra else 0
        normal=struct.unpack('<h',self.read(item+0x538,2))[0] if item else None
        cd=None
        if normal and 0<normal<12000:
            grupo=((normal-1)%960)//16
            if grupo<=42:
                valor=struct.unpack('<f',self.read(contexto+0x8bda0+grupo*4,4))[0]
                if math.isfinite(valor):cd=valor
        return dict(stunned=bool(ativos[73]),paralyzed=bool(ativos[219]),frozen=bool(ativos[235]),effects=ativos,skill_ids=sorted(causas),active_skill_ids=sorted(ids),animation=self.read(player+0x1e0,1)[0],casting=bool(tick and 0<skill<12000),casting_skill=skill if 0<skill<12000 else None,casting_token=tick,normal_skill=normal,normal_cooldown=cd,normal_ready=(cd==0) if cd is not None else None)

    def caca_original_ativa(self):
        cena=self.cena_validada();assistente=self.u32(cena+0xeadf4)
        return bool(assistente and self.u32(assistente+0x1f4))
    def recargas_atalhos(self):
        from huntingaitan.leitura.recargas_barra import decodificar,atalhos_slots
        from huntingaitan.entrada.layout_teclado import caractere_do_vk
        contexto=self.u32(self.base+self.cfg('context_rva'))
        gestor=self.u32(self.base+self.cfg('bar_manager_rva'))
        modo=self.u32(gestor+0x614)
        endereco=contexto+0x8129c
        if modo==1:
            nome=self.read(contexto+0x7fea4,128).split(b'\0')[0]
            inicio,fim=struct.unpack('<2I',self.read(gestor+0x620,8))
            if not nome or fim<inicio or (fim-inicio)%0x120 or (fim-inicio)//0x120>256:
                raise RuntimeError('Perfil da barra indisponivel')
            endereco=None
            for indice in range((fim-inicio)//0x120):
                registro=inicio+indice*0x120
                if self.read(registro,128).split(b'\0')[0]==nome:
                    endereco=registro+128;break
            if endereco is None:raise RuntimeError('Barra do personagem nao encontrada')
        slots=struct.unpack('<40I',self.read(endereco,160))
        try:
            hotkeys=self.read(gestor+0x430,468)
            from huntingaitan.entrada.layout_teclado import layout_da_janela
            try:layout=layout_da_janela(self.u,self.hwnd)
            except Exception:layout=None
            chave=(gestor,hotkeys,layout)
            cache=getattr(self,'_mapa_atalhos_cache',None)
            if cache is None or cache[0]!=chave:
                mapa=atalhos_slots(hotkeys,lambda vk:caractere_do_vk(self.u,self.hwnd,vk))
                self._mapa_atalhos_cache=(chave,mapa)
            else:mapa=cache[1]
        except (RuntimeError,KeyError):mapa={i:str(i+1) for i in range(8)}
        self.tipos_atalhos={mapa[i]:raw&15 for i,raw in enumerate(slots) if i in mapa}
        recargas=struct.unpack('<43f',self.read(contexto+0x8bda0,172))
        return decodificar(slots,recargas,mapa)
    def recargas_grupos(self):
        # Progresso de recarga por grupo (43 floats; 0 = pronta), valido para qualquer skill da barra.
        contexto=self.u32(self.base+self.cfg('context_rva'))
        return list(struct.unpack('<43f',self.read(contexto+0x8bda0,172)))
    def camera_regional(self):
        # Camera usada no setor de selecao em 0x50a021 e 0x50a0ef.
        contexto=self.u32(self.base+self.cfg('context_rva'))
        cam=self.u32(contexto+0x8d2a8)
        yaw=struct.unpack('<f',self.read(cam+8,4))[0]
        pos=struct.unpack('<3f',self.read(cam+0x28,12))
        if not all(math.isfinite(v) and abs(v)<100000 for v in (*pos,yaw)):
            raise RuntimeError('Camera fora dos limites validados')
        return dict(yaw=math.degrees(yaw)%360,position=(pos[0],pos[2]))

    def listar_mobs(self,centro,raio,player):
        # 0x50a1e4: scene+94 -> manager+18; slots contiguos de 0x39bc.
        cena=self.u32(self.base+self.layout['active_scene_rva'])
        if not cena or self.u32(cena)!=self.base+self.layout['scene_vtable_rva']:
            raise RuntimeError('Cena indisponivel para listar entidades')
        gerente=self.u32(cena+self.layout['entity_manager_offset'])
        pool=self.u32(gerente+self.layout['entity_array_offset'])
        quantidade=self.u32(self.base+self.layout['entity_count_rva'])
        passo=self.layout['entity_stride']
        if not 1<=quantidade<=1024 or passo!=0x39bc or not 0x10000<=pool<=0xffff0000-quantidade*passo:
            raise RuntimeError('Lista de entidades fora dos limites validados')
        encontrados=[];vistos=set();tam_cab=max(0x40,self.cfg('ent_pos')+12,self.cfg('ent_id')+4)
        for i in range(quantidade):
            ptr=pool+i*passo
            try:
                cab=self.read(ptr,tam_cab);id_=struct.unpack_from('<I',cab,self.cfg('ent_id'))[0]
                if not 0x800<=id_<0x2800 or id_ in vistos:continue
                pos=struct.unpack_from('<3f',cab,self.cfg('ent_pos'))
                if not all(math.isfinite(v) for v in pos) or math.dist(pos[:2],centro)>raio or abs(pos[2]-player['height'])>5:continue
                mob=self.entidade(ptr)
                if not mob or mob['id']!=id_ or not mob['hostile'] or mob['hp']<=0:continue
                # Duas exclusoes diretas da validacao original 0x5e2480.
                if struct.unpack('<h',self.read(ptr+0x1dc,2))[0]<0:continue
                if self.read(ptr+0x450,1)[0] and not self.u32(self.base+self.cfg('mob_flag_rva')):continue
                mob['slot']=i;encontrados.append(mob);vistos.add(id_)
            except RuntimeError:continue
        if self.u32(self.base+self.layout['active_scene_rva'])!=cena or self.u32(gerente+self.layout['entity_array_offset'])!=pool:
            raise RuntimeError('Mapa mudou durante a leitura das entidades')
        return sorted(encontrados,key=lambda m:math.dist(m['position'],player['position']))

    def jogadores_proximos(self,player,raio=60.):
        """Outros personagens (IDs 1..0x7ff; mobs e NPCs usam 0x800+, pets 0x2800+)."""
        cena=self.u32(self.base+self.layout['active_scene_rva'])
        if not cena or self.u32(cena)!=self.base+self.layout['scene_vtable_rva']:
            raise RuntimeError('Cena indisponivel para listar entidades')
        pool=self.u32(self.u32(cena+self.layout['entity_manager_offset'])+self.layout['entity_array_offset'])
        quantidade=self.u32(self.base+self.layout['entity_count_rva']);passo=self.layout['entity_stride']
        if not 1<=quantidade<=1024 or passo!=0x39bc or not 0x10000<=pool<=0xffff0000-quantidade*passo:
            raise RuntimeError('Lista de entidades fora dos limites validados')
        tam=max(0x40,self.cfg('ent_pos')+12,self.cfg('ent_id')+4);achados=[];vistos=set()
        for i in range(quantidade):
            ptr=pool+i*passo
            try:
                cab=self.read(ptr,tam);id_=struct.unpack_from('<I',cab,self.cfg('ent_id'))[0]
                if not 1<=id_<0x800 or id_==player['id'] or id_ in vistos:continue
                pos=struct.unpack_from('<3f',cab,self.cfg('ent_pos'))
                if not all(math.isfinite(v) for v in pos) or abs(pos[2]-player['height'])>10:continue
                if math.dist(pos[:2],player['position'])>raio:continue
                e=self.entidade(ptr)
                if not e or e['id']!=id_ or e.get('hp',1)<=0:continue
                vistos.add(id_);achados.append(dict(id=id_,name=e.get('name'),position=tuple(pos[:2])))
            except RuntimeError:continue
        return achados

    def snapshot(self):
        # 0x44c774 ativa a cena neste global. O cache context+0x8d2b0
        # e zerado em 0x44c791 e nao deve ser usado como cena ativa.
        scene=self.u32(self.base+self.layout['active_scene_rva'])
        diagnostico=f"PID {getattr(self,'pid','?')}; SHA-256 {getattr(self,'sha256','?')}; global {self.base+self.layout['active_scene_rva']:#x}"
        if not scene:raise RuntimeError('Cena do jogo ainda nao carregada. Entre no mapa e tente Ler dados novamente. '+diagnostico)
        vtable=self.u32(scene)
        login=self.layout.get('login_scene_vtable_rva')
        if login is not None and vtable==self.base+login:
            raise RuntimeError('Cliente selecionado esta na tela de login. Entre com o personagem e atualize a lista. '+diagnostico)
        if vtable!=self.base+self.layout['scene_vtable_rva']:raise RuntimeError(f'Cena ativa nao corresponde ao layout validado. Entre no mapa com o personagem. {diagnostico}; cena {scene:#x}; vtable {vtable:#x}')
        player=self.entidade(self.u32(scene+self.layout['player_offset']))
        if not player:raise RuntimeError('Personagem ainda nao carregado.')
        try:target=self.entidade(self.u32(scene+self.layout['target_offset']))
        except RuntimeError:target=None
        return dict(source='native',player=player,target=target)

if __name__=='__main__':
    d=DadosInternos()
    try:print(json.dumps(d.snapshot(),ensure_ascii=False))
    finally:d.close()
