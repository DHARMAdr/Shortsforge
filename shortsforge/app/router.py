"""
router.py - understands everyday commands WITHOUT any AI model.

WHY it exists:
    Small or offline AI models are slow and often get tool use wrong. But most of what you ask the
    app is simple and predictable: "make 5 shorts from my last video", "trim clip 2 to 0:40-1:10",
    "find where I say pricing". Rules can understand these perfectly, instantly, for free, with
    no internet. Only open questions ("write me a script", "explain...") need a real AI.

HOW it works (two steps, so it is easy to test):
    1. parse(text)   -> a small dict like {"intent": "trim", "clip": 2, "start": 40, "end": 70}
                        or None when the message is not a command (then the AI model answers).
    2. execute(...)  -> runs that intent with the same tools the AI uses, and writes a friendly reply.

COMMANDS (examples; wording is flexible):
    help / what can you do        show my projects / clips        show project <name>
    make 5 shorts from my last video        make valorant shorts with at least 2 kills
                                            make gta clips / pubg clips / x-men clips
    make shorts from https://...            trim clip 2 to 0:40-1:10
    add a clip from 1:05 to 1:40 called Big moment      find where I talk about pricing
    search all my videos for budget         status / is it done        remember that I like blur
    what do you remember / forget everything

HOW TO IMPROVE:
    - Add intents (change layout of a project, delete a clip, export all) = a new branch in parse()
      plus a new branch in execute(), plus rows in tests/test_router.py.
    - Add more phrasings or other languages to the word lists at the top.
"""

import json
import re
from pathlib import Path

from .. import ingest
from ..find import query as find_query
from . import library
from . import uiwords
from . import skills
from . import commandbook
from .assistant import mmss

NUMBER_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
                "nine": 9, "ten": 10, "twelve": 12, "fifteen": 15, "twenty": 20}
ORDINALS = {"first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5, "sixth": 6, "seventh": 7,
            "eighth": 8, "ninth": 9, "tenth": 10, "last": -1}

TIME = r"(?:\d+:\d{1,2}(?::\d{1,2})?|\d+m\d*s?|\d+(?:\.\d+)?\s*(?:seconds?|secs?|minutes?|mins?|s|m)?)"
RANGE = re.compile(rf"(?P<a>{TIME})\s*(?:to|-|–|—|until|till|and|through)\s*(?P<b>{TIME})", re.I)
START_END = re.compile(rf"start(?:s|ing)?(?:\s+at|\s+from)?\s+(?P<a>{TIME})\s*(?:,|and|then)?\s*(?:end|ends|ending|finish|stop)(?:s|ing)?(?:\s+at)?\s+(?P<b>{TIME})", re.I)
CLIP_REF = re.compile(r"\b(?:clip|short|reel|number|no\.?|#)\s*#?\s*(\d{1,2})\b|#(\d{1,2})\b", re.I)
ORDINAL_REF = re.compile(r"\b(first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|last)\s+(?:clip|short|reel|one)\b", re.I)
URL = re.compile(r"https?://\S+", re.I)

HELP_TEXT = """Here is what I can do. You can type it in your own words:

**Simple commands**
- add a video, add captions, add text hello, add music, export
- play, pause, split here, delete this, undo, zoom in, mute, speed it up, make it vertical

**Make shorts**
- make 5 shorts from my last video
- make valorant shorts with at least 2 kills
- make shorts from https://... (a video link)

**Edit clips**
- trim clip 2 to 0:40-1:10
- add a clip from 1:05 to 1:40 called Big moment

**Control the editor (by typing or by voice)**
- cut 2 to 6 minutes / keep 0:30 to 1:10 / remove 10 to 20 seconds
- split at 1:30, delete piece 2, move piece 3 to 1, close the gaps

**Routines (your own one-line commands)**
- make a routine called focus: open the editor then close the gaps
- run routine focus, list my routines, delete routine focus
- how much disk space is left
- add text "WOW" at 5 seconds, add captions to the timeline
- make the video slow motion / black and white, make it square, export in 4k at 60 fps
- add <video name> to the editor, undo, redo, export the edit
- turn web search on, call you Max, add folder D:\\Recordings

**Remember things (works offline)**
- remember that my channel is about cooking / what do you remember
- remind me to post at 6 pm / my reminders
- add goal post 3 shorts this week / my goals

**Save and combine**
- save clip 2 to my PC / save all my shorts to my PC
- combine all my shorts into one video (you can still edit it in the editor)

**Do more with clips**
- make clip 2 black and white / slow motion / add text "WOW" to clip 1
- join clips 1, 2 and 3
- find where I kill Jett  /  find my triple kills (opens the Find screen)
- delete clip 2  /  restore the clip
- find my valorant video  /  open the editor  /  dark mode

**Look around**
- show my projects  /  show project <name>
- find where I talk about pricing
- search all my videos for budget
- status (is it finished?)

**Memory**
- remember that I prefer the blur layout
- what do you remember  /  forget everything

For anything else (ideas, titles, writing, questions) I use the AI you connect in Settings."""


# ---------------------------------------------------------------------------
# Small parsing helpers
# ---------------------------------------------------------------------------
def parse_time(text: str):
    """'1:05' -> 65, '90s' -> 90, '1m30' -> 90, '2 minutes' -> 120, '45' -> 45. None if unreadable."""
    t = str(text).strip().lower().replace(" ", "")
    try:
        if ":" in t:
            total = 0.0
            for part in t.split(":"):
                total = total * 60 + float(part)
            return total
        m = re.fullmatch(r"(\d+)m(\d*)s?", t)
        if m:
            return int(m.group(1)) * 60 + (int(m.group(2)) if m.group(2) else 0)
        m = re.fullmatch(r"(\d+(?:\.\d+)?)(seconds?|secs?|s|minutes?|mins?|m)?", t)
        if m:
            value = float(m.group(1))
            return value * 60 if (m.group(2) or "").startswith("m") else value
    except ValueError:
        pass
    return None


def _count(text: str):
    """How many shorts did the user ask for? None if not said."""
    m = re.search(r"\b(\d{1,2})\s*(?:short|clip|reel|video|highlight|moment)s?\b", text)
    if m:
        return max(1, min(20, int(m.group(1))))
    m = re.search(r"\b(" + "|".join(NUMBER_WORDS) + r")\s+(?:short|clip|reel|highlight|moment)s?\b", text)
    if m:
        return NUMBER_WORDS[m.group(1)]
    m = re.search(r"\b(?:top|best)\s+(\d{1,2})\b", text)
    return max(1, min(20, int(m.group(1)))) if m else None


def _clip_number(text: str):
    """Which clip does the user mean? 1-based number, -1 for 'last', None if not said."""
    m = CLIP_REF.search(text)
    if m:
        return int(m.group(1) or m.group(2))
    m = ORDINAL_REF.search(text)
    return ORDINALS[m.group(1).lower()] if m else None


