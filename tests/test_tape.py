"""Quais faixas abertas no Tape Deck valem: tocando, ou paradas há pouco."""
import unittest

from gr7_presence.repertoire import Setup, Song
from gr7_presence.tape import PAUSE_COUNTS, Tape

ROAD = Song("a", "Estrada", tracks=("Estrada de Terra",), presets=("Riff Pesado",), stage=Setup(preset="Eco Longo"))
OWNERS = {"Estrada de Terra": ROAD}
T0 = 1_800_000_000.0


class TapeCase(unittest.TestCase):
    def setUp(self):
        self.tape, self.now = Tape(), T0

    def see(self, playing, preset="Riff Pesado", tracks=("Estrada de Terra",), owners=None, after=5.0) -> list[str]:
        """Uma volta do loop, 5 s depois da anterior."""
        self.now += after
        return self.tape.counting(list(tracks), playing, preset, OWNERS if owners is None else owners, self.now)

    def opened_by_hand(self, **more) -> list[str]:
        """O Guitar Rig já estava à vista sem faixa, e a pessoa abre uma."""
        self.see(False, tracks=())
        return self.see(False, **more)


class PauseTest(TapeCase):
    def test_playing_counts_and_a_pause_counts_for_five_minutes(self):
        self.assertEqual(self.see(True), ["Estrada de Terra"])
        self.assertEqual(self.see(False), ["Estrada de Terra"])
        self.assertEqual(self.see(False, after=PAUSE_COUNTS - 5), ["Estrada de Terra"])
        self.assertEqual(self.see(False), [])
        self.assertEqual(self.tape.asleep, {"a"})

    def test_play_brings_it_back_at_any_time(self):
        self.see(True)
        self.assertEqual(self.see(False, after=3600), [])
        self.assertEqual(self.see(True, preset="Solto"), ["Estrada de Terra"])       # com qualquer preset
        self.assertEqual(self.tape.asleep, frozenset())
        self.assertEqual(self.see(False), ["Estrada de Terra"])                      # e a pausa começa de novo

    def test_the_forgotten_track_of_someone_without_the_repertoire(self):
        self.see(True, owners={})
        self.assertEqual(self.see(False, preset="Outro", owners={}), ["Estrada de Terra"])     # sem música, o preset não diz nada
        self.assertEqual(self.see(False, preset="Outro", owners={}, after=PAUSE_COUNTS), [])

    def test_opened_by_the_person_counts_from_the_start(self):
        self.assertEqual(self.opened_by_hand(), ["Estrada de Terra"])
        self.assertEqual(self.see(False, after=PAUSE_COUNTS + 1), [])
        both = ("Estrada de Terra", "Valsa")
        self.assertEqual(self.see(False, tracks=both), list(both))                   # outra aberta: foi agora

    def test_reopened_by_guitar_rig_waits_for_play(self):
        self.assertEqual(self.see(None), ["Estrada de Terra"])       # a janela ainda não apareceu
        self.assertEqual(self.see(False), [])
        self.assertEqual(self.see(False), [])
        self.assertEqual(self.see(True), ["Estrada de Terra"])


class PresetTest(TapeCase):
    def test_paused_and_gone_to_another_preset(self):
        self.see(True)
        self.assertEqual(self.see(False, preset="Solto"), [])
        self.assertEqual(self.tape.asleep, {"a"})
        for back in ("Riff Pesado", "Eco Longo"):                    # os dois são dela, o do palco também
            self.assertEqual(self.see(False, preset=back), ["Estrada de Terra"])
        self.assertEqual(self.see(False, after=PAUSE_COUNTS), [])    # voltou, mas a pausa não começa de novo

    def test_the_preset_used_with_the_track_playing_is_not_a_change(self):
        self.see(True, preset="Solto")
        self.assertEqual(self.see(False, preset="Solto"), ["Estrada de Terra"])
        self.assertEqual(self.opened_by_hand(preset="Limpo"), ["Estrada de Terra"])       # nem o que já estava ao abrir

    def test_a_song_without_presets_and_an_unknown_preset(self):
        plain = {"Estrada de Terra": Song("a", "Estrada", tracks=("Estrada de Terra",))}
        self.see(True, owners=plain)
        self.assertEqual(self.see(False, preset="Solto", owners=plain), ["Estrada de Terra"])
        self.see(True)
        self.assertEqual(self.see(False, preset=None), ["Estrada de Terra"])


class StageTest(TapeCase):
    def test_the_stage_wakes_a_track_that_was_already_there(self):
        self.see(True)
        self.assertEqual(self.see(False, after=3600), [])
        self.tape.on_stage(self.now + 2)
        self.assertEqual(self.see(False), ["Estrada de Terra"])
        self.assertEqual(self.see(False, preset="Solto"), [])
        self.assertEqual(self.see(False, after=PAUSE_COUNTS), [])

    def test_the_stage_that_opened_guitar_rig(self):
        self.tape.on_stage(self.now + 1)
        self.tape.reset()                                            # o loop só vê o Guitar Rig novo depois
        self.assertEqual(self.see(None), ["Estrada de Terra"])
        self.assertEqual(self.see(False), ["Estrada de Terra"])
        self.assertEqual(self.see(False, after=PAUSE_COUNTS), [])

    def test_what_was_read_before_the_stage_waits(self):
        self.see(True)
        self.see(False, after=3600)
        self.tape.on_stage(self.now + 60)
        self.assertEqual(self.see(False), [])


class UnseenTest(TapeCase):
    def test_minimized_keeps_what_was_seen(self):
        self.see(True)
        self.assertEqual(self.see(None, after=3600), ["Estrada de Terra"])
        self.see(False)
        self.assertEqual(self.see(None), ["Estrada de Terra"])
        self.assertEqual(self.see(None, after=PAUSE_COUNTS), [])

    def test_without_the_ocr_an_open_track_is_enough(self):
        for _ in range(3):
            self.assertEqual(self.see(None, preset=None, after=3600), ["Estrada de Terra"])

    def test_a_new_run_forgets_the_old_one(self):
        self.see(True)
        self.tape.reset()
        self.assertEqual((self.tape.playing, self.tape.asleep), (None, frozenset()))
        self.assertEqual(self.see(False), [])                        # a mesma faixa, reaberta pelo Guitar Rig

    def test_names_never_reach_the_log(self):
        with self.assertLogs("gr7_presence.tape", "INFO") as logs:
            self.see(True)
            self.see(False, after=3600)
        self.assertEqual(len(logs.output), 2)
        self.assertNotIn("Estrada", " ".join(logs.output))


if __name__ == "__main__":
    unittest.main()
