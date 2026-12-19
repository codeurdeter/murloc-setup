"""WASAPI input/output pairing; no changes to Windows' default audio device."""
import re
import unicodedata

GENERIC = set("microphone microphones micro array headset headphones headphone speakers speaker audio input output hands free ag hf stereo realtek bluetooth device peripherique haut parleurs casque ecouteurs windows system32 drivers bthhfenum sys".split())

def tokens(name):
    name = unicodedata.normalize("NFKD", name.lower())
    return set(re.findall(r"[a-z0-9]+", name)) - GENERIC

def choose_output(source, outputs, overrides=None):
    """Return output index or None; unknown external input must not leak to speakers."""
    if not source:
        return None
    for pattern, target in (overrides or {}).items():
        if pattern.casefold() in source.casefold():
            matches = [i for i, n in outputs.items() if target.casefold() in n.casefold()]
            return matches[0] if len(matches) == 1 else None
    s = source.casefold()
    if "realtek" in s or "microphone intégré" in s:
        for i, name in outputs.items():
            n = name.casefold()
            if "realtek" in n and ("speaker" in n or "haut-parleur" in n):
                return i
        return None
    src = tokens(source)
    scores = []
    for i, name in outputs.items():
        overlap = src & tokens(name)
        if overlap:
            n = name.casefold()
            handsfree = int(("hands-free" in s or "headset" in s) and ("hands-free" in n or "headset" in n))
            scores.append((len(overlap), handsfree, i))
    scores.sort(reverse=True)
    if not scores or (len(scores)>1 and scores[0][:2] == scores[1][:2]):
        return None
    return scores[0][2]
