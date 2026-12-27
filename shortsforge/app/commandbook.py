"""
commandbook.py - the list of everyday things people say to Forge, and what each one does.

WHY: simple words like "add captions", "export", "delete the clip" or "zoom in" were not understood, so without
     an AI connected Forge refused them. The older reader (router.py) only knew longer, exact sentences.
HOW: the sentence is tidied (chatty words removed), then compared with each line of the book. A line must match the
     WHOLE sentence, so long requests still go to the older rules or to the AI. Most lines press the same button or
     shortcut you would press yourself; the page does that (see runUi in index.html).
HOW TO IMPROVE: when Forge misses something you say, add one line here and one line to tests/test_v036_forge.py.
"""
import ast
import difflib
import operator
import platform
import re
import shutil
import time

from . import uiwords

_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
          "ten": 10, "fifteen": 15, "twenty": 20, "thirty": 30}
_VIDEO = r"(?: (?:the |my |this |that )?(?:video|clip|piece|part|timeline|edit|sound))?"


def _ui(say: str, *steps) -> dict:
    return {"intent": "ui", "say": say, "ui": list(steps)}


def _key(label: str, say: str = "", here: bool = False) -> dict:
    """Press an editor shortcut by its exact name. here=True first selects the piece under the red line."""
    return _ui(say or label + ".", {"do": "editor_run", "action": label, "exact": True, "select_here": here})


def _tap(selector: str, say: str) -> dict:
    return _ui(say, {"do": "tap", "view": "editor", "sel": selector})


def _lib(name: str) -> dict:
    return _ui(f"Opened the {name} in the editor. Click the one you want.",
               {"do": "tap", "view": "editor", "sel": f'[data-lib="{name}"]'})


def _say(text: str) -> dict:
    return {"intent": "say", "text": text}


def _tool(tool: str, **args) -> dict:
    return {"intent": "editor", "tool": tool, "args": args}


HOW_TO = {
    "kill": "To find kills: open Create, add your game video, pick the game, then press Make shorts. "
            "Or just say \"make valorant shorts from my last video\".",
    "export": "Say \"export\" or press Ctrl+E in the editor.",
    "caption": "Say \"add captions\" with a video on the editor timeline.",
    "cut": "Put the red line where you want and say \"split here\", or say \"remove 10 to 20 seconds\".",
    "short": "Add a video on Create and say \"make 5 shorts from my last video\".",
}

_GREETING = re.compile(r"(?:(?:hi|hello|hey)(?: there)?|good (?:morning|afternoon|evening))(?:,? forge)?|forge")

