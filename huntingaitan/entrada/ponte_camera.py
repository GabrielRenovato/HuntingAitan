"""Prova local de ponte x86: camera na thread da janela, com destino e versao fixados.
Nao habilitada pelo painel. Nao modifica o executavel em disco.
"""
import ctypes,struct,secrets,math,threading
from ctypes import wintypes as w

class MovimentoDesatualizado(ValueError):
    """O personagem mudou desde o plano; exige nova leitura, sem ampliar alcance."""

class OperacaoPonteRecusada(RuntimeError):
    """Callback respondeu e concluiu a sequência, mas recusou a operação."""

from huntingaitan.leitura.contrato_cliente import RVAS,HASH_MULTI,rvas as rvas_cliente
HASHES=set(RVAS)
CTE_CANCELAR_RVAS={h:r['cte_cancelar'] for h,r in RVAS.items() if r['cte_cancelar']}

def validar_angulos(yaw,pitch):
    if not all(math.isfinite(x) and abs(x)<=.15 for x in (yaw,pitch)):raise ValueError('Incremento de camera deve ser finito e de ate 0.15 radianos')


def montar(d,c,b,cte_cancelar_rva=None,rvas=None):
    from keystone import Ks,KS_ARCH_X86,KS_MODE_32
    ks=Ks(KS_ARCH_X86,KS_MODE_32)
    r=rvas or RVAS[HASH_MULTI]
    if cte_cancelar_rva is None:cte_cancelar_rva=r['cte_cancelar']
    getlong=b+0x30b550;setlong=b+0x30b554;getmod=b+0x30b2c8;getproc=b+0x30b2a4;thread=b+0x30b3c0
    callback=f'''
    push ebp
    mov ebp,esp
    mov eax, dword ptr [{d+8}]
    cmp dword ptr [ebp+12],eax
    jne encaminhar
    mov eax,dword ptr [{d+12}]
    cmp dword ptr [ebp+16],eax
    jne encaminhar
    pushfd
    pushad
    sub esp,544
    lea edi,[esp+15]
    and edi,0xfffffff0
    fxsave [edi]
    mov esi,{d}
    mov eax,dword ptr [ebp+20]
    cmp eax,dword ptr [esi+16]
    jne rejeitar
    mov dword ptr [esi+28],100
    call dword ptr [{thread}]
    mov dword ptr [esi+52],eax
    cmp eax,dword ptr [esi+48]
    jne rejeitar
    push -4
    push dword ptr [esi+56]
    call dword ptr [{getlong}]
    cmp eax,{c}
    jne rejeitar
    mov eax,dword ptr [esi+24]
    cmp eax,1
    je sucesso
    cmp eax,3
    je remover
    mov eax,dword ptr [{b+r['cena_ativa']}]
    cmp eax,dword ptr [esi+32]
    jne rejeitar
    mov ecx,eax
    mov eax,dword ptr [esi+24]
    cmp eax,4
    je selecionar
    cmp eax,5
    je habilidade
    cmp eax,6
    je movimento
    cmp eax,7
    je focar
    cmp eax,8
    je interagir
    cmp eax,9
    je dialogo_liola
    cmp eax,10
    je cancelar_cte
    cmp eax,11
    je dialogo_liola
    cmp eax,12
    je dialogo_liola
    cmp eax,13
    je interface_nativa
    cmp eax,14
    je reviver_nativo
    cmp eax,15
    je dialogo_liola
    cmp eax,16
    je interface_nativa
    cmp eax,17
    je dialogo_liola
    cmp eax,2
    jne rejeitar
    mov ecx,dword ptr [{b+r['contexto']}]
    test ecx,ecx
    jz rejeitar
    mov ecx,dword ptr [ecx+0x8d2a8]
    cmp ecx,dword ptr [esi+36]
    jne rejeitar
    test ecx,ecx
    jz rejeitar
    movss xmm1,dword ptr [esi+40]
    movss xmm2,dword ptr [esi+44]
    mov eax,{b+r['camera']}
    call eax
    jmp sucesso
    selecionar:
    push 0
    mov eax,{b+r['selecionar']}
    call eax
    mov dword ptr [esi+76],eax
    jmp sucesso
    habilidade:
    mov eax,dword ptr [esi+72]
    cmp eax,1
    jb rejeitar
    cmp eax,11999
    ja rejeitar
    push eax
    mov eax,{b+r['habilidade']}
    call eax
    mov dword ptr [esi+76],eax
    jmp sucesso
    focar:
    mov edx,dword ptr [esi+72]
    cmp edx,0x10000
    jb rejeitar
    mov eax,dword ptr [edx+4]
    cmp eax,dword ptr [esi+80]
    jne rejeitar
    cmp eax,0x800
    jb rejeitar
    cmp eax,0x2800
    jae rejeitar
    cmp dword ptr [edx+0x498],0
    jle rejeitar
    cmp word ptr [edx+0x134],0
    jne rejeitar
    push edx
    mov eax,{b+r['focar']}
    call eax
    mov ecx,dword ptr [esi+32]
    mov edx,dword ptr [esi+72]
    xor eax,eax
    cmp dword ptr [ecx+0x90],edx
    sete al
    mov dword ptr [esi+76],eax
    jmp sucesso
    interagir:
    mov edx,dword ptr [esi+72]
    cmp edx,0x10000
    jb rejeitar
    mov eax,dword ptr [edx+4]
    cmp eax,dword ptr [esi+80]
    jne rejeitar
    mov eax,dword ptr [esi+84]
    mov dword ptr [ecx+eax],edx
    push dword ptr [esi+40]
    push 1
    push 0x203
    push dword ptr [esi+56]
    push dword ptr [esi]
    call dword ptr [esi+60]
    jmp sucesso
    reviver_nativo:
    mov eax,{c+0xc00}
    call eax
    test eax,eax
    jz rejeitar
    mov dword ptr [esi+76],eax
    jmp sucesso
    interface_nativa:
    mov eax,{c+0x800}
    call eax
    test eax,eax
    jz rejeitar
    mov dword ptr [esi+76],eax
    jmp sucesso
    dialogo_liola:
    mov edx,dword ptr [esi+72]
    cmp edx,0x10000
    jb rejeitar
    mov eax,dword ptr [edx+4]
    cmp eax,dword ptr [esi+80]
    jne rejeitar
    mov eax,dword ptr [esi+84]
    mov dword ptr [ecx+eax],edx
    push edx
    mov eax,{b+r['focar']}
    call eax
    mov ecx,dword ptr [esi+32]
    push 1
    mov eax,{b+r['acao_cena']}
    call eax
    mov dword ptr [esi+76],eax
    jmp sucesso
    cancelar_cte:
    {'jmp rejeitar' if not cte_cancelar_rva else 'nop'}
    mov ebx,dword ptr [ecx+0xe84c4]
    test ebx,ebx
    jz rejeitar
    cmp dword ptr [ebx+4],ecx
    jne rejeitar
    mov edx,dword ptr [esi+72]
    cmp edx,2
    ja rejeitar
    cmp dword ptr [ebx+edx*4+0xa4],0x6171
    jne rejeitar
    mov eax,dword ptr [ebx+edx*4+8]
    cmp eax,dword ptr [esi+80]
    jne rejeitar
    test eax,eax
    jz rejeitar
    cmp byte ptr [eax+0x29],1
    jne rejeitar
    mov eax,0x467a
    cmp edx,0
    je cte_botao
    mov eax,0x47aa
    cmp edx,1
    je cte_botao
    mov eax,0x48f6
    cte_botao:
    push edx
    push eax
    mov ecx,ebx
    mov eax,{b+cte_cancelar_rva}
    call eax
    mov dword ptr [esi+76],eax
    jmp sucesso
    movimento:
    mov ebx,dword ptr [ecx+0xeadf4]
    test ebx,ebx
    jz rejeitar
    cmp dword ptr [ebx],{b+r['vt_movimento']}
    jne rejeitar
    cmp dword ptr [ebx+0x1f4],0
    jne rejeitar
    push dword ptr [ebx+0x274]
    push dword ptr [ebx+0x278]
    mov eax,dword ptr [esi+40]
    mov dword ptr [ebx+0x274],eax
    mov eax,dword ptr [esi+44]
    mov dword ptr [ebx+0x278],eax
    call dword ptr [{b+0x30b298}]
    push eax
    mov ecx,ebx
    mov eax,{b+r['movimento']}
    call eax
    pop dword ptr [ebx+0x278]
    pop dword ptr [ebx+0x274]
    jmp sucesso
    remover:
    push dword ptr [esi]
    push -4
    push dword ptr [esi+56]
    call dword ptr [{setlong}]
    test eax,eax
    jz rejeitar
    mov dword ptr [esi+64],0
    sucesso:
    mov dword ptr [esi+28],1
    inc dword ptr [esi+68]
    jmp concluir
    rejeitar:
    mov dword ptr [esi+28],-1
    concluir:
    mov eax,dword ptr [esi+16]
    mov dword ptr [esi+20],eax
    fxrstor [edi]
    add esp,544
    popad
    popfd
    mov esp,ebp
    pop ebp
    mov eax,1
    ret 16
    encaminhar:
    push dword ptr [ebp+20]
    push dword ptr [ebp+16]
    push dword ptr [ebp+12]
    push dword ptr [ebp+8]
    push dword ptr [{d}]
    call dword ptr [{d+60}]
    mov esp,ebp
    pop ebp
    ret 16
    '''
    cb=bytes(ks.asm(callback,c)[0]);inicio=c+0x400
    bootstrap=f'''
    push ebp
    mov ebp,esp
    push esi
    mov esi,{d}
    push {d+0x100}
    call dword ptr [{getmod}]
    test eax,eax
    jz falha
    push {d+0x120}
    push eax
    call dword ptr [{getproc}]
    test eax,eax
    jz falha
    mov dword ptr [esi+60],eax
    push -4
    push dword ptr [esi+56]
    call dword ptr [{getlong}]
    test eax,eax
    jz falha
    mov dword ptr [esi],eax
    push {c}
    push -4
    push dword ptr [esi+56]
    call dword ptr [{setlong}]
    test eax,eax
    jz falha
    mov dword ptr [esi+64],1
    mov eax,1
    jmp fim
    falha:
    xor eax,eax
    fim:
    pop esi
    mov esp,ebp
    pop ebp
    ret 4
    '''
    boot=bytes(ks.asm(bootstrap,inicio)[0])
    if len(cb)>0x400 or len(boot)>0x400:raise RuntimeError('Ponte excedeu limite')
    from huntingaitan.entrada.ponte_interface import montar_interface
    extensao=montar_interface(d,c,b,r)
    if len(extensao)>0x400:raise RuntimeError('Interface excedeu limite da ponte')
    from huntingaitan.entrada.ponte_reviver import montar_reviver
    reviver=montar_reviver(d,c,b,r)
    if len(reviver)>0x400:raise RuntimeError('Ressurreição excedeu limite da ponte')
    return cb+b'\xcc'*(0x400-len(cb))+boot+b'\xcc'*(0x400-len(boot))+extensao+b'\xcc'*(0x400-len(extensao))+reviver


