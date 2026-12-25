"""Asks the Darts API about two players and puts the answers next to each other."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any, Callable, Optional

from dartsapi import Client, NotFoundError, UpgradeRequiredError

# Name, how it is written, and where it is in the answer about scoring.
FIGURES = (
    ("Three-dart average", "{:.2f}", ("statistics", "scoring", "three_dart_avg", "value")),
    ("First nine average", "{:.2f}", ("statistics", "scoring", "first_9_avg", "value")),
    ("Best match average", "{:.2f}", ("records", "best_match_avg")),
    ("180s a match", "{:.2f}", ("statistics", "big_scores", "count_180", "per_match")),
    ("Checkouts hit", "{:.1f}%", ("statistics", "finishing", "checkout_pct", "value")),
    ("Highest checkout", "{:.0f}", ("statistics", "finishing", "highest_checkout", "best")),
    ("Legs won, throwing first", "{:.1f}%", ("statistics", "legs", "won_on_throw_pct", "value")),
    ("Legs won, throwing second", "{:.1f}%", ("statistics", "legs", "won_vs_throw_pct", "value")),
)


class NotFound(Exception):
    """No player, or more than one, goes by that name."""


def find(darts: Client, name: str) -> dict[str, Any]:
    """The player a name means. An id such as ``pl_VEB8HM`` works too."""
    if name.startswith("pl_"):
        try:
            return dict(darts.players.get(name).data)
        except NotFoundError:
            raise NotFound(f"There is no player with the id {name}.") from None
    found = [p for p in darts.players.search(name, limit=20).data if isinstance(p, dict)]
    played = [p for p in found if p.get("matches")] or found
    same = [p for p in played if str(p.get("name")).casefold() == name.casefold().strip()]
    # Two people can share a name: the one with far more matches is meant.
    near = sorted(same or played, key=lambda p: -(p.get("matches") or 0))
    if not near:
        raise NotFound(f"No player was found for {name}.")
    if len(near) > 1 and (near[0].get("matches") or 0) < 10 * (near[1].get("matches") or 0):
        raise NotFound(f"{name} could be " + ", ".join(f"{p['name']} ({p['player_id']})" for p in near[:6]) + ". Give the whole name, or the id.")
    return near[0]


def _in(data: Any, path: tuple[str, ...]) -> Optional[float]:
    for step in path:
        data = data.get(step) if isinstance(data, dict) else None
    return float(data) if isinstance(data, (int, float)) and not isinstance(data, bool) else None


def compare(darts: Client, first: str, second: str, *, since: Optional[str] = None, matches: int = 20, meetings: int = 5) -> dict[str, Any]:
    """Everything the key can read about two players. What it cannot read is None, and ``needs`` names the plan that opens it."""
    ids = [str(find(darts, name)["player_id"]) for name in (first, second)]
    if ids[0] == ids[1]:
        raise NotFound(f"{first} and {second} are the same player.")
    since = since or (date.today() - timedelta(days=365)).isoformat()
    needs: list[str] = []
    done: dict[Any, Any] = {}

    def ask(what: Callable[..., Any], *args: Any, **more: Any) -> Any:
        """One answer's data. None when there is nothing, or when the plan does not reach it: then that call is not made again."""
        if what.__name__ in done:
            return None
        try:
            return what(*args, **more)
        except UpgradeRequiredError as e:
            done[what.__name__] = True
            needs.append(str(e.plan_needed or "paid"))
        except NotFoundError:
            pass
        return None

    order = ask(darts.rankings.order_of_merit)
    places = {r.get("player_id"): r for r in ((order.data or {}).get("table") or [])} if order is not None else {}
    players = []
    for i in ids:
        who = darts.players.get(i).data
        record, place = who.get("record") or {}, places.get(i) or {}
        scoring, form = ask(darts.players.scoring, i, date_from=since), ask(darts.players.form, i, matches=matches)
        figures = scoring.data if scoring is not None else None
        recent = form.data if form is not None else None
        players.append({
            "player_id": i, "name": str(who.get("name") or i), "country": who.get("country_code"),
            "record": {k: record.get(k) for k in ("matches", "won", "lost", "win_pct", "first_match", "last_match")},
            "order_of_merit": {"position": place.get("position"), "prize_money_gbp": place.get("prize_money_gbp")},
            "scoring": None if figures is None else {"matches": figures.get("matches_with_figures"), **{name: _in(figures, path) for name, _, path in FIGURES}},
            "form": None if recent is None else {k: recent.get(k) for k in ("won", "lost", "win_pct", "three_dart_avg", "run")},
        })
    rivalry = ask(darts.players.head_to_head, *ids)
    between: Optional[dict[str, Any]] = None
    if rivalry is not None:
        sides = {p.get("player_id"): p for p in rivalry.data.get("players") or []}
        window = str(rivalry.meta.get("window") or "")
        between = {
            "meetings": rivalry.data.get("meetings") or 0, "first": rivalry.data.get("first_meeting"), "last": rivalry.data.get("last_meeting"),
            # A free key reads only a small part of a rivalry, and says so.
            "window": None if not window or window.startswith("everything") else window,
            "sides": [{k: (sides.get(i) or {}).get(k) for k in ("wins", "legs", "average", "best_average")} for i in ids],
            "latest": [{"date": m.get("played_on"), "event": (m.get("event") or {}).get("name"), "round": m.get("round"), "winner": 0 if (m.get("winner") or {}).get("player_id") == ids[0] else 1,
                        "score": f"{(m.get('winner') or {}).get('score')}-{(m.get('loser') or {}).get('score')}"} for m in (rivalry.data.get("matches") or [])[:max(0, meetings)]],
        }
    return {"since": since, "form_over": matches, "players": players, "head_to_head": between, "needs": sorted(set(needs))}


def rows(d: dict[str, Any]) -> list[tuple[str, str, str, int]]:
    """The comparison as lines of a table: a name, both figures as text, and which side is ahead (0, 1, or -1 for neither)."""
    a, b = d["players"]
    out: list[tuple[str, str, str, int]] = []

    def add(name: str, how: str, x: Optional[float], y: Optional[float], *, low: bool = False, neutral: bool = False) -> None:
        if x is None and y is None:
            return
        ahead = -1 if neutral or x is None or y is None or x == y else int((x < y) != low)
        out.append((name, "-" if x is None else how.format(x), "-" if y is None else how.format(y), ahead))

    add("Order of Merit", "{:.0f}", a["order_of_merit"]["position"], b["order_of_merit"]["position"], low=True)
    add("Ranking money", "£{:,.0f}", a["order_of_merit"]["prize_money_gbp"], b["order_of_merit"]["prize_money_gbp"])
    add("Matches, all time", "{:,.0f}", a["record"]["matches"], b["record"]["matches"], neutral=True)
    add("Won, all time", "{:.1f}%", a["record"]["win_pct"], b["record"]["win_pct"])
    for name, how, _ in FIGURES:
        add(name, how, *((p["scoring"] or {}).get(name) for p in (a, b)))
    add(f"Won, last {d['form_over']}", "{:.0f}%", *((p["form"] or {}).get("win_pct") for p in (a, b)))
    add(f"Average, last {d['form_over']}", "{:.2f}", *((p["form"] or {}).get("three_dart_avg") for p in (a, b)))
    return out
