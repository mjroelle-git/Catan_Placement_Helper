# v0.1 Board Engine (no UI)

Pure-logic module. No pygame import. Builds on existing `hex_grid.py` (Red Blob cube math).

## Decisions (locked)
- Standalone `board_engine.py`.
- Pip scale = standard dots (dice ways): 6/8=5, 5/9=4, 4/10=3, 3/11=2, 2/12=1, 7/desert=0.
- Scarcity = pips-per-resource rarity (a resource with few total board pips is scarce).
- Intersection score stores pips / variety / scarcity separately PLUS a weighted total.

## Data model
- `Tile`: `hex` (hex_grid.Hex), `resource` (str|None), `number` (int|None).
- `Board`: list of 19 tiles keyed by hex coord. Built from the 3-4-5-4-3 layout = `hex_distance(center) <= 2`.
- `Intersection`: stable id, the (up to 3) adjacent tile hexes, computed scores.
- `Edge`: stable id, the 2 intersections it connects.

## Tasks
- [x] 1. Geometry: generate the 19 tile hexes (radius<=2 disk). Reuse `hex_grid`.
- [x] 2. Corners -> intersections: dedupe by rounded pixel point to a stable id. 54 confirmed.
- [x] 3. Edges: consecutive corners share an edge. 72 confirmed.
- [x] 4. Pip table + per-resource pip totals across the board (for scarcity).
- [x] 5. Score each intersection: pips / variety / scarcity + weighted total (1.0/0.5/2.0).
- [x] 6. Distance rule: is_legal_settlement + legal_settlements.
- [x] 7. Unit tests (`test_board_engine.py`): 12 tests vs ONE hand-scored board. All pass.
      - counts: 19 tiles, 54 intersections, 72 edges
      - a center intersection touches exactly 3 tiles; a corner touches 1
      - pip/variety/scarcity/total for 2-3 hand-computed intersections
      - distance rule blocks an adjacent spot, allows a non-adjacent one
      Run with venv python; target the key behaviors (>=80% of engine logic).

## Verification
- `python -m pytest test_board_engine.py -q` (or plain `python test_board_engine.py` if pytest absent) green.
- Print counts (19/54/72) and top-5 intersections for the sample board as a sanity dump.

## Out of scope
- UI wiring into catan_board.py, road/longest-road logic, robber, ports, randomized boards.
