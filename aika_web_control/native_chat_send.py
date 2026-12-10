"""Envio explícito de chat na thread da janela, sem teclado nem troca de WndProc.

Contrato x86 do cliente HASH_MULTI: pacote normal 0xf86 (0xa8 bytes),
montado em 0x4e5981..0x4e5c67 e entregue à rotina original 0x40e8f0.
O hook é local à thread do cliente; o Hunting mantém sua própria ponte.
"""
import ctypes
import re
import secrets
import struct
import time
from ctypes import wintypes as w
from chat_monitor import NativeChat,HASH_MULTI
from drop_monitor import ACCOUNTS


def packet(account,channel,recipient,text):
    if account not in ACCOUNTS or channel not in ('local','whisper'):raise ValueError('Conta ou canal inválido')
    if not isinstance(text,str) or not text.strip() or any(ord(c)<32 or ord(c)==127 for c in text):raise ValueError('Escreva uma mensagem em uma única linha')
    raw=text.strip().encode('cp1252',errors='strict')
    if not 1<=len(raw)<=120:raise ValueError('Use até 120 caracteres, sem emoji')
    if channel=='whisper' and (not isinstance(recipient,str) or not re.fullmatch(r'[^\s/:>\[\]\\]{1,16}',recipient)):
        raise ValueError('Destinatário do sussurro inválido')
    name=(recipient if channel=='whisper' else ACCOUNTS[account]).encode('cp1252',errors='strict')
    if len(name)>16:raise ValueError('Nome do personagem muito longo')
    data=bytearray(0xa8)
    struct.pack_into('<H',data,0,0xa8);struct.pack_into('<H',data,6,0xf86)
    data[12]=1 if channel=='whisper' else 0
    struct.pack_into('<I',data,20,0xffff99ff if channel=='whisper' else 0xffffffff)
    data[24:24+len(name)]=name;data[40:40+len(raw)]=raw
    return bytes(data)


def assemble(data,code,base):
    from keystone import Ks,KS_ARCH_X86,KS_MODE_32
    ks=Ks(KS_ARCH_X86,KS_MODE_32)
    callback=f'''
    push ebp
    mov ebp,esp
    lock inc dword ptr [{data+60}]
    cmp dword ptr [ebp+8],0
    jl next_hook
    mov eax,dword ptr [ebp+16]
    mov edx,dword ptr [{data+4}]
    cmp dword ptr [eax+8],edx
    jne next_hook
    mov edx,dword ptr [{data+16}]
    cmp dword ptr [eax+12],edx
    jne next_hook
    mov edx,dword ptr [{data+8}]
    cmp dword ptr [eax+4],edx
    jne next_hook
    mov edx,dword ptr [{data+20}]
    cmp dword ptr [eax],edx
    jne next_hook
    pushfd
    pushad
    sub esp,544
    lea edi,[esp+15]
    and edi,0xfffffff0
    fxsave [edi]
    mov esi,{data}
    xor eax,eax
    mov edx,1
    lock cmpxchg dword ptr [esi+44],edx
    jne restored
    mov dword ptr [esi+28],2
    call dword ptr [{base+0x30b3c0}]
    mov dword ptr [esi+48],eax
    cmp eax,dword ptr [esi+12]
    jne done
    mov eax,dword ptr [{base+0x2b9b148}]
    cmp eax,dword ptr [esi+32]
    jne done
    mov eax,dword ptr [{base+0x2b9b1e0}]
    cmp eax,dword ptr [esi+36]
    jne done
    cmp dword ptr [esi+40],1
    je success
    cmp dword ptr [esi+40],2
    jne done
    cmp dword ptr [{base+0x35db3c}],0
    je done
    mov ax,word ptr [{base+0x2e267b8}]
    test ax,ax
    jz done
    mov word ptr [esi+260],ax
    push 168
    lea eax,[esi+256]
    push eax
    mov eax,{base+0xe8f0}
    call eax
    success:
    mov dword ptr [esi+28],1
    done:
    mov eax,dword ptr [esi+20]
    mov dword ptr [esi+24],eax
    restored:
    fxrstor [edi]
    add esp,544
    popad
    popfd
    next_hook:
    push dword ptr [ebp+16]
    push dword ptr [ebp+12]
    push dword ptr [ebp+8]
    push dword ptr [{data}]
    call dword ptr [{base+0x30b53c}]
    pop ebp
    ret 12
    '''
    install=f'''
    push dword ptr [{data+12}]
    push 0
    push {code}
    push 4
    call dword ptr [{base+0x30b534}]
    mov dword ptr [{data}],eax
    test eax,eax
    jz install_exit
    push ebx
    mov ebx,150
    install_wait:
    push 100
    call dword ptr [{base+0x30b268}]
    cmp dword ptr [{data+64}],1
    je install_remove
    dec ebx
    jnz install_wait
    install_remove:
    push dword ptr [{data}]
    call dword ptr [{base+0x30b530}]
    mov dword ptr [{data+68}],eax
    pop ebx
    install_exit:
    ret 4
    '''
    remove=f'''
    push dword ptr [{data}]
    call dword ptr [{base+0x30b530}]
    ret 4
    '''
    a=bytes(ks.asm(callback,code)[0]);b=bytes(ks.asm(install,code+0x400)[0]);c=bytes(ks.asm(remove,code+0x500)[0])
    if len(a)>0x400 or len(b)>0x100:raise RuntimeError('Callback de chat excedeu o espaço reservado')
    return a.ljust(0x400,b'\xcc')+b.ljust(0x100,b'\xcc')+c


