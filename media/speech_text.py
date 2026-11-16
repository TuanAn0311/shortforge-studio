"""Separate spoken text from experimental non-verbal voice cues."""
import re

CUES = frozenset(("cười", "thở dài", "hắng giọng"))
TAG = re.compile(r"\[[^\[\]]*\]")


def visible_text(text: str) -> str:
    return re.sub(r"[ \t]+", " ", TAG.sub("", str(text))).strip()


def unsupported_cues(text: str) -> list[str]:
    return [m.group(0) for m in TAG.finditer(text) if m.group(0)[1:-1] not in CUES]


def visible_words(words: list[dict]) -> list[dict]:
    """Remove tags even when an aligner split a cue across several timed words."""
    texts = [str(word.get("text", "")) for word in words]
    joined = " ".join(texts)
    spans = [match.span() for match in TAG.finditer(joined)]
    result, offset = [], 0
    for word, text in zip(words, texts):
        clean = "".join(char for i, char in enumerate(text, offset)
                        if not any(start <= i < end for start, end in spans)).strip()
        if clean:
            result.append(dict(word, text=clean))
        offset += len(text) + 1
    return result