# (pattern for the WHOLE tidied sentence, function(match) -> intent)
BOOK = [
    # ----- small talk -----
    (r"(?:thank you|thanks)(?: forge)?", lambda m: _say("You're welcome.")),
    (r"(?:help me|i need help|what should i say|commands)", lambda m: {"intent": "help"}),
    # ----- files and adding things -----
    (r"(?:add|import|open|load|upload)(?: a| the| my)? (?:new )?(?:video|file|footage)(?: file)?", lambda m: _tap("#eAdd", "Choose your video.")),
    (r"add(?: a| the)? (?:picture|image|photo|logo)", lambda m: _tap("#eAddImage", "Choose your picture.")),
    (r"add(?: a| the)?(?: second)? video on top|add(?: an)? overlay", lambda m: _tap("#eAddOverlay", "Choose the video to put on top.")),
    (r"add(?: a| the| some)? (?:music|sound|audio|song)(?: file)?", lambda m: _tap("#eAddAudio", "Choose your sound file.")),
    (r"(?:add )?(?:a )?(?:text to speech|voice from text)", lambda m: _tap("#eAddVoice", "Type the words to be spoken.")),
    (r"(?:record|start recording)(?: my)?(?: a)? ?(?:voice|voice ?over)", lambda m: _tap("#eRecord", "Voiceover recording.")),
    (r"stop recording", lambda m: _tap("#eRecord", "Stopped the recording.")),
    (r"(?:add|write|make|create|generate|put)(?: the| some)? (?:captions|subtitles)(?: (?:to|on|for)" + _VIDEO + r")?",
     lambda m: _tool("editor_captions")),
    (r"add(?: a)? (?:text|title|word) (?:that says |saying )?(.+)", lambda m: _tool("editor_add_text", text=m.group(1).strip('"\' ').upper())),
    (r"add(?: a| some)? (?:text|title)", lambda m: _tap("#eAddText", "Added a text at the red line.")),
    (r"(?:add|show|open)(?: a| the| some)? (transition|filter|effect|sticker|look)s?", lambda m: _lib(m.group(1) + "s")),
    # ----- export, save, new -----
    (r"(?:export|render|download|finish)(?: it| the edit| the video| my video| this video| this)?", lambda m: _key("Export", "Exporting your edit.")),
    (r"(?:quick )?preview(?: it| the video| the edit)?", lambda m: _tap("#ePreview", "Making a quick preview.")),
    (r"save(?: it| this| the project| my project| the video| my work)?",
     lambda m: _say("Your edit is saved by itself after every change. Say \"export\" to make the video file.")),
    (r"(?:start )?(?:a )?new project", lambda m: _tap("#eNew", "Clear the timeline (you can undo it).")),
    (r"(?:add|make|create)(?: a)? new track|add(?: a)? (?:video )?track", lambda m: _key("Add a video track", "Added a track.")),
    (r"(?:add|make|create)(?: a)? new timeline", lambda m: _tap("#eTlNew", "Added a timeline.")),
    (r"(?:add|make|create)(?: a)? new sequence", lambda m: _tap("#eSeqNew", "Added a sequence.")),
    # ----- player -----
    (r"(?:play|start|start playing|resume)" + _VIDEO, lambda m: _ui("Playing.", {"do": "player", "to": "play"})),
    (r"(?:pause|stop|stop playing)" + _VIDEO, lambda m: _ui("Paused.", {"do": "player", "to": "pause"})),
    (r"(?:go to|back to|jump to)(?: the)? (?:start|beginning)|restart", lambda m: _key("Go to start")),
    (r"(?:go|jump)(?: to)?(?: the)? end", lambda m: _key("Go to end")),
    (r"next cut", lambda m: _key("Next cut")),
    (r"previous cut|last cut", lambda m: _key("Previous cut")),
    (r"(?:full ?screen|make(?: it| the)? (?:preview|video) full ?screen)(?: preview| video)", lambda m: _key("Full screen preview")),
    # ----- editing -----
    (r"(?:split|cut|slice)(?: (?:it|this|the video|the clip))?(?: here| at the (?:red )?line)?", lambda m: _key("Split at red line", "Split at the red line.")),
    (r"(?:delete|remove)(?: (?:this|that|it|the (?:selected )?(?:clip|piece|part)|this (?:clip|piece|part)|selected))",
     lambda m: _key("Delete selected", "Deleted the selected piece.", here=True)),
    (r"(?:delete|remove|cut)(?: (?:everything|the part))? (?:to the |on the )?left(?: of (?:the )?(?:red )?line| side)?", lambda m: _key("Delete left of red line")),
    (r"(?:delete|remove|cut)(?: (?:everything|the part))? (?:to the |on the )?right(?: of (?:the )?(?:red )?line| side)?", lambda m: _key("Delete right of red line")),
    (r"(?:delete|remove|cut)(?: off)? the (?:last|final) (?:part|clip|piece)", lambda m: _ui("Deleted the last piece.", {"do": "editor_last"})),
    (r"copy(?: (?:this|it|the (?:clip|piece)))?", lambda m: _key("Copy", "Copied.", here=True)),
    (r"duplicate(?: (?:this|it|the (?:clip|piece)))?", lambda m: _key("Duplicate selected", "Duplicated.", here=True)),
    (r"select (?:all|everything)", lambda m: _key("Select everything", "Selected everything.")),
    (r"(?:unselect|deselect)(?: all| everything)?|select nothing", lambda m: _key("Select nothing")),
    (r"(?:add )?(?:a )?freeze(?: ?frame)?(?: here)?|freeze (?:the )?(?:picture|frame|video)", lambda m: _key("Freeze frame", "Added a freeze frame.")),
    (r"(?:extract|detach|separate)(?: the)? (?:sound|audio)", lambda m: _tap("#eSound", "Moved the sound to its own track.")),
    (r"remove(?: the)? background", lambda m: _tap("#eRmBg", "Removing the background.")),
    (r"(?:flip|mirror)" + _VIDEO, lambda m: _tool("editor_flip", kind="video", mirror=True)),
    (r"rotate" + _VIDEO, lambda m: _tool("editor_flip", kind="video", rotate=90)),
    (r"(?:make (?:it|the video) )?(?:black and white|grayscale|greyscale)", lambda m: _tool("editor_change", filter="black and white")),
    (r"(?:make (?:it|the video) )?(warm|cool|vivid|cinematic)(?:er)?(?: filter)?", lambda m: _tool("editor_change", filter=m.group(1))),
    (r"(?:remove|clear|no)(?: the)? filter", lambda m: _tool("editor_change", filter="none")),
    # ----- speed and sound -----
    (r"(?:speed (?:it |the video |this )?up|make (?:it|the video|this) faster|faster)", lambda m: _tool("editor_change", speed=1.5)),
    (r"(?:slow (?:it |the video |this )?down|make (?:it|the video|this) slower|slower|slow motion)", lambda m: _tool("editor_change", speed=0.5)),
    (r"(?:normal speed)", lambda m: _tool("editor_change", speed=1.0)),
    (r"(?:(?:change|set)(?: the)? speed(?: to)?|speed) (\d+(?:\.\d+)?) ?(?:x|times)?", lambda m: _tool("editor_change", speed=min(4.0, max(0.25, float(m.group(1)))))),
    (r"mute(?: (?:the )?(?:video|sound|audio|clip|it))?", lambda m: _tool("editor_change", volume=0.0)),
    (r"unmute(?: (?:the )?(?:video|sound|audio|clip|it))?", lambda m: _tool("editor_change", volume=1.0)),
    (r"(?:turn (?:the )?(?:volume|sound) up|turn up (?:the )?(?:volume|sound)|louder|volume up)", lambda m: _key("Volume up")),
    (r"(?:turn (?:the )?(?:volume|sound) down|turn down (?:the )?(?:volume|sound)|quieter|volume down)", lambda m: _key("Volume down")),
    (r"(?:set )?(?:the )?volume(?: to)? (\d{1,3}) ?(?:%|percent)?", lambda m: _tool("editor_change", volume=min(200, int(m.group(1))) / 100)),
    # ----- shape and range -----
    (r"(?:crop|make|set|change)(?: (?:it|the video|(?:the )?shape|(?:the )?aspect ratio))?(?: to)? (vertical|portrait|square|horizontal|landscape|wide)",
     lambda m: _tool("editor_set_format", shape={"vertical": "9:16", "portrait": "9:16", "square": "1:1"}.get(m.group(1), "16:9"))),
    (r"(?:trim|cut|remove|delete)(?: off)? the first (\w+) seconds?", lambda m: _range(0, m.group(1))),
    # ----- timeline view -----
    (r"zoom in(?: (?:on )?(?:the )?timeline)?", lambda m: _key("Zoom timeline in", "Zoomed in.")),
    (r"zoom out(?: (?:on )?(?:the )?timeline)?", lambda m: _key("Zoom timeline out", "Zoomed out.")),
    (r"(?:fit|show) (?:the )?(?:whole )?timeline", lambda m: _key("Fit timeline")),
    (r"(?:turn )?snap(?:ping)? (?:on|off)|toggle snap(?:ping)?", lambda m: _key("Snapping on / off")),
    (r"(?:show )?(?:the )?(?:keyboard )?shortcuts", lambda m: _key("Show the shortcuts")),
    # ----- moving around -----
    (r"(?:go back|back|previous (?:screen|page|tab))", lambda m: _ui("Going back.", {"do": "back"})),
    (r"close (?:this|that|it|the (?:popup|dialog|menu|box))", lambda m: _ui("Closed.", {"do": "dismiss"})),
    (r"scroll (down|up)", lambda m: _ui("Scrolled " + m.group(1) + ".", {"do": "scroll", "to": m.group(1)})),
    (r"(?:show|open)(?: me)?(?: the| my)? (?:activity|history|log)", lambda m: {"intent": "screen", "screen": "activity"}),
    (r"(?:what(?: is|'s) happening|what are you doing)", lambda m: {"intent": "status"}),
    (r"(?:change|switch|toggle)(?: the)? theme", lambda m: _ui("Changed the theme.", {"do": "tap", "view": "", "sel": "#themeBtn"})),
    (r"(?:open|show)(?: me)?(?: the| my)? (?:output |clips? |videos? )?folder", lambda m: {"intent": "folder"}),
    (r"analy[sz]e (?:my|the|this) video", lambda m: _ui("Use Find to search inside a video, or Create to make shorts from it.",
                                                        {"do": "open", "screen": "find"})),
    # ----- things Forge cannot do yet: say so and give the nearest way -----
    (r"cancel(?: (?:it|that))?|never ?mind", lambda m: _ui("Okay. I closed any open box. A job that is running has its own Cancel button.", {"do": "dismiss"})),
    (r"(?:take|grab|save)(?: a)? (?:screen ?shot|snapshot|still)",
     lambda m: _say("I cannot take screenshots yet. On Windows press Win + Shift + S. To hold one picture in the edit, say \"freeze frame\".")),
    (r"(?:download|save)(?: (?:this|the|a))? (?:youtube )?(?:video|link)?(?: (?:from )?(https?://\S+))?|(?:open|add|paste|use)(?: a| the)? (?:youtube|video) (?:link|url)",
     lambda m: {"intent": "link", "url": m.group(1) or ""}),
    # ----- handy extras (ideas from the Ultron and OpenJarvis assistants, written again for Forge) -----
    (r"(?:what(?:'s| is)? the time|what time is it|time)", lambda m: _say("It is " + time.strftime("%H:%M") + ".")),
    (r"(?:what(?:'s| is)?(?: the| today's)? date(?: today)?|what day is it(?: today)?)", lambda m: _say("Today is " + time.strftime("%A, %d %B %Y") + ".")),
    (r"(?:calculate|what(?:'s| is)) ([\d\s.+\-*/()x]*\d[\d\s.+\-*/()x]*[+\-*/x][\d\s.+\-*/()x]*)", lambda m: _say(calculate(m.group(1)))),
    (r"(?:system|computer|pc) (?:info|status|information)", lambda m: _say(pc_info())),
    (r"(?:open|go to|launch) (youtube|google|github|twitch|kick)", lambda m: {"intent": "website", "name": m.group(1)}),
]
_BOOK = [(re.compile(pattern), make) for pattern, make in BOOK]

