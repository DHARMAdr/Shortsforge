"""
gamepacks.py - the list of games ShortsForge knows, and everything that depends on WHICH game it is.

WHY it exists:
    Until v0.19 the app was built only for Valorant: the word "valorant" was written into the
    server, the assistant, the titles and the hashtags. Now there are many games (GTA, PUBG,
    X-Men / Marvel Rivals, Fortnite ...), so one place answers "what is this game called, how do
    we find its moments, what hashtags and character names go with it?".

HOW it works:
    - games/catalog.json holds one entry per game (id, name, spellings people type, hashtags,
      title words, character names, and how its moments are found).
    - games/<id>.json is the detection profile of that game (read by config.load_game_profile).
    - normalize()   : any text or id  ->  a known game id (never raises; unknown = "generic")
    - detect_in_text(): finds a game name inside a sentence or a file name ("make gta shorts")
    - characters()  : {"Wolverine": ["wolverine", "logan"], ...} for the scene search
    - hashtags()    : starter hashtags for the game
    Two ways to find moments (the catalog field "method"):
        feed   - reads the kill feed (Valorant). Exact kills.
        action - listens and watches: gunfire-like sound, loudness, fast movement, screen events
                 such as GTA's WASTED screen (gameaction.py). Works for any game, but it measures
                 excitement, not kills. Teaching the app your name gives exact kills again.

HONEST LIMITS:
    - Only Valorant has a kill-feed rule that was tuned on real footage. Every other game is marked
      "verified": false in the catalog until it has been measured on real recordings.

HOW TO IMPROVE:
    - When you have real footage of a game, tune games/<id>.json, switch its method to "feed"
      and set "verified": true.
    - Add more games by adding an entry to catalog.json and a copy of generic.json.
"""

import json
import re
from functools import lru_cache
from pathlib import Path

GAMES_DIR = Path(__file__).resolve().parent / "games"
DEFAULT_GAME = "valorant"          # what the app did before there were other games
FALLBACK_GAME = "generic"          # "any other game": action moments, no assumptions


@lru_cache(maxsize=1)
def _load() -> dict:
    """The catalog as {id: entry}. An unreadable file gives just Valorant, so the app still starts."""
    try:
        data = json.loads((GAMES_DIR / "catalog.json").read_text(encoding="utf-8"))
        return {g["id"]: g for g in data["games"]}
    except (OSError, ValueError, KeyError, TypeError):
        return {DEFAULT_GAME: {"id": DEFAULT_GAME, "name": "Valorant", "aliases": ["valorant"],
                               "method": "feed", "verified": True, "tags": ["#valorant", "#gaming"],
                               "neutral": ["Moment", "Highlight", "Play", "Clip"]}}


PINNED = ["valorant", "gta5", "pubg", "xmen"]     # the games asked for first stay on top of the menu


def all_games() -> list:
    """Every game: the pinned ones first, then A to Z, 'any other game' last (the order of the menu)."""
    games = list(_load().values())

    def rank(g):
        pinned = PINNED.index(g["id"]) if g["id"] in PINNED else len(PINNED)
        return (g["id"] == FALLBACK_GAME, pinned, g["name"].lower())
    games.sort(key=rank)
    return games


def ids() -> list:
    return [g["id"] for g in all_games()]


def _aliases(game: dict) -> list:
    """All the ways a person may write the game, longest first (so 'gta online' beats 'gta')."""
    words = {game["id"], game["name"].lower(), *[a.lower() for a in game.get("aliases", [])]}
    return sorted((w for w in words if w), key=len, reverse=True)


def normalize(value, default: str = DEFAULT_GAME) -> str:
    """Turn an id, a name or a sentence into a game id. Unknown or empty text gives `default`."""
    text = str(value or "").strip().lower()
    if not text:
        return default
    games = _load()
    if text in games:
        return text
    found = detect_in_text(text)
    return found or default


def detect_in_text(text: str):
    """The game named in a sentence or file name, or None. 'GTA_V_2026-11-02.mp4' -> 'gta5'.

    Whole words only, so 'apexes' or 'scoop' never match 'apex' or 'cod'.
    HOW TO IMPROVE: look at the video's folder name too, or at its first frames.
    """
    low = " " + re.sub(r"[_.\-/\\]+", " ", str(text or "").lower()) + " "
    low = re.sub(r"\s+", " ", low)
    best = None                                   # (length of the matching word, id)
    for game in _load().values():
        if game["id"] == FALLBACK_GAME:
            continue
        for word in _aliases(game):
            clean = re.sub(r"[_.\-/\\]+", " ", word)
            if re.search(r"(?<![a-z0-9])" + re.escape(clean) + r"(?![a-z0-9])", low):
                if best is None or len(clean) > best[0]:
                    best = (len(clean), game["id"])
    return best[1] if best else None


def get(game_id) -> dict:
    """The catalog entry (a safe copy) for a game id; unknown ids give the 'any other game' entry."""
    games = _load()
    entry = games.get(normalize(game_id)) or games.get(FALLBACK_GAME) or next(iter(games.values()))
    return dict(entry)


def name(game_id) -> str:
    return get(game_id)["name"]


def method(game_id) -> str:
    """'feed' (reads the kill feed) or 'action' (sound, movement, screen events)."""
    return get(game_id).get("method", "action")


def hashtags(game_id) -> list:
    return list(get(game_id).get("tags") or ["#gaming", "#gameplay", "#clips"])


def neutral_words(game_id) -> list:
    """Title words for a moment that is not a counted kill ('Chaos', 'Team fight' ...)."""
    return list(get(game_id).get("neutral") or ["Moment", "Highlight", "Play", "Clip"])


def characters(game_id) -> dict:
    """{'Wolverine': ['wolverine', 'logan']} for the scene search. {} when the game has none."""
    entry = get(game_id)
    if entry.get("characters"):
        return {n: [a.lower() for a in aliases] for n, aliases in entry["characters"].items()}
    file = entry.get("characters_file")
    if file:
        try:
            data = json.loads((GAMES_DIR / file).read_text(encoding="utf-8"))
            return {n: [a.lower() for a in aliases] for n, aliases in data["agents"].items()}
        except (OSError, ValueError, KeyError):
            return {}
    return {}


def summary() -> list:
    """What the screen needs to build its game menu (small, safe to send to a phone)."""
    return [{"id": g["id"], "name": g["name"], "method": g.get("method", "action"),
             "verified": bool(g.get("verified")), "genre": g.get("genre", "")} for g in all_games()]