class NativeSender:
    def __init__(self,account):
        self.account=account;self.chat=NativeChat(account);self.h=None;self.data=0;self.code=0;self.hook=False;self.uncertain=False;self.seq=0;self.installer=None
        self.k=ctypes.WinDLL('kernel32',use_last_error=True);self.u=ctypes.WinDLL('user32',use_last_error=True)
        for name,args,ret in [
            ('OpenProcess',[w.DWORD,w.BOOL,w.DWORD],w.HANDLE),
            ('VirtualAllocEx',[w.HANDLE,ctypes.c_void_p,ctypes.c_size_t,w.DWORD,w.DWORD],ctypes.c_void_p),
            ('VirtualFreeEx',[w.HANDLE,ctypes.c_void_p,ctypes.c_size_t,w.DWORD],w.BOOL),
            ('WriteProcessMemory',[w.HANDLE,ctypes.c_void_p,ctypes.c_void_p,ctypes.c_size_t,ctypes.POINTER(ctypes.c_size_t)],w.BOOL),
            ('VirtualProtectEx',[w.HANDLE,ctypes.c_void_p,ctypes.c_size_t,w.DWORD,ctypes.POINTER(w.DWORD)],w.BOOL),
            ('FlushInstructionCache',[w.HANDLE,ctypes.c_void_p,ctypes.c_size_t],w.BOOL),
            ('CreateRemoteThread',[w.HANDLE,ctypes.c_void_p,ctypes.c_size_t,ctypes.c_void_p,ctypes.c_void_p,w.DWORD,ctypes.POINTER(w.DWORD)],w.HANDLE),
            ('WaitForSingleObject',[w.HANDLE,w.DWORD],w.DWORD),('GetExitCodeThread',[w.HANDLE,ctypes.POINTER(w.DWORD)],w.BOOL),('CloseHandle',[w.HANDLE],w.BOOL)]:
            f=getattr(self.k,name);f.argtypes=args;f.restype=ret
        self.u.GetWindowThreadProcessId.argtypes=[w.HWND,ctypes.POINTER(w.DWORD)];self.u.GetWindowThreadProcessId.restype=w.DWORD
        self.u.RegisterWindowMessageW.argtypes=[w.LPCWSTR];self.u.RegisterWindowMessageW.restype=w.UINT
        self.u.SendMessageTimeoutW.argtypes=[w.HWND,w.UINT,ctypes.c_size_t,ctypes.c_ssize_t,w.UINT,w.UINT,ctypes.POINTER(ctypes.c_size_t)]
        self.u.SendMessageTimeoutW.restype=ctypes.c_ssize_t

    def write(self,address,raw):
        n=ctypes.c_size_t();buf=ctypes.create_string_buffer(bytes(raw))
        if not self.k.WriteProcessMemory(self.h,address,buf,len(raw),ctypes.byref(n)) or n.value!=len(raw):raise RuntimeError('Não foi possível preparar a resposta')

    def remote(self,offset):
        tid=w.DWORD();thread=self.k.CreateRemoteThread(self.h,None,0,self.code+offset,None,0,ctypes.byref(tid))
        if not thread:raise RuntimeError('Não foi possível instalar o envio na thread do cliente')
        try:
            if self.k.WaitForSingleObject(thread,3000)!=0:self.uncertain=True;raise RuntimeError('Instalação sem confirmação')
            result=w.DWORD()
            if not self.k.GetExitCodeThread(thread,ctypes.byref(result)):raise RuntimeError('Instalação sem resultado')
            return result.value
        finally:self.k.CloseHandle(thread)

    def connect(self):
        sample=self.chat.read();d=self.chat.inventory.reader;binding=self.chat.inventory.binding
        if self.h and binding!=(self.pid,self.hwnd):self.close();raise RuntimeError('O cliente mudou; abra a conversa novamente')
        if self.h:return sample
        if d.sha256!=HASH_MULTI or d.read(d.base+0xe8f0,6)!=bytes.fromhex('558bec8b0d7c'):
            raise RuntimeError('Rotina de envio diferente do cliente validado')
        self.pid,self.hwnd=binding;pid=w.DWORD();self.thread=self.u.GetWindowThreadProcessId(self.hwnd,ctypes.byref(pid))
        if pid.value!=self.pid or not self.thread:raise RuntimeError('Janela do personagem mudou')
        self.h=self.k.OpenProcess(0x43a,False,self.pid)
        if not self.h:raise RuntimeError('O coletor precisa estar como administrador para responder')
        self.data=self.k.VirtualAllocEx(self.h,None,4096,0x3000,4);self.code=self.k.VirtualAllocEx(self.h,None,4096,0x3000,4)
        if not self.data or not self.code:raise RuntimeError('Não foi possível preparar o envio')
        self.msg=self.u.RegisterWindowMessageW('AikaDrops.Chat.'+secrets.token_hex(16));self.token=secrets.randbits(30)|1
        if not self.msg:raise RuntimeError('Mensagem da thread não registrada')
        raw=bytearray(4096);struct.pack_into('<4I',raw,4,self.msg,self.token,self.thread,self.hwnd);self.write(self.data,raw)
        code=assemble(self.data,self.code,d.base);self.write(self.code,code);old=w.DWORD()
        if not self.k.VirtualProtectEx(self.h,self.code,4096,0x20,ctypes.byref(old)):raise RuntimeError('Código de envio não preparado')
        self.k.FlushInstructionCache(self.h,self.code,len(code));tid=w.DWORD()
        self.installer=self.k.CreateRemoteThread(self.h,None,0,self.code+0x400,None,0,ctypes.byref(tid))
        if not self.installer:raise RuntimeError('Instalação do envio não iniciou')
        deadline=time.monotonic()+3
        while time.monotonic()<deadline:
            if d.u32(self.data):self.hook=True;break
            if self.k.WaitForSingleObject(self.installer,20)==0:break
        if not self.hook:raise RuntimeError('Hook de envio recusado pelo Windows')
        self.dispatch(None)
        return sample

    def dispatch(self,raw):
        if self.uncertain:raise RuntimeError('Envio anterior incerto; reinicie somente o coletor')
        d=self.chat.inventory.reader;scene=d.cena_validada();context=d.u32(d.base+d.cfg('context_rva'))
        self.seq+=1
        if raw:self.write(self.data+256,raw)
        self.write(self.data+20,struct.pack('<7I',self.seq,0,0,scene,context,2 if raw else 1,0))
        result=ctypes.c_size_t()
        if not self.u.SendMessageTimeoutW(self.hwnd,self.msg,self.token,self.seq,3,2000,ctypes.byref(result)):
            self.uncertain=True;raise RuntimeError('O jogo não confirmou o envio; não repetir automaticamente')
        completed,status=struct.unpack('<2I',d.read(self.data+24,8))
        if completed!=self.seq or status!=1:
            diag=struct.unpack('<10I',d.read(self.data+20,40))
            raise RuntimeError('Callback de chat não confirmou: '+repr(dict(seq=diag[0],done=diag[1],status=diag[2],mode=diag[5],armed=diag[6],thread=diag[7],expected_thread=self.thread,hits=d.u32(self.data+60))))
        if d.u32(self.data+48)!=self.thread:raise RuntimeError('Thread do envio não confirmada')

    def send(self,channel,recipient,text):
        raw=packet(self.account,channel,recipient,text);before=self.connect();keys={line['key'] for line in before['lines']}
        self.dispatch(raw)
        # Confirma pela mensagem devolvida pelo próprio jogo, sem reenviar em timeout.
        until=time.monotonic()+8
        while time.monotonic()<until:
            sample=self.chat.read()
            for line in sample['lines']:
                if line['key'] in keys or line['text'].strip()!=text.strip():continue
                prefix=line['prefix'].strip()
                if channel=='whisper':matched=prefix.casefold()==f'[W] {ACCOUNTS[self.account]}:{recipient}>'.casefold()
                else:matched=line['channel_id']==0 and prefix.casefold().endswith(ACCOUNTS[self.account].casefold()+'>')
                if matched:return 'sent','Mensagem confirmada no chat do jogo'
            time.sleep(.25)
        return 'uncertain','Cliente recebeu a resposta, mas não confirmou no chat. Confira antes de reenviar.'

    def close(self):
        if self.h:
            if self.installer:
                try:
                    self.write(self.data+64,struct.pack('<I',1))
                    if self.k.WaitForSingleObject(self.installer,3000)!=0:self.uncertain=True
                    if self.hook and not self.chat.inventory.reader.u32(self.data+68):self.uncertain=True
                    result=ctypes.c_size_t()
                    if not self.u.SendMessageTimeoutW(self.hwnd,0,0,0,3,2000,ctypes.byref(result)):self.uncertain=True
                except Exception:self.uncertain=True
                self.k.CloseHandle(self.installer);self.installer=None
            if not self.uncertain:
                for ptr in (self.code,self.data):
                    if ptr:self.k.VirtualFreeEx(self.h,ptr,0,0x8000)
            self.k.CloseHandle(self.h);self.h=None
        self.chat.close()
