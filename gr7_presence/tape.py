"""Quais faixas abertas no Tape Deck valem agora: a que está tocando e a que parou há pouco.

O Guitar Rig segura a faixa aberta até a pessoa trocar por outra e, quando reabre, abre de novo a última. Só por estar
aberta, uma faixa esquecida ficava no perfil e somava tempo com a pessoa tocando outra música. A regra:

* tocando, vale sempre, com qualquer preset;
* parada, vale por mais 5 minutos, para quem pausa e repete um trecho; menos se a pessoa trocou para um preset que não
  é da música da faixa, porque aí ela já foi tocar outra coisa;
* a que o Guitar Rig reabriu sozinho vale a partir do play.

Quem vê se ela toca é o `live.py`, pela cor do botão na janela. Sem conseguir ver (minimizada), fica o que foi visto por
último; se nunca deu para ver (sem o OCR), basta estar aberta.
"""
from __future__ import annotations

import logging

from .repertoire import Song

log = logging.getLogger(__name__)

PAUSE_COUNTS = 5 * 60.0


class Tape:
    def __init__(self):
        self.playing: bool | None = None                 # None: ainda não deu para ver nesta abertura do Guitar Rig
        self.started = 0.0                               # quando começou a tocar pela última vez
        self.asleep: frozenset[str] = frozenset()        # as músicas (id) com a faixa aberta e esquecida
        self._open: frozenset[str] = frozenset()
        self._counted = False
        self._heard = 0.0                                # a última vez em que tocou, ou em que a pessoa abriu a faixa
        self._staged = self._staged_seen = 0.0           # quando o palco pronto pôs a faixa, e se o loop já soube
        self._presets: set[str] = set()                  # os que estavam carregados com ela tocando

    def reset(self) -> None:
        """O Guitar Rig abriu ou fechou: o que se sabia da faixa era da outra vez."""
        self.playing, self.started, self._heard = None, 0.0, 0.0
        self.asleep = self._open = frozenset()
        self._counted, self._presets = False, set()

    def on_stage(self, now: float) -> None:
        """O palco pronto acabou de deixar a faixa no Tape Deck: vale como se a pessoa a tivesse aberto, mesmo que ela já
        estivesse lá parada. Chamado da thread do palco."""
        self._staged = now

    def counting(self, tracks: list[str], playing: bool | None, preset: str | None, owners: dict[str, Song],
                 now: float) -> list[str]:
        """As faixas abertas que valem agora. `playing` é o que se viu na janela (None: não deu para ver), `owners`, a
        música de cada faixa (vazio com o repertório desligado), e `now`, a hora em que a tela foi lida."""
        seen_before = self.playing is not None
        if playing is not None:
            if playing and not self.playing:
                self.started = now
            self.playing = playing
        fresh = set(tracks) - self._open
        self._open = frozenset(tracks)
        if fresh and seen_before:          # a janela já estava à vista: foi a pessoa que abriu, e não o Guitar Rig ao iniciar
            self._heard, self._presets = now, {preset}
        if self._staged_seen < self._staged <= now:
            self._staged_seen, self._heard, self._presets = self._staged, max(self._heard, self._staged), {preset}
        if self.playing:
            self._heard = now
            self._presets.add(preset)
        recent = now - self._heard <= PAUSE_COUNTS
        valid = [t for t in tracks if self.playing is not False or recent and not self._moved_on(preset, owners.get(t))]
        awake = {owners[t].id for t in valid if t in owners}
        self.asleep = frozenset(owners[t].id for t in tracks if t in owners) - awake
        if tracks and bool(valid) != self._counted:      # sem o nome: o registro é o que a pessoa manda ao pedir ajuda
            log.info("Faixa do Tape Deck: %s", "conta" if valid else "parada, não conta")
        self._counted = bool(valid)
        return valid

    def _moved_on(self, preset: str | None, song: Song | None) -> bool:
        """Com a faixa parada, a pessoa trocou para um preset que não é desta música. Só dá para saber de uma música que tem
        preset; o que já estava carregado com a faixa tocando não é troca."""
        theirs = {p for p in (*song.presets, song.stage.preset) if p} if song else set()
        return bool(preset and theirs) and preset not in theirs and preset not in self._presets
