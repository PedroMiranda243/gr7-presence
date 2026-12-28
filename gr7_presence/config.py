"""Configuração em <pasta do projeto>\\dados\\config.json, com recarga ao vivo.

Os dados ficam na pasta do projeto, e não em %APPDATA%: programas abertos de dentro de um app
empacotado (MSIX, como o app desktop do Claude) têm o AppData redirecionado para uma cópia
privada, e o GR7 Presence aberto pelo Menu Iniciar não enxergaria essa cópia.
"""
from __future__ import annotations

import copy
import json
import logging
import threading
from pathlib import Path

from . import files

log = logging.getLogger(__name__)

APP_NAME = "GR7 Presence"
PROJECT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_DIR / "dados"
CONFIG_PATH = DATA_DIR / "config.json"
STATS_PATH = DATA_DIR / "stats.json"
ACHIEVEMENTS_PATH = DATA_DIR / "conquistas.json"   # as conquistas já destravadas (achievements.py)
REPERTOIRE_PATH = DATA_DIR / "repertorio.json"     # as músicas da pessoa (repertoire.py)
LOG_PATH = DATA_DIR / "gr7_presence.log"

MAX_TURN_HOUR = 6   # depois disso já é manhã, e tocar cedo contaria para o dia anterior

DEFAULTS: dict = {
    # Application ID do app "Guitar Rig 7" no Discord Developer Portal.
    "client_id": "1564119765943984278",
    # "pt" ou "en"
    "language": "pt",
    # Segundos entre um cartão e outro (mínimo 15 por causa do limite do Discord).
    "rotate_seconds": 20,
    # "playing" (Jogando), "listening" (Ouvindo), "watching" (Assistindo) ou "competing" (Competindo)
    "activity_type": "playing",
    # O que aparece na lista de membros: "name" (Guitar Rig 7), "details" (linha 1) ou "state" (linha 2)
    "status_display": "name",
    "show_preset": True,
    "show_rack_chain": True,
    "show_tags": True,
    "show_backing_track": True,
    "show_stats": True,
    "show_streak": True,
    # Meta diária de prática, em minutos (0 = sem meta). Aparece nas Estatísticas.
    "daily_goal_minutes": 30,
    # Meta da semana, em horas (0 = sem meta). A semana começa no domingo. É uma segunda barra no Painel.
    "weekly_goal_hours": 0,
    # Extras, desligados até a pessoa ligar: o repertório, que guarda o nome das faixas do Tape Deck e o tempo de
    # cada uma; o preset do dia no Painel; o resumo no começo da semana; a hora (1 a 23) em que lembra da meta do
    # dia, se ainda falta tempo; e depois de quantos minutos seguidos sugere descansar (0 = desligado).
    "repertoire": False,
    "preset_of_day": False,
    "notify_week": False,
    "goal_reminder_hour": 0,
    "rest_reminder_minutes": 0,
    # A hora em que o dia de prática vira, de 0 (meia-noite) a 6. Tocar das 23 h às 2 h conta como um dia só
    # na meta, na sequência, nas estatísticas e nas conquistas de dias.
    "day_turn_hour": 4,
    # Notificação do Windows quando a meta do dia é batida.
    "notify_goal": True,
    # Conquistas: notificação do Windows quando sai uma; o cartão "🏆 Conquista: …" no rodízio por 24 h; e
    # o nível de músico no texto do ícone pequeno (ao passar o mouse), que fica desligado até a pessoa ligar.
    "notify_achievements": True,
    "show_achievement_card": True,
    "show_level": False,
    # A segunda pasta das cópias de segurança, além de dados\copias (ex.: uma no OneDrive). Vazia, não há.
    "backup_folder": "",
    # Notificação do Windows quando o Guitar Rig é minimizado (uma por vez que ele é aberto).
    "notify_minimized": True,
    # A janela de primeira abertura já apareceu (ela aparece uma vez, depois de instalar).
    "welcome_done": False,
    # Detecta o Guitar Rig 7 como plugin VST3 dentro de uma DAW (REAPER, FL Studio, Ableton...).
    "detect_plugin_hosts": True,
    # Uma vez por dia, confere no GitHub se saiu versão nova do GR7 Presence e avisa na bandeja.
    "check_updates": True,
    # Até 2 botões; só outras pessoas os veem. Deixe "url" vazio para esconder.
    "buttons": [
        {"label": "Conhecer o Guitar Rig 7", "url": "https://www.native-instruments.com/en/products/komplete/guitar/guitar-rig-7-pro/"},
        {"label": "", "url": ""},
    ],
    # Chaves das imagens enviadas em Rich Presence > Art Assets.
    "assets": {
        "logo": "gr7_logo",
        "amp": "amp",
        "pedal": "pedal",
        "tape": "tape",
        "clock": "clock",
        "fire": "fire",
        "daw": "daw",
        "trophy": "trophy",
    },
}


