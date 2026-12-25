"""Os testes nunca falam com o Discord de quem os roda: o loop se liga nele até com o Guitar Rig fechado, e um
teste mexeria no perfil de verdade. Quem precisa de um Discord põe um falso no `app.ipc`."""
from gr7_presence import app
from gr7_presence.discord_ipc import DiscordError, DiscordIPC


class NoDiscord(DiscordIPC):
    def connect(self, timeout: float = 5.0) -> dict:
        raise DiscordError("sem Discord nos testes")


app.DiscordIPC = NoDiscord