SITES = {"youtube": "https://www.youtube.com", "google": "https://www.google.com", "github": "https://github.com",
         "twitch": "https://www.twitch.tv", "kick": "https://kick.com"}


def _range(start, count):
    seconds = _WORDS.get(count, int(count) if str(count).isdigit() else 0)
    return _tool("editor_remove_range", from_seconds=start, to_seconds=seconds) if seconds else None


def greeting(text: str):
    """A hello back, or None. Used only when no AI is connected (with an AI, the AI answers a greeting)."""
    raw = " ".join(str(text or "").split()).lower().strip(" .!?,")
    if _GREETING.fullmatch(raw):
        return ("Hello. Tell me what to do, for example \"open clips\", \"add captions\" or \"export\". "
                "To chat about anything else, connect an AI in Settings.")
    return None


def request(text: str):
    """The intent for one everyday sentence, or None when the book does not have it."""
    low = uiwords.tidy(text)
    if not low or len(low) > (300 if "http" in low else 80):
        return None
    how = re.match(r"(?:how do i|how can i|how to)\b(.*)", low)          # a question must never start a job
    if how:
        for word, answer in HOW_TO.items():
            if word in how.group(1):
                return _say(answer)
        return None
    for pattern, make in _BOOK:
        match = pattern.fullmatch(low)
        if match:
            intent = make(match)
            if intent and intent.get("url"):          # take the link as typed: capital letters matter in it
                typed = re.search(r"https?://\S+", str(text), re.I)
                intent["url"] = typed.group(0).rstrip(".,!?") if typed else intent["url"]
            return intent
    return None


