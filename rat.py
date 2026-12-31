"""The janitor rat: a strip of animation that shows files going into a cupboard.

This only draws. The real files are moved by organizer.py.
"""

from __future__ import annotations

import time
import tkinter as tk
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

ASSETS = Path(__file__).resolve().parent / "assets"
CELL_W, CELL_H, FRAMES = 130, 150, 8  # tools/draw_art.py uses the same numbers
POSES = {"walk": 0, "carry": 1, "mop": 2}
MIRRORED = 3  # rows to skip to reach the pictures that face left

HEIGHT, FLOOR = 196, 184
COLUMNS, ROWS = 4, 2
SHELF_W, SHELF_H = 82, 74
CUPBOARD_W, CUPBOARD_H = COLUMNS * SHELF_W + 12, ROWS * SHELF_H + 12
MAX_TRIPS = COLUMNS * ROWS
PILE_X, AT_PILE, MOP_X = 14, 74, 150
CARD_W, CARD_H = 30, 38
DOORS = 0.45  # seconds to open or close the cupboard
COLOURS = ("#e4572e", "#2e86ab", "#7b5ea7", "#3a9d5d", "#d99a1c", "#c2437b", "#4a6fa5", "#6b7280")


@dataclass(frozen=True)
class Trip:
    slot: int
    label: str
    files: int  # how many real files this trip stands for


def plan_trips(moves) -> tuple[list[str], list[Trip]]:
    """Turn any number of moves into a few trips, giving every shelf its share."""
    groups = defaultdict(list)
    for move in moves:
        groups[move.target.parent.name].append(move.source.suffix.lstrip(".").upper()[:4] or "FILE")
    ordered = sorted(groups.items(), key=lambda item: (-len(item[1]), item[0]))
    if len(ordered) > MAX_TRIPS:
        rest = [label for _, labels in ordered[MAX_TRIPS - 1:] for label in labels]
        ordered = ordered[:MAX_TRIPS - 1] + [("More", rest)]

    runs = [0] * len(ordered)
    free = MAX_TRIPS
    while free and any(r < len(labels) for r, (_, labels) in zip(runs, ordered)):
        for slot, (_, labels) in enumerate(ordered):
            if free and runs[slot] < len(labels):
                runs[slot] += 1
                free -= 1

    trips = []
    for turn in range(max(runs, default=0)):
        for slot, (_, labels) in enumerate(ordered):
            if turn < runs[slot]:
                total = len(labels)
                files = total * (turn + 1) // runs[slot] - total * turn // runs[slot]
                trips.append(Trip(slot, labels[turn], files))
    return [name for name, _ in ordered], trips


def between(a, b, u):
    u = max(0.0, min(1.0, u))
    return a + (b - a) * u