def _time_range(text: str):
    """(start, end) seconds from text like '0:40-1:10', or None."""
    cleaned = CLIP_REF.sub(" ", text)
    cleaned = ORDINAL_REF.sub(" ", cleaned)
    m = START_END.search(cleaned) or RANGE.search(cleaned)
    if not m:
        return None
    a, b = parse_time(m.group("a")), parse_time(m.group("b"))
    return (a, b) if a is not None and b is not None else None


def _title(text: str):
    """A title given as: called/titled/named X, or 'quoted'."""
    m = re.search(r"\b(?:called|titled|named|title)\s*[:=]?\s*[\"“']?(.+?)[\"”']?\s*$", text, re.I)
    if m:
        return m.group(1).strip()[:90] or None
    return None


def _quoted(text: str):
    m = re.search(r"[\"“']([^\"”']{2,80})[\"”']", text)
    return m.group(1).strip() if m else None


# Spoken word -> editor setting.
EDIT_WORDS = [
    (r"black and white|\bb&w\b|greyscale|grayscale", "filter", "black and white"),
    (r"\bwarm(?:er)?\b", "filter", "warm"), (r"\bcool(?:er)? (?:filter|look|tone)", "filter", "cool"),
    (r"\bvivid\b|more colou?rful", "filter", "vivid"), (r"\bcinematic\b", "filter", "cinematic"),
    (r"\bvintage\b", "filter", "vintage"), (r"\bsepia\b", "filter", "sepia"),
    (r"slow ?-?mo(?:tion)?|slow (?:it )?down|slower", "speed", 0.5),
    (r"speed (?:it )?up|\bfaster\b", "speed", 1.5), (r"\bshake\b", "effect", "shake"),
    (r"\bglitch\b", "effect", "glitch"), (r"\bvhs\b", "effect", "vhs"),
    (r"zoom punch|punch zoom", "effect", "zoom punch"), (r"\bzoom in\b", "effect", "zoom in"),
    (r"\bvignette\b", "effect", "vignette"), (r"\bmirror|\bflip (?:it )?horizontal", "mirror", True),
    (r"\bmute\b|no sound", "volume", 0.0),
]


def _edit_intent(raw: str, low: str):
    """"make clip 2 black and white", "join clips 1, 2 and 3" -> an edit intent, else None."""
    numbers = []
    for m in re.finditer(r"\b(?:clips?|shorts?|reels?)\s+((?:\d{1,2}(?:\s*(?:,|and|&|\+)\s*)?)+)", low):
        numbers += [int(n) for n in re.findall(r"\d{1,2}", m.group(1))]
    if not numbers:
        return None
    changes = {}
    for pattern, key, value in EDIT_WORDS:
        if re.search(pattern, low):
            changes[key] = value
    speed = re.search(r"\b(\d(?:\.\d+)?)\s*x\b", low)
    if speed:
        changes["speed"] = float(speed.group(1))
    join = bool(re.search(r"\b(?:join|merge|combine|montage|stitch)\b", low)) and len(numbers) > 1
    words = re.search(r"\b(?:add|put|write)\b.*?\btext\b\s*[:=]?\s*[\"“']?(.+?)[\"”']?\s*(?:\b(?:to|on|in)\s+(?:clip|short|reel).*)?$", raw, re.I)
    if words and _quoted(raw):
        text = _quoted(raw)
    elif words:
        text = re.sub(r"\b(?:to|on|in)\s+(?:clip|short|reel)s?\b.*$", "", words.group(1), flags=re.I).strip()
    else:
        text = ""
    if not (changes or join or text):
        return None
    return {"intent": "edit", "clips": numbers, "changes": changes, "text": text, "project": raw}


# ---------------------------------------------------------------------------
# Step 1: parse (pure text -> intent; no side effects)
# ---------------------------------------------------------------------------
def _scene_request(low: str) -> bool:
    """Is this "find me that moment inside a video"? (not a video file, project or spoken words)."""
    if not re.search(r"^(?:please |can you |could you )?(?:find|locate|search|show|cut|crop|get|clip)\b", low):
        return False
    if re.search(r"\b(?:say|said|saying|mention\w*|talk\w*|discuss\w*|speak\w*|transcript|projects?|"
                 r"make|create|generate)\b", low) or re.search(r"\bkills? (?:video|recording)s?\b", low):
        return False
    if find_query.find_agents(low, find_query.load_all_agents()) and re.search(r"\bkill|\bdie|\bdeath", low):
        return True
    return bool(re.search(r"\b(?:scenes?|moment where|part where|where (?:i|we|the|there)\b.*\b(?:kill|die|plant|defus|win|los)\w*|"
                          r"(?:ace|triple kill|double kill|quadra kill)s?|my (?:kills|deaths))\b", low))


_PANELS = {"preview": "Preview", "settings": "Settings", "inspector": "Settings", "library": "Library", "edit tools": "Edit tools",
           "tools": "Edit tools", "timelines": "Timelines", "sequences": "Sequences", "timeline": "Timeline", "header": "Header"}


def _panel_request(low: str):
    """{"intent": "panel", "name": "Library", "op": "small"} for a layout command, else None.

    HOW: needs a panel word AND the word "panel" or a size/place word, so "cut the timeline" is not caught.
    HOW TO IMPROVE: add "move the library to the left" and "make the preview 600 pixels wide".
    """
    if not re.search(r"\bpanels?\b|\b(?:small|smaller|big|bigger|large|larger|normal|default|upright|vertical|horizontal|minimi[sz]e|maxim[iz]e|close|hide|open|show|restore|reset)\b", low):
        return None
    if re.search(r"\b(?:clip|shot|kill|video|project|export|render|cut|trim|split|delete|remove|add)\b", low) and not re.search(r"\bpanel", low):
        return None
    name = next((v for k, v in sorted(_PANELS.items(), key=lambda kv: -len(kv[0])) if re.search(rf"\b{re.escape(k)}\b", low)), None)
    if not name:
        return None
    op = None
    if re.search(r"\b(?:small|smaller|shrink|minimi[sz]e|tiny|titles only)\b", low):
        op = "small"
    elif re.search(r"\b(?:big|bigger|large|larger|enlarge|maxim[iz]e|grow|full)\b", low):
        op = "big"
    elif re.search(r"\b(?:normal|default|restore|reset|original)\b", low):
        op = "normal"
    elif re.search(r"\b(?:close|hide)\b", low):
        op = "close"
    elif re.search(r"\b(?:open|show|bring back)\b", low):
        op = "open"
    elif re.search(r"\b(?:upright|vertical|standing)\b", low):
        op = "vertical"
    elif re.search(r"\bhorizontal|lying|flat\b", low):
        op = "horizontal"
    if not op or (name == "Header" and op in ("close",)):
        return None
    return {"intent": "panel", "name": name, "op": op}


