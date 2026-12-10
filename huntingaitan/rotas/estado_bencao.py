"""Confirma presença/ausência apenas contra IDs previamente identificados."""
import time


class EstadoBencao:
    def __init__(self, ids_confirmados, relogio=time.monotonic, confirmar_s=1.0, tolerancia_inicial_s=5.0):
        self.ids = frozenset(ids_confirmados)
        self.relogio = relogio
        self.confirmar_s = confirmar_s
        self.tolerancia_inicial_s = tolerancia_inicial_s
        self.inicio = relogio()
        self.viu_presenca = False
        self.ausente_desde = None
        self.ausencias = 0
        self.estado = 'aguardando_leitura'

    def observar(self, efeitos):
        agora = self.relogio()
        if not self.ids or efeitos is None:
            self.ausente_desde = None
            self.ausencias = 0
            self.estado = 'identificacao_pendente' if not self.ids else 'leitura_indisponivel'
            return False
        if self.ids.intersection(efeitos):
            self.viu_presenca = True
            self.ausente_desde = None
            self.ausencias = 0
            self.estado = 'presente'
            return False
        self.estado = 'confirmando_ausencia'
        if self.ausente_desde is None:
            self.ausente_desde = agora
        self.ausencias += 1
        if not self.viu_presenca and agora - self.inicio < self.tolerancia_inicial_s:
            return False
        if self.ausencias < 3 or agora - self.ausente_desde < self.confirmar_s:
            return False
        self.estado = 'expirou' if self.viu_presenca else 'ausente_desde_inicio'
        return True
