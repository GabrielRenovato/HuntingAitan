"""Chamadas fixas dos controles de interface, executadas pela thread da janela."""
from huntingaitan.leitura.paineis_nativos import CONTROLES


def montar_interface(d, c, b, r=None):
    from huntingaitan.leitura.contrato_cliente import RVAS, HASH_MULTI
    r = r or RVAS[HASH_MULTI]
    from keystone import Ks, KS_ARCH_X86, KS_MODE_32
    linhas = ['push ebx', 'push edi', f'mov ebx,dword ptr [{d+32}]', f'mov eax,dword ptr [{d+72}]']
    for controle in CONTROLES:
        linhas += [f'cmp eax,{controle}', f'je c{controle}']
    linhas += ['jmp negar']
    for controle, (poff, recurso, coff, rotina, argumento) in CONTROLES.items():
        linhas += [f'c{controle}:', f'mov edi,dword ptr [ebx+{poff}]',
            f'cmp edi,dword ptr [{d+80}]', 'jne negar', 'cmp edi,0x10000', 'jb negar',
            f'cmp dword ptr [edi+0x34],{recurso}', 'jne negar', 'cmp byte ptr [edi+0x29],1', 'jne negar']
        if coff is not None:
            linhas += [f'mov edi,dword ptr [ebx+{coff}]', f'cmp edi,dword ptr [{d+88}]',
                'jne negar', 'cmp edi,0x10000', 'jb negar', f'cmp dword ptr [edi+0x34],{controle}',
                'jne negar', 'cmp byte ptr [edi+0x29],1', 'jne negar',
                f'cmp dword ptr [{d+24}],16', f'je c{controle}_mina',
                'cmp dword ptr [ebx+0xd8a44],5', 'jne negar', f'jmp c{controle}_dg_ok',
                f'c{controle}_mina:', 'cmp dword ptr [ebx+0xd8a44],4', 'jne negar', f'c{controle}_dg_ok:']
        if controle in (0x3c04, 0x45a9):
            linhas += [f'mov eax,dword ptr [{d+92}]', 'cmp eax,1', 'jb negar', 'cmp eax,2',
                'ja negar', 'cmp dword ptr [ebx+0xd8a48],eax', 'jne negar']
        linhas += ['mov ecx,ebx']
        if argumento is not None:
            linhas += [f'push {argumento}']
        linhas += [f'mov eax,{b+r[rotina]}', 'call eax', 'mov eax,1', 'jmp fim']
    linhas += ['negar:', 'xor eax,eax', 'fim:', 'pop edi', 'pop ebx', 'ret']
    return bytes(Ks(KS_ARCH_X86, KS_MODE_32).asm('\n'.join(linhas), c+0x800)[0])