def parse(text: str):
    """Turn a message into an intent dict, or None if it is not a command we know."""
    words = " ".join(str(text or "").split())
    # "play" and "pause" must never flip the wrong way round, so the book's version wins for those two.
    book = commandbook.request(words)
    if book and any(step.get("do") == "player" for step in book.get("ui", [])):
        return book
    found = _rules(text)
    # v0.36: the command book only fills the gaps. WHY: the older rules are tested and more exact, so they go first.
    return found if found is not None else book


def _rules(text: str):
    """The older, longer-sentence rules."""
    raw = " ".join(str(text or "").split())
    low = raw.lower().strip(" .!?")
    if not low:
        return None

    # ----- v0.35: routines (skills.py) come first, so their steps are not read as separate commands -----
    routine = skills.request(raw)
    if routine:
        return routine

    # ----- v0.33: moving around the app (screens, window buttons, menus), with natural wording -----
    moving = uiwords.request(low)
    if moving:
        return moving

    # ----- v0.24: panel layout ("make the library small", "close the timelines panel", "put the settings upright") -----
    # WHY: Forge could not resize a panel. Panels live in the browser page, so this only returns a small instruction
    #      ({"do": "panel"}) that the page carries out with its own layout code. No code is rewritten.
    panel = _panel_request(low)
    if panel:
        return panel

    # ----- the internet and upload texts need the AI, not the offline commands -----
    if re.search(r"\b(?:web|internet|online|google|wikipedia)\b", low) and \
            not re.search(r"\b(?:turn|switch|set|enable|disable)\b.*\b(?:web|internet) search\b", low) and \
            re.search(r"\b(?:search|look|find|check|google)\b", low):
        return None
    if re.search(r"\bhashtags?\b|\bdescriptions?\b|\b(?:write|suggest|give)\b.*\btitles?\b", low) and \
            not re.search(r"\b(?:say|said|mention\w*|talk\w*)\b", low) and not _time_range(low):
        return None

    # ----- help -----
    if re.fullmatch(r"(?:help|\?|commands?|menu|(?:what|how) (?:can|do) you (?:do|work)\b.*|what are your (?:commands|features|abilities)|how (?:do|to) (?:i )?use (?:you|this|it))", low):
        return {"intent": "help"}

    # ----- memory -----
    m = re.match(r"(?:please )?remember(?: that| this| :)?\s+(.+)", raw, re.I)
    if m:
        return {"intent": "remember", "text": m.group(1)}
    if re.search(r"\b(?:what|which things?) (?:do you|did you) (?:remember|know about me)\b|\bshow (?:my )?(?:memory|notes)\b|\bwhat have i told you\b", low):
        return {"intent": "recall"}
    if re.search(r"\b(?:forget (?:everything|all|it all)|clear (?:your |the )?memory|wipe (?:your )?memory)\b", low):
        return {"intent": "forget"}

    # ----- v0.31 goals and reminders (offline) -----
    m = re.match(r"(?:please )?remind me(?: to| about| that)?\s+(.+?)(?: in (\d{1,4}) (minutes?|mins?|hours?))?$", raw, re.I)
    if m and len(m.group(1)) > 2:
        minutes = None
        if m.group(2):
            minutes = int(m.group(2)) * (60 if m.group(3).lower().startswith("hour") else 1)
        return {"intent": "remind", "text": m.group(1), "minutes": minutes}
    if re.fullmatch(r"(?:show |list |what are )?(?:my )?reminders?", low):
        return {"intent": "reminders"}
    m = re.match(r"(?:please )?(?:add|set|save)(?: a| my)? goal(?: to| of| :)?\s+(.+)", raw, re.I)
    if m:
        return {"intent": "goal", "text": m.group(1)}
    if re.fullmatch(r"(?:show |list |what are )?(?:my )?goals?", low):
        return {"intent": "goals"}

    # ----- v0.32 offline skill recipes (daily digest, plan my day, todo from notes) -----
    from . import personas
    skill = personas.skill_from_text(low)
    if skill and len(low) < 80:
        return {"intent": "skill", "skill": skill}

    # ----- status -----
    if re.search(r"\b(?:status|progress|is it (?:done|finished|ready)|are (?:you|we) done|how long|still (?:working|running))\b", low) and len(low) < 60:
        return {"intent": "status"}

    # ----- open a screen / theme -----
    # v0.32: wider wording. "show / open / go to / take me to / switch to the Find tab", and the Ask Forge tab too.
    #        WHY: "show the find tab" and "open the editor tab" used to be missed or read as "open project".
    m = re.fullmatch(r"(?:please |can you |could you )?(?:open|go to|go back to|switch to|show(?: me)?|take me to|bring up|jump to|navigate to)"
                     r"(?: the| my)? (create|clips?|find|teach|editor|edit|settings|activity|ask(?: forge)?|chat|forge)(?: screen| tab| page| section| view)?", low)
    # "show clips" (no word "tab/screen/page") keeps its old meaning: list my clips.
    if m and not (re.match(r"(?:please )?(?:show(?: me)?|bring up)\b", low) and not re.search(r"\b(?:tab|screen|page|section|view)$", low)
                  and m.group(1) in ("clip", "clips", "create", "find", "activity")):
        word = m.group(1)
        word = {"clip": "clips", "edit": "editor", "chat": "ask", "forge": "ask", "ask forge": "ask"}.get(word, word)
        return {"intent": "screen", "screen": word}
    m = re.fullmatch(r"(?:please )?(?:switch to|turn on|use|set)?\s*(dark|light) (?:mode|theme)", low)
    if m:
        return {"intent": "theme", "theme": m.group(1)}

    # ----- the look of the app -----
    m = re.search(r"\b(studio|editor|glass|terminal|paper|midnight|graphite|oled|contrast)\b.*\b(?:look|theme|style|skin)\b|\b(?:look|theme|style|skin)\b.*\b(studio|editor|glass|terminal|paper|midnight|graphite|oled|contrast)\b", low)
    if m and re.search(r"\b(?:use|switch|change|set|make|apply|go|turn|try|give)\b", low) and not re.search(r"\b(?:timeline|clip|video)\b", low):
        return {"intent": "look", "look": m.group(1) or m.group(2)}

    # ----- new titles / clear temporary files / what the app learned (all work offline) -----
    if re.search(r"\b(?:regenerate|redo|rewrite|refresh|new|different)\b.*\b(?:titles?|descriptions?|hashtags?)\b", low):
        shot = re.search(r"\b(?:shot|clip|short)\s*(?:no\.?\s*)?(\d+)\b", low)
        return {"intent": "titles_regen", "project": raw, "number": int(shot.group(1)) if shot else None}
    if re.search(r"\b(?:clear|clean|empty|free)\b.*\b(?:cache|temporary files?|temp files?)\b", low):
        return {"intent": "clear_cache", "project": raw}
    if re.search(r"\bwhat (?:have you|did you|has the app) learn", low):
        return {"intent": "approved"}

    # ----- delete everything / a whole project / the combined video -----
    if re.search(r"\b(?:delete|remove|clear|erase|trash|wipe)\b", low) and \
            re.search(r"\b(?:all|every|each|everything)\b.*\b(?:clips?|shots?|shorts?|reels?)\b|\b(?:clips?|shots?|shorts?)\b.*\b(?:all|everything)\b", low) and \
            not re.search(r"\bproject\b", low):
        return {"intent": "delete_all", "project": raw,
                "confirmed": bool(re.search(r"\b(?:yes|confirm|confirmed|sure|i am sure|go ahead)\b", low))}
    if re.search(r"\b(?:delete|remove|erase|trash|wipe)\b.*\b(?:whole |entire |this |the )?project\b", low):
        return {"intent": "delete_project", "project": raw,
                "confirmed": bool(re.search(r"\b(?:yes|confirm|confirmed|sure|i am sure|go ahead)\b", low))}
    if re.search(r"\b(?:send|open|move|put)\b.*\b(?:combined|joined|strip)\b.*\b(?:editor|studio)\b|"
                 r"\b(?:combined|joined)\b (?:video|strip).*\bto (?:the )?(?:editor|studio)\b", low):
        return {"intent": "strip_editor", "project": raw}
    if re.search(r"\b(?:make|build|create|show|give me)\b.*\b(?:combined|joined)\b.*\b(?:video|strip)\b|"
                 r"\bcombined (?:video|strip)\b", low):
        from . import router_editor
        shape = router_editor._format_args(low)
        return {"intent": "strip", "project": raw, "shape": shape.get("shape", "9:16"), "size": shape.get("size", 1080),
                "keep_captions": bool(re.search(r"\bcaptions?\b|\bpopups?\b", low))}

    # ----- delete / restore a clip -----
    if re.search(r"\b(?:restore|bring back|undo (?:the )?delete)\b", low) and \
            re.search(r"\b(?:clip|short|reel|it|that)\b", low):
        return {"intent": "restore", "project": raw}
    if re.search(r"\b(?:delete|remove)\b", low) and _clip_number(low) is not None \
            and not re.search(r"\b(?:text|effect|filter|music|sound|caption)s?\b", low):
        return {"intent": "delete", "clip": _clip_number(low), "project": raw}

    # ----- editor and settings commands (cut 2 to 6 minutes, split, text, undo, export ...) -----
    from . import router_editor
    editor_intent = router_editor.parse(raw, low)
    if editor_intent:
        editor_intent["text"] = raw                  # the words, so "this video" can be resolved later
        return editor_intent

    # ----- save clips to a folder on the PC / combine everything into one editable video -----
    if re.search(r"\b(?:save|copy|export|download)\b", low) and \
            re.search(r"\b(?:pc|computer|laptop|videos folder|my videos|disk|drive|folder)\b", low) and \
            re.search(r"\b(?:clip|short|video|reel)s?\b|\ball\b", low) and not _time_range(low):
        return {"intent": "save", "clip": _clip_number(low), "project": raw}
    if re.search(r"\b(?:combine|merge|join|stitch|put)\b", low) and \
            re.search(r"\ball\b.*\b(?:clip|short|reel)s?\b|\b(?:clip|short|reel)s?\b.*\b(?:into|in) (?:one|a single|1)\b", low) and \
            _clip_number(low) is None:
        return {"intent": "combine", "project": raw}

    # ----- edit or join finished clips -----
    edit = _edit_intent(raw, low)
    if edit:
        return edit

    # ----- find a SCENE inside a video (kill on a character, spike, ace ...) -----
    if _scene_request(low):
        return {"intent": "scene", "text": raw}

    # ----- find a video FILE on this PC -----
    if re.search(r"\b(?:find|locate|search for|look for|where(?: is|'s)?)\b.*\b(?:video|videos|recording|recordings|footage|file)\b", low) \
            and not re.search(r"\b(?:say|said|saying|mention\w*|talk\w*|discuss\w*|speak\w*|about|word|phrase|topic|transcript|projects?|shorts?|clips?|part|moment)\b", low) \
            and not re.search(r"\b(?:make|create|generate)\b", low):
        return {"intent": "find_video", "text": raw}

    times = _time_range(low)
    clip = _clip_number(low)
    has_verb_edit = re.search(r"\b(?:trim|cut|shorten|change|set|edit|adjust|fix|move|make|update|re-?export|crop)\b", low)
    has_verb_add = re.search(r"\b(?:add|new|another|create|make|cut|extract|save)\b", low)
    mentions_clip = re.search(r"\b(?:clip|short|reel|part|moment|section|segment)s?\b", low)

    # ----- trim an existing clip: needs a clip number + a time range -----
    if times and clip is not None and has_verb_edit and not re.search(r"\b(?:add|new|another)\b", low):
        return {"intent": "trim", "clip": clip, "start": times[0], "end": times[1],
                "title": _title(raw), "project": raw}

    # ----- add a new clip from a time range -----
    if times and mentions_clip and has_verb_add:
        return {"intent": "add", "start": times[0], "end": times[1], "title": _title(raw), "project": raw}

    # ----- search what was said -----
    if re.search(r"\b(?:find|search|look (?:for|up)|locate|where (?:do|did|does|is|was)|when (?:do|did|does|was)|which (?:part|video|clip))\b", low) and \
            re.search(r"\b(?:say|said|saying|mention\w*|talk\w*|discuss\w*|speak\w*|about|for|word|phrase|topic|transcript|video|videos|projects?)\b", low) and \
            not re.search(r"\b(?:make|create|generate)\b.*\b(?:shorts?|reels?)\b", low):
        query = _quoted(raw)
        if not query:
            m = re.search(r"\b(?:about|for|mention(?:s|ed|ing)?|say(?:s|ing)?|said|discuss(?:es|ed|ing)?|talk(?:s|ed|ing)? about|word|phrase|topic)\s+(.+)$", low)
            if m:
                query = m.group(1)
        if not query:
            return None
        query = re.sub(r"\b(?:in|from|across|inside)\s+(?:all\s+)?(?:my\s+|the\s+|this\s+|last\s+)?(?:\w+\s+)?(?:videos?|projects?|clips?|transcripts?)$", "", query).strip(" .?!")
        query = re.sub(r"^(?:all\s+)?(?:my\s+)?(?:videos?|projects?)\s+(?:for|about)\s+", "", query).strip()
        if len(query) < 2:
            return None
        everywhere = bool(re.search(r"\b(?:all|every|any|each|across|everywhere)\b", low))
        return {"intent": "search", "query": query, "scope": "all" if everywhere else "one", "project": raw}

    # ----- make shorts -----
    if re.search(r"\b(?:make|create|generate|cut|produce|turn|convert|find|get|give me|extract)\b", low) and \
            re.search(r"\b(?:shorts?|reels?|highlights?|clips?|tiktoks?|plays?|moments?|kills?)\b", low) and \
            not re.search(r"\b(?:ideas?|titles?|hashtags?|captions? for|script|description)\b", low):
        from .. import gamepacks                          # v0.19: "make gta shorts", "pubg clips", "x-men highlights"
        named = gamepacks.detect_in_text(low)
        game = bool(named) or bool(re.search(r"\b(?:game|gameplay|kills?|ace|clutch|frag|plays?)\b", low))
        out = {"intent": "make", "mode": "game" if game else "talk", "count": _count(low), "text": raw}
        if named:
            out["game"] = named
        url = URL.search(raw)
        if url:
            out["source"] = url.group(0).rstrip(".,)")
        if re.search(r"\bblur", low):
            out["layout"], out["framing"] = "blur", "blur"
        elif re.search(r"\b(?:facecam|stack(?:ed)?)\b", low):
            out["layout"] = "stack"
        elif re.search(r"\b(?:center|centre|zoom)\b", low):
            out["layout"], out["framing"] = "center", "center"
        if re.search(r"\b(?:without|no)\s+captions?\b", low):
            out["captions"] = False
        mk = re.search(r"(?:at least|min(?:imum)?|only)\s+(\d)\s*kills?", low)
        if mk:
            out["min_kills"] = max(1, min(5, int(mk.group(1))))
        elif re.search(r"\b(?:doubles?|double kills?)\b", low):
            out["min_kills"] = 2
        elif re.search(r"\b(?:triples?|triple kills?)\b", low):
            out["min_kills"] = 3
        return out

    # ----- show projects / clips -----
    if re.search(r"\b(?:show|list|open|see|view|display|what are|what's|whats)\b", low) and \
            re.search(r"\b(?:projects?|clips?|shorts?|reels?|videos?|results?|work|files?)\b", low):
        return {"intent": "show", "project": raw,
                "all": bool(re.search(r"\b(?:projects|all|everything|videos|files)\b", low)) and
                       not re.search(r"\b(?:project|clips?|shorts?) (?:named|called)\b", low)}
    if re.fullmatch(r"(?:my )?(?:projects|clips|shorts|videos)", low):
        return {"intent": "show", "project": raw, "all": low.endswith(("projects", "videos"))}
    return None


