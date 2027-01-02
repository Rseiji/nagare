"""The diagrams: what is refused, and that nothing covers anything."""

import json
import random
import subprocess
import sys
from itertools import combinations, pairwise
from pathlib import Path
from xml.etree import ElementTree

import draw
import pytest
from draw import DiagramError, read, save, svg

SKILL = Path(__file__).parent.parent / "skills" / "nagare-diagram" / "SKILL.md"
EXAMPLE = SKILL.read_text(encoding="utf-8").split("```json\n")[1].split("```")[0]


def describe(boxes, arrows, title="A title"):
    return json.dumps({"title": title, "boxes": boxes, "arrows": arrows})


def sides(box):
    return box.x - box.width / 2, box.y, box.x + box.width / 2, box.y + box.height


def overlap(one, other):
    a, b = sides(one), sides(other)
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def goes_through(start, end, box):
    """Whether a line has a point inside the box, and not only on its border."""
    left, top, right, bottom = sides(box)
    for i in range(201):
        x = start[0] + (end[0] - start[0]) * i / 200
        y = start[1] + (end[1] - start[1]) * i / 200
        if left + 0.5 < x < right - 0.5 and top + 0.5 < y < bottom - 0.5:
            return True
    return False


@pytest.mark.parametrize("seed", range(40))
def test_nothing_covers_anything(seed):
    chance = random.Random(seed)
    names = [f"b{i}" for i in range(chance.randint(1, draw.MAX_BOXES))]
    boxes = [{"id": name, "text": "word " * chance.randint(1, 15)} for name in names]
    pairs = [(a, b) for a in names for b in names if a != b]
    chosen = chance.sample(pairs, min(len(pairs), chance.randint(0, draw.MAX_ARROWS)))
    arrows = [{"from": a, "to": b, "text": chance.choice(["", "if it works"])} for a, b in chosen]
    diagram = read(describe(boxes, arrows))
    labels = [arrow.place for arrow in diagram.arrows if arrow.place]
    for one, other in combinations([*diagram.boxes.values(), *labels], 2):
        assert not overlap(one, other)
    for arrow in diagram.arrows:
        for start, end in pairwise(arrow.points):
            for box in [*diagram.boxes.values(), *labels]:
                if box is not arrow.place:
                    assert not goes_through(start, end, box)
    ElementTree.fromstring(svg(diagram))


def test_an_arrow_starts_and_ends_at_its_boxes_even_when_it_goes_back():
    diagram = read(EXAMPLE)
    for arrow in diagram.arrows:
        for name, (x, y) in ((arrow.start, arrow.points[0]), (arrow.end, arrow.points[-1])):
            left, top, right, bottom = sides(diagram.boxes[name])
            assert left < x < right
            assert y in (top, bottom)
    assert diagram.boxes["build"].y < diagram.boxes["check"].y < diagram.boxes["merge"].y


def test_the_text_reaches_both_files(tmp_path):
    boxes = [{"id": "a", "text": 'Salva <b> & "fecha"', "group": "Você"}]
    boxes.append({"id": "b", "text": "設計"})
    (tmp_path / "x.json").write_text(
        describe(boxes, [{"from": "a", "to": "b", "text": "não"}]), encoding="utf-8"
    )
    image, editable = save(tmp_path / "x.json")
    assert (image.name, editable.name) == ("x.svg", "x.excalidraw")
    shown = "".join(ElementTree.parse(image).getroot().itertext())
    data = json.loads(editable.read_text(encoding="utf-8"))
    kept = [element["originalText"] for element in data["elements"] if element["type"] == "text"]
    for text in ("A title", 'Salva <b> & "fecha"', "設計", "não", "Você"):
        assert text in shown
        assert text in kept


def test_the_links_of_the_editable_file_exist():
    data = json.loads(draw.excalidraw(read(EXAMPLE)))
    elements = {element["id"]: element for element in data["elements"]}
    assert len(elements) == len(data["elements"])
    for element in data["elements"]:
        for other in element["boundElements"]:
            assert elements[other["id"]]["type"] == other["type"]
        if element["type"] == "arrow":
            assert element["points"][0] == [0, 0]
            for end in ("startBinding", "endBinding"):
                assert elements[element[end]["elementId"]]["type"] == "rectangle"
        if element.get("containerId"):
            inside = {"id": element["id"], "type": "text"}
            assert inside in elements[element["containerId"]]["boundElements"]


def test_a_file_that_the_user_edited_is_not_lost(tmp_path):
    (tmp_path / "x.json").write_text(EXAMPLE)
    _, editable = save(tmp_path / "x.json")
    save(tmp_path / "x.json")
    editable.write_text("edited")
    with pytest.raises(DiagramError, match="already exists"):
        save(tmp_path / "x.json")
    assert editable.read_text() == "edited"
    save(tmp_path / "x.json", replace=True)
    assert editable.read_text() != "edited"


A, B = {"id": "a", "text": "A"}, {"id": "b", "text": "B"}


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("{", "not valid JSON"),
        ("[]", "must be an object"),
        (describe([], []), "no boxes"),
        (describe([A], [], title=""), "'title' must be"),
        (describe([{"id": "a"}], []), "'text' must be"),
        (describe([A, A], []), "Two boxes"),
        (describe(["a"], []), "list of objects"),
        (describe([A], [{"from": "a", "to": "z"}]), "'z', which is not"),
        (describe([A], [{"from": "a", "to": "a"}]), "to itself"),
        (describe([{"id": "a", "text": "x" * 91}], []), "too long"),
        (describe([{"id": str(i), "text": "x"} for i in range(16)], []), "too many"),
        (describe([{"id": str(i), "text": "x", "group": str(i)} for i in range(6)], []), "groups"),
    ],
)
def test_a_bad_description_says_what_is_wrong(text, message):
    with pytest.raises(DiagramError, match=message):
        read(text)


def test_a_missing_file_is_reported(tmp_path):
    with pytest.raises(DiagramError, match="cannot be read"):
        save(tmp_path / "nothing.json")


def test_the_command_reports_a_mistake_in_one_line(tmp_path):
    script = SKILL.with_name("draw.py")
    done = subprocess.run(
        [sys.executable, script, tmp_path / "nothing.json"], capture_output=True, text=True
    )
    assert done.returncode == 1
    assert done.stderr.startswith("Error:")
    assert "Traceback" not in done.stderr
