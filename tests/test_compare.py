from __future__ import annotations

import json
from typing import Any

import pytest
from PIL import Image

from darts_compare.cli import main


def run(capsys: Any, *args: str) -> tuple[int, str, str]:
    code = main(list(args))
    got = capsys.readouterr()
    return code, got.out, got.err


def test_everything_on_a_paid_plan(server: Any, capsys: Any) -> None:
    code, out, err = run(capsys, "ana", "Bea Stone", "--since", "2026-01-01", "--form", "10", "--meetings", "2", "--json")
    d = json.loads(out)
    a, b = d["players"]
    assert code == 0 and err == "" and d["needs"] == []
    # Of two players called Bea Stone, the one with hundreds of matches is meant.
    assert (a["player_id"], b["player_id"]) == ("pl_AAAAAA", "pl_BBBBBB")
    assert a["scoring"]["Three-dart average"] == 101.25 and a["scoring"]["180s a match"] == 4.05 and a["scoring"]["Highest checkout"] == 170
    assert a["order_of_merit"]["position"] == 1 and a["form"]["three_dart_avg"] == 102.25
    # The API gives the two sides in its own order.
    h = d["head_to_head"]
    assert h["meetings"] == 6 and [s["wins"] for s in h["sides"]] == [4, 2] and len(h["latest"]) == 2
    assert [m["winner"] for m in h["latest"]] == [1, 0]
    asked = dict(server.asked)
    assert asked["/v1/players/pl_AAAAAA/scoring"] == {"from": "2026-01-01"} and asked["/v1/players/pl_AAAAAA/form"] == {"matches": "10"}
    assert len(server.asked) == 10


def test_the_table_is_for_people(server: Any, capsys: Any) -> None:
    code, out, _ = run(capsys, "Ana Łuczak", "Bea Stone")
    assert code == 0 and "None" not in out and "They have met 6 times: Ana Łuczak won 4, Bea Stone won 2." in out
    line = next(x for x in out.splitlines() if x.startswith("Order of Merit"))
    # The lower place is the better one.
    assert line.split() == ["Order", "of", "Merit", "*", "1", "14"]
    assert "WWLWWLWWWL " in out and "semi final" in out


def test_the_free_key_says_what_it_does_not_read(server: Any, capsys: Any) -> None:
    server.free = True
    code, out, err = run(capsys, "Ana Łuczak", "Bea Stone")
    assert code == 0 and "None" not in out and "Won, all time" in out and "Three-dart" not in out
    assert "this key reads yesterday" in out and "They have not met" not in out and "paid plan" in err
    # A call the plan does not reach is not made a second time for the other player.
    assert sum(p.endswith(("scoring", "form")) for p, _ in server.asked) == 2


def test_two_who_never_met(server: Any, capsys: Any) -> None:
    assert "They have not met" in run(capsys, "Ana Łuczak", "Cat Stoneman")[1]


@pytest.mark.parametrize("names, said", [(("Stone", "Ana"), "could be Bea Stone"), (("Nobody", "Ana"), "No player was found for Nobody"), (("Ana", "pl_AAAAAA"), "same player"), (("pl_ZZZZZZ", "Ana"), "no player with the id")])
def test_names_it_cannot_place(server: Any, capsys: Any, names: tuple[str, str], said: str) -> None:
    code, out, err = run(capsys, *names)
    assert code == 1 and out == "" and said in err


@pytest.mark.parametrize("free", [False, True])
def test_a_picture(server: Any, capsys: Any, tmp_path: Any, free: bool, monkeypatch: Any) -> None:
    server.free = free
    for font in (True, False):
        if not font:
            monkeypatch.setattr("darts_compare.picture.Pen._has", staticmethod(lambda name: False))
        file = tmp_path / f"{font}.png"
        code, _, err = run(capsys, "Ana Łuczak", "Bea Stone", "--picture", str(file))
        assert code == 0 and "Saved" in err
        with Image.open(file) as image:
            assert image.size == (1200, 675) and len(image.convert("RGB").getcolors(100000) or []) > 20


def test_a_picture_that_cannot_be_saved(server: Any, capsys: Any, tmp_path: Any) -> None:
    for name in ("no/such/folder.png", "final.nonsense"):
        code, _, err = run(capsys, "Ana", "Bea Stone", "--picture", str(tmp_path / name))
        assert code == 1 and "could not be saved" in err


def test_no_key(monkeypatch: Any, capsys: Any) -> None:
    monkeypatch.delenv("DARTS_API_KEY", raising=False)
    code, _, err = run(capsys, "a", "b", "--json")
    assert code == 1 and "DARTS_API_KEY" in err
