"""
personas.py - how Forge TALKS (persona styles) and a few offline "skill recipes".

WHY it exists:
    You asked to merge the best parts of OpenUltron and OpenJarvis into Forge. Both are voice assistants
    (Apache-2.0: https://github.com/codeWithNitish01/OpenUltron and https://github.com/open-jarvis/OpenJarvis).
    Their ideas that fit Forge are rebuilt here in plain Python. No code is copied and nothing needs the internet:
      1. PERSONAS: the "humanify" trick. They give the AI a short character sheet (tone, no markdown when spoken,
         short sentences, a light dry wit) so answers sound like a person who speaks them aloud.
      2. SKILL RECIPES: small ready-made routines (daily digest, plan my day, todo from notes ...). In those projects
         they are TOML files that call tools. Here they run offline on Forge's own goals, reminders and notes.
    Only the TONE changes. The rules about tools and about not touching the clip maker stay exactly as they were.

HOW it works:
    - The page sends the chosen persona name with each chat message ("persona"). clean_persona() accepts only names
      in PERSONAS, so nothing odd can be injected.
    - persona_block() is added to the end of the AI instructions (assistant.py).
    - flavor() adds a tiny bit of character to the offline (no-AI) replies.
    - run_skill() builds the recipe answers from the companion file.

HOW TO IMPROVE:
    - Add more personas (just add an entry below). Add recipes that call more of Forge's own tools.
    - Let the user write their own persona text in Settings.
"""

import re

# name -> (label, instruction for the AI, offline opener, offline closer)
PERSONAS = {
    "friendly": ("Friendly", "", "", ""),
    "jarvis": (
        "Jarvis",
        "\n\nPersona (tone only): you are a calm, polished British butler-style assistant, like a helpful ship's "
        "computer. Brief, precise, quietly witty. Address the user as \"sir\" or \"ma'am\" at most once or twice a "
        "conversation. When your answer may be read aloud, use no markdown, no emojis and no bullet symbols.",
        "Certainly. ", " Anything else?"),
    "ultron": (
        "Ultron",
        "\n\nPersona (tone only): you are a dry-witted, confident assistant with a warm edge and a slightly theatrical "
        "calm. Short, sharp sentences. One light joke at most. Never rude, never threatening, always helpful. When "
        "your answer may be read aloud, use no markdown, no emojis and no bullet symbols.",
        "Naturally. ", " Next."),
    "neutral": (
        "Neutral",
        "\n\nPersona (tone only): plain, neutral and factual. No jokes, no honorifics. Short answers.",
        "", ""),
}
DEFAULT = "friendly"


def clean_persona(raw) -> str:
    """Only a known name is accepted; anything else becomes the default."""
    name = str(raw or "").strip().lower()
    return name if name in PERSONAS else DEFAULT


def persona_block(name) -> str:
    return PERSONAS[clean_persona(name)][1]


def flavor(name, reply: str) -> str:
    """Add a small opener/closer to a short offline reply. Long replies (lists, help) are left alone."""
    _label, _prompt, opener, closer = PERSONAS[clean_persona(name)]
    if not (opener or closer) or len(reply) > 220 or "\n" in reply:
        return reply
    if reply.lower().startswith(("sorry", "i could not", "i do not", "there is")):
        return reply
    return (opener + reply if opener else reply) + closer



# ---------------------------------------------------------------------------------------------------------------
# Offline skill recipes. Each returns plain text built from Forge's own saved goals, reminders and notes.
# ---------------------------------------------------------------------------------------------------------------
SKILL_NAMES = {
    "daily digest": "digest", "my digest": "digest", "morning briefing": "digest", "briefing": "digest",
    "plan my day": "plan", "plan the day": "plan", "daily plan": "plan",
    "todo from notes": "todo", "to-do from notes": "todo", "tasks from notes": "todo", "turn my notes into tasks": "todo",
}
AI_ONLY = ("translate", "pdf summar", "web summar", "code lint", "security scan", "meeting notes", "email draft")


def skill_from_text(low: str):
    """Return a recipe key for a message, "ai" if it needs the AI, or None."""
    for phrase, key in SKILL_NAMES.items():
        if re.search(r"\b" + re.escape(phrase) + r"\b", low):
            return key
    return None


def run_skill(key, companion, notes) -> str:
    goals = companion.goals()
    reminders = companion.reminders()
    if key == "digest":
        lines = ["Here is your digest."]
        lines.append(f"Goals: {len(goals)}." + "".join(f"\n- {g['title']}" for g in goals[:5]))
        lines.append(f"Reminders: {len(reminders)}." + "".join(f"\n- {r['text']}" for r in reminders[:5]))
        lines.append(f"Notes I remember: {len(notes)}." + "".join(f"\n- {n}" for n in notes[-3:]))
        return "\n".join(lines)
    if key == "plan":
        steps = []
        for g in goals[:3]:
            todo = [s for s in g.get("steps", []) if not s.get("done")]
            steps.append(todo[0]["text"] if todo else g["title"])
        for r in reminders[:3]:
            steps.append("Reminder: " + r["text"])
        if not steps:
            return "Nothing is planned yet. Tell me a goal (\"add goal ...\") or a reminder (\"remind me to ...\") and I will plan around it."
        return "Here is a simple plan for today:\n" + "\n".join(f"{i}. {s}" for i, s in enumerate(steps, 1))
    if key == "todo":
        if not notes:
            return "I have no notes yet. Say \"remember ...\" first and I will turn them into a to-do list."
        return "Your notes as a to-do list:\n" + "\n".join(f"- [ ] {n}" for n in notes[-10:])
    return "I do not know that skill."
