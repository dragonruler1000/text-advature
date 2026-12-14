import flet as ft
import os, sys, json
from typing import TypedDict
from pathlib import Path

from story_map import print_story_map, story_map_control
from story_files import game_path, import_story, list_games, user_games_dir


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
    with open(game_path(choice), "r", encoding="utf-8") as f:
        return json.load(f)


def play():
    games = [f for f in list_games() if f.endswith(".json")]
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


def show_map():
    print(list_games())
    choice = input("What story do you want a map of (include extension): ")
    print_story_map(chosen_game(choice))  # type: ignore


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
            b.save(f"{user_games_dir()}{name}.json")
            break
        if mode == 5:
            break


ENDING_TYPES = ["win", "lose", "neutral"]


def safe_filename(title: str) -> str:
    """Turn a story title into something safe to use as a file name."""
    cleaned = "".join(c for c in title if c.isalnum() or c in "-_ ").strip()
    return cleaned.replace(" ", "_") or "untitled"


def ui_main(page: ft.Page):
    page.title = "Text Adventures"
    page.scroll = ft.ScrollMode.AUTO
    page.padding = 16

    page.theme = ft.Theme(
        color_scheme_seed=ft.Colors.GREEN, surfaces=ft.ThemeSurfaces.TONAL
    )
    page.dark_theme = ft.Theme(
        color_scheme_seed=ft.Colors.BLUE, surfaces=ft.ThemeSurfaces.TONAL
    )

    # ------- helpers --------
    def snack(msg: str):
        page.show_dialog(ft.SnackBar(ft.Text(msg)))

    def alert(title: str, message: str):
        page.show_dialog(
            ft.AlertDialog(
                title=ft.Text(title),
                content=ft.Text(message),
                actions=[ft.TextButton("OK", on_click=lambda e: page.pop_dialog())],
            )
        )

    def show(title: str, *controls: ft.Control, back: bool = True):
        """Replace whatever is on screen with a titled, single-column view."""
        page.clean()
        header: list[ft.Control] = [ft.Text(title, size=42, weight=ft.FontWeight.BOLD)]
        if back:
            header.insert(0, ft.TextButton("< Back", on_click=lambda e: home()))
        page.add(
            ft.Column(
                [*header, *controls],
                width=640,
                spacing=12,
                horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            )
        )
        page.update()

    # ----------- home -----------
    def home():
        show(
            "text Adventures",
            ft.Button("Play a story", on_click=lambda e: pick_story()),
            ft.Button("Write a story", on_click=lambda e: new_story()),
            ft.Button(
                "View a story map",
                on_click=lambda e: pick_story("Choose a story to map", show_map),
            ),
            ft.Button("Import stories", on_click=import_stories),
            back=False,
        )

    # ----------- play ------------
    def pick_story(title: str = "Choose a story", on_pick=None):
        on_pick = on_pick or play_story
        try:
            games = list_games()
        except FileNotFoundError:
            games = []

        def opener(filename: str):
            return lambda e: on_pick(filename)

        if games:
            controls: list[ft.Control] = [
                ft.Button(g.removesuffix(".json"), on_click=opener(g)) for g in games
            ]
        else:
            controls = [ft.Text(f"No stories found in {user_games_dir()}")]
        show(title, *controls)

    def play_story(filename: str):
        try:
            game = chosen_game(filename)
            game["nodes"][game["start"]]  # Make sure the start node exists
        except (OSError, json.JSONDecodeError, KeyError) as err:
            snack(f"Couldn't load {filename}: {err!r}")
            return
        step(game, game["start"])

    def step(game: Story, node_id: str):
        nodes = game["nodes"]
        node = nodes[node_id]

        def chooser(target: str):
            def handler(e):
                if target not in nodes:
                    snack(f"This story is broken: missing node '{target}'")
                    return
                step(game, target)

            return handler

        parts: list[ft.Control] = [ft.Text(node["text"], size=18)]
        if node["choices"]:
            parts += [
                ft.Button(c["text"], on_click=chooser(c["next"]))
                for c in node["choices"]
            ]
        else:
            parts += [
                ft.Divider(),
                ft.Text(
                    f"The End ({node.get('ending', 'unkown')})",
                    size=22,
                    weight=ft.FontWeight.BOLD,
                ),
                ft.Button("Play again", on_click=lambda e: step(game, game["start"])),
            ]
        show(game["title"], *parts)

    # ------- write ---------
    def new_story():
        title_field = ft.TextField(label="Story title", autofocus=True)

        def start(e):
            title = (title_field.value or "").strip()
            if not title:
                snack("Give your story a title first")
                return
            edit_story(StoryBuilder(title))

        title_field.on_submit = start
        show("New story", title_field, ft.Button("Start writing", on_click=start))

    def edit_story(b: StoryBuilder):
        nodes = b.story["nodes"]
        options = [ft.DropdownOption(key=n, text=n) for n in nodes]

        # -- add node form --
        node_id = ft.TextField(label="Node id (e.g. lamp_room)")
        node_text = ft.TextField(label="Node text", multiline=True, min_lines=2)
        ending = ft.Dropdown(
            label="node type",
            value="none",
            options=[ft.DropdownOption(key="none", text="Normal node")]
            + [ft.DropdownOption(key=t, text=f"Ending ({t})") for t in ENDING_TYPES],
        )

        def add_node(e):
            nid = (node_id.value or "").strip()
            text = (node_text.value or "").strip()
            if not nid or not text:
                snack("A node needs both an id and some text")
                return
            try:
                b.add_node(nid, text, None if ending.value == "none" else ending.value)
            except ValueError as err:
                snack(str(err))
                return
            edit_story(b)

        # -- add choice form --
        from_dd = ft.Dropdown(label="from node", options=options)
        choice_text = ft.TextField(label="choice text")
        to_dd = ft.Dropdown(label="Leads to node", options=options)

        def add_choice(e):
            text = (choice_text.value or "").strip()
            if not (from_dd.value and to_dd.value and text):
                snack("Pick both nodes and write the choice text")
                return
            if "ending" in nodes[from_dd.value]:
                snack("Ending nodes can't have choices")
                return
            b.add_choice(from_dd.value, text, to_dd.value)
            edit_story(b)

        # -- story overview --
        overview: list[ft.Control] = []
        for nid, node in nodes.items():
            tags = []
            if nid == b.story["start"]:
                tags.append("start")
            if "ending" in node:
                tags.append(f"ending: {node['ending']}")
            label = nid + (f" ({', '.join(tags)})" if tags else "")
            lines: list[ft.Control] = [
                ft.Text(label, weight=ft.FontWeight.BOLD),
                ft.Text(node["text"]),
            ]
            lines += [
                ft.Text(f"  -> {c['text']} [{c['next']}]") for c in node["choices"]
            ]
            overview.append(
                ft.Card(content=ft.Container(ft.Column(lines, spacing=4), padding=12))
            )

        # -- save --
        def save(e):
            problems = b.validate()
            if problems:
                alert("Fix these before saving", "\n".join(problems))
                return
            path = user_games_dir() / f"{safe_filename(b.story['title'])}.json"
            try:
                path.parent.mkdir(parents=True, exist_ok=True)
                b.save(str(path))
            except OSError as err:
                snack(f"Couldn't save: {err!r}")
                return
            home()
            snack(f"Saved {path.name}")

        show(
            b.story["title"],
            ft.Text("Add a node (the first one you add is the start)", size=10),
            node_id,
            node_text,
            ending,
            ft.Button("Add node", on_click=add_node),
            ft.Divider(),
            ft.Text("Add a choice", size=18),
            from_dd,
            choice_text,
            to_dd,
            ft.Button("Add choice", on_click=add_choice),
            ft.Divider(),
            ft.Text("Your story so far", size=18),
            *(overview or [ft.Text("Nothing yet")]),
            ft.FilledButton("Save story", on_click=save),
        )

    # ------- show map ---------

    def show_map(filename: str):
        try:
            game = chosen_game(filename)
        except (OSError, json.JSONDecodeError) as err:
            snack(f"Couldn't load {filename}: {err!r}")
            return
        show(
            f"{game['title']}: map",
            story_map_control(game),  # type: ignore
            ft.Text(
                "Each color is a branch. Squares are endings; rings point back to a spot already shown."
            ),
        )

    async def import_stories(e):
        picker = ft.FilePicker() # services register themselves with the page
        files = await picker.pick_files(
            dialog_title="Choose story files", allow_multiple=True, with_data=True
        )
        if not files:
            return # cancelled
        reults, ok = [], 0
        for f in files:
            try:
                raw = f.bytes
                if raw is None and f.path:
                    raw = Path(f.path).read_bytes()
                if raw is None:
                    raise ValueError("Couldn't read the file")
                dest = import_story(f.name, raw)
                reults.append(f"Imported {dest.name}")
            except (ValueError, OSError) as err:
                reults.append(f"Skipped {f.name}: {err}")
        alert(f"Imported {ok} of {len(files)}", "\n".join(reults))


    home()


def main():
    print("Text Adventures")
    while True:
        print("\n Advalible Modes:")
        print("1. Play a story")
        print("2. Write a story to file")
        print("3. View a story map")
        print("4. Quit")
        mode = int(input("\n What do you want to do: "))
        if mode == 1:
            play()
        elif mode == 2:
            write()
        elif mode == 3:
            show_map()
        elif mode == 4:
            break
        else:
            print("Invalid option")


if __name__ == "__main__":
    if "--cli" in sys.argv:
        main()
    else:
        ft.run(ui_main)