def _fit(key: str, default, value):
    """O valor do config.json, se for do tipo que a opção espera; senão, o padrão. O arquivo pode ter sido
    editado à mão, e um tipo trocado faria cada volta do loop dar erro: o perfil parava de funcionar."""
    if isinstance(default, dict):
        if isinstance(value, dict):
            return _merge(default, value)
    elif isinstance(default, list):
        if value is None or isinstance(value, list):
            return [item for item in value or [] if isinstance(item, dict)]
    elif isinstance(default, bool):
        if value is None or isinstance(value, (bool, int, float)):
            return bool(value)
    elif isinstance(default, int):
        try:
            if not isinstance(value, (dict, list)):
                int(value or 0)
                return value
        except (TypeError, ValueError, OverflowError):
            pass
    elif value is None or (isinstance(value, (str, int)) and not isinstance(value, bool)):
        return "" if value is None else str(value)
    log.warning("config.json: %s não pode ser %r; valendo o padrão", key, value)
    return copy.deepcopy(default)


def _merge(base: dict, override: dict) -> dict:
    out = copy.deepcopy(base)
    for key, value in override.items():
        out[key] = _fit(key, out[key], value) if key in out else value
    return out


def turn_hour(config) -> int:
    """A hora em que o dia de prática vira, de 0 a 6. Escrita errada no config.json, vale a padrão."""
    try:
        hour = int(config["day_turn_hour"])
    except (TypeError, ValueError):
        return DEFAULTS["day_turn_hour"]
    return hour if 0 <= hour <= MAX_TURN_HOUR else DEFAULTS["day_turn_hour"]


def whole(config, key: str, top: int) -> int:
    """Uma opção que é um número inteiro de 0 a `top`; escrita errada no config.json, vale 0 (desligada)."""
    try:
        value = int(config[key] or 0)
    except (TypeError, ValueError):
        return 0
    return value if 0 <= value <= top else 0


class Config:
    """As opções. A janela muda, o loop relê e a restauração troca tudo, cada um na sua thread: a trava
    impede uma releitura de desfazer a opção que a pessoa acabou de mudar."""

    def __init__(self, path: Path = CONFIG_PATH):
        self.path = Path(path)
        self._lock = threading.RLock()
        self._mtime: float | None = None
        self._changed = False            # a janela mudou algo que o loop ainda não reaplicou
        self.data: dict = copy.deepcopy(DEFAULTS)
        self.load()

    def __getitem__(self, key: str):
        return self.data.get(key, DEFAULTS.get(key))

    def get(self, key: str, default=None):
        return self.data.get(key, default)

    def load(self) -> None:
        with self._lock:
            mtime = self._stat()
            if mtime is None:
                self._try_save()
                return
            try:
                text = files.read_text(self.path)
            except UnicodeDecodeError:
                text = ""                # nem texto é: cai no mesmo caso do arquivo com erro
            except OSError as exc:       # preso por outro programa: tenta de novo na próxima volta
                log.warning("Não consegui ler o config.json agora: %s", exc)
                return
            self._mtime = mtime
            try:
                user = json.loads(text)
                if not isinstance(user, dict):
                    raise ValueError("o arquivo precisa ser um objeto JSON")
            except ValueError as exc:
                # Uma vírgula a mais, quase sempre. A próxima opção mudada na janela grava por cima, então
                # o que a pessoa escreveu fica guardado ao lado.
                log.error("config.json inválido (%s); mantendo a configuração anterior e guardando cópia em %s",
                          exc, files.copy_aside(self.path))
                return
            known = {k: v for k, v in user.items() if k in DEFAULTS}
            self.data = _merge(DEFAULTS, known)
            if len(known) < len(user):   # opções de versões antigas
                self._try_save()

    def save(self) -> None:
        with self._lock:
            files.write_text(self.path, json.dumps(self.data, indent=2, ensure_ascii=False))
            self._mtime = self._stat()

    def _try_save(self) -> bool:
        try:
            self.save()
            return True
        except OSError as exc:
            log.warning("Não consegui gravar o config.json (%s); as opções valem até fechar o programa", exc)
            return False

    def set(self, key: str, value) -> None:
        with self._lock:
            self._reload()
            self.data = {**self.data, key: value}
            self._try_save()

    def update(self, key: str, value) -> None:
        """Muda uma opção pela janela de Ajustes e avisa o loop, como se a pessoa tivesse editado o
        config.json: assim ele reaplica o idioma, a detecção de DAWs e reenvia o cartão."""
        with self._lock:
            self.set(key, value)
            self._changed = True

    def replace(self, data: dict, keep: tuple[str, ...] = ()) -> None:
        """Troca as opções pelas de uma cópia de segurança, menos as de `keep`, que ficam como estão."""
        with self._lock:
            before = self.data
            now = {key: self[key] for key in keep}
            self.data = _merge(DEFAULTS, {k: v for k, v in data.items() if k in DEFAULTS}) | now
            try:
                self.save()
            except OSError:
                self.data = before
                raise
            self._changed = True

    def _reload(self) -> bool:
        """Relê o arquivo se ele mudou no disco (editado à mão)."""
        mtime = self._stat()
        if mtime is None or mtime == self._mtime:
            return False
        self.load()
        log.info("config.json recarregado")
        return True

    def reload_if_changed(self) -> bool:
        """O loop chama a cada volta: True se há opção nova para reaplicar."""
        with self._lock:
            on_disk = self._reload()
            changed, self._changed = self._changed, False
            return on_disk or changed

    def _stat(self) -> float | None:
        try:
            return self.path.stat().st_mtime
        except OSError:
            return None
