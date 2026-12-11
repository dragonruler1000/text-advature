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
        base_path = sys._MEIPASS  # type: ignore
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
    with open(
        resource_path(f"src/text_adventure/games/{choice}"), "r", encoding="utf-8"
    ) as f:
        return json.load(f)


def play():
    games = [f for f in os.listdir("src/text_adventure/games") if f.endswith(".json")]
    print(games)
    choice = input("What game do you want to play (include exstention): ")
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


class StoryBuilder:
    def __init__(self, title: str):
        self.story = {"title": title, "start": None, "nodes": {}}

    def add_node(self, node_id: str, text: str, ending: str | None = None) -> None:
        if node_id in self.story["nodes"]:
            raise ValueError(f"Node '{node_id}' already exists")
        node = {"text": text, "choices": []}
        if ending:
            node["ending"] = ending
        self.story["nodes"][node_id] = node
        if self.story["start"] is None:
            self.story["start"] = node_id  # First node becomes the start

    def add_choice(self, from_id: str, text: str, to_id: str) -> None:
        self.story["nodes"][from_id]["choices"].append({"text": text, "next": to_id})

    def validate(self) -> list[str]:
        """Return a list of problems (empty if the story is valid)."""
        problems = []
        nodes = self.story["nodes"]
        if self.story["start"] not in nodes:
            problems.append("Start node is missing")
        for node_id, node in nodes.items():
            for choice in node["choices"]:
                if choice["next"] not in nodes:
                    problems.append(
                        f"'{node_id}' links to missing node '{choice['next']}'"
                    )
            if not node["choices"] and "ending" not in node:
                problems.append(
                    f"'{node_id}' has no choices and isn't marked as an ending"
                )
        return problems

    def save(self, path: str) -> None:
        problems = self.validate()
        if problems:
            raise ValueError("\n".join(problems))
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self.story, f, indent=2, ensure_ascii=False)


def write():
    print("\n Welcome to the story builder")
    name = input("what is the name of the story: ")
    b = StoryBuilder(name)
    while True:
        print(
            "\n Modes \n 1 - Add node \n 2 - Add ending \n 3 - Add choice \n 4 - save & quit \n 5 - quit without saving"
        )
        mode = int(input("What do you want to do: "))
        if mode == 1:
            node_id = input("What do you want to name the node <node id>: ")
            node_text = input("What is the text for the node: ")
            b.add_node(node_id, node_text)
        if mode == 2:
            node_id = input("What do you want to name the ending node <node id>: ")
            node_text = input("What is the text for the ending: ")
            type = input("Is the ending a win or lose: ")
            b.add_node(node_id, node_text, type)
        if mode == 3:
            choice_from = input("What node is this for: ")
            choice_text = input("What is the text for the ending: ")
            choice_next = input("What is the node id to go to: ")
            b.add_choice(from_id=choice_from, text=choice_text, to_id=choice_next)
        if mode == 4:
            b.save(f"src/text_adventure/games/{name}.json")
            break
        if mode == 5:
            break


def main():
    print("Text Adventures")
    while True:
        print("\n Advalible Modes:")
        print("1. Play a story")
        print("2. Write a story to file")
        print("3. Quit")
        mode = int(input("\n What do you want to do: "))
        if mode == 1:
            play()
        elif mode == 2:
            write()
        elif mode == 3:
            break
        else:
            print("Invalid option")


if __name__ == "__main__":
    main()
