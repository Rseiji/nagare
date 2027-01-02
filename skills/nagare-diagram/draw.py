"""Draws a diagram from a short description: an image, and a file for excalidraw.com.

Use: python3 draw.py <file.json> [--replace]

The description says what the boxes are and which arrows connect them. The code decides the
places, so boxes never cover each other and no arrow goes behind a box.
"""

import argparse
import json
import sys
import unicodedata
from dataclasses import dataclass, field
from html import escape
from itertools import pairwise
from pathlib import Path
from typing import Any

MAX_BOXES = 15
"""More than this confuses more than it explains."""
MAX_ARROWS = 25
MAX_TEXT = 90
MAX_LABEL = 40

FONT = 18
LINE = 1.25
WRAP = 220
SPACE = 48
"""Between two boxes of the same row."""
GAP = 26
"""Between a row and what is above it."""
ROW = 12
MARGIN = 40

INK = "#1e1e1e"
COLORS = ["#a5d8ff", "#b2f2bb", "#ffec99", "#ffc9c9", "#d0bfff"]
PLAIN = "#ffffff"


class DiagramError(Exception):
    """The description cannot become a diagram."""


@dataclass
class Box:
    """Something with a place: a box, or the point where an arrow crosses a row."""

    text: str = ""
    color: str = PLAIN
    width: float = 0
    height: float = ROW
    x: float = 0
    """The center. The top is in `y`."""
    y: float = 0
    lines: list[str] = field(default_factory=list)


@dataclass
class Arrow:
    start: str
    end: str
    label: str = ""
    points: list[tuple[float, float]] = field(default_factory=list)
    place: Box | None = None
    """Where the label goes."""


@dataclass
class Diagram:
    title: str
    boxes: dict[str, Box]
    arrows: list[Arrow]
    groups: dict[str, str]
    """The color of each group, for the legend."""


def read(text: str) -> Diagram:
    """Read a description, or say what is wrong with it."""
    try:
        data = json.loads(text)
    except ValueError as error:
        raise DiagramError(f"The description is not valid JSON: {error}") from error
    if not isinstance(data, dict):
        raise DiagramError("The description must be an object with title, boxes and arrows.")
    boxes: dict[str, Box] = {}
    groups: dict[str, str] = {}
    for item in _items(data, "boxes", MAX_BOXES):
        name, label = _text(item, "id", MAX_LABEL), _text(item, "text", MAX_TEXT)
        group = _text(item, "group", MAX_LABEL, needed=False)
        if name in boxes:
            raise DiagramError(f"Two boxes have the id '{name}'.")
        if group and group not in groups:
            if len(groups) == len(COLORS):
                raise DiagramError(f"Use at most {len(COLORS)} groups.")
            groups[group] = COLORS[len(groups)]
        boxes[name] = _sized(label, groups.get(group, PLAIN), 32, 24)
    if not boxes:
        raise DiagramError("The description has no boxes.")
    arrows = []
    for item in _items(data, "arrows", MAX_ARROWS):
        arrow = Arrow(
            _text(item, "from", MAX_LABEL),
            _text(item, "to", MAX_LABEL),
            _text(item, "text", MAX_LABEL, needed=False),
        )
        for name in (arrow.start, arrow.end):
            if name not in boxes:
                raise DiagramError(f"An arrow uses '{name}', which is not the id of a box.")
        if arrow.start == arrow.end:
            raise DiagramError(f"An arrow goes from '{arrow.start}' to itself.")
        arrows.append(arrow)
    diagram = Diagram(_text(data, "title", MAX_TEXT), boxes, arrows, groups)
    _arrange(diagram)
    return diagram


def _items(data: dict[str, Any], name: str, limit: int) -> list[dict[str, Any]]:
    items = data.get(name, [])
    if not isinstance(items, list) or not all(isinstance(item, dict) for item in items):
        raise DiagramError(f"'{name}' must be a list of objects.")
    if len(items) > limit:
        raise DiagramError(
            f"{len(items)} {name} are too many to understand. Use at most {limit}: join what goes "
            "together, or make two diagrams."
        )
    return items


