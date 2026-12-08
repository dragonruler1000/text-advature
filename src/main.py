import flet as ft
import os, sys, json
from typing import TypedDict
from pathlib import Path

class Choice(TypedDict):
    text: str
    next: str

class Node(TypedDict):
    text: str
    choices: list[Choice]

class Story(TypedDict):
    title: str
    start: str
    nodes: dict[str, Node]

def resource_path(relative_path):
    """Get absoluth path to resource
    
    Args:
        relative_path: The relitive path to the file
    
    Returns:
        The absolute path to the file
    """
    try:
        base_path = sys._MEIPASS # type: ignore
    except Exception:
        base_path = os.path.abspath(".")

    return os.path.join(base_path, relative_path)
def chosen_game(choice: str) -> Story:
    """Load a story from its JSON file in the games directory.
    
    Args:
        choice: File name of the story, including the exstension (e.g. "game1.json"), relative to src/games/.
    
    Returns:
        The chosen story as a python dict with the keys "title" (str), "start" (str, the id of the first node), and "nodes" (dict mapping node ids to node dicts).

    Raises:
        FileNotFoundError: If no story file named `choice` exists.
        json.JSONDecodeError: If the file is not valid JSON.
    """
    with open(resource_path(f"src/games/{choice}"), "r", encoding="utf-8") as f:
        return json.load(f)
        


def main():
    games = os.listdir("src/games")
    print(games)
    choice = input("What game do you want to play (.json only): ")
    game = chosen_game(choice)
    nodes = game["nodes"]
    current = nodes[game["start"]]
    print(game["title"])
    while True:
        print("\n" + current["text"])

        if not current["choices"]:
            print(f"\nThe End ({current.get('ending', 'unkown')})")
            break

        for i, choice in enumerate(current["choices"], start=1):
            print(f"{i}. {choice['text']}")

        pick = int(input("> ")) - 1
        current = nodes[current["choices"][pick]["next"]]


if __name__ == "__main__":
    main()