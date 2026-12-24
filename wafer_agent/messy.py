"""The second note set typed badly, with real maintenance records in between (docs/messy-notes-plan.md).

  python -m wafer_agent.messy                          show the notes with typing errors
  python -m wafer_agent.messy add gold_release.json    draw one real record per scenario into messy_real.json

No person has to be asked: code makes the typing errors, and the records come from MaintIE, a public set of work orders that
technicians wrote (MIT licence, github.com/nlp-tlp/maintie).
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from wafer_sim.rng import Rng

REAL = Path(__file__).with_name("messy_real.json")
P_WORD = 0.2           # share of the longer words that get one typing error


def type_badly(text, seed):
    """Swapped, missing and doubled letters, dropped apostrophes, sloppy chamber names. Numbers are never changed."""
    rng = Rng(seed)
    if rng.uniform() < 0.5:
        text = text.lower()
    text = text.replace("'", "").replace("\u2019", "")

    def word(m):
        w = m.group()
        if len(w) < 4 or rng.uniform() >= P_WORD:
            return w
        i = 1 + int(rng.uniform() * (len(w) - 2)) % (len(w) - 2)          # the first and last letter stay
        kind = int(rng.uniform() * 3) % 3
        if kind == 0:
            return w[:i] + w[i + 1] + w[i] + w[i + 2:]
        return w[:i] + w[i + 1:] if kind == 1 else w[:i] + w[i] + w[i:]

    text = re.sub(r"[A-Za-z]+(?![A-Za-z0-9-])", word, text)
    return re.sub(r"\b(PM|pm)(\d)", lambda m: ("pm" + m[2], "PM " + m[2], m[0])[int(rng.uniform() * 3) % 3], text)


def real_lines():
    return json.loads(REAL.read_text(encoding="utf-8")) if REAL.exists() else []


def draw(records, n, seed=20261230):
    """n different records of three or more words, without the set's <id> or <num> marks. Nobody picks by hand."""
    pool = sorted({r["text"].strip() for r in records if len(r["text"].split()) >= 3 and "<" not in r["text"]})
    rng, out = Rng(seed), []
    while len(out) < n:
        out.append(pool.pop(int(rng.uniform() * len(pool)) % len(pool)))
    return out


if __name__ == "__main__":
    from .scenarios import MESSY
    if sys.argv[1:2] == ["add"]:
        REAL.write_text(json.dumps(draw(json.loads(Path(sys.argv[2]).read_text(encoding="utf-8")), len(MESSY)), indent=1), encoding="utf-8")
        print(f"wrote {REAL.name}")
    else:
        for sc in MESSY:
            for note in sc.notes:
                print(f"{sc.id} t={note.t:.0f} {note.text}")
