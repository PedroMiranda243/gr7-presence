"""O estado com que o Guitar Rig abre: trocar o preset e a faixa sem mexer no resto."""
import unittest
from xml.dom import minidom

from gr7_presence.gr7_edit import Deck, _rack_text, build_state, is_saved, join_blocks, split_blocks
from gr7_presence.gr7_state import parse_buffer
from tests.sinteticos import FUNK, RIFF, full_preset, full_rack, ngrr, state_tle, tle

TRACK = r"D:\Músicas & cia\1\2 \g<0>.mp3"      # o "\1" e o "\g<0>" são comandos para o re.sub
DECK = Deck(TRACK, 80, -2, True, 0.25, 0.5)


def rack_of(state: bytes) -> str:
    return _rack_text(next(content for _v, kind, content in split_blocks(state)[1] if kind == b"tsrp"))


def values(rack: str, part: str) -> dict:
    node = next(n for n in minidom.parseString(rack).getElementsByTagName("fix-component") if n.getAttribute("name") == part)
    return {p.getAttribute("id"): p.getAttribute("value") for p in node.getElementsByTagName("parameter")}


class BuildStateTest(unittest.TestCase):
    def build(self, **kwargs) -> bytes:
        return build_state(state_tle(), DECK, full_preset(**kwargs), FUNK["name"], False)

    def test_reading_and_writing_changes_nothing(self):
        self.assertEqual(join_blocks(*split_blocks(state_tle())), state_tle())

    def test_leftover_after_the_last_block_is_dropped(self):
        header, blocks = split_blocks(state_tle(leftover=b"sobra de uma gravacao maior"))
        self.assertEqual(join_blocks(header, blocks), state_tle())

    def test_the_program_reads_the_new_preset(self):
        info = parse_buffer(self.build())
        self.assertEqual((info.name, info.author, info.amp), (FUNK["name"], FUNK["author"], "Plex"))
        self.assertEqual(info.chain[:3], FUNK["components"][:3])
        self.assertEqual((info.preset_uri, info.is_factory), (f"GR7://RackPreset/User/{FUNK['name']}", False))

    def test_factory_preset_keeps_the_edition(self):
        info = parse_buffer(build_state(state_tle(), Deck(), full_preset(), FUNK["name"], True))
        self.assertEqual(info.preset_uri, f"GR7://RackPreset/Factory/Guitar Rig 7 Pro/{FUNK['name']}")

    def test_without_a_deck_the_tape_deck_stays(self):
        """Um preset aberto sozinho não tira a faixa que a pessoa deixou lá."""
        before = build_state(state_tle(), DECK, full_preset(), FUNK["name"], False)
        after = build_state(before, None, full_preset(), FUNK["name"], False)
        self.assertEqual(values(rack_of(after), "TapeDeck 1"), values(rack_of(before), "TapeDeck 1"))
        self.assertEqual(values(rack_of(after), "TapeDeck 1")["te"], values(rack_of(self.build()), "TapeDeck 1")["te"])

    def test_only_the_sound_changes(self):
        rack = rack_of(self.build())
        mark = lambda part: rack.split(f'name="{part}">')[1].split('mark="')[1].split('"')[0]
        self.assertEqual([mark(part) for part in ("Macros", "Preset Volume", "Tuner")], ["preset", "preset", "estado"])
        self.assertIn('<control mark="preset"/>', rack)

    def test_preset_with_another_indentation(self):
        """Presets montados por outros programas fecham a seção com outro recuo, ou com tudo numa linha só."""
        usual = full_rack("preset", FUNK["components"])
        for old, new in (("\n    </non-fix", "\n      </non-fix"), ("\n    </non-fix", "</non-fix"), ("\n  </realtime", "\n</realtime")):
            with self.subTest(new):
                rack = rack_of(self.build(rack=usual.replace(old, new)))
                self.assertEqual(rack.count("</non-fix-components>"), 1)
                self.assertEqual([rack.count(f'name="{name}"') for name in ("Plex", "Loop Machine Pro")], [1, 1])
                self.assertIn('<control mark="preset"/>', rack)

    def test_the_loop_machine_stays(self):
        rack = rack_of(self.build())
        self.assertIn('mark="da pessoa"', rack)
        self.assertEqual(rack.count('name="Loop Machine Pro"'), 1)
        own = full_rack("preset", ["Plex"], looper="do preset")      # o preset traz a dele
        rack = rack_of(self.build(rack=own))
        self.assertEqual(rack.count('name="Loop Machine Pro"'), 1)
        self.assertIn('mark="do preset"', rack)

    def test_old_preset_without_some_parts(self):
        rack = rack_of(self.build(rack=full_rack("preset", ["Plex"], old=True)))
        self.assertIn('name="Macro" value="0.1" mark="estado"', rack)
        self.assertIn('name="Plex"', rack)

    def test_track(self):
        rack = rack_of(self.build())
        deck = minidom.parseString(rack).getElementsByTagName("tapedeckbase")[0]
        self.assertEqual(deck.getAttribute("filename"), TRACK)
        self.assertEqual(values(rack, "TapeDeck 1"), {"te": "80", "tr": "-2", "iP": "1", "l": "1", "ls": "0.250000", "le": "0.500000"})
        self.assertIn('visible="true"', rack)

    def test_no_track_empties_the_deck(self):
        state = state_tle(rack=full_rack("estado", ["Van 51"], deck='<tapedeckbase filename="D:\\Outra.mp3"/>'))
        rack = rack_of(build_state(state, Deck()))
        self.assertIn("<tapedeckbase/>", rack)
        self.assertNotIn("Outra", rack)
        self.assertIn('visible="false"', rack)               # quem não usa o Tape Deck não o ganha na tela
        self.assertEqual(parse_buffer(state_tle()).name, RIFF["name"])

    def test_tells_a_saved_sound(self):
        preset = full_preset(rack=full_rack("x", ["Plex", "Delay Man"]))
        state = lambda rack: state_tle(rack=rack)
        same = full_rack("y", ["Plex", "Delay Man"], looper="da pessoa", deck='<tapedeckbase filename="D:\\Outra.mp3"/>')
        self.assertTrue(is_saved(state(same), preset))          # a faixa e a Loop Machine não são do som
        self.assertTrue(is_saved(state(same.replace("0.5", "0.500001")), preset))
        self.assertTrue(is_saved(state(same), full_preset(rack=full_rack("x", ["Plex", "Delay Man"], old=True))))
        for change in (("1.000000", "0.000000"), ('value="0.5"', 'value="0.7"'), ("Delay Man", "Outro")):      # pedal, volume, componente
            with self.subTest(change):
                self.assertFalse(is_saved(state(same.replace(*change)), preset))
        with self.assertRaises(ValueError):
            is_saved(tle(), preset)

    def test_unknown_shape_is_refused(self):
        for state in (b"", b"\0" * 100, tle(), state_tle(rack="<gr-instrument-chunk></gr-instrument-chunk>")):
            with self.subTest(len(state)), self.assertRaises(ValueError):
                build_state(state, DECK, full_preset(), "X", False)
        with self.assertRaises(ValueError):
            build_state(state_tle(), DECK, ngrr(), "X", False)      # preset sem as partes esperadas


if __name__ == "__main__":
    unittest.main()
