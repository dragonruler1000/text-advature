"""Where stories live, and how new ones get imported.

Weo folders are searched:

    builtin_games_dir() stories shipped with the app. Read only once the app is built (on Android you can't write here).
    user_games_dir()    stories the player imported or wrote. In a built Flet app this is the app's private data folder, which survives restarts and is writable on every platform. When running from source it is the built-in folder, so dropping files in still works whild developing.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

_APP_DIR = Path(__file__).resolve().parent


def builtin_games_dir() -> Path:
    """Find the folder of stories that ship with the app.
    Tries in order: next to this file (this is where it ends up in a `flet build`, e.g. app/games), .app/games, the PyInstaller bundle, and the source-tree path used while developing.
    """
    candidates = [_APP_DIR/ "games", Path("app/games")]
    bundle = getattr(sys, "_MEIPASS", None)
    if bundle:
        candidates.append(Path(bundle) / "src" / "text_adventure" / "games")
    candidates.append(Path("src/text_adventure/games"))
    for folder in candidates:
        if folder.is_dir():
            return folder
    return candidates[0]

def user_games_dir() -> Path:
    """Return the writable folder for imported and newly written stories."""
    storage = os.environ.get("FLET_APP_STORAGE_DATA")
    if storage:
        folder = Path(storage) / "games"
    elif getattr(sys, "frozen", False):
        # A PyInstaller app unpacks into a temp folder that is deleted on
        # exit, so imported stories need a permanent home of their own.
        folder = Path.home() / ".text_adventure" / "games"
    else:
        folder = builtin_games_dir()
    folder.mkdir(parents=True, exist_ok=True)
    return folder

def list_games() -> list[str]:
    """Return the story file names (*.json) from both folders, sorted."""
    names: set[str] = set()
    for folder in (builtin_games_dir(), user_games_dir()):
        if folder.is_dir():
            names.update(p.name for p in folder.glob("*.json"))
    return sorted(names)

def game_path(filename: str) -> Path:
    """Find a story file by name (imported stories win over built-in ones).
    
    Raises:
        FileNotFoundError: If neither folder has a file with that name.
    """
    for folder in (user_games_dir(), builtin_games_dir()):
        path = folder / filename
        if path.is_file():
            return path
    raise FileNotFoundError(filename)

def story_problems(data: object) -> list[str]:
    """Return structural problems that would stop a story from being playable.
    
    An empty list means the data looks like a story. Links that point at missing nodes and unreachable nodes are *not* counted here, since the map view exists to show exists to show exactly those.
    """
    if not isinstance(data, dict):
        return["The top level must be a JSON object"]
    missing = [key for key in ("title", "start", "nodes") if key not in data]
    if missing:
        return [f"missing {', '.join(repr(key) for key in missing)}"]

    nodes = data["nodes"]
    if not isinstance(nodes, dict) or not nodes:
        return ["'nodes' must be an object with at least one node"]
    if not isinstance(data["start"], str) or data["start"] not in nodes:
        return [f"the start node {data['start']!r} doesn't exist"]

    problems: list[str] = []
    for node_id, node in nodes.items():
        if (
            not isinstance(node, dict)
            or "text" not in node
            or not isinstance(node.get("choices"), list)
        ):
            problems.append(f"node '{node_id}' needs 'text' and a 'choices' list")
            continue
        for choice in node["choices"]:
            if not isinstance(choice, dict) or "text" not in choice or "next" not in choice:
                problems.append(f"node '{node_id}' has a choice without 'text' and 'next'")
    return problems

def _unique_path(folder: Path, name: str) -> Path:
    """Return folder/name, or folder/name_2, name_3... if it already exists."""
    dest = folder / name
    stem, suffix = Path(name).stem, Path(name).suffix
    n = 2
    while dest.exists():
        dest = folder / f"{stem}_{n}{suffix}"
        n += 1
    return dest

def import_story(name: str, raw: bytes) -> Path:
    """Check a story file's contents and save it to the user's games folder.
    
    Args:
        name: The picked file's name (only the base name is used).
        raw: The file's bytes.
    
    Returns:
        Where the story was saved. Existing giles are never overwritten; a number is added to the name insted.

    Raises:
        ValueError: If the file isn't a .json file, isn't valid JSON, or doesn't look like a story. The message is ment for the player.
        OSError: If the file couldn't be written.
    """
    name = Path(name).name
    if not name.lower().endswith(".json"):
        raise ValueError("not a .json file")
    try:
        data = json.loads(raw.decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError) as err:
        raise ValueError(f"not valid JSON ({err})") from err
    problems = story_problems(data)
    if problems:
        raise ValueError("; ".join(problems[:3]))

    dest = _unique_path(user_games_dir(), name)
    dest.write_bytes(raw)
    return dest