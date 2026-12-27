"""
personas.py - how Forge TALKS (one voice) and a few offline "skill recipes".

WHY it exists:
    Forge used to have three styles to pick from (Classic, Jarvis, Ultron). They only changed the colours and the
    tone, so they looked like three assistants. In v0.36 they became ONE Forge that keeps the good parts of each:
    calm and precise (Jarvis), short sentences and a little dry wit (Ultron), friendly and plain (Classic).
    The recipe ideas come from OpenUltron and OpenJarvis (Apache-2.0) and are written again here; no code is copied.

HOW it works:
    - persona_block() is added to the end of the AI instructions (assistant.py). It changes the TONE only; the
      rules about tools and about not touching the clip maker stay exactly as they were.
    - run_skill() builds the recipe answers from the companion file (goals, reminders, notes).

HOW TO IMPROVE:
    - Edit VOICE below to change how Forge sounds. Add recipes that call more of Forge's own tools.
"""

import re

VOICE = (
    "\n\nHow you speak (tone only): you are Forge, one assistant. Calm, precise and friendly, in short plain "
    "sentences, with a light dry wit at most once in a while. Never rude. If the user asks you to do something in "
    "the app, do it with a tool, then say in one sentence what happened. When your answer may be read aloud, use no "
    "markdown, no emojis and no bullet symbols.")


def persona_block() -> str:
    return VOICE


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