class PonteCamera:
    def __init__(self,dados):
        self.dados=dados;self.hwnd=dados.hwnd;self.pid=dados.pid;self.h=None;self.codigo=0;self.d=0;self.instalada=False;self.incerta=False;self.seq=0;self.lock=threading.Lock();self.mutex=None
        rvas_cliente(dados.sha256)
        if not 0x10000<=dados.base<0xf0000000:raise RuntimeError('Base do modulo fora do intervalo x86 validado')
        # RVAs estaveis no hash validado; a assinatura inicial nao contem relocacoes.
        if dados.read(dados.base+self.rvas['camera'],6)!=bytes.fromhex('558bec83ec1c'):raise RuntimeError('Rotina de camera diferente')
        self.k=ctypes.WinDLL('kernel32',use_last_error=True);self.u=ctypes.WinDLL('user32',use_last_error=True)
        k=self.k;u=self.u
        k.OpenProcess.argtypes=[w.DWORD,w.BOOL,w.DWORD];k.OpenProcess.restype=w.HANDLE
        k.VirtualAllocEx.argtypes=[w.HANDLE,ctypes.c_void_p,ctypes.c_size_t,w.DWORD,w.DWORD];k.VirtualAllocEx.restype=ctypes.c_void_p
        k.WriteProcessMemory.argtypes=[w.HANDLE,ctypes.c_void_p,ctypes.c_void_p,ctypes.c_size_t,ctypes.POINTER(ctypes.c_size_t)];k.WriteProcessMemory.restype=w.BOOL
        k.VirtualProtectEx.argtypes=[w.HANDLE,ctypes.c_void_p,ctypes.c_size_t,w.DWORD,ctypes.POINTER(w.DWORD)]
        k.VirtualFreeEx.argtypes=[w.HANDLE,ctypes.c_void_p,ctypes.c_size_t,w.DWORD]
        k.FlushInstructionCache.argtypes=[w.HANDLE,ctypes.c_void_p,ctypes.c_size_t]
        k.CreateRemoteThread.argtypes=[w.HANDLE,ctypes.c_void_p,ctypes.c_size_t,ctypes.c_void_p,ctypes.c_void_p,w.DWORD,ctypes.POINTER(w.DWORD)];k.CreateRemoteThread.restype=w.HANDLE
        k.WaitForSingleObject.argtypes=[w.HANDLE,w.DWORD];k.GetExitCodeThread.argtypes=[w.HANDLE,ctypes.POINTER(w.DWORD)];k.CloseHandle.argtypes=[w.HANDLE]
        k.GetExitCodeProcess.argtypes=[w.HANDLE,ctypes.POINTER(w.DWORD)];k.GetExitCodeProcess.restype=w.BOOL
        k.CreateMutexW.argtypes=[ctypes.c_void_p,w.BOOL,w.LPCWSTR];k.CreateMutexW.restype=w.HANDLE;k.ReleaseMutex.argtypes=[w.HANDLE]
        u.GetWindowThreadProcessId.argtypes=[w.HWND,ctypes.POINTER(w.DWORD)];u.GetWindowThreadProcessId.restype=w.DWORD
        u.GetWindowLongA.argtypes=[w.HWND,ctypes.c_int];u.GetWindowLongA.restype=w.LONG
        u.RegisterWindowMessageW.argtypes=[w.LPCWSTR];u.RegisterWindowMessageW.restype=w.UINT
        u.SendMessageTimeoutW.argtypes=[w.HWND,w.UINT,w.WPARAM,w.LPARAM,w.UINT,w.UINT,ctypes.POINTER(ctypes.c_size_t)];u.SendMessageTimeoutW.restype=w.LPARAM
        self.mutex=k.CreateMutexW(None,False,'Local\\HuntingAitan.PonteCamera.'+str(self.pid))
        if not self.mutex or k.WaitForSingleObject(self.mutex,0) not in (0,0x80):
            if self.mutex:k.CloseHandle(self.mutex);self.mutex=None
            raise RuntimeError('Ja existe uma ponte para esse cliente')
        try:
            pid=w.DWORD();self.thread=u.GetWindowThreadProcessId(self.hwnd,ctypes.byref(pid))
            if pid.value!=self.pid:raise RuntimeError('Janela mudou')
            self.original=0  # GWL_WNDPROC e consultado dentro do processo alvo pelo bootstrap.
            self.msg=u.RegisterWindowMessageW('HuntingAitan.PonteCamera.'+secrets.token_hex(16));self.token=secrets.randbits(30)|1
            self.h=k.OpenProcess(0x43a,False,self.pid)
            if not self.h:raise RuntimeError('Acesso da ponte negado')
            self.d=self._alocar_pagina('dados')
            self.codigo=self._alocar_pagina('código')
            raw=bytearray(4096)
            for off,val in ((4,self.original),(8,self.msg),(12,self.token),(48,self.thread),(56,self.hwnd),(84,dados.cfg('hover_entity_offset'))):struct.pack_into('<I',raw,off,val)
            for off,valor in ((0x100,b'user32.dll\0'),(0x120,b'CallWindowProcA\0')):raw[off:off+len(valor)]=valor
            self.escrever(self.d,raw);code=montar(self.d,self.codigo,dados.base,self.rvas['cte_cancelar'],self.rvas);self.escrever(self.codigo,code);old=w.DWORD()
            if not k.VirtualProtectEx(self.h,self.codigo,4096,0x20,ctypes.byref(old)):raise RuntimeError('Protecao de codigo falhou')
            k.FlushInstructionCache(self.h,self.codigo,len(code));tid=w.DWORD();t=k.CreateRemoteThread(self.h,None,0,self.codigo+0x400,None,0,ctypes.byref(tid))
            if not t:
                erro=ctypes.get_last_error()
                if erro==8:
                    raise RuntimeError('Memoria insuficiente para iniciar a ponte (Windows 8). Feche e reabra o cliente do Aika deste personagem antes de tentar novamente.')
                raise RuntimeError(f'Instalacao da ponte nao iniciou (Windows {erro}: {ctypes.FormatError(erro).strip()})')
            try:
                if k.WaitForSingleObject(t,3000)!=0:self.incerta=True;raise RuntimeError('Instalacao sem confirmacao; nao reutilizar ponte')
                status=w.DWORD();k.GetExitCodeThread(t,ctypes.byref(status))
                if status.value!=1:raise RuntimeError('Instalacao recusada')
            finally:k.CloseHandle(t)
            self.instalada=True;self.original=dados.u32(self.d);self.pedir(1)
        except Exception:
            self.close();raise

    def _alocar_pagina(self,etapa):
        ptr=self.k.VirtualAllocEx(self.h,None,4096,0x3000,4)
        if ptr:return ptr
        # Outra chamada Win32 pode apagar o erro da alocação que falhou.
        # Não tenta instalar nem escolhe outra conta depois dessa falha.
        erro=ctypes.get_last_error();saida=w.DWORD()
        if self.k.GetExitCodeProcess(self.h,ctypes.byref(saida)) and saida.value!=259:
            motivo='O cliente foi encerrado durante a instalação; abra o jogo e selecione o personagem novamente.'
        elif erro==5:
            motivo='Acesso negado; abra o Hunting como administrador, no mesmo nível do jogo.'
        elif erro in (8,14):
            motivo='O Windows não conseguiu reservar memória dentro deste cliente. Feche e reabra somente o Aika deste personagem; RAM livre no PC não garante espaço no processo de 32 bits.'
        elif erro==1455:
            motivo='O limite de memória comprometida do Windows foi atingido; confira a memória virtual do sistema.'
        else:
            motivo='Atualize a lista e confira se o cliente selecionado continua aberto.'
        raise RuntimeError(f'Alocação da ponte falhou ({etapa}, PID {self.pid}, Windows {erro}: {ctypes.FormatError(erro).strip()}). {motivo}')

    def escrever(self,a,raw):
        n=ctypes.c_size_t();buf=ctypes.create_string_buffer(bytes(raw))
        if not self.k.WriteProcessMemory(self.h,a,buf,len(raw),ctypes.byref(n)) or n.value!=len(raw):raise RuntimeError('Escrita da ponte falhou')

    def pedir(self,op,yaw=0.,pitch=0.,parametro=0,alvo_id=0,lparam=0):
        if op not in (1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17):raise ValueError('Operacao nao permitida')
        if op==6:
            if not all(math.isfinite(x) and 0<=x<=9999 for x in (yaw,pitch)):raise ValueError('Destino fora do mapa')
            if math.dist(self.dados.snapshot()['player']['position'],(yaw,pitch))>12:raise MovimentoDesatualizado('Movimento interno limitado a trechos de 12 unidades')
        else:validar_angulos(yaw,pitch)
        if op==5 and (not isinstance(parametro,int) or not 1<=parametro<=11999):raise ValueError('Skill invalida')
        interface=None
        morte=None
        if op==14:
            from huntingaitan.leitura.modal_morte import localizar_morte
            morte=localizar_morte(self.dados)
            if not morte or morte['painel']!=alvo_id:raise ValueError('Modal de morte não confirmado')
            assinatura=bytes.fromhex('558bec83ec14')
            if self.dados.read(self.dados.base+self.rvas['reviver'],len(assinatura))!=assinatura:
                raise RuntimeError('Rotina de ressurreição difere do binário validado')
        if op in (13,16):
            from huntingaitan.leitura.paineis_nativos import CONTROLES,ASSINATURAS,controle_visivel
            if parametro not in CONTROLES:raise ValueError('Controle nativo não permitido')
            if op==16 and parametro not in (0x3c19,0x3c04,0x45a9):raise ValueError('Controle não permitido para a Mina Elite')
            interface=controle_visivel(self.dados,parametro,4) if op==16 else controle_visivel(self.dados,parametro)
            if not interface or interface['painel']!=alvo_id:raise ValueError('Painel nativo mudou antes do comando')
            rotina=CONTROLES[parametro][3];rva=self.rvas[rotina];assinatura=bytes.fromhex(ASSINATURAS[rotina])
            if self.dados.read(self.dados.base+rva,len(assinatura))!=assinatura:raise RuntimeError('Rotina de interface diferente do binário validado')
            if parametro in (0x3c04,0x45a9) and lparam not in (1,2):raise ValueError('Dificuldade da entrada não confirmada')
            if op==16 and lparam!=2:raise ValueError('A Mina exige Elite confirmado')
        if op==7:
            alvo=self.dados.entidade(parametro);player=self.dados.snapshot()['player']
            if not alvo or alvo['id']!=alvo_id or not alvo['hostile'] or alvo['hp']<=0:raise ValueError('Alvo deixou de ser o hostil esperado')
            if math.dist(alvo['position'],player['position'])>50 or abs(alvo['height']-player['height'])>5:raise ValueError('Alvo fora do alcance validado')
        if op in (8,9,11,12,15,17):
            if not 0x10000<=parametro<=0xffff0000:raise ValueError('Referencia invalida para interacao')
            id_=self.dados.u32(parametro+self.dados.cfg('ent_id'))
            if id_!=alvo_id:raise ValueError('ID do altar nao confere')
            pos=struct.unpack('<3f',self.dados.read(parametro+self.dados.cfg('ent_pos'),12))
            from huntingaitan.leitura.npc_liola import conferir_liola
            from huntingaitan.leitura.npc_luis import conferir_luis
            if op==17:
                from huntingaitan.leitura.npc_mina import conferir_npc_mina
                liola=conferir_npc_mina(self.dados,parametro)
            elif op==15:
                from huntingaitan.rotas.interacao_portal_mina import conferir_portal
                liola=conferir_portal(self.dados,parametro)
            elif op==12:
                from huntingaitan.rotas.interacao_altar import conferir_altar
                liola=conferir_altar(self.dados,parametro)
            else:liola=conferir_luis(self.dados,parametro) if op==11 else conferir_liola(self.dados,parametro)
            if liola:
                player=self.dados.snapshot()['player']
                if player['hp']<=0 or math.dist(player['position'],liola['posicao'])>7:
                    raise ValueError('Liola fora do alcance de interação')
            else:
                if op in (9,11,12,15,17):raise ValueError('NPC não corresponde à operação de diálogo solicitada')
                from huntingaitan.rotas.entrada_jardim import PORTAL
                if not all(math.isfinite(v) for v in pos) or math.dist(pos[:2],PORTAL)>6:raise ValueError('Altar fora do alcance do portal')
        with self.lock:
            if self.incerta or not self.instalada:raise RuntimeError('Ponte indisponivel')
            pid=w.DWORD();thread=self.u.GetWindowThreadProcessId(self.hwnd,ctypes.byref(pid))
            if pid.value!=self.pid or thread!=self.thread:raise RuntimeError('Janela do cliente foi substituida')
            self.seq+=1;scene=camera=0
            # Probe/remocao sao tratados antes de acessar a cena no callback.
            # Um teleporte pode destruir a cena; isso nao pode impedir restaurar
            # a WndProc e liberar a ponte que continua instalada na janela.
            if op not in (1,3):
                scene=self.dados.cena_validada();contexto=self.dados.u32(self.dados.base+self.dados.cfg('context_rva'));camera=self.dados.u32(contexto+0x8d2a8)
                if not camera:raise RuntimeError('Camera indisponivel')
            if op==8:self.escrever(self.d+16,struct.pack('<8I',self.seq,0,op,0,scene,camera,lparam&0xFFFFFFFF,0))
            else:self.escrever(self.d+16,struct.pack('<6I2f',self.seq,0,op,0,scene,camera,yaw,pitch))
            resultado=ctypes.c_size_t()
            self.escrever(self.d+72,struct.pack('<II',parametro,0))
            self.escrever(self.d+80,struct.pack('<I',alvo_id))
            if interface:self.escrever(self.d+88,struct.pack('<II',interface['botao'],lparam))
            if morte:self.escrever(self.d+88,struct.pack('<I',morte['player']))
            ok=self.u.SendMessageTimeoutW(self.hwnd,self.msg,self.token,self.seq,3,1500,ctypes.byref(resultado))
            if not ok:self.incerta=True;raise RuntimeError('Thread do jogo nao confirmou; ponte suspensa')
            seq,concluido,op_,status=struct.unpack('<4I',self.dados.read(self.d+16,16))
            if seq==self.seq and concluido==self.seq and op_==op and status==0xffffffff:
                raise OperacaoPonteRecusada('Operacao rejeitada pela ponte: '+str(status))
            if concluido!=self.seq or status!=1:raise RuntimeError('Operacao rejeitada pela ponte: '+str(status))
            if op==3:self.instalada=False
            return dict(seq=seq,thread=self.dados.u32(self.d+52),status=status,resultado=self.dados.u32(self.d+76))

    @property
    def rvas(self):
        from huntingaitan.leitura.contrato_cliente import rvas_de
        return rvas_de(self.dados)
    def girar(self,yaw,pitch=0.):return self.pedir(2,yaw,pitch)
    def selecionar(self):return self.pedir(4)
    def cancelar_cte(self):
        from huntingaitan.leitura.modal_cte import localizar_cte
        modal=localizar_cte(self.dados)
        if modal is None:return False
        rva=self.rvas['cte_cancelar']
        if not rva:
            raise RuntimeError('Cancelamento CTE ainda não mapeado para esta versão do cliente.')
        raw=self.dados.read(self.dados.base+rva,0x32)
        if raw[:6]!=bytes.fromhex('55 8b ec 83 ec 48') or any(raw[offset:offset+5]!=bytes([0x3d])+struct.pack('<I',botao) for offset,botao in ((0x1f,0x467a),(0x26,0x47aa),(0x2d,0x48f6))):
            raise RuntimeError('Rotina Cancelar CTE difere do binário validado.')
        resposta=self.pedir(10,parametro=modal['indice'],alvo_id=modal['painel'])
        if not resposta.get('resultado') or localizar_cte(self.dados) is not None:
            raise RuntimeError('Cancelamento nativo do CTE não confirmado; comandos suspensos.')
        return True
    def usar(self,skill_id):return self.pedir(5,parametro=skill_id)
    def mover(self,x,y):return self.pedir(6,x,y)
    def focar(self,alvo):return self.pedir(7,parametro=alvo['ref'],alvo_id=alvo['id'])
    def interagir_liola(self,npc):
        from huntingaitan.leitura.npc_liola import conferir_liola
        if conferir_liola(self.dados,npc['ref'])!=npc:raise ValueError('Identidade da Liola mudou antes da interação')
        if self.dados.read(self.dados.base+self.rvas['acao_cena'],8)!=bytes.fromhex('558bec83ec28833d'):
            raise RuntimeError('Assinatura da rotina de ação da cena mudou')
        return self.pedir(9,parametro=npc['ref'],alvo_id=npc['id'])

    def interagir_luis(self,npc):
        from huntingaitan.leitura.npc_luis import conferir_luis
        if conferir_luis(self.dados,npc['ref'])!=npc:raise ValueError('Identidade do Luis Mandez mudou antes da interação')
        if self.dados.read(self.dados.base+self.rvas['acao_cena'],8)!=bytes.fromhex('558bec83ec28833d'):
            raise RuntimeError('Assinatura da rotina de ação da cena mudou')
        return self.pedir(11,parametro=npc['ref'],alvo_id=npc['id'])

    def interagir(self,altar,lparam):return self.pedir(8,parametro=altar['ref'],alvo_id=altar['id'],lparam=lparam)

    def interagir_altar(self,altar):
        from huntingaitan.rotas.interacao_altar import conferir_altar
        if conferir_altar(self.dados,altar['ref'])!=altar:raise ValueError('Identidade do altar mudou antes da interação')
        if self.dados.read(self.dados.base+self.rvas['acao_cena'],8)!=bytes.fromhex('558bec83ec28833d'):
            raise RuntimeError('Assinatura da rotina de ação da cena mudou')
        return self.pedir(12,parametro=altar['ref'],alvo_id=altar['id'])

    def interagir_portal_mina(self,portal):
        from huntingaitan.rotas.interacao_portal_mina import conferir_portal
        if conferir_portal(self.dados,portal['ref'])!=portal:raise ValueError('Identidade do portal da Mina mudou')
        if self.dados.read(self.dados.base+self.rvas['acao_cena'],8)!=bytes.fromhex('558bec83ec28833d'):
            raise RuntimeError('Assinatura da rotina de ação da cena mudou')
        return self.pedir(15,parametro=portal['ref'],alvo_id=portal['id'])

    def interagir_npc_mina(self,npc):
        from huntingaitan.leitura.npc_mina import conferir_npc_mina
        if conferir_npc_mina(self.dados,npc['ref'],npc['funcao'])!=npc:raise ValueError('NPC da Mina mudou antes da interação')
        if self.dados.read(self.dados.base+self.rvas['acao_cena'],8)!=bytes.fromhex('558bec83ec28833d'):
            raise RuntimeError('Assinatura da rotina de ação da cena mudou')
        return self.pedir(17,parametro=npc['ref'],alvo_id=npc['id'])

    def acionar_controle(self,controle,dificuldade=0):
        from huntingaitan.leitura.paineis_nativos import controle_visivel
        atual=controle_visivel(self.dados,controle)
        if not atual:return False
        return bool(self.pedir(13,parametro=controle,alvo_id=atual['painel'],lparam=dificuldade).get('resultado'))

    def acionar_controle_mina(self,controle):
        from huntingaitan.leitura.paineis_nativos import controle_visivel
        if controle not in (0x3c19,0x3c04,0x45a9):raise ValueError('Controle não permitido para a Mina Elite')
        atual=controle_visivel(self.dados,controle,4)
        if not atual:return False
        return bool(self.pedir(16,parametro=controle,alvo_id=atual['painel'],lparam=2).get('resultado'))

    def fechar_passe(self):
        from huntingaitan.leitura.paineis_nativos import controle_visivel
        if not controle_visivel(self.dados,0x7578):return False
        if not self.acionar_controle(0x7578) or controle_visivel(self.dados,0x7578) is not None:
            raise RuntimeError('Fechamento nativo do passe não confirmado')
        return True

    def reviver_local_salvo(self):
        from huntingaitan.leitura.modal_morte import localizar_morte
        morte=localizar_morte(self.dados)
        if not morte:return False
        return bool(self.pedir(14,alvo_id=morte['painel']).get('resultado'))

    def close(self):
        if self.instalada and not self.incerta:
            try:self.pedir(3)
            except Exception:self.incerta=True
        if self.h:
            if not self.instalada and not self.incerta:
                for ptr in (self.codigo,self.d):
                    if ptr:self.k.VirtualFreeEx(self.h,ptr,0,0x8000)
            self.k.CloseHandle(self.h);self.h=None
        if self.mutex:self.k.ReleaseMutex(self.mutex);self.k.CloseHandle(self.mutex);self.mutex=None
