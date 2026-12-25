"""
uiwords.py - understand "move around the app" sentences: open a screen, control the window, press a button.

WHY: the old rule needed an almost exact sentence, so "go to the clips tab again" or "go to the teacher tab"
     fell through to the AI, which sometimes answered "done" without doing anything.
HOW: first remove chatty words ("okay", "now", "again", "please"), then match short command shapes.
     Only whole sentences match, so normal commands ("delete all clips") are never taken over.
HOW TO IMPROVE: add the words Whisper mishears to SCREENS; add new chatty words to _LEAD and _TAIL.
"""
import re

# Every word people use for a screen -> the screen's real name in the page (data-view="...").
SCREENS = {
    "create": "create", "home": "create",
    "clip": "clips", "clips": "clips", "clipping": "clips", "shorts": "clips",
    "find": "find", "finder": "find", "search": "find",
    "editor": "editor", "edit": "editor", "editing": "editor", "studio": "editor",
    "teach": "teach", "teacher": "teach", "teaching": "teach", "training": "teach",
    "ask": "ask", "ask forge": "ask", "forge": "ask", "chat": "ask", "ai": "ask", "agent": "ask",
    "assistant": "ask", "ai assistant": "ask", "forge assistant": "ask", "ai agent": "ask",
    "activity": "activity", "settings": "settings", "setting": "settings",
}

_LEAD = re.compile(r"^(?:(?:okay|ok|so|now|and|then|um+|uh+|hey|hi|please|forge|jarvis|ultron|also|just)\b[, ]*|"
                   r"(?:can|could|will|would) you (?:please )?|i (?:want|need)(?: you)? to |i would like(?: you)? to )", re.I)
_TAIL = re.compile(r"[, ]*\b(?:again|please|now|once more|one more time|for me|too|forge|thank you|thanks)$", re.I)
_GO = (r"(?:open|go|go to|go back to|go into|switch to|switch over to|change to|move to|show(?: me)?|take me to|"
       r"bring up|jump to|navigate to|head to|return to)")
_PAGE = r"(?: screen| tab| page| section| view| panel)"
_NAMES = "|".join(sorted((re.escape(k) for k in SCREENS), key=len, reverse=True))
_MENUS = r"(file|edit|view|clip|sequence|effects|window|help)"
_WHAT = r"(?: (?:the )?(?:window|app|application|screen|shortsforge))?"


def tidy(text: str) -> str:
    """Lower-case the sentence and strip chatty words from both ends."""
    out = " ".join(str(text or "").split()).lower().strip(" .!?,")
    for _ in range(6):                                  # they can be stacked: "okay now can you please ..."
        before = out
        out = _TAIL.sub("", _LEAD.sub("", out)).strip(" .!?,")
        if out == before:
            break
    return out


def request(text: str):
    """Return a window / press / screen intent, or None so the older rules can try."""
    low = tidy(text)
    if not low or len(low) > 70:
        return None

    if re.fullmatch(r"(?:maximi[sz]e|restore|make (?:it |the window )?(?:full ?screen|bigger)|full ?screen)" + _WHAT, low):
        return {"intent": "window", "action": "max"}
    if re.fullmatch(r"(?:minimi[sz]e|hide)(?: (?:the )?(?:window|app|application|shortsforge))?", low) and low != "hide":
        return {"intent": "window", "action": "min"}
    if re.fullmatch(r"(?:close|quit|exit) (?:the )?(?:window|app|application|shortsforge)", low):
        return {"intent": "window", "action": "close"}

    m = re.fullmatch(r"(?:open|show)(?: me)?(?: the)? " + _MENUS + r" menu", low)
    if m:
        return {"intent": "press", "label": "", "menu": m.group(1)}
    m = re.fullmatch(r"(?:click|press|tap|choose|select|use)(?: on)?(?: the)? (.+?) (?:from|in|on) (?:the )?" + _MENUS + r" menu", low)
    if m:
        return {"intent": "press", "label": m.group(1), "menu": m.group(2)}
    m = re.fullmatch(r"(?:click|tap)(?: on)?(?: the)? (.+?)(?: button)?|press(?: the)? (.+?) button", low)
    if m:
        return {"intent": "press", "label": m.group(1) or m.group(2), "menu": ""}

    m = re.fullmatch(_GO + r"(?: the| my)? (" + _NAMES + r")(" + _PAGE + r")?", low)
    if m:
        word, page = m.group(1), m.group(2)
        # "show my clips" (no word "tab") keeps its old meaning: list the clips in the chat.
        if not page and low.startswith(("show", "bring up")) and word in ("clips", "clip", "shorts", "create", "find", "activity"):
            return None
        return {"intent": "screen", "screen": SCREENS[word]}
    return None


_CLAIM = re.compile(r"\b(?:switched|opened|navigated|moved|gone|went|taken you|changed)\b[^.\n]{0,50}"
                    r"\b(?:tab|screen|page|window|menu|view)\b|"
                    r"\b(?:maximi[sz]ed|minimi[sz]ed)\b", re.I)


def honest(reply: str, ui: list) -> str:
    """If the AI says it changed the screen but sent no instruction to the page, say so plainly."""
    if ui or not _CLAIM.search(reply or ""):
        return reply
    return ("I did not change the screen: I could not turn that into an action. "
            "Try \"go to the clips tab\", \"open the file menu\" or \"click export\".")
