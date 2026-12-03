# Program: Unit tests for the Catan Board Engine
# Developer: Max Roelle with contributions and review by Claude
# Description: Tests board_engine.py against ONE board whose key intersections
#              were scored by hand (see comments). Plain asserts, no pytest needed.
# Run: python test_board_engine.py   (from the project folder, venv active)

import board_engine as be


# One fixed, fully legal board. Order matches board_engine.tile_order()
# (= the order of _board_hexes()). Center tile (index 9) is ore 8.
# Resource counts: wood 4, sheep 4, wheat 4, brick 3, ore 3, desert 1 = 19.
SAMPLE_LAYOUT = [
    ("wood", 11), ("sheep", 3), ("wheat", 6),                      # 0,1,2
    ("brick", 5), ("ore", 4), ("wood", 6), ("sheep", 10),          # 3,4,5,6
    ("wheat", 9), ("wood", 8), ("ore", 8), ("sheep", 5), ("brick", 11),  # 7-11
    ("wheat", 12), ("wood", 3), ("sheep", 4), ("desert", None),     # 12-15
    ("ore", 9), ("brick", 2), ("wheat", 8),                         # 16,17,18
]


def _board():
    return be.Board(SAMPLE_LAYOUT)


# --- geometry counts -------------------------------------------------------
def test_tile_count():
    assert len(_board().tiles) == 19


def test_intersection_count():
    # A standard Catan board has 54 settlement spots.
    assert len(_board().intersections) == 54


def test_edge_count():
    # ...and 72 road spots.
    assert len(_board().edges) == 72


def test_adjacency_shape():
    # Corners are shared by 1, 2, or 3 tiles. Inner corners touch 3,
    # outer-edge corners touch 2, and the outermost points touch 1.
    board = _board()
    counts = {1: 0, 2: 0, 3: 0}
    for inter in board.intersections.values():
        counts[len(inter.tiles)] += 1
    assert counts == {3: 24, 2: 12, 1: 18}


# --- pip table -------------------------------------------------------------
def test_pip_values():
    assert be.pip_value(6) == 5
    assert be.pip_value(8) == 5
    assert be.pip_value(2) == 1
    assert be.pip_value(12) == 1
    assert be.pip_value(None) == 0   # desert / empty


def test_resource_pip_totals():
    # Hand-summed from SAMPLE_LAYOUT dots.
    # wood: 11,6,8,3 -> 2+5+5+2 = 14 ; ore: 4,8,9 -> 3+5+4 = 12
    totals = _board().resource_pip_totals()
    assert totals["wood"] == 14
    assert totals["ore"] == 12
    assert "desert" not in totals


# --- scoring (hand-computed anchors) --------------------------------------
def _find_center_intersection(board):
    """The 3-tile corner shared by the center hex (0,0,0) and tiles
    (-1,0,1) and (0,-1,1): ore 4, wood 8, ore 8."""
    target = {(0, 0, 0), (-1, 0, 1), (0, -1, 1)}
    for inter in board.intersections.values():
        hexes = {(t.hex.q, t.hex.r, t.hex.s) for t in inter.tiles}
        if hexes == target:
            return inter
    raise AssertionError("expected center intersection not found")


def test_center_intersection_score():
    # Tiles: ore 4 (3 pips), wood 8 (5), ore 8 (5).
    # pips     = 3+5+5 = 13
    # variety  = {ore, wood} = 2
    # scarcity = 1/12 + 1/14 + 1/12 = 0.238095...
    # total    = 1.0*13 + 0.5*2 + 2.0*0.238095 = 14.476190...
    inter = _find_center_intersection(_board())
    assert inter.pips == 13
    assert inter.variety == 2
    assert abs(inter.scarcity - (1/12 + 1/14 + 1/12)) < 1e-9
    assert abs(inter.total - (13 + 1.0 + 2.0 * (1/12 + 1/14 + 1/12))) < 1e-9


def test_corner_intersection_score():
    # A 1-tile corner on wood 11 (2 pips):
    # pips=2, variety=1, scarcity=1/14, total = 2 + 0.5 + 2/14 = 2.642857...
    board = _board()
    corners = [i for i in board.intersections.values() if len(i.tiles) == 1]
    wood11 = next(
        i for i in corners
        if i.tiles[0].resource == "wood" and i.tiles[0].number == 11
    )
    assert wood11.pips == 2
    assert wood11.variety == 1
    assert abs(wood11.scarcity - 1/14) < 1e-9
    assert abs(wood11.total - (2 + 0.5 + 2.0 * (1/14))) < 1e-9


def test_desert_contributes_nothing():
    # The desert tile (index 15, number None) adds 0 pips, 0 variety, 0 scarcity.
    board = _board()
    desert_tile = board.tiles[15]
    assert desert_tile.resource == "desert"
    # Every intersection that touches ONLY the desert scores zero.
    desert_only = [
        i for i in board.intersections.values()
        if len(i.tiles) == 1 and i.tiles[0].resource == "desert"
    ]
    for inter in desert_only:
        assert inter.pips == 0
        assert inter.variety == 0
        assert inter.scarcity == 0.0
        assert inter.total == 0.0


# --- distance rule ---------------------------------------------------------
def test_distance_rule_blocks_adjacent():
    # Occupy any intersection; a directly-connected neighbor must be illegal,
    # and the occupied spot itself must be illegal.
    board = _board()
    occupied_id = 18
    neighbor_id = next(iter(board._neighbors[occupied_id]))
    assert board.is_legal_settlement(occupied_id, {occupied_id}) is False
    assert board.is_legal_settlement(neighbor_id, {occupied_id}) is False


def test_distance_rule_allows_non_adjacent():
    # A spot that is NOT an edge-neighbor of the occupied one stays legal.
    board = _board()
    occupied_id = 18
    blocked = board._neighbors[occupied_id] | {occupied_id}
    far_id = next(
        iid for iid in board.intersections if iid not in blocked
    )
    assert board.is_legal_settlement(far_id, {occupied_id}) is True


def test_legal_settlements_excludes_blocked():
    board = _board()
    occupied = {18}
    legal = set(board.legal_settlements(occupied))
    assert 18 not in legal
    for neighbor in board._neighbors[18]:
        assert neighbor not in legal
    # Nothing else should be removed: legal = all - occupied - neighbors.
    expected = set(board.intersections) - occupied - board._neighbors[18]
    assert legal == expected


# --- runner ----------------------------------------------------------------
def run_all():
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    failures = 0
    for test in tests:
        try:
            test()
            print("PASS", test.__name__)
        except AssertionError as exc:
            failures += 1
            print("FAIL", test.__name__, "--", exc)
    print("\n{} passed, {} failed".format(len(tests) - failures, failures))
    return failures


if __name__ == "__main__":
    raise SystemExit(run_all())