def _text(data: dict[str, Any], name: str, limit: int, needed: bool = True) -> str:
    value = data.get(name, "")
    if not isinstance(value, str) or (needed and not value.strip()):
        raise DiagramError(f"'{name}' must be a text, in {json.dumps(data)[:120]}.")
    value = " ".join(value.split())
    if len(value) > limit:
        raise DiagramError(f"'{value[:30]}...' is too long. Use at most {limit} characters.")
    return value


# The size of the text. No font is read, so this is a little larger than the real one.


def _width(text: str) -> float:
    total = 0.0
    for letter in text:
        if unicodedata.east_asian_width(letter) in "WF":
            total += 1.15
        elif letter in "iljtfr.,:;'|!()[] ":
            total += 0.36
        elif letter in "mwMW@%":
            total += 0.95
        else:
            total += 0.74 if letter.isupper() else 0.6
    return total * FONT


def _sized(text: str, color: str, side: float, top: float) -> Box:
    lines = [""]
    for word in text.split():
        # A word that does not fit in a line alone is cut.
        while _width(word) > WRAP:
            cut = next(i for i in range(len(word), 0, -1) if _width(word[:i]) <= WRAP)
            lines.append(word[:cut])
            word = word[cut:]
        joined = f"{lines[-1]} {word}".strip()
        if _width(joined) <= WRAP:
            lines[-1] = joined
        else:
            lines.append(word)
    lines = [line for line in lines if line]
    width = max(_width(line) for line in lines) + side
    return Box(text, color, width, len(lines) * FONT * LINE + top, lines=lines)


# The places. Boxes go in rows, from top to bottom, and arrows cross the other rows in
# places of their own. Every second row only has arrows and their labels.


def _arrange(diagram: Diagram) -> None:
    back = _going_back(diagram)
    links = [
        (arrow.end, arrow.start) if i in back else (arrow.start, arrow.end)
        for i, arrow in enumerate(diagram.arrows)
    ]
    rows = _rows(list(diagram.boxes), links)
    nodes: dict[Any, Box] = dict(diagram.boxes)
    layers: list[list[Any]] = [[] for _ in range(max(rows.values()) + 1)]
    for name, row in rows.items():
        layers[row].append(name)
    up: dict[Any, list[Any]] = {name: [] for name in nodes}
    down: dict[Any, list[Any]] = {name: [] for name in nodes}
    paths = []
    for i, (first, last) in enumerate(links):
        arrow = diagram.arrows[i]
        middle = (rows[first] + rows[last]) // 2
        path: list[Any] = [first]
        for row in range(rows[first] + 1, rows[last]):
            key = (i, row)
            nodes[key] = Box(width=8)
            if row == middle and arrow.label:
                nodes[key] = arrow.place = _sized(arrow.label, PLAIN, 12, 4)
            up[key], down[key] = [], []
            layers[row].append(key)
            path.append(key)
        path.append(last)
        for above, below in pairwise(path):
            down[above].append(below)
            up[below].append(above)
        paths.append(path)
    _order(layers, up, down)
    _place(layers, nodes, up, down)
    for i, path in enumerate(paths):
        _draw(diagram.arrows[i], path, i in back, nodes, up, down)


def _going_back(diagram: Diagram) -> set[int]:
    """The arrows that close a circle. They are arranged as if they went the other way."""
    leaving: dict[str, list[tuple[int, str]]] = {name: [] for name in diagram.boxes}
    for i, arrow in enumerate(diagram.arrows):
        leaving[arrow.start].append((i, arrow.end))
    back, open_now, seen = set(), set(), set()

    def visit(name: str) -> None:
        seen.add(name)
        open_now.add(name)
        for i, end in leaving[name]:
            if end in open_now:
                back.add(i)
            elif end not in seen:
                visit(end)
        open_now.remove(name)

    for name in diagram.boxes:
        if name not in seen:
            visit(name)
    return back


def _rows(names: list[str], links: list[tuple[str, str]]) -> dict[str, int]:
    """Each box goes two rows below the last one that points to it."""
    rows = dict.fromkeys(names, 0)
    for _ in names:
        for first, last in links:
            rows[last] = max(rows[last], rows[first] + 2)
    return rows