# ---------------------------------------------------------------------------
# Step 2: execute (runs the intent with the app's tools, writes a friendly reply)
# ---------------------------------------------------------------------------
def _call(toolbox, tool_name, /, **args):
    """Run a tool and return (result dict, label). (positional-only: tools may take a `name` argument)"""
    text, label = toolbox.run(tool_name, args)
    return json.loads(text), label


def _projects(toolbox):
    return _call(toolbox, "list_projects")[0].get("projects", [])


def _pick_project(toolbox, text: str):
    """The project the user means: named in the text, else the newest. None if there are none."""
    projects = _projects(toolbox)
    if not projects:
        return None
    flat = re.sub(r"[^a-z0-9]+", " ", text.lower())
    for p in projects:
        name = re.sub(r"[^a-z0-9]+", " ", p["name"].lower()).strip()
        if name and name in flat:
            return p["name"]
    for p in projects:                                  # a distinctive word of the name, e.g. "cooking"
        words = [w for w in re.sub(r"[^a-z0-9]+", " ", p["name"].lower()).split() if len(w) > 3 and not w.isdigit()]
        if any(w in flat.split() for w in words):
            return p["name"]
    shown = str((getattr(toolbox, "context", None) or {}).get("project") or "")
    if shown and any(p["name"] == shown for p in projects):
        return shown                                    # the project open on screen
    return projects[0]["name"]                          # newest first


