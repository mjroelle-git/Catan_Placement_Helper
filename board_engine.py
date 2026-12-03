# Program: Catan Board Engine (pure logic, no UI)
# Developer: Max Roelle with contributions and review by Claude
# Description: Models the Catan board as hexes, generates every settlement spot
#              (intersection) and road spot (edge), scores each intersection, and
#              enforces the distance rule (no settlement next to another).
# Depends on hex_grid.py (Red Blob Games cube-coordinate hex math).

from __future__ import annotations

import hex_grid as hg


# --- Board shape -----------------------------------------------------------
# A standard Catan board is a hexagon of 19 tiles arranged 3-4-5-4-3.
# In cube coordinates that is exactly every hex within distance 2 of the center.
BOARD_RADIUS = 2
CENTER = hg.Hex(0, 0, 0)

# Layout used only to turn hex corners into pixel points so shared corners can be
# detected. Size is arbitrary; any positive value gives the same topology.
_LAYOUT = hg.Layout(hg.layout_flat, hg.Point(1.0, 1.0), hg.Point(0.0, 0.0))

# Rounding precision when matching corner pixel positions. Corners shared by
# neighboring tiles land on the same point; floating error is well below this.
_COORD_PRECISION = 3


# --- Resources and numbers -------------------------------------------------
DESERT = "desert"

# Count of each resource tile on a standard board (sums to 19 with the desert).
RESOURCE_COUNTS = {
    "wood": 4,
    "sheep": 4,
    "wheat": 4,
    "brick": 3,
    "ore": 3,
    DESERT: 1,
}

# "Dots" on each number token = number of dice combinations that roll it.
# 6 and 8 have the most dots (5); 2 and 12 the fewest (1). 7 is never on a tile.
PIP_VALUES = {
    2: 1, 3: 2, 4: 3, 5: 4, 6: 5,
    8: 5, 9: 4, 10: 3, 11: 2, 12: 1,
}

# Scoring weights for the blended total. Separate so the UI can show a breakdown
# and so these can be retuned without touching the scoring logic.
WEIGHT_PIPS = 1.0
WEIGHT_VARIETY = 0.5
WEIGHT_SCARCITY = 2.0


def pip_value(number):
    """Dots for a number token. Desert / empty tiles (number is None) give 0."""
    if number is None:
        return 0
    return PIP_VALUES.get(number, 0)


# --- Tile, Intersection, Edge ---------------------------------------------
class Tile:
    """One hex of land: where it sits, what it produces, and its roll number."""

    def __init__(self, hex_coord, resource=None, number=None):
        self.hex = hex_coord
        self.resource = resource
        self.number = number

    @property
    def pips(self):
        return pip_value(self.number)


class Intersection:
    """A settlement spot: a corner shared by up to 3 tiles.

    `point` is the rounded pixel location (its stable identity). `tiles` is the
    list of Tile objects that touch this corner. Scores are filled in by the
    Board once resources and numbers are known.
    """

    def __init__(self, intersection_id, point):
        self.id = intersection_id
        self.point = point
        self.tiles = []
        # Score breakdown (see Board.score_intersections).
        self.pips = 0
        self.variety = 0
        self.scarcity = 0.0
        self.total = 0.0


class Edge:
    """A road spot: the connection between two neighboring intersections."""

    def __init__(self, edge_id, intersection_a, intersection_b):
        self.id = edge_id
        # Store the pair as a sorted tuple so A-B and B-A are the same edge.
        self.ends = tuple(sorted((intersection_a, intersection_b)))


# --- Corner geometry helpers ----------------------------------------------
def _round_point(point):
    """Snap a pixel point to a hashable key so shared corners collapse to one."""
    return (round(point.x, _COORD_PRECISION), round(point.y, _COORD_PRECISION))


def _board_hexes():
    """Every hex within BOARD_RADIUS of the center = the 19 Catan tiles."""
    hexes = []
    for q in range(-BOARD_RADIUS, BOARD_RADIUS + 1):
        for r in range(-BOARD_RADIUS, BOARD_RADIUS + 1):
            s = -q - r
            if abs(s) <= BOARD_RADIUS:
                hexes.append(hg.Hex(q, r, s))
    return hexes