def _order(layers: list[list[Any]], up: dict[Any, Any], down: dict[Any, Any]) -> None:
    """Put each thing near what it connects to, and keep the order with fewer crossings."""
    best, fewest = [list(layer) for layer in layers], _crossings(layers, down)
    for turn in range(12):
        near = up if turn % 2 == 0 else down
        for layer in layers if turn % 2 == 0 else reversed(layers):
            place = {name: i for other in layers for i, name in enumerate(other)}
            layer.sort(key=lambda name: _mean([place[n] for n in near[name]], place[name]))
        crossings = _crossings(layers, down)
        if crossings < fewest:
            best, fewest = [list(layer) for layer in layers], crossings
    layers[:] = best


def _crossings(layers: list[list[Any]], down: dict[Any, Any]) -> int:
    total = 0
    for layer, following in pairwise(layers):
        place = {name: i for i, name in enumerate(following)}
        ends = [(i, place[end]) for i, name in enumerate(layer) for end in down[name]]
        total += sum(a < c and b > d for a, b in ends for c, d in ends)
    return total


def _mean(values: list[float], otherwise: float) -> float:
    return sum(values) / len(values) if values else otherwise


def _place(
    layers: list[list[Any]], nodes: dict[Any, Box], up: dict[Any, Any], down: dict[Any, Any]
) -> None:
    y = 0.0
    for layer in layers:
        height = max((nodes[name].height for name in layer), default=ROW)
        for name in layer:
            # The same height in the whole row, so an arrow that leaves one never meets another.
            nodes[name].y, nodes[name].height = y, height
        y += height + GAP
        _keep_apart([nodes[name] for name in layer], [0.0] * len(layer))
    for turn in range(40):
        near = [up, down][turn % 2]
        for layer in layers if turn % 2 == 0 else reversed(layers):
            wanted = [_mean([nodes[n].x for n in near[name]], nodes[name].x) for name in layer]
            _keep_apart([nodes[name] for name in layer], wanted)


def _keep_apart(boxes: list[Box], wanted: list[float]) -> None:
    """Put each box as near as possible to where it wants to be, without changing the order."""
    offset, offsets = 0.0, []
    for i, box in enumerate(boxes):
        if i:
            offset += (boxes[i - 1].width + box.width) / 2 + SPACE
        offsets.append(offset)
    # Neighbors that want the same place form a block, which goes to the mean of them.
    blocks: list[list[float]] = []
    for want, place in zip(wanted, offsets, strict=True):
        blocks.append([want - place])
        while len(blocks) > 1 and _mean(blocks[-2], 0) > _mean(blocks[-1], 0):
            blocks[-2:] = [blocks[-2] + blocks[-1]]
    starts = [_mean(block, 0) for block in blocks for _ in block]
    for box, start, place in zip(boxes, starts, offsets, strict=True):
        box.x = start + place


def _draw(
    arrow: Arrow,
    path: list[Any],
    going_back: bool,
    nodes: dict[Any, Box],
    up: dict[Any, Any],
    down: dict[Any, Any],
) -> None:
    first, last = nodes[path[0]], nodes[path[-1]]
    points = [(_port(first, path[1], down[path[0]], nodes), first.y + first.height)]
    for name in path[1:-1]:
        node = nodes[name]
        points += [(node.x, node.y), (node.x, node.y + node.height)]
    points.append((_port(last, path[-2], up[path[-1]], nodes), last.y))
    arrow.points = points[::-1] if going_back else points


def _port(box: Box, other: Any, others: list[Any], nodes: dict[Any, Box]) -> float:
    """Arrows on the same side of a box do not touch each other."""
    order = sorted(others, key=lambda name: nodes[name].x)
    step = min(36.0, box.width * 0.8 / len(order))
    return box.x + (order.index(other) - (len(order) - 1) / 2) * step


# The two files.


def _edges(diagram: Diagram) -> tuple[float, float, float, float]:
    boxes = [*diagram.boxes.values(), *(arrow.place for arrow in diagram.arrows if arrow.place)]
    across = [x for arrow in diagram.arrows for x, _ in arrow.points]
    left = min([*across, *(box.x - box.width / 2 for box in boxes)])
    right = max([*across, *(box.x + box.width / 2 for box in boxes)])
    return left, 0.0, right, max(box.y + box.height for box in boxes)


def _legend(diagram: Diagram) -> list[tuple[str, str, float, float]]:
    """The name, the color and the place of each group, one below the other."""
    left, _, _, bottom = _edges(diagram)
    return [
        (name, color, left, bottom + 36 + i * 28)
        for i, (name, color) in enumerate(diagram.groups.items())
    ]


