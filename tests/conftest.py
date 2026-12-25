from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, urlsplit

import pytest

PLAYERS = {"pl_AAAAAA": ("Ana Łuczak", 400, 70.5, 101.25, 1), "pl_BBBBBB": ("Bea Stone", 900, 61.0, 97.5, 14), "pl_CCCCCC": ("Bea Stone", 3, 33.3, 70.0, None), "pl_DDDDDD": ("Cat Stoneman", 500, 55.0, 91.0, 40)}


def meeting(n: int) -> dict[str, Any]:
    a, b = ("pl_AAAAAA", "pl_BBBBBB") if n % 3 else ("pl_BBBBBB", "pl_AAAAAA")
    return {"match_id": f"mt_{n}", "played_on": f"2026-0{1 + n}-10", "round": "semi_final", "event": {"name": "Made-up Open"},
            "winner": {"player_id": a, "name": PLAYERS[a][0], "score": 7}, "loser": {"player_id": b, "name": PLAYERS[b][0], "score": n}}


class Server:
    """A small darts API with made-up players, so the tests need no network and no key."""

    def __init__(self) -> None:
        self.free = False
        self.asked: list[tuple[str, dict[str, str]]] = []
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                u = urlsplit(self.path)
                q = {k: v[0] for k, v in parse_qs(u.query).items()}
                outer.asked.append((u.path, q))
                status, body = outer.answer(u.path, q)
                raw = json.dumps(body).encode()
                self.send_response(status)
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def log_message(self, *args: Any) -> None:
                pass

        self.http = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.http.server_port}"
        threading.Thread(target=self.http.serve_forever, args=(0.01,), daemon=True).start()

    def answer(self, path: str, q: dict[str, str]) -> tuple[int, dict[str, Any]]:
        parts = path.strip("/").split("/")[1:]
        meta = {"window": "yesterday" if self.free else "everything: a paid key"}
        if self.free and parts[-1] in ("scoring", "form"):
            return 403, {"error": {"code": "upgrade_required", "message": "This needs a paid plan.", "plan_needed": "archive"}}
        if parts == ["players"]:
            return 200, {"data": [{"player_id": i, "name": p[0], "matches": p[1]} for i, p in PLAYERS.items() if q["q"].casefold() in p[0].casefold()], "meta": meta}
        if parts == ["order-of-merit"]:
            return 200, {"data": {"date": "2026-12-24", "table": [{"position": p[4], "player_id": i, "prize_money_gbp": 1000000 // p[4]} for i, p in PLAYERS.items() if p[4]]}, "meta": meta}
        if parts == ["head-to-head"]:
            rows = [meeting(n) for n in range(6, 0, -1)] if {q["player_id"], q["opponent_id"]} == {"pl_AAAAAA", "pl_BBBBBB"} and not self.free else []
            sides = [{"player_id": i, "name": PLAYERS[i][0], "wins": sum(m["winner"]["player_id"] == i for m in rows), "legs": 30, "average": 99.5 if rows else None}
                     for i in (q["opponent_id"], q["player_id"])]
            return 200, {"data": {"players": sides, "meetings": len(rows), "matches": rows}, "meta": meta}
        if parts[1] not in PLAYERS:
            return 404, {"error": {"code": "not_found", "message": "No such player."}}
        name, played, pct, avg, _ = PLAYERS[parts[1]]
        if parts[-1] == "scoring":
            value = lambda v: {"value": v, "matches": 50}  # noqa: E731
            return 200, {"data": {"matches_with_figures": 50, "statistics": {
                "scoring": {"three_dart_avg": value(avg), "first_9_avg": value(avg + 9)}, "big_scores": {"count_180": {"total": 100, "per_match": avg / 25}},
                "finishing": {"checkout_pct": value(avg - 60), "highest_checkout": {"best": 170}}, "legs": {"won_on_throw_pct": value(70), "won_vs_throw_pct": value(40)}},
                "records": {"best_match_avg": avg + 12}}, "meta": meta}
        if parts[-1] == "form":
            return 200, {"data": {"won": 14, "lost": 6, "win_pct": pct, "three_dart_avg": avg + 1, "run": "WWLWWLWWWLWW"}, "meta": meta}
        return 200, {"data": {"player_id": parts[1], "name": name, "country_code": "gb-eng", "record": {"matches": played, "won": 1, "lost": 1, "win_pct": pct}}, "meta": meta}


@pytest.fixture
def server(monkeypatch: pytest.MonkeyPatch) -> Any:
    s = Server()
    monkeypatch.setenv("DARTS_API_KEY", "test")
    monkeypatch.setenv("DARTS_BASE_URL", s.url)
    yield s
    s.http.shutdown()
    s.http.server_close()
