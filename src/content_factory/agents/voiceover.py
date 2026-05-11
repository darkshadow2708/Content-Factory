"""Voiceover Agent — synthesizes narration and derives KARAOKE word-level
caption cues from char-level timings. Words wrapped in **bold** in the script
are flagged for visual emphasis (yellow flash) at render time.
"""
from __future__ import annotations

from ..state import CaptionCue, FactoryState
from ..tools.tts import synthesize
from ..utils.logging import get_logger

log = get_logger(__name__)

# Group up to N words per cue for readability on a phone screen.
# 2 words = punchy, very TikTok-native. Use 1 for max impact, 3 for slower content.
_WORDS_PER_CUE = 2


def _build_word_cues(text: str, char_timings: list[dict], emph_words: set[str]) -> list[CaptionCue]:
    """Group char timings into word-level cues.

    A word ends when we hit whitespace OR sentence-ending punctuation. We
    then group _WORDS_PER_CUE consecutive words into one cue. If any word
    in the group matches the emphasized set (case-insensitive, alpha-only),
    the whole cue is flagged for emphasis.
    """
    cues: list[CaptionCue] = []
    if not char_timings:
        return cues

    words: list[tuple[float, float, str]] = []  # (start, end, word)
    cur: list[str] = []
    cur_start: float | None = None
    cur_end: float = 0.0

    def _close_word():
        nonlocal cur, cur_start, cur_end
        w = "".join(cur).strip()
        if w and cur_start is not None:
            words.append((cur_start, cur_end, w))
        cur = []
        cur_start = None

    for ct in char_timings:
        ch = ct["char"]
        if ch.isspace():
            _close_word()
            continue
        if cur_start is None:
            cur_start = ct["start_s"]
        cur.append(ch)
        cur_end = ct["end_s"]
        # Sentence-end punctuation: keep as part of current word, then flush
        if ch in ".!?,;:":
            _close_word()
    _close_word()

    # Group words → cues
    def _norm(w: str) -> str:
        return "".join(c for c in w.lower() if c.isalnum())

    for i in range(0, len(words), _WORDS_PER_CUE):
        group = words[i : i + _WORDS_PER_CUE]
        if not group:
            continue
        start = group[0][0]
        end = group[-1][1]
        text_chunk = " ".join(w for _, _, w in group)
        emph = any(_norm(w) in emph_words for _, _, w in group)
        cues.append(CaptionCue(start_s=start, end_s=end, text=text_chunk, emphasis=emph))
    return cues


# Sync tuning:
#  - lead bias: edge-tts often reports word offsets ~80ms early (boundary fires
#    when the engine starts *preparing* the word, not when audible)
#  - min duration: avoid flickery <0.30s flashes
#  - extend to next: stretch each cue to the next cue's start so the caption
#    stays on screen through tiny silent gaps between words. Capped to avoid
#    one cue covering an entire sentence pause.
_LEAD_BIAS_S = 0.06       # delay caption start by 60ms to feel synced
_MIN_CUE_S = 0.35
_MAX_GAP_FILL_S = 0.45    # only fill gaps shorter than this


def _polish_cues(cues: list[CaptionCue], total_duration: float) -> list[CaptionCue]:
    """Apply lead-bias, minimum duration, and gap-fill so captions feel locked
    to the voiceover instead of appearing slightly early and disappearing in
    silent micro-gaps."""
    if not cues:
        return cues
    polished: list[CaptionCue] = []
    for c in cues:
        s = max(0.0, c.start_s + _LEAD_BIAS_S)
        e = max(s + _MIN_CUE_S, c.end_s + _LEAD_BIAS_S)
        polished.append(CaptionCue(start_s=s, end_s=e, text=c.text, emphasis=c.emphasis))
    # Extend each cue to (next.start) when the gap is small
    for i in range(len(polished) - 1):
        gap = polished[i + 1].start_s - polished[i].end_s
        if 0 < gap <= _MAX_GAP_FILL_S:
            polished[i].end_s = polished[i + 1].start_s
    # Final cue: extend to track end if we know it
    if total_duration and polished[-1].end_s < total_duration:
        polished[-1].end_s = min(polished[-1].end_s + _MAX_GAP_FILL_S, total_duration)
    return polished


def run(state: FactoryState) -> FactoryState:
    script = state["script"]
    text = script.full_narration  # already strips ** markers
    emph_words = script.emphasized_words
    log.info("[voiceover] %d chars, %d emphasized words", len(text), len(emph_words))

    out = state["output_dir"] / "voiceover.mp3"
    result = synthesize(text, out)
    cues = _build_word_cues(text, result.char_timings, emph_words)
    cues = _polish_cues(cues, result.duration_s)
    n_emph = sum(1 for c in cues if c.emphasis)
    log.info(
        "[voiceover] %.2fs, %d karaoke cues (%d emphasized, +%dms lead bias, gap-fill <%dms)",
        result.duration_s, len(cues), n_emph,
        int(_LEAD_BIAS_S * 1000), int(_MAX_GAP_FILL_S * 1000),
    )

    return {
        "voiceover_path": result.audio_path,
        "voiceover_duration_s": result.duration_s,
        "captions": cues,
    }

