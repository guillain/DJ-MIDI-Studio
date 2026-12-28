"""An unknown controller name asked again and again warns once (a port name polled every 2 s flooded the log)."""

import logging

import pytest

from djmidi import catalog
from djmidi.gui.main_window import _supported_software


def test_an_unknown_controller_warns_only_once(caplog):
    caplog.set_level(logging.DEBUG, logger="djmidi.catalog._registry")
    for _ in range(3):
        with pytest.raises(ValueError):
            catalog.get_definition("No Such Controller (7)")
    warnings = [r for r in caplog.records if r.levelno == logging.WARNING and "No Such Controller (7)" in r.getMessage()]
    assert len(warnings) == 1


def test_a_second_port_finds_its_controller_without_any_warning(caplog):
    name = catalog.all_controller_definitions()[0].name
    caplog.set_level(logging.WARNING, logger="djmidi.catalog._registry")
    assert _supported_software(f"{name} (2)") == tuple(catalog.get_definition(name).supported_software)
    assert _supported_software("Unplugged Thing (2)") == ()
    assert not [r for r in caplog.records if r.levelno == logging.WARNING]
