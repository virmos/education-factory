from __future__ import annotations

FORM = {
    "page_size": (1000, 1400),
    "origin": (170, 300),
    "x_step": 150,
    "y_step": 180,
    "bubble_radius": 24,
    "choices": 5,
    "rows_per_page": 4,
    "choice_labels": "ABCDE",
    "anchors": [(60, 60), (940, 60), (60, 1340), (940, 1340)],
    "anchor_size": 60,
}


def bubble_center(row, choice):
    origin_x, origin_y = FORM["origin"]
    return (origin_x + int(choice) * FORM["x_step"], origin_y + int(row) * FORM["y_step"])


def anchor_box(anchor):
    half = FORM["anchor_size"] // 2
    return [anchor[0] - half, anchor[1] - half, anchor[0] + half, anchor[1] + half]
