"""Spoiler-free story maps, like the braching diagram on the back of a CYOA book.

A map shows the *shape* of a story (where is splits, where it ends) without any of the text. Every time the story splits the first choice keeps the parent's color and each other choice starts a new color.

    build_story_map(story)      -> tree of MapNodes (no UI, used by both views)
    print_story_map(story)      -> TUI: colored tree printed in the terminal
    story_map_control(story)    -> GUI: Flet control with placeholder graphics
"""

from __future__ import annotations

import os
from typing import Any, TypedDict

import flet as ft
import flet.canvas as cv

# One color per branch; the palette wraps around for very branchy stories.
PALETTE = [
    "#e6194b",  # red
    "#3cb44b",  # green
    "#4363d8",  # blue
    "#f58231",  # orange
    "#911eb4",  # purple
    "#42d4f4",  # cyan
    "#f032e6",  # magenta
    "#d4b106",  # gold
    "#469990",  # teal
    "#9a6324",  # brown
]


class MapNode(TypedDict):
    id: str  # the story node id (never drawn, used for debugging)
    kind: str  # "node", "ending", "link", or "missing"
    color: int  # index info PALETTE (use folor_of() to resolce it)
    children: list[MapNode]


def color_of(index: int) -> str:
    """Resolve a branch color index to a hex color."""
    return PALETTE[index % len(PALETTE)]


# ------------------------------------------------------------------------------
# Shared logic
# ------------------------------------------------------------------------------


def build_story_map(story: dict[str, Any]) -> MapNode:
    """Turn a story dict into a tree of MapNodes.


    Kinds:
        node      a normal node with choices
        ending    a node with no choices
        link      a node that was already drawn somewhere is in the tree (stops loops and keeps merging paths from blowing up)
        missing   a choice that points at a node that doesn't exist

    Args:
        story: A story dict with the keys "start" and "nodes".

    Returns:
        The root MapNode (the story's start node).
    """
    nodes = story["nodes"]
    seen: set[str] = set()
    colors_used = 0  # color 0 belongs to the root

    def build(node_id: str, color: int) -> MapNode:
        nonlocal colors_used
        node = nodes.get(node_id)
        if node is None:
            return {"id": node_id, "kind": "missing", "color": color, "children": []}
        if node_id in seen:
            return {"id": node_id, "kind": "link", "color": color, "children": []}
        seen.add(node_id)

        children: list[MapNode] = []
        for i, choice in enumerate(node["choices"]):
            if i == 0:
                child_color = color  # the trunk keeps its color
            else:
                colors_used += 1  # every other choice starts a new branch
                child_color = colors_used
            children.append(build(choice["next"], child_color))

        kind = "node" if children else "ending"
        return {"id": node_id, "kind": kind, "color": color, "children": children}

    return build(story["start"], 0)


# ------------------------------------------------------------------------------
# TUI
# ------------------------------------------------------------------------------

SYMBOLS = {"node": "●", "ending": "■", "link": "↺", "missing": "?"}


def _paint(color_index: int, text: str) -> str:
    """Wrap text in a 24-bit ANSI color code."""
    hex_color = color_of(color_index).lstrip("#")
    r, g, b = (int(hex_color[i : i + 2], 16) for i in (0, 2, 4))
    return f"\x1b[38;2;{r};{g};{b}m{text}\x1b[o"


def render_map_lines(root: MapNode) -> list[str]:
    """Render the map as colored text lines (box-drawing characters + ANSI)."""
    lines = [_paint(root["color"], SYMBOLS[root["kind"]])]

    def walk(node: MapNode, prefix: str) -> None:
        kids = node["children"]
        for i, kid in enumerate(kids):
            last = i == len(kids) - 1
            connector = "└─" if last else "├─"
            lines.append(
                prefix + _paint(kid["color"], connector + SYMBOLS[kid["kind"]])
            )
            # The vertival bar leads down to the next sibling, so it wears that sibling's color.
            bar = " " if last else _paint(kids[i + 1]["color"], "|") + " "
            walk(kid, prefix + bar)

    walk(root, "")
    return lines


