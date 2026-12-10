"""Avança os painéis conhecidos do Jardim pela memória e pela thread do cliente."""
import time
from huntingaitan.leitura.paineis_nativos import estado_jardim, controle_visivel


class EntradaJardimNativa:
    def __init__(self, dados, dificuldade, emitir, ponte=None, relogio=time.monotonic):
        self.dados=dados;self.indice={'dificil':1,'elite':2}[dificuldade]
        self.emitir=emitir;self.ponte=ponte;self.relogio=relogio
        self.selecao_anterior=None;self.confirmada=False;self.enviados=set();self.trocar_em=0.

    def acionar(self, controle):
        from huntingaitan.entrada.ponte_camera import PonteCamera
        ponte=(self.ponte or PonteCamera)(self.dados)
        try:
            ponte.fechar_passe()
            ponte.cancelar_cte()
            return ponte.acionar_controle(controle,self.indice)
        finally:ponte.close()

    def passo(self):
        if controle_visivel(self.dados,0x7578):
            self.acionar(0x7578)
            return 'aguardar'
        estado=estado_jardim(self.dados)
        if not estado:
            self.selecao_anterior=None
            return None
        agora=self.relogio();ref=estado['controle'];fase=estado['fase']
        if estado['dificuldade']!=self.indice:
            self.confirmada=False;self.selecao_anterior=None
            if fase=='grupo':raise RuntimeError('Grupo do Jardim abriu com dificuldade diferente; confirmação não enviada')
            if agora>=self.trocar_em:
                controle=0x3c17+self.indice
                if controle_visivel(self.dados,controle) and self.acionar(controle):
                    self.trocar_em=agora+.3
                    self.emitir(dict(event='cycle',state='selecionar_elite' if self.indice==2 else 'selecionar_dificil',origem='memoria',message='Dificuldade solicitada pela thread do jogo, sem OCR.'))
            return 'aguardar'
        identidade=(ref['cena'],ref['painel'],estado['dificuldade'])
        if identidade!=self.selecao_anterior:
            self.selecao_anterior=identidade
            return 'aguardar'
        self.confirmada=True
        chave=(fase,ref['cena'],ref['painel'])
        if chave not in self.enviados and self.acionar(0x45a9 if fase=='grupo' else 0x3c04):
            self.enviados.add(chave)
            self.emitir(dict(event='cycle',state='entrar_grupo_mazmorra' if fase=='grupo' else 'confirmar_calabouco',origem='memoria',message='Controle do Jardim acionado pela thread após confirmação binária da dificuldade.'))
        return 'aguardar'