def svg(diagram: Diagram) -> str:
    left, top, right, bottom = _edges(diagram)
    legend = _legend(diagram)
    title = _width(diagram.title) * 1.35
    right = max([right, left + title, *(x + 28 + _width(name) for name, _, x, _ in legend)])
    bottom = max([bottom, *(y + 18 for _, _, _, y in legend)])
    x, y = left - MARGIN, top - MARGIN - 44
    width, height = right - left + 2 * MARGIN, bottom - y + MARGIN
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width:.0f}" height="{height:.0f}" '
        f'viewBox="{x:.1f} {y:.1f} {width:.1f} {height:.1f}" '
        f'font-family="Helvetica, Arial, sans-serif" font-size="{FONT}" fill="{INK}">',
        f"<title>{escape(diagram.title)}</title>",
        '<defs><marker id="head" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" '
        f'markerHeight="8" orient="auto"><path d="M0 0L10 5L0 10z" fill="{INK}"/></marker></defs>',
        f'<rect x="{x:.1f}" y="{y:.1f}" width="{width:.1f}" height="{height:.1f}" fill="white"/>',
        f'<text x="{left:.1f}" y="{top - 36:.1f}" font-size="{FONT * 1.3:.0f}" '
        f'font-weight="bold">{escape(diagram.title)}</text>',
    ]
    for arrow in diagram.arrows:
        points = " ".join(f"{a:.1f},{b:.1f}" for a, b in arrow.points)
        parts.append(
            f'<polyline points="{points}" fill="none" stroke="{INK}" stroke-width="1.6" '
            'stroke-linejoin="round" marker-end="url(#head)"/>'
        )
    for arrow in diagram.arrows:
        if arrow.place:
            parts += [_rectangle(arrow.place, "white", "none"), _lines(arrow.place)]
    for box in diagram.boxes.values():
        parts += [_rectangle(box, box.color, INK), _lines(box)]
    for name, color, a, b in legend:
        parts += [
            f'<rect x="{a:.1f}" y="{b:.1f}" width="18" height="18" rx="4" fill="{color}" '
            f'stroke="{INK}"/>',
            f'<text x="{a + 28:.1f}" y="{b + 15:.1f}">{escape(name)}</text>',
        ]
    return "\n".join([*parts, "</svg>"]) + "\n"


def _rectangle(box: Box, color: str, border: str) -> str:
    return (
        f'<rect x="{box.x - box.width / 2:.1f}" y="{box.y:.1f}" width="{box.width:.1f}" '
        f'height="{box.height:.1f}" rx="8" fill="{color}" stroke="{border}" stroke-width="1.6"/>'
    )


def _lines(box: Box) -> str:
    top = box.y + (box.height - len(box.lines) * FONT * LINE) / 2
    spans = "".join(
        f'<tspan x="{box.x:.1f}" y="{top + (i + 0.8) * FONT * LINE:.1f}">{escape(line)}</tspan>'
        for i, line in enumerate(box.lines)
    )
    return f'<text text-anchor="middle">{spans}</text>'


