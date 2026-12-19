"""
Check that every server message id has a text in the 5 languages.

For every `Public Const MSG_* As Integer|Long = N` in the server's modMessageIDs.bas with N <= --max,
the 5 init/<lang>_LocalMsg.dat sources and the 5 generated init/<lang>_localindex.dat must hold a
non-empty MsgN, and the placeholders (the set of ¬1, ¬2...) must be the same in the 5 languages.

Ids the client never looks up are listed in TEXTLESS with the reason.

Usage: python -I tools/verificar_textos_msg.py [--recursos DIR] [--ids FILE] [--max N]
Exit code 0 = OK, 1 = problems found (listed on stdout).
"""

from __future__ import annotations

import argparse
import os
import re
import sys

LANGS = ["sp", "en", "pt", "fr", "it"]

# id -> why it needs no text
TEXTLESS = {
    2266: "MSG_DYNAMIC_MESSAGE_BOX: the client shows strExtra as is and never reads Msg2266 "
          "(dev/client/CODIGO/modLocale.bas, Locale_Parse_ServerMessage)",
}
_BLANKED = "blanked on purpose in sp/en (Recursos 70eb632c: hunger/thirst/stamina texts are dead)"
TEXTLESS.update({n: _BLANKED for n in [921, 1260, 1875] + list(range(1895, 1906)) + list(range(1913, 1918))})

# Placeholder mismatches that already existed when this check was written (2026-12-18, mostly
# machine-translated pt/fr/it lines that lost a ¬n). Reported as WARN; any other mismatch fails.
KNOWN_PLACEHOLDER_GAPS = frozenset([
    29, 32, 33, 110, 186, 187, 197, 198, 199, 200, 203, 388, 390, 391, 522, 958, 1107, 1220, 1221,
    1281, 1291, 1293, 1345, 1346, 1380, 1381, 1385, 1422, 1426, 1427, 1441, 1448, 1458, 1467, 1473,
    1492, 1501, 1502, 1508, 1518, 1530, 1548, 1593, 1594, 1595, 1613, 1615, 1617, 1625, 1627, 1628,
    1633, 1635, 1636, 1638, 1642, 1647, 1650, 1672, 1674, 1695, 1696, 1699, 1704, 1705, 1707, 1710,
    1713, 1715, 1720, 1727, 1744, 1746, 1788, 1808, 1816, 1817, 1821, 1822, 1825, 1827, 1829, 1846,
    1849, 1851, 1854, 1858, 1870, 1884, 1890, 1894, 1908, 1909, 1910, 1918, 1919, 1920, 1921, 1922,
    1923, 1924, 1951, 1957, 1961, 1962, 1963, 1966, 1993, 1994, 2041,
])

CONST_RE = re.compile(r"^\s*Public\s+Const\s+(MSG_\w+)\s+As\s+(?:Integer|Long)\s*=\s*(\d+)", re.I | re.M)
MSG_RE = re.compile(r"^\s*Msg(\d+)\s*=(.*)$", re.I)
PLACEHOLDER_RE = re.compile("¬(\\d+)")


def find_ci(folder: str, name: str) -> str | None:
    for entry in os.listdir(folder):
        if entry.lower() == name.lower():
            return os.path.join(folder, entry)
    return None


def read_cp1252(path: str) -> str:
    with open(path, "rb") as f:
        return f.read().decode("cp1252")


def message_constants(ids_path: str, max_id: int) -> dict[int, str]:
    found: dict[int, str] = {}
    for name, value in CONST_RE.findall(read_cp1252(ids_path)):
        n = int(value)
        if n <= max_id:
            found.setdefault(n, name)
    return found


def read_msgs(path: str, section_suffix: str | None = None) -> dict[int, str]:
    """MsgN=text lines. With section_suffix only inside a [..<suffix>] section (localindex)."""
    msgs: dict[int, str] = {}
    inside = section_suffix is None
    for line in read_cp1252(path).splitlines():
        s = line.strip()
        if s.startswith("["):
            if section_suffix is not None:
                inside = s.upper().rstrip("]").endswith(section_suffix)
            continue
        if not inside:
            continue
        m = MSG_RE.match(line)
        if m:
            msgs[int(m.group(1))] = m.group(2).strip()
    return msgs


def check(recursos: str, ids_path: str, max_id: int, warnings: list[str] | None = None) -> list[str]:
    init = os.path.join(recursos, "init")
    consts = message_constants(ids_path, max_id)
    wanted = sorted(n for n in consts if n not in TEXTLESS)
    problems: list[str] = []
    if warnings is None:
        warnings = []
    sources: dict[str, dict[int, str]] = {}
    for lang in LANGS:
        for kind, fname, suffix in (("LocalMsg", f"{lang}_LocalMsg.dat", None),
                                    ("localindex", f"{lang}_localindex.dat", "_MSG")):
            path = find_ci(init, fname)
            if path is None:
                problems.append(f"MISSING FILE init/{fname}")
                continue
            msgs = read_msgs(path, suffix)
            if kind == "LocalMsg":
                sources[lang] = msgs
            empty = [n for n in wanted if not msgs.get(n)]
            if empty:
                problems.append(f"NO TEXT {os.path.basename(path)}: "
                                + ", ".join(f"{n} ({consts[n]})" for n in empty))
    if len(sources) == len(LANGS):
        for n in wanted:
            sets = {lang: frozenset(PLACEHOLDER_RE.findall(sources[lang].get(n, ""))) for lang in LANGS}
            if any(sources[lang].get(n) for lang in LANGS) and len(set(sets.values())) > 1:
                detail = " ".join(f"{lang}={sorted(sets[lang], key=int)}" for lang in LANGS)
                line = f"PLACEHOLDERS Msg{n} ({consts[n]}): {detail}"
                (warnings if n in KNOWN_PLACEHOLDER_GAPS else problems).append(line)
    return problems


def main(argv: list[str] | None = None) -> int:
    here = os.path.dirname(os.path.abspath(__file__))
    recursos_default = os.path.dirname(here)
    ids_default = os.path.join(os.path.dirname(recursos_default), "server", "Codigo", "modMessageIDs.bas")
    p = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    p.add_argument("--recursos", default=recursos_default)
    p.add_argument("--ids", default=ids_default)
    p.add_argument("--max", type=int, default=2392)
    a = p.parse_args(argv)
    warnings: list[str] = []
    problems = check(a.recursos, a.ids, a.max, warnings)
    out = sys.stdout
    if hasattr(out, "reconfigure"):
        out.reconfigure(encoding="utf-8")
    for line in problems:
        print(line)
    print(f"{'FAIL' if problems else 'OK'}: {len(problems)} problem(s), {len(warnings)} known placeholder "
          f"gap(s) (WARN); ids <= {a.max}, textless by design: {sorted(TEXTLESS)}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
