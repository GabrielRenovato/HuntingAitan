"""Somente o handler normal do modal tipo 5, com HP zero revalidado na thread."""
def montar_reviver(d,c,b,r=None):
    from huntingaitan.leitura.contrato_cliente import RVAS,HASH_MULTI
    r=r or RVAS[HASH_MULTI]
    from keystone import Ks,KS_ARCH_X86,KS_MODE_32
    fonte=f'''
    mov ecx,dword ptr [{d+32}]
    mov eax,dword ptr [ecx+0x104]
    cmp eax,dword ptr [{d+88}]
    jne negar
    cmp eax,0x10000
    jb negar
    cmp dword ptr [eax+0x498],0
    jne negar
    mov eax,dword ptr [ecx+0x69c]
    cmp eax,dword ptr [{d+80}]
    jne negar
    cmp eax,0x10000
    jb negar
    cmp byte ptr [eax+0x29],1
    jne negar
    cmp dword ptr [eax+0x1c0],5
    jne negar
    cmp dword ptr [{b+r['reviver_modo1']}],0
    jne negar
    cmp dword ptr [{b+r['reviver_modo2']}],0
    jne negar
    mov eax,{b+r['reviver']}
    call eax
    mov eax,1
    ret
    negar:
    xor eax,eax
    ret
    '''
    return bytes(Ks(KS_ARCH_X86,KS_MODE_32).asm(fonte,c+0xc00)[0])