def excalidraw(diagram: Diagram) -> str:
    """The same diagram, in the format that excalidraw.com opens and edits."""
    ids = {name: f"box-{i}" for i, name in enumerate(diagram.boxes)}
    bound: dict[str, list[dict[str, str]]] = {name: [] for name in diagram.boxes}
    elements = []
    left, top, _, _ = _edges(diagram)
    size = FONT * 1.3
    elements.append(
        _element(
            *("text", "title", left, top - 36 - size, _width(diagram.title) * 1.35, size * LINE),
            **_words(diagram.title, size=size, align="left"),
        )
    )
    for i, arrow in enumerate(diagram.arrows):
        name = f"arrow-{i}"
        x, y = arrow.points[0]
        across, along = [p[0] for p in arrow.points], [p[1] for p in arrow.points]
        ends = [{"elementId": ids[end], "focus": 0, "gap": 1} for end in (arrow.start, arrow.end)]
        for end in (arrow.start, arrow.end):
            bound[end].append({"id": name, "type": "arrow"})
        elements.append(
            _element(
                *("arrow", name, x, y, max(across) - min(across), max(along) - min(along)),
                points=[[a - x, b - y] for a, b in arrow.points],
                lastCommittedPoint=None,
                startBinding=ends[0],
                endBinding=ends[1],
                startArrowhead=None,
                endArrowhead="arrow",
                elbowed=False,
                boundElements=[{"id": f"{name}-text", "type": "text"}] if arrow.place else [],
            )
        )
        if arrow.place:
            elements.append(_inside(arrow.place, name))
    for name, box in diagram.boxes.items():
        elements.append(
            _element(
                *("rectangle", ids[name], box.x - box.width / 2, box.y, box.width, box.height),
                backgroundColor=box.color,
                roundness={"type": 3},
                boundElements=[*bound[name], {"id": f"{ids[name]}-text", "type": "text"}],
            )
        )
        elements.append(_inside(box, ids[name]))
    for i, (name, color, x, y) in enumerate(_legend(diagram)):
        elements.append(_element("rectangle", f"legend-{i}", x, y, 18, 18, backgroundColor=color))
        elements.append(
            _element(
                *("text", f"legend-{i}-text", x + 28, y - 2, _width(name), FONT * LINE),
                **_words(name, align="left"),
            )
        )
    data = {
        "type": "excalidraw",
        "version": 2,
        "source": "nagare",
        "elements": [{**element, "seed": i + 1} for i, element in enumerate(elements)],
        "appState": {"viewBackgroundColor": "#ffffff", "gridSize": None},
        "files": {},
    }
    return json.dumps(data, indent=2, ensure_ascii=False) + "\n"


def _inside(box: Box, container: str) -> dict[str, Any]:
    width = max(_width(line) for line in box.lines)
    height = len(box.lines) * FONT * LINE
    return _element(
        *("text", f"{container}-text", box.x - width / 2, box.y + (box.height - height) / 2),
        *(width, height),
        **{**_words("\n".join(box.lines)), "containerId": container, "originalText": box.text},
    )


def _words(text: str, size: float = FONT, align: str = "center") -> dict[str, Any]:
    return {
        "text": text,
        "originalText": text,
        "fontSize": size,
        "fontFamily": 2,
        "textAlign": align,
        "verticalAlign": "middle",
        "containerId": None,
        "lineHeight": LINE,
        "autoResize": True,
    }


def _element(
    kind: str, name: str, x: float, y: float, width: float, height: float, **more: Any
) -> dict[str, Any]:
    return {
        "id": name,
        "type": kind,
        "x": round(x, 1),
        "y": round(y, 1),
        "width": round(width, 1),
        "height": round(height, 1),
        "angle": 0,
        "strokeColor": INK,
        "backgroundColor": "transparent",
        "fillStyle": "solid",
        "strokeWidth": 1,
        "strokeStyle": "solid",
        "roughness": 1,
        "opacity": 100,
        "groupIds": [],
        "frameId": None,
        "roundness": None,
        "version": 1,
        "versionNonce": 1,
        "isDeleted": False,
        "boundElements": [],
        "updated": 1,
        "link": None,
        "locked": False,
        **more,
    }


def save(description: Path, replace: bool = False) -> list[Path]:
    """Write the image and the editable file beside the description."""
    try:
        diagram = read(description.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError) as error:
        raise DiagramError(f"{description} cannot be read: {error}") from error
    files = {
        description.with_suffix(".svg"): svg(diagram),
        description.with_suffix(".excalidraw"): excalidraw(diagram),
    }
    for path, text in files.items():
        # The user may have edited it in Excalidraw.
        if path.exists() and not replace and path.read_bytes() != text.encode():
            raise DiagramError(
                f"{path} already exists and is different. Use another name for the description, "
                "or --replace to lose what is there."
            )
    for path, text in files.items():
        path.write_bytes(text.encode())
    return list(files)


def main() -> int:
    parser = argparse.ArgumentParser(description="Draw a diagram, as an image and for Excalidraw.")
    parser.add_argument("description", type=Path, help="JSON file with the boxes and the arrows")
    parser.add_argument(
        "--replace", action="store_true", help="lose the files of an earlier diagram, even edited"
    )
    options = parser.parse_args()
    try:
        image, editable = save(options.description, options.replace)
    except DiagramError as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    print(f"Image: {image.resolve()}")
    print(f"To edit in excalidraw.com: {editable.resolve()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