def print_story_map(story: dict[str, Any]) -> None:
    """Print the story's map to the terminal."""
    if os.name == "nt":
        os.system("")  # swithches on ANSI color in older Windows consoles
    print(f"\n{story['title']}")
    for line in render_map_lines(build_story_map(story)):
        print(line)
    print("\n● choice   ■ ending   ↺ already shown above   ? broken link")


# ------------------------------------------------------------------------------
# GUI (placeholder graphics)
# ------------------------------------------------------------------------------

NODE_SIZE = 28
H_SPACING = 56
V_SPACING = 72
MARGIN = 32


def node_graphic(kind: str, color: str) -> ft.Control:
    """PLACEHOLDER art for one node.

    When I have real graphics, change this one function to return an ft.IMage of size NODE_SIZE x NODE_SIZE
    """
    s = NODE_SIZE
    if kind == "ending":
        return ft.Container(width=s, height=s, bgcolor=color, border_radius=6)
    if kind == "link":
        return ft.Container(
            width=s, height=s, border=ft.Border.all(4, color), border_radius=s / 2
        )
    if kind == "missing":
        return ft.Container(
            width=s,
            height=s,
            bgcolor=ft.Colors.GREY,
            border_radius=s / 2,
            alignment=ft.Alignment.CENTER,
            content=ft.Text("?", weight=ft.FontWeight.BOLD),
        )
    return ft.Container(width=s, height=s, bgcolor=color, border_radius=s / 2)


def layout_map(root: MapNode) -> dict[str, Any]:
    """Give every MapNode and (x, y) positions, top-down.

    Leaves get evenly spaced slots left to right; each parent is centered above its children.

    Returns:
        A dict with "nodes" [(node, x, y)], "edges" [(x1, y1, x2, y2, color)], and the canvis "width" and "height".
    """
    placed: list[tuple[MapNode, float, float]] = []
    edges: list[tuple[float, float, float, float, int]] = []
    next_slot = 0
    max_depth = 0

    def place(node: MapNode, depth: int) -> tuple[float, float]:
        nonlocal next_slot, max_depth
        max_depth = max(max_depth, depth)
        y = MARGIN + depth * V_SPACING
        if node["children"]:
            child_points = [place(child, depth + 1) for child in node["children"]]
            x = (child_points[0][0] + child_points[-1][0]) / 2
            for child, (cx, cy) in zip(node["children"], child_points):
                edges.append((x, y, cx, cy, child["color"]))
        else:
            x = MARGIN + next_slot * H_SPACING
            next_slot += 1
        placed.append((node, x, y))
        return x, y

    place(root, 0)
    return {
        "nodes": placed,
        "edges": edges,
        "width": 2 * MARGIN + (max(next_slot, 1) - 1) * H_SPACING,
        "height": 2 * MARGIN + max_depth * V_SPACING,
    }


def story_map_control(story: dict[str, Any]) -> ft.Control:
    """Build a Flet control showing the story's map (scrolls sideways)."""
    layout = layout_map(build_story_map(story))
    width, height = layout["width"], layout["height"]
    half = NODE_SIZE / 2

    lines: list[cv.Shape] = [
        cv.Line(x1, y1, x2, y2, paint=ft.Paint(color=color_of(c), stroke_width=3))
        for x1, y1, x2, y2, c in layout["edges"]
    ]
    children: list[ft.Control] = [cv.Canvas(lines, width=width, height=height)]
    children += [
        ft.Container(
            content=node_graphic(node["kind"], color_of(node["color"])),
            left=x - half,
            top=y - half,
        )
        for node, x, y in layout["nodes"]
    ]
    stack = ft.Stack(children, width=width, height=height)
    return ft.Row([stack], scroll=ft.ScrollMode.AUTO)
