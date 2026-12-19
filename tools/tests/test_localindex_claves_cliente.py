"""The client reads some OBJ keys from <lang>_localindex.dat that only reach it
if generar_localindex.py whitelists them. Campfire smoke (OBJ63
CreaParticulaPiso=355, official pack 2026-12-09) was lost this way."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GEN = ROOT / "tools" / "generar_localindex.py"
LANGS = ("sp", "en", "pt", "fr", "it")


def obj_whitelist():
    text = GEN.read_text(encoding="utf-8")
    block = re.search(r'"OBJ":\s*\[(.*?)\]', text, re.S).group(1)
    return set(re.findall(r'"(\w+)"', block))


def obj_section(path, obj):
    text = path.read_bytes().decode("cp1252")
    m = re.search(r"(?ms)^\[OBJ%d\]\r?\n(.*?)(?=^\[|\Z)" % obj, text)
    return m.group(1) if m else ""


class ClientObjKeys(unittest.TestCase):
    def test_floor_particle_and_light_keys_are_whitelisted(self):
        wl = obj_whitelist()
        for key in ("CreaParticulaPiso", "CreaLuz"):
            self.assertIn(key, wl)

    def test_campfire_floor_particle_in_dat_and_every_localindex(self):
        self.assertRegex(obj_section(ROOT / "Dat" / "obj.dat", 63), r"(?m)^CreaParticulaPiso=355\r?$")
        for lang in LANGS:
            with self.subTest(lang=lang):
                section = obj_section(ROOT / "init" / f"{lang}_localindex.dat", 63)
                self.assertRegex(section, r"(?m)^CreaParticulaPiso=355\r?$")


if __name__ == "__main__":
    unittest.main()