_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}


def calculate(expression: str) -> str:
    """Add, subtract, multiply and divide only (no code is ever run)."""
    def walk(node):
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return node.value
        if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
            return _OPS[type(node.op)](walk(node.left), walk(node.right))
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            return -walk(node.operand)
        raise ValueError
    try:
        value = walk(ast.parse(expression.replace("x", "*").strip()[:60], mode="eval").body)
        return f"That is {round(value, 6):g}."
    except ZeroDivisionError:
        return "You cannot divide by zero."
    except (ValueError, SyntaxError, OverflowError):
        return "I could not work that out."


def pc_info() -> str:
    free = shutil.disk_usage(".").free / 1e9
    return f"{platform.system()} {platform.release()}, {free:.0f} GB free on this drive."


# Short examples used to suggest what to say when nothing matched.
EXAMPLES = ["open clips", "open the editor", "add a video", "add captions", "add text hello", "add music", "export",
            "split here", "delete this", "undo", "zoom in", "mute", "speed it up", "make it vertical", "play", "pause",
            "make 5 shorts from my last video", "show my projects", "go back", "dark mode", "maximize the window",
            "what can you do", "close the gaps", "run routine morning"]


def suggestions(text: str, count: int = 3) -> list:
    low = uiwords.tidy(text)
    words = set(re.findall(r"[a-z]+", low))
    scored = sorted(EXAMPLES, key=lambda e: (len(words & set(e.split())),
                                             difflib.SequenceMatcher(None, low, e).ratio()), reverse=True)
    return scored[:count]
