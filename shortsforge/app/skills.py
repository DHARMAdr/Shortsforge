"""
skills.py - Forge "routines": your own one-line commands that run several commands in order.

WHY: you asked for skills like the ones in OpenJarvis (small files that list steps) and Ultron ("protocols": one
     phrase runs a chain of actions). This is our own small version of that idea; no code was copied.
HOW: a routine is a name plus a list of ordinary Forge commands. Built-in ones are listed below; yours are saved
     in <output folder>/_forge_routines.json. Each step is read by the normal command reader (router.py), so a
     routine can never do anything you could not already ask for. Steps that delete or clear things are refused.
HOW TO IMPROVE: let a step wait for the step before it to finish (a render, for example).
"""
import json
import re
import shutil
from pathlib import Path

BUILT_IN = {
    "morning": ["daily digest", "show my clips"],
    "tidy edit": ["close the gaps", "open the editor"],
    "study": ["open the teach tab", "plan my day"],
}
MAX_ROUTINES, MAX_STEPS = 40, 8
RISKY = re.compile(r"\b(?:delete|remove|erase|wipe|clear|reset|forget|quit|exit|close the (?:app|window))\b")
_SAFE_RISKY = re.compile(r"\b(?:close|remove|delete|fill)\b.*\bgaps?\b")      # closing gaps only moves pieces


def request(text: str):
    """The intent for a routine or PC-space message, or None when it is something else."""
    raw = " ".join(str(text or "").split())
    low = raw.lower().strip(" .!?")
    if re.fullmatch(r"(?:please )?(?:list|show|what are)(?: me)?(?: my| the)? (?:routines|skills)", low):
        return {"intent": "routines"}
    m = re.match(r"(?:please )?(?:make|create|save|add|teach yourself)(?: a| an| the)? (?:routine|skill) (?:called |named )?"
                 r"(.{1,40}?)\s*(?::| that does | which does | to do )\s*(.+)$", raw, re.I)
    if m:
        return {"intent": "routine_save", "name": _name(m.group(1)), "steps": _steps(m.group(2))}
    m = re.fullmatch(r"(?:please )?(?:delete|remove|forget)(?: the| my)? (?:routine|skill) (.{1,40})", low)
    if m:
        return {"intent": "routine_delete", "name": _name(m.group(1))}
    m = (re.fullmatch(r"(?:please )?(?:run|start|do)(?: the| my)? (?:routine|skill) (.{1,40})", low)
         or re.fullmatch(r"(?:please )?(?:run|start|do)(?: the| my)? (.{1,40}?) (?:routine|skill)", low))
    if m:
        return {"intent": "routine_run", "name": _name(m.group(1))}
    if re.fullmatch(r"(?:how much |what is the |check |show )?(?:free )?(?:disk|drive|storage) ?(?:space)?(?: is)?(?: left| free)?(?: do i have)?", low) \
            and re.search(r"disk|drive|storage", low):
        return {"intent": "disk"}
    return None


def _name(text: str) -> str:
    return " ".join(str(text).lower().split()).strip(" .!?\"'")


def _steps(text: str) -> list:
    parts = re.split(r"\s*(?:;|,? and then |,? then |, )\s*", text.strip(" ."), flags=re.I)
    return [p for p in (x.strip() for x in parts) if p]


def _file(out_dir) -> Path:
    return Path(out_dir) / "_forge_routines.json"


def mine(out_dir) -> dict:
    try:
        data = json.loads(_file(out_dir).read_text(encoding="utf-8"))
        return {str(k): [str(s) for s in v][:MAX_STEPS] for k, v in data.items()}
    except (OSError, ValueError, AttributeError, TypeError):
        return {}


def all_routines(out_dir) -> dict:
    return {**BUILT_IN, **mine(out_dir)}


def save(out_dir, name: str, steps: list, understands) -> str:
    """Save a routine. `understands(step)` says whether Forge can read a step."""
    if not name or not steps:
        return 'Say it like this: "make a routine called focus: open the editor then close the gaps".'
    if len(steps) > MAX_STEPS:
        return f"A routine can have at most {MAX_STEPS} steps."
    for step in steps:
        low = step.lower()
        if RISKY.search(low) and not _SAFE_RISKY.search(low):
            return f'I will not put "{step}" in a routine, because it deletes or clears something. Ask for it directly.'
        if request(step):
            return "A routine cannot contain another routine."
        if not understands(step):
            return f'I do not understand the step "{step}", so nothing was saved.'
    own = mine(out_dir)
    if name not in own and len(own) >= MAX_ROUTINES:
        return "You already have many routines. Delete one first."
    own[name] = steps
    _file(out_dir).parent.mkdir(parents=True, exist_ok=True)
    _file(out_dir).write_text(json.dumps(own, indent=2), encoding="utf-8")
    return f'Saved the routine "{name}" with {len(steps)} step(s). Say "run routine {name}".'


def delete(out_dir, name: str) -> str:
    own = mine(out_dir)
    if name not in own:
        return f'You have no saved routine called "{name}".'
    del own[name]
    _file(out_dir).write_text(json.dumps(own, indent=2), encoding="utf-8")
    return f'Deleted the routine "{name}".'


def listing(out_dir) -> str:
    rows = [f"- {name}: {', then '.join(steps)}" for name, steps in all_routines(out_dir).items()]
    return "Your routines (say \"run routine <name>\"):\n" + "\n".join(rows)


def disk(out_dir) -> str:
    """Free space where the clips are saved, because long videos need a lot of room."""
    folder = Path(out_dir)
    while not folder.exists() and folder != folder.parent:
        folder = folder.parent
    use = shutil.disk_usage(folder)
    return f"{use.free / 1e9:.1f} GB free of {use.total / 1e9:.1f} GB on the drive with your clips."
