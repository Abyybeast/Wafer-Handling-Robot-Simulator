"""The keyword reader for the two orders that agent version 7 has on top (max_busy, hold / release of a load lock).

It gives the non-AI opponent the same list of orders as the model. Written with the notes K31 to K36 and the practice notes in
view, before the new test notes had a wording. Everything else goes to note_keywords.parse_note, which stays as it was.
English only, like that one: a reader for four languages would be four sets of rules.
"""
from __future__ import annotations

import re

from .note_keywords import normalise, parse_note

_ROOM = r"(?:chambers?|pms?\b|modules?|process(?:es|ing)?|running|run\b|of them)"
_TOGETHER = r"(?:same time|at once|at a time|together|in parallel|simultaneous\w*|processing|running|busy|at any (?:moment|time))"
_MAX = [rf"\b(?:max(?:imum)?|at most|no more than|not more than|more than|up to|only|just|limit\w*(?: to)?)(?: of)? (\d|one)\b[^.;]{{0,40}}{_ROOM}[^.;]{{0,45}}{_TOGETHER}",
        rf"\b(\d|one) (?:chambers?|pms?|modules?)? ?(?:at most|max(?:imum)?|only)\b", rf"\b(\d|one) (?:chambers?|pms?|modules?) at (?:a|the same|any) time",
        rf"\b(\d)[^.;]{{0,30}}{_TOGETHER}[^.;]{{0,10}}\b(?:max(?:imum)?|at most)"]
_NOT_ALL = rf"\b(?:never|not|no)\b[^.;]{{0,20}}\b(?:all (?:3|of them)|pm1\+pm2\+pm3|3 (?:chambers|pms))\b[^.;]{{0,30}}{_TOGETHER}"
_ALL = r"\b(?:all (?:3|of them)|pm1\+pm2\+pm3|3 (?:chambers|pms))\b[^.;]{0,40}\b(?:again|ok|okay|allowed|fine|can|may)\b"
_HOLD = [r"\b(?:hold|freeze|pause|park|block|stop|suspend)(?: taking| picking| using)?(?: (?:new|wafers?|from|on|the|out|of|lot|in))* (ll[ab])\b", r"\b(ll[ab])\b (?:is |now |stays |goes |be )*(?:on hold|blocked|frozen|held|paused)",
         r"\b(?:no|not|nothing|never|leave)\b[^.;]{0,45}\b(?:out of|from|in)\b[^.;]{0,20}\b(ll[ab])\b",
         r"\b(ll[ab])\b[^.;]{0,20}\b(?:no|not|nothing)\b[^.;]{0,30}\bfrom (?:there|it)\b", r"\b(ll[ab])\b[^.;]{0,50}\b(?:no|not|nothing) (?:take |pick |touch |any |more |new )+"]
_FREE = [r"\b(ll[ab])\b(?: \w+){0,3} (?:released?|free|cleared|clear|ok|okay|good|back|open)\b", r"\b(?:release|free|resume|unblock|go ahead with|carry on with|continue with|go on with)(?: \w+){0,2} (ll[ab])\b",
         r"\b(ll[ab])\b[^.;]{0,50}\b(?:again|go on with it|go ahead)\b"]
_ORDER = r"\b(?:first|before|after|priority)\b"


def parse_note7(text, t):
    """Orders found in a note (dicts for PlanRule7.order)."""
    s = normalise(text)
    out = []
    n = next((1 if m[1] == "one" else int(m[1]) for p in _MAX for m in [re.search(p, s)] if m), None)
    if re.search(_NOT_ALL, s):
        n = 2
    if n in (1, 2):
        out.append(dict(kind="max_busy", n=n))
    elif re.search(_ALL, s):
        out.append(dict(kind="max_busy", n=3))
    later = re.search(r"\b(?:until|till)\b", s)                  # "hold LL-A until it is released"
    free = next((m for p in _FREE for m in [re.search(p, s)] if m), None) if not re.search(_ORDER, s) else None
    held = next((m for p in _HOLD for m in [re.search(p, s)] if m), None)
    if held and (later or not free or held.start() < free.start()):
        out.append(dict(kind="hold", ll="LL-" + held[1][-1].upper()))
    elif free:
        out.append(dict(kind="release", ll="LL-" + free[1][-1].upper()))
    if out:
        return out + [o for o in parse_note(text, t) if o["kind"] == "route"]
    return parse_note(text, t)
