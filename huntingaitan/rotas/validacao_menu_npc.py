"""Descarta menus de NPC interrompidos, sem repetir transações já enviadas."""
import math
import time

from huntingaitan.visao.avisos_hunt import reconfirmar_imagem


class MenuNPCInterrompido(RuntimeError):
    """O chamador precisa reabrir o NPC e obter controles novos."""


class GuardaMenuNPC:
    def __init__(self, captura, ui, avisos, fechar_nativo, clicar, verificar, log,
                 esperar=time.sleep, geracao=None, ausentes_nativos=None):
        self.captura, self.ui, self.avisos = captura, ui, avisos
        self.fechar_nativo, self.clicar = fechar_nativo, clicar
        self.verificar, self.log, self.esperar = verificar, log, esperar
        self.geracao = geracao or (lambda: 0)
        self.ausentes_nativos = ausentes_nativos
        self.ultima_geracao = self.geracao()
        self.invalidado = False
        self.transacao_enviada = False
        self.ocupado = False

    def localizar_aviso(self, imagem):
        ausentes=frozenset()
        if self.ausentes_nativos:
            try:ausentes=frozenset(self.ausentes_nativos()) & {'season_pass','cte_elter'}
            except (RuntimeError,OSError):pass
        return self.avisos.localizar(imagem,ausentes=ausentes) if ausentes else self.avisos.localizar(imagem)

    def reabrir(self):
        self.invalidado = False

    def conferir(self, visual=True):
        if self.ocupado:
            raise RuntimeError('Validação de menu NPC reentrante')
        self.ocupado = True
        try:
            interrompido = self.geracao() != self.ultima_geracao
            tipos = []
            im = None
            # Cada rotina nativa já confirma a ausência do seu painel em memória.
            for _ in range(6):
                self.verificar()
                nativo = self.fechar_nativo() is True
                interrompido |= nativo
                # Entre conferências visuais, a sondagem nativa não deve
                # aguardar um quadro. Uma interrupção ainda exige a limpeza.
                if visual or interrompido:
                    im = self.captura.capturar()
                    aviso = self.localizar_aviso(im)
                else:aviso = None
                if not aviso:
                    if nativo:
                        continue
                    break
                interrompido = True
                tipos.append(aviso['tipo'])
                self._cancelar_aviso(aviso)
            else:
                raise RuntimeError('Aviso continua aberto; menu NPC não será utilizado')
            if interrompido:
                self.invalidado = True
                # O aviso é fechado primeiro para expor os controles verdadeiros
                # do NPC. Nenhuma coordenada anterior é reaproveitada.
                im = self._fechar_menu()
                self.log('Menu NPC invalidado: aviso e menu fechados; é necessária nova abertura.',
                         tipos=tipos or ['nativo'])
            self.ultima_geracao = self.geracao()
            if self.invalidado and not self.transacao_enviada:
                raise MenuNPCInterrompido('Menu interrompido; reabrir o NPC antes de continuar')
            return im
        finally:
            self.ocupado = False

    def _cancelar_aviso(self, aviso):
        if aviso['tipo'] not in ('cte_elter', 'arena_elter', 'season_pass', 'conversa_amigo'):
            raise RuntimeError('Aviso desconhecido sobre o menu NPC')
        ponto = reconfirmar_imagem(aviso, self.captura.capturar(), self.captura.area)
        if ponto:
            self.verificar()
            if self.clicar(ponto) is False:
                raise RuntimeError('Thread não confirmou o fechamento do aviso do NPC')
        self.esperar(.12)

    def _fechar_menu(self):
        limpas = 0
        for _ in range(8):
            self.verificar()
            im = self.captura.capturar()
            # Também trata um segundo convite que apareça durante a limpeza.
            nativo=self.fechar_nativo() is True
            if nativo:
                limpas=0
                continue
            aviso=self.localizar_aviso(im)
            if aviso:
                limpas=0
                self._cancelar_aviso(aviso)
                continue
            controle = self.ui.fechamento_menu(im)
            if controle is None:
                limpas += 1
                if limpas >= 2:
                    return im
                self.esperar(.08)
                continue
            limpas = 0
            fresh = self.captura.capturar()
            aviso=self.localizar_aviso(fresh)
            if aviso:
                self._cancelar_aviso(aviso)
                continue
            atual = self.ui.fechamento_menu(fresh)
            if not atual or atual['tipo'] != controle['tipo'] or math.dist(atual['ponto'], controle['ponto']) > 5:
                continue
            self.verificar()
            x, y = atual['ponto']
            if self.clicar((self.captura.area['left']+x, self.captura.area['top']+y)) is False:
                raise RuntimeError('Thread não confirmou o fechamento do menu NPC')
            self.esperar(.12)
        raise RuntimeError('Menu NPC continua aberto após interrupção; ações suspensas')