# --- Board -----------------------------------------------------------------
class Board:
    """Holds the 19 tiles and the derived intersection/edge graph.

    Pass a layout list of (resource, number) in the same tile order as
    `tile_order()` (which is the order the UI uses), or leave tiles empty and
    set them later. Call `score_intersections()` after filling tiles.
    """

    def __init__(self, layout=None):
        # Build tiles in a stable order and index them by hex for fast lookup.
        self.tiles = [Tile(h) for h in _board_hexes()]
        self._tile_by_hex = {t.hex: t for t in self.tiles}

        # Build the settlement/road graph once; it never changes with resources.
        self.intersections = {}   # id -> Intersection
        self._corner_to_id = {}    # rounded point -> id
        self.edges = {}            # id -> Edge
        self._build_graph()

        # Which intersection ids are one road apart (the distance-rule graph).
        self._neighbors = self._build_intersection_neighbors()

        if layout is not None:
            self.load_layout(layout)
            self.score_intersections()

    # --- construction ------------------------------------------------------
    def _build_graph(self):
        """Create the 54 intersections and 72 edges from tile corners."""
        for tile in self.tiles:
            corners = hg.polygon_corners(_LAYOUT, tile.hex)
            corner_ids = []
            for corner in corners:
                key = _round_point(corner)
                if key not in self._corner_to_id:
                    new_id = len(self.intersections)
                    self._corner_to_id[key] = new_id
                    self.intersections[new_id] = Intersection(new_id, key)
                cid = self._corner_to_id[key]
                corner_ids.append(cid)
                # Record this tile as touching that corner (no duplicates).
                if tile not in self.intersections[cid].tiles:
                    self.intersections[cid].tiles.append(tile)

            # Consecutive corners around a hex share an edge (a road spot).
            for i in range(6):
                a = corner_ids[i]
                b = corner_ids[(i + 1) % 6]
                self._add_edge(a, b)

    def _add_edge(self, a, b):
        key = tuple(sorted((a, b)))
        if key not in self.edges:
            self.edges[key] = Edge(len(self.edges), a, b)

    def _build_intersection_neighbors(self):
        """Map each intersection id to the set of ids one edge away."""
        neighbors = {iid: set() for iid in self.intersections}
        for edge in self.edges.values():
            a, b = edge.ends
            neighbors[a].add(b)
            neighbors[b].add(a)
        return neighbors

    # --- loading tiles -----------------------------------------------------
    def load_layout(self, layout):
        """Fill tiles from a list of (resource, number) in tile order."""
        if len(layout) != len(self.tiles):
            raise ValueError(
                "layout has {} tiles, expected {}".format(len(layout), len(self.tiles))
            )
        for tile, (resource, number) in zip(self.tiles, layout):
            tile.resource = resource
            tile.number = number

    def tile_order(self):
        """The hex order tiles are stored in (matches layout/UI indexing)."""
        return [t.hex for t in self.tiles]

    def load_from_axial(self, tiles_by_qr):
        """Fill tiles from a dict keyed by (q, r) axial coords.

        Use this when the caller (e.g. the pygame UI) stores tiles in a
        different order than tile_order(): matching by coordinate instead of by
        list position keeps scores attached to the correct tiles.
        """
        for (q, r), (resource, number) in tiles_by_qr.items():
            s = -q - r
            key = hg.Hex(q, r, s)
            if key not in self._tile_by_hex:
                raise ValueError("({}, {}) is not a board tile".format(q, r))
            tile = self._tile_by_hex[key]
            tile.resource = resource
            tile.number = number

    # --- scoring -----------------------------------------------------------
    def resource_pip_totals(self):
        """Total pips contributed by each resource across the whole board.

        Used for scarcity: a resource with few total pips is strategically rare.
        """
        totals = {}
        for tile in self.tiles:
            if tile.resource in (None, DESERT):
                continue
            totals[tile.resource] = totals.get(tile.resource, 0) + tile.pips
        return totals

    def score_intersections(self):
        """Compute pips / variety / scarcity / total for every intersection."""
        pip_totals = self.resource_pip_totals()
        for inter in self.intersections.values():
            pips = sum(tile.pips for tile in inter.tiles)

            # Variety: distinct producing (non-desert) resources touched.
            producing = {
                tile.resource for tile in inter.tiles
                if tile.resource not in (None, DESERT)
            }
            variety = len(producing)

            # Scarcity: rarer resources (fewer board pips) are worth more.
            scarcity = 0.0
            for tile in inter.tiles:
                if tile.resource in (None, DESERT):
                    continue
                board_pips = pip_totals.get(tile.resource, 0)
                if board_pips > 0:
                    scarcity += 1.0 / board_pips

            inter.pips = pips
            inter.variety = variety
            inter.scarcity = scarcity
            inter.total = (
                WEIGHT_PIPS * pips
                + WEIGHT_VARIETY * variety
                + WEIGHT_SCARCITY * scarcity
            )

    # --- distance rule -----------------------------------------------------
    def is_legal_settlement(self, intersection_id, occupied):
        """True if a settlement may be placed here given already-occupied spots.

        The distance rule: no settlement may sit directly next to another
        (one road / one edge away). The spot itself must also be free.
        """
        occupied = set(occupied)
        if intersection_id in occupied:
            return False
        return self._neighbors[intersection_id].isdisjoint(occupied)

    def legal_settlements(self, occupied):
        """All intersection ids where a settlement is currently legal."""
        return [
            iid for iid in self.intersections
            if self.is_legal_settlement(iid, occupied)
        ]

    def ranked_intersections(self):
        """Intersections sorted best-first by total score."""
        return sorted(
            self.intersections.values(), key=lambda i: i.total, reverse=True
        )


if __name__ == "__main__":
    # Quick sanity dump when run directly.
    from test_board_engine import SAMPLE_LAYOUT

    board = Board(SAMPLE_LAYOUT)
    print("tiles:        ", len(board.tiles))
    print("intersections:", len(board.intersections))
    print("edges:        ", len(board.edges))
    print("\nTop 5 settlement spots:")
    for inter in board.ranked_intersections()[:5]:
        resources = [t.resource for t in inter.tiles]
        print(
            "  id={:<3} total={:>5.2f}  pips={:<2} variety={} scarcity={:.3f}  {}".format(
                inter.id, inter.total, inter.pips, inter.variety,
                inter.scarcity, resources,
            )
        )
