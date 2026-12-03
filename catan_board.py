"""
Catan Placement Helper -- interactive board.

Shows the classic 19-hex Catan board (rows of 3-4-5-4-3). Hovering a tile
highlights and "raises" it. Clicking a tile opens a bottom panel where you pick
a resource type, then a number token (2-12, no 7). Desert tiles skip the number.
A "Check Board" button verifies the board has a legal set of tiles and numbers.

Written to be readable by non-programmers: most steps have a plain-English
comment next to them.
"""
import os
import sys

import numpy as np
import pygame as pg
import hexy as hx

import board_engine as be

# The hex-drawing helper lives in the vendored "hexyexamples" folder next to
# this file, so add that folder to Python's import search path first.
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "hexyexamples"))
from example_hex import make_hex_surface  # noqa: E402  # type: ignore[import-not-found]

# --- Board geometry constants ------------------------------------------------
BOARD_RADIUS = 2                       # radius 2 gives 19 hexes (3-4-5-4-3)
HEX_RADIUS = 50                        # size of each hex in pixels
BASE_TILE_COLOR = (222, 207, 160)      # color of an unassigned (sandy) tile
BORDER_COLOR = (90, 75, 50)            # outline color of every tile
BACKGROUND_COLOR = (40, 70, 110)       # ocean blue behind the board
VIEWPORT_MARGIN = 60                   # empty padding around the board
TARGET_FPS = 60                        # how many times per second we redraw

# --- Best-spots overlay constants --------------------------------------------
BEST_SPOTS_COUNT = 6                   # how many top settlement spots to mark
BEST_SPOT_COLOR = (255, 60, 60)        # red dot on a top spot
BEST_SPOT_RADIUS = 11                  # size of the dot in pixels
BEST_SPOT_EDGE_COLOR = (255, 255, 255)  # white outline so it pops on any tile
BEST_SPOT_LABEL_COLOR = (255, 255, 255)  # pip-count number on the dot

# --- Hover / selection effect constants --------------------------------------
HOVER_RAISE = 8                        # how far (pixels) a hovered tile lifts up
HOVER_HIGHLIGHT_COLOR = (255, 240, 120)  # color of the hovered tile
SELECTED_RING_COLOR = (30, 200, 255)   # bright outline around the selected tile
SELECTED_RING_WIDTH = 5                # thickness of that outline, in pixels

# --- Resource tiles: how many of each, and what color --------------------------
# Each resource has a count (how many belong on a legal board) and a color.
RESOURCES = {
    "wood":   {"count": 4, "color": (34, 139, 34)},    # forest green
    "sheep":  {"count": 4, "color": (140, 200, 90)},   # pasture green
    "wheat":  {"count": 4, "color": (255, 215, 0)},    # golden yellow
    "brick":  {"count": 3, "color": (178, 34, 34)},    # brick red
    "ore":    {"count": 3, "color": (128, 128, 128)},  # gray
    "desert": {"count": 1, "color": (210, 180, 140)},  # tan
}
# The order resource buttons appear in the panel (left to right).
RESOURCE_ORDER = ["wood", "sheep", "wheat", "brick", "ore", "desert"]

# --- Number tokens -----------------------------------------------------------
# Valid dice numbers for tokens. There is no 7 in Catan.
NUMBER_VALUES = [2, 3, 4, 5, 6, 8, 9, 10, 11, 12]
HOT_NUMBERS = (6, 8)                   # these are drawn in red (highest odds)
TOKEN_TEXT_COLOR = (0, 0, 0)           # normal number color (black)
TOKEN_HOT_COLOR = (200, 0, 0)          # 6 and 8 number color (red)
TOKEN_FACE_COLOR = (245, 240, 225)     # the little circle behind the number
TOKEN_EDGE_COLOR = (0, 0, 0)           # circle outline

# --- Dev testing: load a filled-in sample board on startup -------------------
# Set to False to start with an empty board instead.
DEV_LOAD_SAMPLE = True
# A single legal board (counts: 4 wood, 4 sheep, 4 wheat, 3 brick, 3 ore, 1 desert;
# numbers 2-12 with no 7; desert has no number). Used only for dev convenience.
SAMPLE_BOARD = [
    ("wood",   5),
    ("sheep",  2),
    ("wheat",  6),
    ("brick",  3),
    ("ore",    8),
    ("desert", None),
    ("wood",   10),
    ("sheep",  9),
    ("wheat",  12),
    ("brick",  11),
    ("ore",    4),
    ("wood",   8),
    ("sheep",  10),
    ("wheat",  9),
    ("brick",  4),
    ("ore",    5),
    ("wood",   6),
    ("sheep",  3),
    ("wheat",  11),
]

