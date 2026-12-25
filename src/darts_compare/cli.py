"""The darts-compare command."""

from __future__ import annotations

import argparse
import getpass
import json
import os
import sys
from datetime import date
from typing import Any, Optional

from dartsapi import BASE_URL, Client, DartsAPIError

from ._version import __version__
from .compare import NotFound, compare, rows
from .picture import draw

FREE_KEY = "https://dartsapi.com/free-api-key"
PLANS = "https://dartsapi.com/pricing"


def day(text: str) -> str:
    try:
        return date.fromisoformat(text).isoformat()
    except ValueError:
        raise argparse.ArgumentTypeError(f"{text} is not a day such as 2026-01-01") from None


def form(text: str) -> int:
    if not text.isdigit() or not 5 <= int(text) <= 100:
        raise argparse.ArgumentTypeError("form is over 5 to 100 matches")
    return int(text)


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="darts-compare", description="Two darts players side by side: averages, 180s, checkouts, form and every meeting.",
                                epilog=f"Needs a Darts API key: {FREE_KEY}")
    p.add_argument("--version", action="version", version=f"darts-compare {__version__}")
    p.add_argument("first", help="a player's name, in quotes, or an id")
    p.add_argument("second", help="the other player")
    p.add_argument("--since", type=day, metavar="DAY", help="count averages, 180s and checkouts from this day (a year ago)")
    p.add_argument("--form", type=form, default=20, metavar="MATCHES", help="how many matches recent form covers, 5 to 100 (20)")
    p.add_argument("--meetings", type=int, default=5, help="how many of their latest meetings to list (5)")
    p.add_argument("-p", "--picture", metavar="FILE", help="save the comparison as a picture, such as final.png")
    p.add_argument("--json", action="store_true", help="print the answer as JSON, and never ask anything")
    return p


def say(text: str = "") -> None:
    print(text, file=sys.stderr, flush=True)


def paint(text: str, colour: str) -> str:
    return text if os.environ.get("NO_COLOR") is not None or not sys.stdout.isatty() else f"\033[{colour}m{text}\033[0m"


def show(d: dict[str, Any]) -> None:
    a, b = (p["name"] for p in d["players"])
    print(f"\n{'':<27}{paint(f'{a[:24]:>24}', '32')}  {paint(f'{b[:24]:>24}', '31')}\n")
    for name, x, y, ahead in rows(d):
        left, right = (f"{('* ' if ahead == side else '') + v:>24}" for side, v in enumerate((x, y)))
        print(f"{name:<27}{paint(left, '32') if ahead == 0 else left}  {paint(right, '31') if ahead == 1 else right}")
    runs = [str((p["form"] or {}).get("run") or "")[:10] for p in d["players"]]
    if any(runs):
        print(f"{'Latest, newest first':<27}{runs[0]:>24}  {runs[1]:>24}")
    if any(p["scoring"] for p in d["players"]):
        over = " and ".join(f"{(p['scoring'] or {}).get('matches') or 0:,}" for p in d["players"])
        print(f"\nAverages, 180s and checkouts are since {d['since']}, over {over} matches.")
    h = d["head_to_head"]
    if h and h["window"]:
        print(f"\nTheir meetings: this key reads {h['window']}.")
    elif h and not h["meetings"]:
        print("\nThey have not met in the results held.")
    elif h:
        n, sides = h["meetings"], h["sides"]
        print(f"\nThey have met {n} time{'s' if n != 1 else ''}: {a} won {sides[0]['wins'] or 0}, {b} won {sides[1]['wins'] or 0}.")
        if sides[0]["average"] and sides[1]["average"]:
            print(f"Averages against each other: {sides[0]['average']:.2f} and {sides[1]['average']:.2f}.")
    for m in h["latest"] if h else []:
        print(f"  {m['date']}  {d['players'][m['winner']]['name']} won {m['score']}   {m['event'] or ''}{', ' + str(m['round']).replace('_', ' ') if m['round'] else ''}")
    if d["needs"]:
        say(f"\nAverages, 180s, checkouts, form and every meeting come with a paid plan: {PLANS}")


def main(argv: Optional[list[str]] = None) -> int:
    args = parser().parse_args(argv)
    key = os.environ.get("DARTS_API_KEY", "").strip()
    if not key and not args.json and sys.stdin.isatty():
        say(f"A Darts API key is needed. Get a free one, with no card: {FREE_KEY}")
        key = getpass.getpass("Paste the key (it stays hidden, and is not kept): ").strip()
    if not key:
        say(f"Stopped: no API key. Set DARTS_API_KEY. A free key: {FREE_KEY}")
        return 1
    try:
        with Client(key, base_url=os.environ.get("DARTS_BASE_URL", BASE_URL)) as darts:
            d = compare(darts, args.first, args.second, since=args.since, matches=args.form, meetings=args.meetings)
        if args.picture:
            draw(d).save(args.picture)
    except (NotFound, DartsAPIError) as e:
        say(f"Stopped: {e}")
        return 1
    except (OSError, ValueError) as e:
        say(f"Stopped: the picture could not be saved: {e}")
        return 1
    except KeyboardInterrupt:
        say("\nStopped.")
        return 130
    print(json.dumps(d, indent=2, ensure_ascii=False)) if args.json else show(d)
    if args.picture:
        say(f"\nSaved {args.picture}")
    return 0
