"""
Tests for verificar_textos_msg.py (merge oficial E7-1).

The checker must go red when a message id that the server sends has no text in one of the 5
LocalMsg/localindex files, or when the placeholders (¬n) differ between languages, and stay green
for ids marked textless by design.
"""

from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import verificar_textos_msg as ver

IDS_BAS = "\r\n".join([
    "Public Const MSG_ONE As Integer = 10",
    "Public Const MSG_TWO     As Long = 20",
    "Public Const MSG_DYNAMIC_MESSAGE_BOX As Integer = 2266",
    "Public Const MSG_ABOVE_MAX As Integer = 5000",
    "",
])

TEXTS = {
    "sp": {10: "Hola ¬1.", 20: "Chau."},
    "en": {10: "Hello ¬1.", 20: "Bye."},
    "pt": {10: "Ola ¬1.", 20: "Tchau."},
    "fr": {10: "Salut ¬1.", 20: "Au revoir."},
    "it": {10: "Ciao ¬1.", 20: "Arrivederci."},
}


def write(path: str, text: str) -> None:
    with open(path, "w", encoding="cp1252", newline="") as f:
        f.write(text)


def build(root: str, texts: dict[str, dict[int, str]]) -> tuple[str, str]:
    init = os.path.join(root, "init")
    os.makedirs(init)
    for lang, msgs in texts.items():
        body = "".join(f"Msg{n}={t}\r\n" for n, t in sorted(msgs.items()))
        write(os.path.join(init, f"{lang.upper()}_LocalMsg.dat"),
              f"[INIT]\r\nNumLocale{lang.upper()}_Msg=20\r\n\r\n[{lang.upper()}_MSG]\r\n{body}")
        write(os.path.join(init, f"{lang}_localindex.dat"),
              f"[INIT]\r\nNUMLOCALEMSG=20\r\n\r\n[{lang.upper()}_MSG]\r\n{body}\r\n[OBJ1]\r\nMsg10=not a message\r\n")
    ids = os.path.join(root, "modMessageIDs.bas")
    write(ids, IDS_BAS)
    return root, ids


def copy_texts() -> dict[str, dict[int, str]]:
    return {lang: dict(msgs) for lang, msgs in TEXTS.items()}


class VerificarTextosMsgTest(unittest.TestCase):
    def test_complete_set_is_green(self):
        with TemporaryDirectory() as tmp:
            rec, ids = build(tmp, copy_texts())
            self.assertEqual(ver.check(rec, ids, 2392), [])

    def test_missing_text_in_one_language_is_red(self):
        texts = copy_texts()
        del texts["it"][20]
        with TemporaryDirectory() as tmp:
            rec, ids = build(tmp, texts)
            problems = ver.check(rec, ids, 2392)
        self.assertTrue(any("NO TEXT IT_LocalMsg.dat: 20 (MSG_TWO)" in p for p in problems), problems)
        self.assertTrue(any("NO TEXT it_localindex.dat: 20 (MSG_TWO)" in p for p in problems), problems)

    def test_empty_text_is_red(self):
        texts = copy_texts()
        texts["sp"][20] = ""
        with TemporaryDirectory() as tmp:
            rec, ids = build(tmp, texts)
            problems = ver.check(rec, ids, 2392)
        self.assertTrue(any("NO TEXT SP_LocalMsg.dat: 20" in p for p in problems), problems)

    def test_placeholder_mismatch_is_red(self):
        texts = copy_texts()
        texts["pt"][10] = "Ola."
        with TemporaryDirectory() as tmp:
            rec, ids = build(tmp, texts)
            problems = ver.check(rec, ids, 2392)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("PLACEHOLDERS Msg10 (MSG_ONE)", problems[0])
        self.assertIn("pt=[]", problems[0])

    def test_textless_and_above_max_ids_are_not_required(self):
        # 2266 is textless by design and 5000 is above --max: neither has text in the fixture.
        with TemporaryDirectory() as tmp:
            rec, ids = build(tmp, copy_texts())
            self.assertEqual(ver.check(rec, ids, 2392), [])
            problems = ver.check(rec, ids, 6000)
        self.assertTrue(any("5000 (MSG_ABOVE_MAX)" in p for p in problems), problems)
        self.assertFalse(any("2266" in p for p in problems), problems)

    def test_localindex_reads_only_the_msg_section(self):
        texts = copy_texts()
        with TemporaryDirectory() as tmp:
            rec, ids = build(tmp, texts)
            # Empty Msg10 inside the language section; the [OBJ1] Msg10 line must not hide it.
            p = os.path.join(rec, "init", "fr_localindex.dat")
            raw = Path(p).read_bytes().replace(b"Msg10=Salut \xac1.", b"Msg10=")
            Path(p).write_bytes(raw)
            problems = ver.check(rec, ids, 2392)
        self.assertTrue(any("NO TEXT fr_localindex.dat: 10" in p for p in problems), problems)


if __name__ == "__main__":
    unittest.main()
