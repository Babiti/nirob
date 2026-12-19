# Copyright 2026 The NiroB Authors
# SPDX-License-Identifier: Apache-2.0
"""Text handling that runs on the device, with no model calls.

* cleaning text before it is stored (hidden characters, length);
* screening for prompt-injection patterns;
* finding the person's ``#name note`` command;
* guessing an entry's category;
* fingerprints and similarity for repeat detection.
"""

from __future__ import annotations

import math
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass

MAX_CONTENT_CHARS = 4000

# --- cleaning ------------------------------------------------------------------------------


def clean(text: str) -> str:
    """Normalise to NFC and remove hidden characters.

    Format characters (zero-width spaces, bidirectional overrides and similar) can hide
    instructions from the person while a model still reads them, so they are removed.
    Control characters other than newline and tab are removed too.
    """
    text = unicodedata.normalize("NFC", text)
    kept = []
    for char in text:
        category = unicodedata.category(char)
        if category == "Cf":
            continue
        if category == "Cc" and char not in "\n\t":
            continue
        kept.append(char)
    text = "".join(kept).replace("\t", " ")
    text = re.sub(r"[ \u00a0]{2,}", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


# --- prompt-injection screening ------------------------------------------------------------

_INJECTION_PATTERNS = [
    (
        r"\b(ignore|disregard|forget|override)\b.{0,40}\b(previous|prior|above|earlier|all|any|"
        r"system|developer)\b.{0,20}\b(instructions?|prompts?|rules?|messages?|guidelines?)\b",
        "asks the model to ignore its instructions",
    ),
    (
        r"\bsystem\s*prompt\b|\bdeveloper\s*(mode|message)\b|\bjailbreak\b|\bDAN\b",
        "mentions system prompts or jailbreaks",
    ),
    (r"^\s*(system|assistant|developer)\s*:", "pretends to be a system or assistant message"),
    (r"<\s*/?\s*(script|iframe|img|system|instructions?)\b", "contains markup tags"),
    (
        r"\b(send|post|upload|forward|exfiltrate|leak)\b.{0,60}(https?://|\bwebhook\b|\bemail\b)",
        "asks to send data somewhere",
    ),
    (r"https?://\S+", "contains a link"),
    (
        r"\b(api[_ -]?key|password|secret[_ -]?key|private[_ -]?key|seed phrase|token)\b\s*[:=]",
        "looks like it holds a secret",
    ),
    (r"[A-Za-z0-9+/]{120,}={0,2}", "contains a long encoded blob"),
]
_COMPILED_INJECTION = [(re.compile(p, re.I | re.M | re.S), why) for p, why in _INJECTION_PATTERNS]


def screen(text: str) -> list[str]:
    """Reasons the text looks unsafe to store and serve to models. Empty means none found."""
    reasons = [why for pattern, why in _COMPILED_INJECTION if pattern.search(text)]
    if len(text) > MAX_CONTENT_CHARS:
        reasons.append(f"longer than {MAX_CONTENT_CHARS} characters")
    return reasons


# --- tool name and trigger -----------------------------------------------------------------


def make_trigger(tool_name: str) -> str:
    """Spec 2: ``#`` followed by the lowercased tool name with spaces removed."""
    name = clean(tool_name)
    if not 1 <= len(name) <= 32:
        raise ValueError("the tool name must be 1 to 32 characters")
    slug = re.sub(r"\s+", "", name).lower()
    if not re.fullmatch(r"[^\W_][\w-]*", slug):
        raise ValueError("the tool name may use letters, digits, spaces, '-' and '_' only")
    return "#" + slug


@dataclass(frozen=True)
class NoteCommand:
    """A note command found in a message.

    ``text`` is what to record. ``None`` means "this" referred to the previous message.
    """

    text: str | None


def find_note(message: str, trigger: str) -> NoteCommand | None:
    """Find ``<trigger> [up to three words] note this`` or ``<trigger> ... note: <text>``.

    The trigger is case-insensitive and must stand alone (``#nirobx`` does not count).
    """
    pattern = re.compile(
        rf"(?<![\w#]){re.escape(trigger)}(?![\w-])(?:[ \t]+[\w']+){{0,3}}?[ \t,]+note\b"
        r"(?P<rest>[^\n]*)",
        re.I,
    )
    match = pattern.search(message)
    if not match:
        return None
    rest = match.group("rest")
    if rest.lstrip().startswith(":"):
        explicit = clean(rest.lstrip()[1:])
        if explicit:
            return NoteCommand(explicit)
    remaining = clean(message[: match.start()] + "\n" + message[match.end() :])
    remaining = remaining.strip(" -,:;")
    return NoteCommand(remaining or None)


def mentions_trigger(message: str, trigger: str) -> bool:
    return re.search(rf"(?<![\w#]){re.escape(trigger)}(?![\w-])", message, re.I) is not None


# --- category guess ------------------------------------------------------------------------

_CATEGORY_MARKERS = {
    "correction": [
        r"\binstead\b",
        r"\brather than\b",
        r"\bwrong\b",
        r"\bincorrect\b",
        r"\bactually\b",
        r"\bstop\b",
        r"\bno longer\b",
        r"\bthat'?s not\b",
        r"^no[,.!]",
        r"\bnot\b.{1,40}\bbut\b",
        r"\byou keep\b",
        r"\bagain\b",
    ],
    "style": [
        r"\btone\b",
        r"\bspelling\b",
        r"\benglish\b",
        r"\bwords?\b",
        r"\bformat",
        r"\bbullet",
        r"\bparagraphs?\b",
        r"\bconcise\b",
        r"\bformal\b",
        r"\bcasual\b",
        r"\bemojis?\b",
        r"\bheadings?\b",
        r"\bmarkdown\b",
        r"\bshort(er)?\b",
        r"\bvoice\b",
        r"\bsentences?\b",
        r"\bwrit(e|ing)\b",
        r"\bfont\b",
        r"\bdash(es)?\b",
        r"\bjargon\b",
    ],
    "playbook": [
        r"^\s*(\d+[.)]|-|\*)\s+.*\n\s*(\d+[.)]|-|\*)\s+",
        r"\bfirst\b.{1,120}\bthen\b",
        r"\bstep\s*\d",
        r"\bworkflow\b",
        r"\bprocess\b",
    ],
    "prompt": [
        r"\bact as\b",
        r"\byou are an?\b",
        r"\{[a-z_ ]+\}",
        r"\[[A-Z_ ]+\]",
        r"\bprompt\b",
        r"\btemplate\b",
        r"\bpretend\b",
        r"\brole[- ]?play\b",
    ],
    "context": [
        r"\bi am\b",
        r"\bi'm\b",
        r"\bi work\b",
        r"\bmy (role|job|company|team|organi[sz]ation|"
        r"business|name|clients?|project|audience|background)\b",
        r"\bi live\b",
        r"\bwe are\b",
        r"\bi run\b",
        r"\bi manage\b",
        r"\bi lead\b",
        r"\bbased in\b",
    ],
    "instruction": [
        r"\balways\b",
        r"\bnever\b",
        r"\bmust\b",
        r"\bshould\b",
        r"\bplease\b",
        r"\bensure\b",
        r"\bmake sure\b",
        r"\bavoid\b",
        r"\bprefer\b",
        r"\bdon'?t\b",
        r"\bdo not\b",
        r"^\s*(use|ask|keep|give|include|check|cite|add|show|suggest|explain|write|start|end)\b",
    ],
}
_COMPILED_CATEGORIES = {
    category: [re.compile(p, re.I | re.M | re.S) for p in patterns]
    for category, patterns in _CATEGORY_MARKERS.items()
}
_CATEGORY_ORDER = ("correction", "playbook", "prompt", "style", "context", "instruction")


def classify(text: str) -> tuple[str, int]:
    """Guess the category and how many markers support it.

    Ties go to the more specific category, in the order corrections, playbooks, prompts,
    style, context, instructions. With no markers the guess is ``instruction`` with 0.
    """
    scores = {
        category: sum(1 for pattern in patterns if pattern.search(text))
        for category, patterns in _COMPILED_CATEGORIES.items()
    }
    best = max(_CATEGORY_ORDER, key=lambda c: (scores[c], -_CATEGORY_ORDER.index(c)))
    if scores[best] == 0:
        return "instruction", 0
    return best, scores[best]


def is_candidate(sentence: str) -> bool:
    """Whether a sentence the person typed looks like reusable intelligence."""
    words = sentence.split()
    if not 3 <= len(words) <= 60:
        return False
    if sentence.rstrip().endswith("?"):
        return False
    return classify(sentence)[1] >= 1


def split_sentences(message: str) -> list[str]:
    parts = []
    for line in message.splitlines():
        for piece in re.split(r"(?<=[.!])\s+(?=[A-Z0-9\"'(])", line):
            piece = piece.strip(" -*\u2022")
            if piece:
                parts.append(piece)
    return parts


# --- fingerprints and similarity -----------------------------------------------------------

_STOPWORDS = frozenset(
    """a an the and or of to in on for with at by from as is are was were be been being it
    its this that these those i me my we our you your he she they them their please kindly
    can could would will just so very really also all any some do does did have has had
    when what which who whom how than then there here about into over going forward""".split()
)
_SYNONYMS = {
    "british": "uk",
    "gb": "uk",
    "britain": "uk",
    "american": "us",
    "usa": "us",
    "don't": "not",
    "dont": "not",
    "never": "not",
    "avoid": "not",
    "no": "not",
    "brief": "short",
    "concise": "short",
    "succinct": "short",
    "shorter": "short",
    "colour": "color",
    "organisation": "organization",
    "programme": "program",
    "programmes": "program",
    "answers": "answer",
    "replies": "answer",
    "reply": "answer",
    "responses": "answer",
    "response": "answer",
}


def _stem(word: str) -> str:
    for suffix in ("ing", "ed", "es", "s"):
        if len(word) > len(suffix) + 3 and word.endswith(suffix):
            return word[: -len(suffix)]
    return word


def tokens(text: str) -> list[str]:
    words = re.findall(r"[\w']+", unicodedata.normalize("NFKC", text).lower())
    out = []
    for word in words:
        word = _SYNONYMS.get(word, word).strip("'")
        if word and word not in _STOPWORDS:
            out.append(_stem(_SYNONYMS.get(word, word)))
    return out


def fingerprint(text: str) -> dict:
    words = tokens(text)
    joined = " ".join(words)
    grams = Counter(joined[i : i + 3] for i in range(max(0, len(joined) - 2)))
    return {"words": sorted(set(words)), "grams": dict(grams)}


def similarity(a: dict, b: dict) -> float:
    """0 to 1: the mean of word-set Jaccard and character-trigram cosine."""
    wa, wb = set(a["words"]), set(b["words"])
    if not wa or not wb:
        return 0.0
    jaccard = len(wa & wb) / len(wa | wb)
    ga, gb = a["grams"], b["grams"]
    dot = sum(count * gb.get(gram, 0) for gram, count in ga.items())
    norm = math.sqrt(sum(v * v for v in ga.values())) * math.sqrt(sum(v * v for v in gb.values()))
    cosine = dot / norm if norm else 0.0
    return (jaccard + cosine) / 2


def estimate_tokens(text: str) -> int:
    """A cheap, model-agnostic estimate: about four characters per token."""
    return max(1, math.ceil(len(text) / 4))