class Stage(tk.Canvas):
    def __init__(self, parent, scale: int = 1):
        super().__init__(parent, height=HEIGHT * scale, highlightthickness=0, background="#e9f0f4")
        self.s = scale
        sheet = tk.PhotoImage(master=self, file=ASSETS / ("rat@2x.png" if scale == 2 else "rat.png"))
        self.pictures = {}
        w, h = CELL_W * scale, CELL_H * scale
        for pose, row in POSES.items():
            for left in (False, True):
                for frame in range(FRAMES):
                    picture = tk.PhotoImage(master=self, width=w, height=h)
                    x, y = frame * w, (row + MIRRORED * left) * h
                    self.tk.call(picture, "copy", sheet, "-from", x, y, x + w, y + h)
                    self.pictures[pose, left, frame] = picture
        self.names: list[str] = []
        self.trips: list[Trip] = []
        self.playing = False
        self.reverse = False
        self.lively = True  # False keeps the rat still
        self.started = time.monotonic()
        self.bind("<Button-1>", lambda event: self.skip())
        self.bind("<Configure>", lambda event: self.draw(time.monotonic() - self.started))
        self.after(0, self.tick)

    # --- control ---

    def show(self, moves) -> None:
        """Wait beside a pile that stands for these moves."""
        self.names, self.trips = plan_trips(moves)
        self.playing = False

    def play(self, moves, reverse, is_done, on_finish) -> None:
        """Animate moves. Calls on_finish once the show is over and is_done() is true."""
        self.names, self.trips = plan_trips(moves)
        self.playing, self.reverse = True, reverse
        self.is_done, self.on_finish = is_done, on_finish
        self.trip_time = max(1.0, min(1.8, 9 / max(1, len(self.trips))))
        self.started = time.monotonic()

    def skip(self) -> None:
        if self.playing:
            self.started = float("-inf")

    @property
    def length(self) -> float:
        return 2 * DOORS + len(self.trips) * self.trip_time

    def tick(self) -> None:
        now = time.monotonic() - self.started
        if self.playing and now >= self.length and self.is_done():
            self.playing = False
            self.started = time.monotonic()
            self.on_finish()
            now = 0
        if self.playing or self.lively:
            self.draw(now)
        self.after(33 if self.playing else 120, self.tick)

    # --- drawing: everything is worked out from the time t ---

    def draw(self, t: float) -> None:
        self.delete("all")
        width = max(self.winfo_width() / self.s, 1)
        self.box(0, FLOOR - 8, width, HEIGHT, "#cdb894")
        self.box(0, FLOOR - 12, width, FLOOR - 8, "#ffffff")
        self.cupboard_x = width - CUPBOARD_W - 14

        if not self.playing:
            self.cupboard(0, [0] * len(self.names))
            self.pile(self.trips[::-1])
            self.rat("mop", False, int(t * 7) if self.lively else 0, MOP_X)
            return

        t = min(t, self.length)
        current, u = divmod(max(0.0, t - DOORS) / self.trip_time, 1)
        current = int(current)
        if current >= len(self.trips):
            current, u = len(self.trips), 0
        stored = [0] * len(self.names)
        handled = 0 if t < DOORS else current
        arrived = handled + (not self.reverse and u >= .7)  # on the shelf already
        left_shelf = handled + (self.reverse and u >= .35)
        shelved = self.trips[left_shelf:] if self.reverse else self.trips[:arrived]
        for trip in shelved:
            stored[trip.slot] += trip.files
        picked_up = handled + (u > 0)
        self.cupboard(min(1, t / DOORS, max(0, (self.length - t) / DOORS)), stored)
        self.pile(self.trips[:handled] if self.reverse else self.trips[picked_up:][::-1])

        if t < DOORS or handled >= len(self.trips):
            self.rat("walk", False, 0, AT_PILE)
            return
        self.trip(self.trips[current], u, int(t * 20), current)

    def trip(self, trip: Trip, u: float, step: int, number: int) -> None:
        shelf = self.shelf_centre(trip.slot)
        at_shelf = shelf[0] - 93
        paw_right = (93, FLOOR - CELL_H + 98)
        paw_left = (CELL_W - 93, paw_right[1])
        pile = (PILE_X + 40, FLOOR - 30)
        colour = COLOURS[trip.slot]

        def move_card(start, end, part):
            self.card(between(start[0], end[0], part), between(start[1], end[1], part), trip.label, colour)

        if not self.reverse:
            if u < .12:
                move_card(pile, (AT_PILE + paw_left[0], paw_left[1]), u / .12)
                self.rat("carry", True, 0, AT_PILE)
            elif u < .55:
                x = between(AT_PILE, at_shelf, (u - .12) / .43)
                self.card(x + paw_right[0], paw_right[1], trip.label, colour)
                self.rat("carry", False, step, x)
            elif u < .7:
                self.rat("carry", False, 0, at_shelf)
                move_card((shelf[0], paw_right[1]), shelf, (u - .55) / .15)
            else:
                self.rat("walk", True, step, between(at_shelf, AT_PILE, (u - .7) / .3))
        else:
            if u < .35:
                self.rat("walk", False, step, between(AT_PILE, at_shelf, u / .35))
            elif u < .48:
                self.rat("carry", False, 0, at_shelf)
                move_card(shelf, (shelf[0], paw_right[1]), (u - .35) / .13)
            elif u < .88:
                x = between(at_shelf, AT_PILE, (u - .48) / .4)
                self.card(x + paw_left[0], paw_left[1], trip.label, colour)
                self.rat("carry", True, step, x)
            else:
                move_card((AT_PILE + paw_left[0], paw_left[1]), pile, (u - .88) / .12)
                self.rat("carry", True, 0, AT_PILE)

    def rat(self, pose: str, left: bool, step: int, x: float) -> None:
        picture = self.pictures[pose, left, step % FRAMES]
        self.create_image(x * self.s, (FLOOR - CELL_H + 6) * self.s, image=picture, anchor="nw")

    def shelf_centre(self, slot: int) -> tuple[float, float]:
        row, column = divmod(slot, COLUMNS)
        return (self.cupboard_x + 6 + (column + .5) * SHELF_W,
                FLOOR - CUPBOARD_H + 6 + row * SHELF_H + 28)

    def cupboard(self, opened: float, stored: list[int]) -> None:
        x, y = self.cupboard_x, FLOOR - CUPBOARD_H
        right = x + CUPBOARD_W
        self.box(x, y, right, FLOOR, "#8a5a35")
        for slot in range(MAX_TRIPS):
            cx, cy = self.shelf_centre(slot)
            left, top = cx - SHELF_W / 2 + 2, cy - 26
            self.box(left, top, left + SHELF_W - 4, top + SHELF_H - 4, "#5f3b20")
            if slot >= len(self.names):
                continue
            for i in range(min(3, stored[slot])):
                self.card(cx - 6 + i * 6, cy, "", COLOURS[slot])
            if stored[slot]:
                self.text(cx - 6 + (min(3, stored[slot]) - 1) * 6, cy + 5, f"{stored[slot]:,}", "#2b2d33", 12, bold=True)
            self.box(left, top + 53, left + SHELF_W - 4, top + SHELF_H - 4, COLOURS[slot])
            self.text(cx, top + 61, self.names[slot], "#ffffff", 11)
        door = between(CUPBOARD_W / 2, 5, opened)
        for a, b, handle in ((x, x + door, x + door - 12), (right - door, right, right - door + 8)):
            self.box(a, y, b, FLOOR, "#a9713f", "#7a4d2b")
            if door > 40:
                self.box(a + 12, y + 12, b - 18 if a == x else b - 12, FLOOR - 12, "#b67e4a", "#96622f")
                self.box(handle, y + 70, handle + 4, y + 96, "#ffd45c")

    def pile(self, trips: list[Trip]) -> None:
        """Draw a heap, first trip at the bottom."""
        for i, trip in enumerate(trips):
            row, column = divmod(i, 3)
            self.card(PILE_X + 16 + column * 24 + row * 7, FLOOR - 20 - row * 24 - (i * 5) % 7,
                      trip.label, COLOURS[trip.slot])

    def card(self, cx: float, cy: float, label: str, colour: str) -> None:
        x, y = cx - CARD_W / 2, cy - CARD_H / 2
        self.box(x, y, x + CARD_W, y + CARD_H, "#ffffff", "#8b95a1")
        self.box(x, y, x + CARD_W, y + 9, colour, "#8b95a1")
        if label:
            self.text(cx, cy + 5, label, "#2b2d33", 10, bold=True)

    def box(self, x1, y1, x2, y2, fill, outline="") -> None:
        s = self.s
        self.create_rectangle(x1 * s, y1 * s, x2 * s, y2 * s, fill=fill, outline=outline, width=s)

    def text(self, x, y, text, colour, size, bold=False) -> None:
        font = ("Helvetica", -size * self.s, "bold" if bold else "normal")
        self.create_text(x * self.s, y * self.s, text=text, fill=colour, font=font)
