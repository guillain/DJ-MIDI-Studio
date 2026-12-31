"""Less room for the same tools (the maintainer, 2026-12-31: tool windows needed a big screen).

- `button_flow(buttons)`: buttons side by side at their own width, wrapping in a narrow dock, instead of one
  full-width row each.
- `compact_box(layout)`: tighter margins and spacing inside a group box.
- `fit_list_to_rows(view, rows)`: a short list only as tall as its rows (between `min_rows` and `max_rows`),
  so a list of two ports doesn't take the height of ten.
"""

from __future__ import annotations

from collections.abc import Sequence

from PySide6.QtWidgets import (
    QAbstractButton,
    QLayout,
    QListWidget,
    QSizePolicy,
    QWidget,
)

from djmidi.gui.action_groups import FlowLayout


def button_flow(buttons: Sequence[QAbstractButton], spacing: int = 6) -> QWidget:
    row = QWidget()
    flow = FlowLayout(row, spacing)
    for button in buttons:
        button.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        flow.addWidget(button)
    return row


def compact_box(layout: QLayout) -> None:
    layout.setContentsMargins(8, 4, 8, 6)
    layout.setSpacing(4)


def fit_list_to_rows(view: QListWidget, min_rows: int = 2, max_rows: int = 6) -> None:
    rows = max(min_rows, min(max_rows, view.count()))
    row_height = view.sizeHintForRow(0) if view.count() else view.fontMetrics().height() + 6
    frame = 2 * view.frameWidth() + 4
    view.setMaximumHeight(rows * max(row_height, 1) + frame)
    view.setMinimumHeight(min_rows * max(row_height, 1) + frame)


__all__ = ["button_flow", "compact_box", "fit_list_to_rows"]