# --- Panel (bottom bar) constants --------------------------------------------
PANEL_HEIGHT = 150                     # height of the bottom panel in pixels
MIN_PANEL_WIDTH = 760                  # window won't be narrower than this (fits all buttons)
PANEL_COLOR = (235, 230, 215)          # panel background
BUTTON_COLOR = (255, 255, 255)         # button background
BUTTON_EDGE_COLOR = (60, 60, 60)       # button outline
BUTTON_DISABLED_COLOR = (200, 200, 200)  # grayed-out button (none left)
BUTTON_TEXT_COLOR = (20, 20, 20)       # button label color
TEXT_COLOR = (20, 20, 20)             # general panel text color


def make_flat_top_hex_surface(color, radius, border_color=BORDER_COLOR):
    """
    Draw one flat-top hexagon and return it as an image.

    The example helper draws a pointy-top hex (point on top). Rotating that image
    90 degrees turns it into a flat-top hex (flat edge on top), which is how real
    Catan tiles sit.
    """
    pointy = make_hex_surface(color, radius, border_color=border_color)
    return pg.transform.rotate(pointy, 90)


class CatanBoard:
    def __init__(self, caption="Catan Placement Helper"):
        # --- Build the 19 tile positions -------------------------------------
        # Get the 19 hex coordinates that form the Catan hexagon, then convert
        # them into on-screen pixel positions.
        cube_coords = hx.get_disk(np.array((0, 0, 0)), BOARD_RADIUS)
        axial_coords = hx.cube_to_axial(cube_coords)

        # Remember each tile's (q, r) coordinate, in the same order as the
        # tiles below. The scoring engine keys tiles by coordinate (not list
        # position), so this is how a tile index maps to a board location.
        self.tile_coords = [(int(q), int(r)) for q, r in axial_coords]

        # hexy lays hexes out "pointy-top". Swapping x and y (the [:, ::-1])
        # turns that into the "flat-top" Catan layout where tiles tessellate
        # exactly: 5 columns of 3-4-5-4-3 tiles.
        self.pixels = hx.axial_to_pixel(axial_coords, HEX_RADIUS)[:, ::-1]

        # Pre-draw the two tile images we reuse every frame.
        self.hex_image = make_flat_top_hex_surface(BASE_TILE_COLOR, HEX_RADIUS)
        self.hover_image = make_flat_top_hex_surface(HOVER_HIGHLIGHT_COLOR, HEX_RADIUS)
        # Half the image size: used to turn a tile's center into its top-left
        # corner when drawing.
        self.hex_half = np.array(self.hex_image.get_size()) / 2

        # --- Work out the window size ----------------------------------------
        # Find how wide/tall the board is, add margins, and reserve space at the
        # bottom for the panel.
        mins = self.pixels.min(axis=0)
        maxs = self.pixels.max(axis=0)
        span = (maxs - mins) + 2 * self.hex_half
        board_size = (span + 2 * VIEWPORT_MARGIN).astype(int)
        self.board_height = int(board_size[1])
        # Window is as wide as the board, but never narrower than the panel needs.
        window_width = max(int(board_size[0]), MIN_PANEL_WIDTH)
        self.viewport_size = (window_width, self.board_height + PANEL_HEIGHT)

        # Center point of the BOARD area only (panel sits below this).
        self.center = np.array([self.viewport_size[0] / 2, self.board_height / 2])
        # Screen center of each tile, used to find which tile the mouse is over.
        self.screen_centers = self.pixels + self.center

        # --- Per-tile data ---------------------------------------------------
        # Each tile remembers its chosen resource and number (None = not set).
        self.tiles = [{"resource": None, "number": None} for _ in range(19)]
        # How many of each resource are still available to place.
        self.remaining = {name: RESOURCES[name]["count"] for name in RESOURCES}

        # --- Interaction state -----------------------------------------------
        self.hovered = None            # tile index under the mouse, or None
        self.selected = None           # tile index being edited, or None
        self.panel_mode = "resource"   # "resource" or "number" step in the panel
        self.status_text = ""          # message shown after "Check Board"
        self.show_best = False         # when True, mark the top settlement spots

        # Buttons are rebuilt each frame; we store them to hit-test on click.
        self.buttons = []

        # Dev convenience: start with a filled-in sample board.
        if DEV_LOAD_SAMPLE:
            self._load_sample_board()

        # --- Start pygame and open the window --------------------------------
        pg.init()
        self.main_surf = pg.display.set_mode(self.viewport_size)
        pg.display.set_caption(caption)
        self.clock = pg.time.Clock()
        # Two fonts: a small one for tokens/buttons, a slightly bigger one for text.
        self.font = pg.font.SysFont(None, 22)
        self.big_font = pg.font.SysFont(None, 28)

    # ------------------------------------------------------------------ helpers
    def _draw_position(self, pixel):
        """Convert a tile center into the top-left corner for drawing its image."""
        return pixel + self.center - self.hex_half

    def tile_at(self, mouse_pos):
        """
        Return the index of the tile under the mouse, or None if the mouse is
        not over a tile.

        It simply finds the nearest tile center and checks the mouse is within
        one hex radius of it (so clicks on the surrounding ocean count as misses).
        """
        # Ignore clicks/moves inside the bottom panel area.
        if mouse_pos[1] >= self.board_height:
            return None
        distances = np.sqrt(((self.screen_centers - np.array(mouse_pos)) ** 2).sum(axis=1))
        closest = int(distances.argmin())
        if distances[closest] <= HEX_RADIUS:
            return closest
        return None

    # ------------------------------------------------------------------- events
    def handle_events(self):
        """Process input. Returns False when the window should close."""
        for event in pg.event.get():
            # Window closed or Escape pressed -> quit.
            if event.type == pg.QUIT:
                return False
            if event.type == pg.KEYDOWN and event.key == pg.K_ESCAPE:
                return False

            # Hover disabled for now (building mobile-first; hover after a tap
            # feels odd on touch). Re-enable to bring back the raise effect.
            # if event.type == pg.MOUSEMOTION:
            #     self.hovered = self.tile_at(event.pos)

            # Left mouse button pressed.
            if event.type == pg.MOUSEBUTTONDOWN and event.button == 1:
                self._handle_click(event.pos)

        return True

    def _handle_click(self, pos):
        """Decide what a left-click does, based on where it landed."""
        # A click might have hit one of the panel buttons (these are always
        # present, whether or not a tile is selected).
        if self._click_button(pos):
            return

        # Otherwise, clicking a tile selects it and opens the panel.
        tile = self.tile_at(pos)
        if tile is not None:
            self.selected = tile
            self.panel_mode = "resource"   # always start on the resource step
            self.status_text = ""

    def _click_button(self, pos):
        """
        Check the panel buttons against a click position. Returns True if a
        button was clicked (so the click is "used up").
        """
        for button in self.buttons:
            # Skip disabled buttons and clicks outside the button's rectangle.
            if button["disabled"] or not button["rect"].collidepoint(pos):
                continue
            button["action"]()   # run whatever this button does
            return True
        return False

    # --------------------------------------------------------------- tile edits
    def _assign_resource(self, name):
        """Give the selected tile a resource, then move to the number step."""
        if self.selected is None:   # nothing selected -> nothing to do
            return
        tile = self.tiles[self.selected]

        # If the tile already had a resource, give that one back to the pool.
        if tile["resource"] is not None:
            self.remaining[tile["resource"]] += 1
            tile["number"] = None          # old number no longer applies

        # Take one of the newly chosen resource from the pool.
        tile["resource"] = name
        self.remaining[name] -= 1

        # Desert has no number token, so we are done; otherwise pick a number.
        if name == "desert":
            self.selected = None
        else:
            self.panel_mode = "number"

    def _assign_number(self, value):
        """Give the selected tile a number token and close the panel."""
        if self.selected is None:   # nothing selected -> nothing to do
            return
        self.tiles[self.selected]["number"] = value
        self.selected = None

    def _clear_tile(self):
        """Erase the selected tile's resource and number, refunding the pool."""
        if self.selected is None:   # nothing selected -> nothing to do
            return
        tile = self.tiles[self.selected]
        if tile["resource"] is not None:
            self.remaining[tile["resource"]] += 1
        tile["resource"] = None
        tile["number"] = None
        self.selected = None

    def _clear_board(self):
        """Wipe every tile and refund all resources back to the full pool."""
        for tile in self.tiles:
            tile["resource"] = None
            tile["number"] = None
        # Reset the remaining pool to the official starting counts.
        self.remaining = {name: RESOURCES[name]["count"] for name in RESOURCES}
        self.selected = None
        self.status_text = ""

    def _load_sample_board(self):
        """Fill every tile from SAMPLE_BOARD (dev testing only)."""
        for i, (resource, number) in enumerate(SAMPLE_BOARD):
            self.tiles[i]["resource"] = resource
            self.tiles[i]["number"] = number
            self.remaining[resource] -= 1   # take it from the pool

    def _check_board(self):
        """
        Verify the board is a legal Catan setup and show the result.

        Legal means: every tile has a resource, the resource counts match
        (4 wood, 4 sheep, 4 wheat, 3 brick, 3 ore, 1 desert), and every
        non-desert tile has a number token.
        """
        problems = []

        # 1) Every tile must have a resource.
        if any(t["resource"] is None for t in self.tiles):
            problems.append("some tiles have no resource")

        # 2) Resource counts must match the official amounts.
        for name in RESOURCES:
            placed = sum(1 for t in self.tiles if t["resource"] == name)
            if placed != RESOURCES[name]["count"]:
                problems.append(f"{name}: {placed}/{RESOURCES[name]['count']}")

        # 3) Every non-desert tile needs a number.
        if any(t["resource"] not in (None, "desert") and t["number"] is None
               for t in self.tiles):
            problems.append("some tiles have no number")

        self.status_text = "Board is valid!" if not problems else "Issues: " + ", ".join(problems)

    def analyze_board(self):
        """Build a scored engine board from the current tiles.

        Hands the placed tiles to board_engine (matching tiles by their (q, r)
        coordinate), scores every settlement spot, and returns the Board so the
        caller can read intersection scores and legal placements. Not drawn yet.
        """
        # Map each tile's coordinate to its (resource, number).
        tiles_by_qr = {
            self.tile_coords[i]: (t["resource"], t["number"])
            for i, t in enumerate(self.tiles)
        }
        board = be.Board()
        board.load_from_axial(tiles_by_qr)
        board.score_intersections()
        return board

    def _tile_corners(self, index):
        """The six screen-pixel corners of a tile, in order (flat-top hex)."""
        center = self.screen_centers[index]
        corners = []
        for angle_deg in range(0, 360, 60):
            angle = np.deg2rad(angle_deg)
            corners.append(center + HEX_RADIUS * np.array([np.cos(angle), np.sin(angle)]))
        return corners

    def _settlement_spots(self):
        """Every settlement spot as (screen_x, screen_y, set_of_tile_indices).

        Built purely from this window's own tile corners: corners shared by
        neighboring tiles land on the same pixel, so rounding them to a key and
        grouping collapses the 19 tiles' corners into the 54 shared spots.
        """
        spots = {}   # rounded pixel key -> {"pos": .., "tiles": set()}
        for i in range(19):
            for corner in self._tile_corners(i):
                key = (round(float(corner[0]), 1), round(float(corner[1]), 1))
                spot = spots.setdefault(key, {"pos": corner, "tiles": set()})
                spot["tiles"].add(i)
        return spots

    def _best_spots_by_pips(self):
        """Top settlement spots ranked by pips only (no strategy yet).

        Returns a list of (x, y, pips) for the highest-pip spots. Matches each
        on-screen spot to the engine's score by the set of tiles it touches.
        """
        board = self.analyze_board()

        # Engine side: map each intersection's tile set -> its pip score.
        # Key by the frozenset of UI tile indices so both sides agree on a spot.
        coord_to_index = {coord: i for i, coord in enumerate(self.tile_coords)}
        pips_by_tileset = {}
        for inter in board.intersections.values():
            tile_indices = frozenset(
                coord_to_index[(t.hex.q, t.hex.r)] for t in inter.tiles
            )
            pips_by_tileset[tile_indices] = inter.pips

        # UI side: pair each on-screen spot with its pip score, then rank.
        scored = []
        for spot in self._settlement_spots().values():
            pips = pips_by_tileset.get(frozenset(spot["tiles"]), 0)
            scored.append((spot["pos"], pips))
        scored.sort(key=lambda sp: sp[1], reverse=True)

        return [
            (float(pos[0]), float(pos[1]), pips)
            for pos, pips in scored[:BEST_SPOTS_COUNT]
        ]

    def _toggle_best_spots(self):
        """Turn the best-spots overlay on or off."""
        self.show_best = not self.show_best

    # --------------------------------------------------------------- draw board
    def _tile_color(self, tile):
        """Return the fill color for a tile based on its resource (or base)."""
        if tile["resource"] is None:
            return BASE_TILE_COLOR
        return RESOURCES[tile["resource"]]["color"]

    def _draw_token(self, pixel, value):
        """Draw a number token (small circle + number) at a tile's center."""
        center = (self._draw_position(pixel) + self.hex_half).astype(int)
        radius = HEX_RADIUS // 3
        # Circle face and outline.
        pg.draw.circle(self.main_surf, TOKEN_FACE_COLOR, center, radius)
        pg.draw.circle(self.main_surf, TOKEN_EDGE_COLOR, center, radius, 2)
        # 6 and 8 are the strongest numbers, so draw them red.
        color = TOKEN_HOT_COLOR if value in HOT_NUMBERS else TOKEN_TEXT_COLOR
        # Nudge the number up a little to leave room for the pip dots below it.
        text = self.font.render(str(value), True, color)
        self.main_surf.blit(text, text.get_rect(center=(center[0], center[1] - 4)))

        # A row of small dots under the number = its pips (dice odds), just like
        # the real tokens: 6 and 8 show 5 dots, 2 and 12 show 1.
        pips = be.pip_value(value)
        if pips:
            dot_gap = 5                       # spacing between dot centers
            row_width = (pips - 1) * dot_gap
            dot_y = center[1] + radius // 2   # sit the row in the lower half
            start_x = center[0] - row_width // 2
            for i in range(pips):
                dot_center = (start_x + i * dot_gap, dot_y)
                pg.draw.circle(self.main_surf, color, dot_center, 2)

    def _draw_tile(self, index, raised=False):
        """Draw one tile (its colored hex + number token if it has one)."""
        tile = self.tiles[index]
        pixel = self.pixels[index]

        # Pick the image: highlighted if raised, otherwise its resource color.
        if raised:
            image = self.hover_image
        else:
            image = make_flat_top_hex_surface(self._tile_color(tile), HEX_RADIUS)

        # Raised tiles are shifted up so they look lifted off the board.
        offset = np.array([0, HOVER_RAISE]) if raised else np.array([0, 0])
        self.main_surf.blit(image, self._draw_position(pixel) - offset)

        # Draw the number token on top, if this tile has one.
        if tile["number"] is not None:
            self._draw_token(pixel - offset, tile["number"])

    def _draw_best_spots(self):
        """Draw a numbered red dot on each top settlement spot (by pips)."""
        for x, y, pips in self._best_spots_by_pips():
            center = (int(x), int(y))
            # Red dot with a white outline so it shows on any tile color.
            pg.draw.circle(self.main_surf, BEST_SPOT_COLOR, center, BEST_SPOT_RADIUS)
            pg.draw.circle(self.main_surf, BEST_SPOT_EDGE_COLOR, center, BEST_SPOT_RADIUS, 2)
            # The pip count, centered on the dot.
            label = self.font.render(str(pips), True, BEST_SPOT_LABEL_COLOR)
            self.main_surf.blit(label, label.get_rect(center=center))

    def _draw_selection_ring(self, index):
        """Draw a bright outline around a tile to show it is selected."""
        center = self._draw_position(self.pixels[index]) + self.hex_half
        # The six corners of a flat-top hex: angles 0, 60, 120, ... degrees.
        corners = []
        for angle_deg in range(0, 360, 60):
            angle = np.deg2rad(angle_deg)
            corner = center + HEX_RADIUS * np.array([np.cos(angle), np.sin(angle)])
            corners.append(corner)
        pg.draw.polygon(self.main_surf, SELECTED_RING_COLOR, corners, SELECTED_RING_WIDTH)

    def draw(self):
        """Redraw the whole window: ocean, tiles, hovered tile, then panel."""
        self.main_surf.fill(BACKGROUND_COLOR)

        # Draw all tiles flat. (Hover/raise disabled for now -- see handle_events.)
        for i in range(19):
            self._draw_tile(i)
        # Hover raise, disabled for now:
        # for i in range(19):
        #     if i != self.hovered:
        #         self._draw_tile(i)
        # if self.hovered is not None:
        #     self._draw_tile(self.hovered, raised=True)

        # Ring the selected tile so it stands out.
        if self.selected is not None:
            self._draw_selection_ring(self.selected)

        # Mark the best settlement spots, if that overlay is turned on.
        if self.show_best:
            self._draw_best_spots()

        # Draw the bottom panel (also rebuilds the clickable button list).
        self._draw_panel()

        pg.display.update()
        self.clock.tick(TARGET_FPS)

    # --------------------------------------------------------------- draw panel
    def _draw_panel(self):
        """Draw the bottom bar and its buttons; rebuild the clickable list."""
        self.buttons = []   # start fresh each frame

        # Panel background rectangle along the bottom.
        panel_rect = pg.Rect(0, self.board_height, self.viewport_size[0], PANEL_HEIGHT)
        pg.draw.rect(self.main_surf, PANEL_COLOR, panel_rect)

        if self.selected is None:
            # No tile selected: show board-wide buttons and any status text.
            self._add_button("Check Board", 10, self.board_height + 10, 140, 40,
                             self._check_board)
            self._add_button("Clear Board", 160, self.board_height + 10, 140, 40,
                             self._clear_board)
            # Toggle the best-spots overlay; label reflects the current state.
            best_label = "Hide Best" if self.show_best else "Best Spots"
            self._add_button(best_label, 310, self.board_height + 10, 140, 40,
                             self._toggle_best_spots)
            if self.status_text:
                text = self.big_font.render(self.status_text, True, TEXT_COLOR)
                self.main_surf.blit(text, (460, self.board_height + 18))
            return

        # A tile is selected: show either the resource step or the number step.
        if self.panel_mode == "resource":
            self._draw_resource_buttons()
        else:
            self._draw_number_buttons()

        # Both steps offer a "Clear" button to wipe the tile.
        self._add_button("Clear", self.viewport_size[0] - 90,
                         self.board_height + PANEL_HEIGHT - 50, 80, 40,
                         self._clear_tile)

    def _draw_resource_buttons(self):
        """One button per resource, each showing its remaining count."""
        label = self.big_font.render("Pick a resource:", True, TEXT_COLOR)
        self.main_surf.blit(label, (10, self.board_height + 8))

        x = 10
        y = self.board_height + 40
        for name in RESOURCE_ORDER:
            left = self.remaining[name]
            color = RESOURCES[name]["color"]
            # Gray out (disable) a resource with none remaining.
            disabled = left <= 0
            rect = self._add_button(
                name, x, y, 95, 80,
                lambda n=name: self._assign_resource(n),  # n=name locks the value
                disabled=disabled, swatch=color)
            # Little count badge in the button's top-right corner.
            badge = self.font.render(str(left), True, TEXT_COLOR)
            self.main_surf.blit(badge, (rect.right - 16, rect.top + 4))
            x += 105

    def _draw_number_buttons(self):
        """One button per valid dice number (2-12, no 7)."""
        label = self.big_font.render("Pick a number:", True, TEXT_COLOR)
        self.main_surf.blit(label, (10, self.board_height + 8))

        x = 10
        y = self.board_height + 40
        for value in NUMBER_VALUES:
            color = TOKEN_HOT_COLOR if value in HOT_NUMBERS else BUTTON_TEXT_COLOR
            self._add_button(str(value), x, y, 50, 50,
                             lambda v=value: self._assign_number(v),
                             text_color=color)
            x += 56

    def _add_button(self, text, x, y, w, h, action, disabled=False,
                    swatch=None, text_color=BUTTON_TEXT_COLOR):
        """
        Draw a button and record it so clicks can be detected later.

        text    -- label shown on the button
        action  -- function to run when the button is clicked
        disabled-- if True, button is grayed out and does nothing
        swatch  -- optional color block drawn on the button (for resources)
        Returns the button's rectangle.
        """
        rect = pg.Rect(x, y, w, h)
        # Fill + outline. Disabled buttons use a dull gray.
        fill = BUTTON_DISABLED_COLOR if disabled else BUTTON_COLOR
        pg.draw.rect(self.main_surf, fill, rect)
        pg.draw.rect(self.main_surf, BUTTON_EDGE_COLOR, rect, 2)

        # Optional color swatch (a filled box) near the top of the button.
        if swatch is not None:
            pg.draw.rect(self.main_surf, swatch, (x + 8, y + 8, w - 16, 24))

        # Button label, centered horizontally. If there is a swatch, put the
        # label below it; otherwise center it in the button.
        label = self.font.render(text, True, text_color)
        if swatch is not None:
            label_pos = label.get_rect(center=(rect.centerx, y + 55))
        else:
            label_pos = label.get_rect(center=rect.center)
        self.main_surf.blit(label, label_pos)

        # Remember this button for click handling.
        self.buttons.append({"rect": rect, "action": action, "disabled": disabled})
        return rect

    # ----------------------------------------------------------------- main loop
    def run(self):
        """Keep drawing and handling input until the window is closed."""
        while self.handle_events():
            self.draw()
        pg.quit()


if __name__ == "__main__":
    CatanBoard().run()