def _newest_video(toolbox, text: str):
    """Video the user means: the file name or words in the text, else the newest one."""
    videos = _call(toolbox, "list_videos")[0].get("videos", [])
    low = text.lower()
    for v in videos:
        if Path(v["path"]).name.lower() in low:
            return v["path"]
    on_screen = toolbox.context_video() if hasattr(toolbox, "context_video") else ""
    if on_screen and not re.search(r"\b(?:from|of|using)\s+(?:the\s+|my\s+)?(?!video\b|this\b|it\b|clip\b|start\b|beginning\b|the\b|minutes?\b|mins?\b|seconds?\b|secs?\b)[a-z]\w*", low):
        return on_screen                                # "this video", "the video", or no name: the open one
    named = re.search(r"\b(?:from|of|using)\s+(?:the\s+|my\s+)?(.+?)(?:\s+with\b|$)", low)
    if named:
        words = [w for w in re.findall(r"[a-z0-9]+", named.group(1)) if w not in library.FILLER]
        if words:                                       # "from my stream recording" -> "stream"
            found = _call(toolbox, "find_videos", name=" ".join(words))[0].get("videos", [])
            return found[0]["path"] if found else None
    used = [v for v in videos if v["where"] != "on this PC"]
    best = max(used or videos, key=lambda v: v["modified"], default=None)
    return best["path"] if best else None


def _clip_lines(clips):
    lines = []
    for c in clips:
        score = f" (score {c['score']})" if c.get("score") is not None else ""
        kills = f", {len(c['kills_at_seconds'])} kills" if c.get("kills_at_seconds") else ""
        lines.append(f"{c['number']}. **{c.get('title') or 'Untitled'}**: {mmss(c['start'])} to {mmss(c['end'])}{score}{kills}")
    return "\n".join(lines)


# ---------------------------------------------------------------------------------------------------------------
# v0.32: SEVERAL COMMANDS IN ONE MESSAGE ("open the editor and then go to clips")
# WHY: parse() reads one command. A message with two was read as one odd command ("open project Edits").
# HOW: cut the message at words like "and then", "then", "after that", ";" (always a split), or at a plain "and" / ","
#      (a split only when EVERY piece is a command we know). If any piece is not understood we do NOT split, so a
#      normal sentence is never torn apart.
# TO IMPROVE: add more joining words to _SEQ_WORDS.
# ---------------------------------------------------------------------------------------------------------------
_SEQ_WORDS = re.compile(r"\s*(?:[,;]\s*)?\b(?:and then|and after that|after that|afterwards|and next|then|next|and also|also)\b\s*|\s*;\s*", re.I)
_SOFT_WORDS = re.compile(r"\s*(?:,\s*and|,|\band\b)\s+", re.I)


