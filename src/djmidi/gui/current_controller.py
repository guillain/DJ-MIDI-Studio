"""The controller the DJ is working on, one for the whole Controller tab.

Every sub-tab (Images, Studio, Designer, Mapping) used to ask "which controller?" on its own and
forgot the answer when you moved on. `ControllerSelection` holds that answer once; the
`ControllerBar` in the corner of the Controller tabs shows and changes it, and `MainWindow` makes each
tool follow it. By default it is the controller that is plugged in.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence

from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QLabel, QWidget


class ControllerSelection(QObject):
    """The current controller's name; `changed(name)` fires only when it really changes."""

    changed = Signal(str)

    def __init__(
        self,
        names: Callable[[], Sequence[str]],
        plugged: Callable[[], Sequence[str]] = list,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._names = names
        self._plugged = plugged
        self.current = ""
        self.chosen = False  # the DJ picked one: a plug-in no longer moves it

    def names(self) -> list[str]:
        return list(self._names())

    def plugged(self) -> list[str]:
        known = set(self.names())
        return [name for name in dict.fromkeys(self._plugged()) if name in known]

    def set_current(self, name: str, *, by_user: bool = False) -> bool:
        """Selects `name` (False when unknown). `by_user` pins the choice."""
        if name not in self.names():
            return False
        newly_pinned = by_user and not self.chosen
        if by_user:
            self.chosen = True
        if name != self.current or newly_pinned:  # picking the model shown by default makes it the DJ's too
            self.current = name
            self.changed.emit(name)
        return True

    def refresh(self) -> None:
        """Picks a controller when none is chosen yet: the plugged one, else the first of the list.
        A controller the DJ picked stays, and so does the current one while it is plugged in."""
        names = self.names()
        if self.current in names and (self.chosen or self.current in self.plugged() or not self.plugged()):
            return
        plugged = self.plugged()
        target = plugged[0] if plugged else (self.current if self.current in names else (names[0] if names else ""))
        if target:
            self.set_current(target)


class ControllerBar(QWidget):
    """"Controller: [DDJ-XP2 ▾]" with a ● before the controllers that are plugged in."""

    def __init__(self, selection: ControllerSelection, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.selection = selection
        self.setObjectName("controllerBar")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 6, 0)
        self._label = QLabel(self.tr("Working on"))
        self.combo = QComboBox()
        self.combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.combo.setMinimumContentsLength(14)
        self.combo.setToolTip(
            self.tr("The controller every tab below works on. ● = plugged in. Change it here, once.")
        )
        self.combo.setAccessibleName(self.tr("Controller you are working on"))
        layout.addWidget(self._label)
        layout.addWidget(self.combo)
        self.combo.activated.connect(self._picked)
        selection.changed.connect(lambda _name: self.sync())
        self.sync()

    def sync(self) -> None:
        """Rebuild the list (plugged first, marked ●) and show the current controller."""
        plugged = self.selection.plugged()
        names = [*plugged, *(n for n in self.selection.names() if n not in plugged)]
        self.combo.blockSignals(True)
        self.combo.clear()
        for name in names:
            self.combo.addItem(("● " if name in plugged else "") + name, name)
        index = self.combo.findData(self.selection.current)
        self.combo.setCurrentIndex(max(index, 0))
        self.combo.blockSignals(False)

    def _picked(self, index: int) -> None:
        name = self.combo.itemData(index)
        if name:
            self.selection.set_current(str(name), by_user=True)


__all__ = ["ControllerBar", "ControllerSelection"]
