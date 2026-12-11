"""Controles da primeira Mina Elite conferidos em memória, sem OCR."""
import time
from huntingaitan.leitura.paineis_nativos import estado_mina


def transicao_confirmada(nativa,posicao,inicial,spawn):
    from huntingaitan.rotas.mina_lenfer import dentro_mina
    import math
    enviados=getattr(nativa,'enviados',None)
    return bool(nativa and nativa.confirmada and isinstance(enviados,(set,frozenset))
                and any(e[0]=='grupo' for e in enviados) and inicial is not None
                and not dentro_mina(inicial) and dentro_mina(posicao)
                and math.dist(posicao,spawn)<=15)


class EntradaMinaNativa:
    def __init__(self,dados,emitir,ponte=None,relogio=time.monotonic):
        self.dados=dados;self.emitir=emitir;self.ponte=ponte;self.relogio=relogio
        self.anterior=None;self.confirmada=False;self.enviados=set();self.proximo=0.

    def acionar(self,controle):
        from huntingaitan.entrada.ponte_camera import PonteCamera
        ponte=(self.ponte or PonteCamera)(self.dados)
        try:
            ponte.fechar_passe();ponte.cancelar_cte()
            return ponte.acionar_controle_mina(controle)
        finally:ponte.close()

    def passo(self):
        estado=estado_mina(self.dados)
        if not estado:self.anterior=None;return None
        ref=estado['controle'];fase=estado['fase']
        if estado['dificuldade']!=2:
            self.confirmada=False;self.anterior=None
            if fase=='grupo':raise RuntimeError('Grupo da Mina aberto sem Elite; confirmação não enviada')
            if self.relogio()>=self.proximo:
                self.proximo=self.relogio()+.3
                if self.acionar(0x3c19):self.emitir(dict(event='cycle',state='selecionar_elite',origem='memoria',message='Elite da Mina solicitado pela thread do jogo.'))
            return 'aguardar'
        identidade=(ref['cena'],ref['painel'],2)
        if self.anterior!=identidade:self.anterior=identidade;return 'aguardar'
        self.confirmada=True;chave=(fase,ref['cena'],ref['painel'])
        if chave not in self.enviados and self.acionar(0x45a9 if fase=='grupo' else 0x3c04):
            self.enviados.add(chave)
            self.emitir(dict(event='cycle',state='entrar_grupo_mazmorra' if fase=='grupo' else 'confirmar_calabouco',origem='memoria',message='Entrar da Mina acionado pela thread após duas leituras de Elite.'))
        return 'aguardar'