_FILLER = re.compile(r"^(?:(?:uh+|um+|hmm+|okay|ok|so|hey forge|hi forge|forge|please|can you|could you|would you|i want you to|i need you to|i would like you to)[ ,]+)+", re.I)


def _clean_part(part: str) -> str:
    """Remove spoken fillers ("uh", "please", "can you") from the start of a piece."""
    return _FILLER.sub("", part.strip(" ,.;!?")).strip(" ,.;!?")


def _parse_piece(part: str):
    """One piece of a spoken sentence -> an intent, trying the cleaned and the typo-fixed wording."""
    for candidate in (part, _clean_part(part)):
        if candidate:
            found = parse(candidate)
            if found is not None:
                return found
    try:
        from . import fuzzy
        for variant in fuzzy.variants(_clean_part(part)):
            found = parse(variant)
            if found is not None:
                return found
    except Exception:                                   # noqa: BLE001  (fuzzy is only a helper)
        pass
    return None


def split_commands(text: str):
    """Return a list of pieces (2 or more) when the message holds several commands, else None.
    v0.38: a message with a clear "then / and then / ;" is split when AT LEAST HALF the pieces are known commands
    (the unknown ones are reported back instead of the whole message failing). A plain "and" / "," needs EVERY piece known."""
    raw = " ".join(str(text or "").split())
    if len(raw) < 6 or len(raw) > 600:
        return None
    for splitter, strict in ((_SEQ_WORDS, False), (_SOFT_WORDS, True)):
        parts = [p.strip(" ,.;!?") for p in splitter.split(raw)]
        parts = [p for p in parts if p]
        if len(parts) < 2 or len(parts) > 6:
            continue
        known = sum(1 for p in parts if _parse_piece(p) is not None)
        if known == len(parts) or (not strict and known >= 1 and known * 2 >= len(parts)) or (strict and known >= 2 and known >= len(parts) - 1):
            return parts
    return None


# v0.39: sentences that Forge itself says ("I have opened the clips tab", "The rest is on screen"). If the microphone
# hears them back from the speakers they must never run as commands.
_ANSWER_LIKE = re.compile(r"^(?:i have |i ve |i just |i did |i opened |i switched |i found |i could not |i did not |here is |here are |"
                          r"the rest is on screen|done i |sorry that did not work)")


def parse_many(text: str):
    """Return a list of intents (one or more), or None when nothing is understood.
    Unknown pieces of a longer sentence become {"intent": "unknown", "text": piece}."""
    if _ANSWER_LIKE.match(" ".join(str(text or "").lower().split())):
        return None                                    # v0.39: that is Forge's own answer heard back, not a command
    # v0.35: "make a routine called x: a then b" is ONE message. Never split it.
    routine = skills.request(text)
    if routine:
        return [routine]
    parts = split_commands(text)
    if parts is None:
        whole = parse(text)
        if whole is None:
            whole = _parse_piece(text)                  # fillers / typos in a single command
        return [whole] if whole is not None else None
    out = []
    for piece in parts:
        found = _parse_piece(piece)
        out.append(found if found is not None else {"intent": "unknown", "text": piece})
    return out


def execute_many(intents, toolbox, memory):
    """Run several intents in order. Joins the replies; stops after a part that fails to start."""
    replies, actions = [], []
    for number, intent in enumerate(intents, 1):
        if intent.get("intent") == "unknown":
            replies.append(f"{number}. I did not understand \"{intent['text']}\", so I skipped it.")
            continue
        reply, acts = execute(intent, toolbox, memory)
        actions.extend(acts)
        replies.append(f"{number}. {reply}" if len(intents) > 1 else reply)
    return "\n".join(replies), actions


