# Compare two darts players

Type two names and see the players side by side: three-dart averages, 180s, checkouts, recent form, the Order of Merit and every meeting between them. In the terminal, as JSON, or as a picture to share.

The figures come from the [Darts API](https://dartsapi.com), which holds darts results from 1994 to yesterday.

[Website](https://dartsapi.com) · [Documentation](https://dartsapi.com/documentation) · [Get a free key](https://dartsapi.com/free-api-key) · [Plans](https://dartsapi.com/pricing) · [Support](https://dartsapi.com/support)

```bash
pip install git+https://github.com/DartsAPI/compare-two-players
darts-compare "Luke Littler" "Luke Humphries"
```

## Contents

- [Quick start](#quick-start)
- [What it compares](#what-it-compares)
- [Make a picture](#make-a-picture)
- [Choices](#choices)
- [Use it in your own code](#use-it-in-your-own-code)
- [The API calls it makes](#the-api-calls-it-makes)
- [Questions](#questions)

## Quick start

1. Get a [free key](https://dartsapi.com/free-api-key). No card is needed.
2. Set it as `DARTS_API_KEY`, or paste it when asked. It is not kept.
3. Name two players, each in quotes:

```bash
darts-compare "Michael van Gerwen" "Gary Anderson"
```

Part of a name is enough when it can only mean one player. When it could mean several, the tool lists them. Python 3.9 or newer.

## What it compares

| Figure | Free key | Paid plan |
|---|---|---|
| Place and money on the Order of Merit | Yes | Yes |
| All-time matches and how many were won | Yes | Yes |
| Three-dart average, first nine and best match | | Yes |
| 180s a match | | Yes |
| Checkouts hit and highest checkout | | Yes |
| Legs won when throwing first and second | | Yes |
| Recent form: results and average | | Yes |
| Every meeting: who won, the scores, averages against each other | | Yes |

A star marks the better of the two. Averages, 180s and checkouts cover the last year, so a long career does not hide how someone plays now. Change that with `--since`.

## Make a picture

```bash
darts-compare "Luke Littler" "Luke Humphries" --picture final.png
```

This saves a picture of 1200 by 675 pixels, the shape most social sites show in full. It has both names, the head to head, the last ten results and every figure in the table.

## Choices

| Choice | What it does |
|---|---|
| `--since 2026-01-01` | Count averages, 180s and checkouts from this day. A year ago when left out |
| `--form 10` | How many matches recent form covers, from 5 to 100. 20 when left out |
| `--meetings 10` | How many of their latest meetings to list. 5 when left out |
| `--picture final.png` | Save a picture as well |
| `--json` | The whole answer as JSON |

## Use it in your own code

```python
from dartsapi import Client
from darts_compare import compare, draw

with Client() as darts:          # reads DARTS_API_KEY
    d = compare(darts, "Luke Littler", "Luke Humphries", since="2026-01-01")

for player in d["players"]:
    print(player["name"], player["record"]["win_pct"])

draw(d).save("final.png")
```

What the key cannot read is `None`. It is built on the [Python client for the Darts API](https://github.com/DartsAPI/python-sdk), which reaches everything else: fixtures, live scores, rankings and ratings.

## The API calls it makes

| Endpoint | For | Plan |
|---|---|---|
| [`GET /v1/players`](https://dartsapi.com/documentation/endpoints/players) | Finding a player by name | Free |
| [`GET /v1/players/{player_id}`](https://dartsapi.com/documentation/endpoints/player) | The all-time record | Free |
| [`GET /v1/order-of-merit`](https://dartsapi.com/documentation/endpoints/oom-table) | Place and ranking money | Free |
| [`GET /v1/players/{player_id}/scoring`](https://dartsapi.com/documentation/endpoints/player-scoring) | Averages, 180s, checkouts and legs | Paid |
| [`GET /v1/players/{player_id}/form`](https://dartsapi.com/documentation/endpoints/player-form) | Recent form | Paid |
| [`GET /v1/head-to-head`](https://dartsapi.com/documentation/endpoints/head-to-head) | Their meetings | Free for yesterday, paid for all |

One comparison makes up to 10 calls.

## Questions

**Where do the averages come from?** Each is the mean of the player's match averages over the time you chose, for matches where figures are held. The tool prints how many matches that was.

**Can I compare players from different times?** Yes, as long as both have results held. Use `--since` with an early day, such as `--since 1994-01-01`, so both careers count.

**A name is spelt with an accent. Do I need it?** No. Accents are handled when it searches.

**Something is wrong or missing.** For the data or your account, use the [support page](https://dartsapi.com/support). For this tool, open an [issue](https://github.com/DartsAPI/compare-two-players/issues).

## Licence

The code is MIT licensed, see [LICENSE](LICENSE). The data is under the [API's terms](https://dartsapi.com/terms).
