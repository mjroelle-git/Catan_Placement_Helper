# Catan_Placement_Helper

A free-time project: a helper for planning placements on a Catan board.

## What it does (v0.1)

**Interactive board (`catan_board.py`)** — a pygame window showing the classic
19-hex Catan board (rows of 3-4-5-4-3):

- Click a tile to open a bottom panel, pick a resource, then a number token
  (2-12, no 7). Desert tiles skip the number.
- Number tokens show pip dots under the number, like real tokens (6/8 = 5 dots,
  in red; 2/12 = 1 dot).
- **Check Board** verifies a legal setup (correct resource counts, every
  non-desert tile numbered).
- **Clear Board** wipes everything back to an empty board.
- **Best Spots** marks the top settlement spots with numbered red dots, ranked
  purely by pips (dice odds) for now.
- A sample board loads on startup for quick testing (`DEV_LOAD_SAMPLE`).

**Board engine (`board_engine.py`)** — pure logic, no UI. Builds on
`hex_grid.py` (Red Blob Games hex math):

- Generates the 19 tiles, 54 settlement spots (intersections), and 72 road
  spots (edges).
- Scores each settlement spot: pips, resource variety, and resource scarcity,
  plus a weighted total.
- Enforces the distance rule (no settlement directly next to another).

## Running it

Create a virtual environment and install the dependencies, then run the board:

```
pip install -r hexyexamples/requirements.txt
python catan_board.py
```

## Tests

```
python test_board_engine.py
```

Checks the engine against one hand-scored board (counts, adjacency, scoring,
and the distance rule). No pytest required.

## Not yet included

Strategy-based best spots, roads / longest road, the robber, ports, and
randomized boards.
