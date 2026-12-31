"""Light a control on every controller showing it: the real one (its own
output port, when plugged in) and the virtual ones (each open Controller
Emulator of the same model). The Studio's colour chips and the Designer's
swatches go through here, so a colour picked anywhere is seen everywhere.

The message sent is the feature's recorded LED output (`Feature.led`): a Note
On whose velocity is the value picked; nothing is sent for a control without
LED data, so no value is ever invented."""

from __future__ import annotations

import logging
from collections.abc import Callable, Iterable

from djmidi.atelier.features import Feature
from djmidi.controller_sync import ControllerSyncSet, resolve_output_port

log = logging.getLogger(__name__)

Sender = Callable[..., None]


class PadLighter:
    def __init__(
        self,
        views: Callable[[], Iterable[object]] = list,
        ports: Callable[[], list[str]] | None = None,
        sender: Sender | None = None,
    ) -> None:
        self._views = views
        self._ports = ports
        self._sender = sender

    def port_for(self, controller: str) -> str | None:
        """The controller's own output port when it's plugged in, else None."""
        from djmidi import midi_io

        try:
            ports = (self._ports or midi_io.list_output_ports)()
        except Exception:  # noqa: BLE001 - no MIDI backend
            return None
        return resolve_output_port(ControllerSyncSet(controller), ports)

    def light(self, feature: Feature, value: int, colour: str | None = None, send: Sender | None = None) -> bool:
        """Sends `value` to `feature`'s LED on the real controller and shows
        `colour` (None = unlit) on every virtual one. True when the real
        controller got it. `send`: a port already open to that controller
        (`midi_io.open_midi_output`), for a burst such as the sampler's running light."""
        for view in self._views():
            show = getattr(view, "show_light", None)
            if show is not None:
                show(feature, colour)
        if feature.led is None:
            return False
        if send is not None:
            try:
                send(event_type="Note On", channel_1_based=feature.led.channel, data1=feature.led.note, data2=value)
            except Exception:
                log.info("could not light %s", feature.id, exc_info=True)
                return False
            return True
        port = self.port_for(feature.controller)
        if not port:
            return False
        from djmidi import midi_io

        sender = self._sender or midi_io.send_midi_message
        try:
            sender(
                output_port_name=port,
                event_type="Note On",
                channel_1_based=feature.led.channel,
                data1=feature.led.note,
                data2=value,
            )
        except Exception:
            log.info("could not light %s on %s", feature.id, port, exc_info=True)
            return False
        return True

    def ring(self, controller: str, record, value: int) -> bool:
        """Lights LED `value` of a ring of LEDs (`led_data.RING_LED` record: a Control Change) on the real
        controller. True when it got it."""
        port = self.port_for(controller)
        if not port:
            return False
        from djmidi import midi_io

        sender = self._sender or midi_io.send_midi_message
        try:
            sender(
                output_port_name=port,
                event_type="Control Change",
                channel_1_based=record.channel,
                data1=record.note,
                data2=value,
            )
        except Exception:
            log.info("could not light ring %s on %s", record.feature_id, port, exc_info=True)
            return False
        return True


def no_ring(_controller: str, _record: object, _value: int) -> bool:
    """The default before MainWindow wires a PadLighter in (tests, docs)."""
    return False


def no_light(_feature: Feature, _value: int, _colour: str | None = None) -> bool:
    """The default before MainWindow wires a PadLighter in (tests, docs)."""
    return False