def execute(intent: dict, toolbox, memory):
    """Run an intent. Returns (reply_text, [action labels])."""
    actions = []

    def run(tool_name, /, **args):             # positional-only: a tool may have an argument called "name"
        result, label = _call(toolbox, tool_name, **args)
        actions.append(label)
        return result

    kind = intent["intent"]

    if kind == "window":                           # v0.33: the page presses its own window button
        if getattr(toolbox, "remote", False):
            return "The window can only be controlled on the computer.", actions
        toolbox.ui.append({"do": "window", "action": intent["action"]})
        words = {"max": "Maximising or restoring", "min": "Minimising", "close": "Closing"}
        return f"{words[intent['action']]} the window.", actions

    if kind == "press":                            # v0.33: the page finds the button and tells you if it cannot
        toolbox.ui.append({"do": "press", "label": intent["label"], "menu": intent["menu"]})
        what = intent["label"] or f"the {intent['menu']} menu"
        return f"Trying {what}.", actions

    if kind == "panel":
        toolbox.ui.append({"do": "panel", "name": intent["name"], "op": intent["op"]})
        words = {"small": "small (titles only)", "big": "big", "normal": "normal size", "close": "closed", "open": "open",
                 "vertical": "upright", "horizontal": "lying flat"}
        actions.append("Changed the layout")
        return f"Done: the {intent['name']} panel is now {words[intent['op']]}. (Layout only; nothing in your project changed.)", actions

    if kind == "link":                             # the Create page takes a video link in its file box
        toolbox.ui.append({"do": "link", "url": intent["url"]})
        return ("I opened Create and put the link in the box. Press Make shorts when ready. Use only videos you may reuse."
                if intent["url"] else "I opened Create. Paste your video link in the box at the top."), actions

    # v0.36: undo / redo use the editor's own history when its page is open. It holds BOTH your clicks and Forge's
    #        changes; the server's history only holds Forge's, so "undo" could take back the wrong thing.
    if kind == "editor" and intent["tool"] in ("editor_undo", "editor_redo") and not getattr(toolbox, "remote", False) \
            and getattr(toolbox.state, "ui_keys", None):
        word = "Undo" if intent["tool"] == "editor_undo" else "Redo"
        toolbox.ui.append({"do": "editor_run", "action": word, "exact": True, "select_here": False})
        return word + ".", [word]

    if kind == "say":
        return intent["text"], actions

    if kind == "ui":                                      # the page presses the button or key for us
        toolbox.ui.extend(intent["ui"])
        actions.append("Did it on screen")
        return intent["say"], actions

    if kind == "website":
        if getattr(toolbox, "remote", False):
            return "Websites can only be opened from the computer itself.", actions
        import webbrowser
        webbrowser.open(commandbook.SITES[intent["name"]])
        return f"Opened {intent['name'].title()} in your browser.", actions

    if kind == "folder":
        projects = run("list_projects").get("projects") or []
        if not projects:
            return "There is no project yet, so there is no folder to open.", actions
        data = run("open_folder", project=projects[0]["name"])
        return data.get("error") or f"Opened the folder of {projects[0]['name']}.", actions

    if kind == "routines":
        return skills.listing(toolbox.state.out_dir), actions

    if kind == "routine_save":
        return skills.save(toolbox.state.out_dir, intent["name"], intent["steps"],
                           lambda step: parse_many(step) is not None), actions

    if kind == "routine_delete":
        return skills.delete(toolbox.state.out_dir, intent["name"]), actions

    if kind == "routine_run":
        steps = skills.all_routines(toolbox.state.out_dir).get(intent["name"])
        if not steps:
            return f'I have no routine called "{intent["name"]}". Say "list my routines".', actions
        intents = [one for step in steps for one in (parse_many(step) or [])
                   if not str(one.get("intent", "")).startswith("routine")]
        if not intents:
            return "I could not read any step of that routine.", actions
        reply, done = execute_many(intents, toolbox, memory)
        return reply, actions + done

    if kind == "disk":
        return skills.disk(toolbox.state.out_dir), actions

    if kind == "skill":
        from . import personas
        return personas.run_skill(intent["skill"], toolbox._companion(), toolbox.state.memory.texts()), actions

    if kind == "help":
        return HELP_TEXT, actions

    if kind == "remember":
        note = memory.add(intent["text"])
        return f"Okay, I will remember: \"{note}\"", actions
    if kind == "recall":
        notes = memory.texts()
        return ("Here is what I remember:\n" + "\n".join(f"- {n}" for n in notes)) if notes else \
            "I have no notes yet. Say \"remember that ...\" and I will keep it.", actions
    if kind in ("remind", "reminders", "goal", "goals"):
        box = toolbox._companion()
        try:
            if kind == "remind":
                row = box.add_reminder(intent["text"], intent.get("minutes"))
                actions.append("Saved a reminder")
                return f"Okay, I will keep this reminder: \"{row['text']}\"", actions
            if kind == "goal":
                row = box.add_goal(intent["text"])
                actions.append("Saved a goal")
                return f"Saved your goal: \"{row['title']}\". Tell me small steps and I will tick them off.", actions
        except ValueError as exc:
            return str(exc), actions
        if kind == "reminders":
            rows = box.reminders()
            return ("Your reminders:\n" + "\n".join(f"- {r['text']}" for r in rows)) if rows else \
                "You have no reminders. Say \"remind me to ... in 30 minutes\".", actions
        rows = box.goals()
        return ("Your goals:\n" + "\n".join(f"- {g['title']}" for g in rows)) if rows else \
            "You have no goals yet. Say \"add goal post 3 shorts this week\".", actions

    if kind == "forget":
        memory.clear()
        return "Done. I forgot everything I had noted.", actions

    if kind in ("editor", "editor_add"):
        from . import router_editor
        reply = router_editor.execute(intent, run, lambda text: _newest_video(toolbox, text),
                                      getattr(toolbox, "context", {}))
        # show the editor only when the command changed the timeline (not for settings, shortcuts, Activity ...)
        if (kind == "editor" and str(intent.get("tool", "")).startswith("editor_")) or "Added" in reply:
            actions.append("Opened the editor")
            toolbox.ui.append({"do": "open", "screen": "editor"})
        return reply, actions

    if kind == "titles_regen":
        project = _pick_project(toolbox, intent["project"])
        if not project:
            return "You need a project first. Make some shorts, then I can write titles.", actions
        data = run("regenerate_titles", project=project, clip_number=intent.get("number"))
        return data.get("error") or f"Wrote new titles, descriptions and hashtags ({data['changed']} shot(s) of **{project}**).", actions
    if kind == "clear_cache":
        data = run("clear_cache")
        return data.get("error") or (f"Cleared temporary files ({data.get('removed', 0)} item(s)). "
                                     "Your exported videos, shots and originals were not touched."), actions
    if kind == "approved":
        data = run("approved_status")
        return (f"I learned from **{data['count']}** shot(s) you saved. Usual length: {data['typical_length']} s, "
                f"average score: {data['average_score']}." if data.get("count") else
                "Nothing yet. Save some shots you like to your PC and I will learn from them."), actions
    if kind == "screen":
        data = run("open_screen", screen=intent["screen"])
        return data.get("error") or f"Opened {intent['screen']}.", actions
    if kind == "look":
        data = run("set_look", look=intent["look"])
        return data.get("error") or f"Changed the look of the app to **{intent['look']}**. You can also pick it in Settings.", actions
    if kind == "theme":
        data = run("set_options", theme=intent["theme"])
        return data.get("error") or f"Switched to {intent['theme']} mode.", actions
    if kind in ("delete_all", "delete_project", "strip", "strip_editor"):
        project = _pick_project(toolbox, intent["project"])
        if not project:
            return "You need a project first. Make some shorts, then I can do that.", actions
        if kind == "delete_all":
            if not intent.get("confirmed"):               # SAFETY: deleting every shot needs a clear yes
                return (f"This deletes ALL the shots of **{project}** (they can be restored one by one, and your "
                        f"original video stays). Say **yes, delete all shots** to confirm."), actions
            data = run("delete_clips", project=project, all=True, confirm=True)
            return data.get("error") or (f"Deleted all {data['deleted']} clip(s) of **{project}**. "
                                         "Say \"restore the clip\" to bring the last one back."), actions
        if kind == "delete_project":
            if not intent.get("confirmed"):
                return (f"This deletes the whole project **{project}** (all its shorts). Your original video stays. "
                        f"Say **yes, delete project {project}** to confirm."), actions
            data = run("delete_project", project=project, confirm=True)
            return data.get("error") or f"Deleted the project **{project}**.", actions
        if kind == "strip":
            data = run("make_strip", project=project, shape=intent["shape"], size=intent["size"],
                       keep_captions=intent["keep_captions"])
            return data.get("error") or (f"Making the combined video of **{project}** ({intent['shape']}) from the "
                                         "original video. It appears below the shorts."), actions
        data = run("strip_to_editor", project=project)
        return data.get("error") or "Opened the combined video in the editor.", actions
    if kind in ("delete", "restore", "edit", "save", "combine"):
        project = _pick_project(toolbox, intent["project"])
        if not project:
            return "You need a project first. Make some shorts, then I can edit them.", actions
        if kind == "delete":
            number = intent["clip"]
            if number == -1:
                number = len(run("get_project", name=project).get("clips", [])) or 1
            data = run("delete_clip", project=project, clip_number=number)
            return data.get("error") or (f"Deleted clip {number} of **{project}**. Say "
                                         "\"restore the clip\" to bring it back."), actions
        if kind == "save":
            number = intent.get("clip")
            data = run("save_to_pc", project=project, clip_numbers=[number] if number else [])
            return data.get("error") or f"Saved {data['count']} video(s) to **{data['folder']}**.", actions
        if kind == "combine":
            data = run("combine_all", project=project)
            return data.get("error") or ("Joining all shorts into one video. It will appear in the project "
                                         "**Edits**, and the editor holds it as a draft so you can still change it."), actions
        if kind == "restore":
            data = run("restore_clip", project=project)
            return data.get("error") or f"Brought back: {data.get('restored')}.", actions
        data = run("edit_clips", project=project, clips=intent["clips"], text=intent["text"],
                   **intent["changes"])
        if "error" in data:
            return data["error"], actions
        return ("Started the edit. Your original clips stay; the new video appears in the project "
                "**Edits**."), actions

    if kind == "find_video":
        data = run("find_videos", name=intent["text"])
        videos = data.get("videos", [])
        if not videos:
            places = ", ".join(data.get("searched", [])[:6])
            return (f"I could not find a matching video. I looked in: {places}.\nPress **Browse** in "
                    "the Create tab, or add your recording folder in Settings > Video folders."), actions
        lines = [f"- **{v['name']}** ({v['size_mb']} MB, {v['date']})\n  {v['path']}" for v in videos[:6]]
        return ("I found these (newest first):\n" + "\n".join(lines) +
                "\n\nSay \"make valorant shorts from <name>\" to use one."), actions

    if kind == "scene":
        video = _newest_video(toolbox, intent["text"])
        if not video:
            return ("I could not find a video to search. Open the **Find** tab and press Browse.",
                    actions)
        # Words about WHICH video are not part of the scene description.
        wanted = re.sub(r"\b(?:in|from)\s+(?:my|the)\s+(?:last\s+|latest\s+|newest\s+)?[\w .-]*?"
                        r"(?:video|recording|stream|footage)\b", " ", intent["text"], flags=re.I)
        result = run("find_scene", video=video, description=" ".join(wanted.split()))
        if result.get("started"):
            return (f"Searching **{Path(video).name}**. The results will appear on the **Find** "
                    "screen, where you tick the ones to cut."), actions
        return result.get("error", "I could not start the search."), actions

    if kind == "status":
        jobs = toolbox.state.jobs.jobs
        if not jobs:
            return "Nothing is running right now.", actions
        job = list(jobs.values())[-1]
        snap = toolbox.state.jobs.snapshot(job.id, 0)
        if snap["status"] == "running":
            tail = snap["log"][-1] if snap["log"] else "starting"
            return f"Still working. Last step: {tail}", actions
        if snap["status"] == "done":
            name = (snap.get("result") or {}).get("project_name")
            return "The last task is finished." + (f" Open the Clips tab and choose **{name}**." if name else ""), actions
        return f"The last task stopped: {snap.get('error') or 'something went wrong'}", actions

    if kind == "show":
        projects = _projects(toolbox)
        actions.append("Looked at your projects")
        if not projects:
            return "You have no projects yet. Open the Create tab, choose a video and press Make shorts. Or tell me: make 5 shorts from my last video.", actions
        named = _pick_project(toolbox, intent["project"])
        flat = re.sub(r"[^a-z0-9]+", " ", intent["project"].lower())
        explicit = any(re.sub(r"[^a-z0-9]+", " ", p["name"].lower()).strip() in flat for p in projects)
        if intent.get("all") and not explicit:
            return "Your projects (newest first):\n" + "\n".join(f"- **{p['name']}**: {p['clips']} clips" for p in projects[:12]), actions
        data = run("get_project", name=named)
        if "error" in data:
            return data["error"], actions
        return f"**{data['name']}** has {len(data['clips'])} clips:\n" + _clip_lines(data["clips"]), actions

    if kind == "search":
        if intent["scope"] == "all":
            data = run("search_all_transcripts", query=intent["query"])
        else:
            project = _pick_project(toolbox, intent["project"])
            if not project:
                return "There is nothing to search yet. Make shorts from a talking video first.", actions
            data = run("search_transcript", project=project, query=intent["query"])
        if "error" in data:
            return data["error"], actions
        matches = data.get("matches", [])
        if not matches:
            return f"I could not find \"{intent['query']}\" in the transcripts.", actions
        lines = []
        for m in matches[:6]:
            where = f" ({m['project']})" if m.get("project") else ""
            lines.append(f"- **{m['at']}**{where}: {m['text']}")
        hint = "\n\nTo turn one into a short, say: add a clip from 1:05 to 1:40"
        return f"Found {len(matches)} place{'s' if len(matches) != 1 else ''}:\n" + "\n".join(lines) + hint, actions

    if kind in ("trim", "add"):
        project = _pick_project(toolbox, intent["project"])
        if not project:
            return "You need a project first. Make some shorts, then I can edit them.", actions
        if intent["end"] <= intent["start"]:
            return "The end time must be after the start time. For example: trim clip 2 to 0:40-1:10.", actions
        if kind == "trim":
            number = intent["clip"]
            if number == -1:
                data = run("get_project", name=project)
                number = len(data.get("clips", [])) or 1
            data = run("trim_clip", project=project, clip_number=number, start_seconds=intent["start"],
                       end_seconds=intent["end"], title=intent.get("title"))
            if "error" in data:
                return data["error"], actions
            return f"Done. Clip {number} of **{project}** now runs {mmss(intent['start'])} to {mmss(intent['end'])}.", actions
        data = run("add_clip", project=project, start_seconds=intent["start"], end_seconds=intent["end"],
                   title=intent.get("title"))
        if "error" in data:
            return data["error"], actions
        return f"Done. I added a new clip ({mmss(intent['start'])} to {mmss(intent['end'])}) to **{project}**. Open it in the Clips tab.", actions

    if kind == "make":
        source = intent.get("source") or _newest_video(toolbox, intent["text"])
        if not source:
            return ("I do not see a video yet. Upload one in the Create tab (or drop it onto the window), "
                    "or paste a video link, then ask me again."), actions
        args = {"source": source, "mode": intent["mode"], "count": intent.get("count") or 5}
        for key in ("layout", "framing", "min_kills", "captions", "game"):
            if key in intent:
                args[key] = intent[key]
        data = run("make_shorts", **args)
        if not data.get("started"):
            return data.get("error", "I could not start that."), actions
        name = source if ingest.is_url(source) else Path(source).name
        from .. import gamepacks
        kind_word = (f"{gamepacks.name(intent['game'])} highlights" if intent.get("game")
                     else "gameplay highlights" if intent["mode"] == "game" else "shorts")
        return (f"Started! I am making {args['count']} {kind_word} from **{name}**. It can take several minutes. "
                "Watch the progress strip at the top. I will tell you when it is ready."), actions

    return "Sorry, I did not understand that.", actions
