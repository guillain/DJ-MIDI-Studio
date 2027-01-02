"""Mix Together: a Designer surface shared by every DJ, its moves played in every DJ software."""

from contextlib import contextmanager

from djmidi.atelier import surface as model
from djmidi.midi_io import MidiEvent
from djmidi.remote_mix import shared_surface


def _surface(name="Shared"):
    surface = model.Surface(name)
    pad = surface.add("pad", 0, 0)
    pad.set_function("normal", 1, model.Function("play"))
    surface.add("knob", 1, 0)
    return surface


def test_the_layout_travels_in_parts_and_the_last_share_wins():
    host, guest = shared_surface.SharedSurface(0), shared_surface.SharedSurface(1)
    big = model.Surface("Big")
    big.add_panel(8, 8, "Grid")
    for n in range(64):
        big.add("pad", n % 8, n // 8, panel="m1")
    messages = host.share(big)
    assert all(len(m["d"]) <= shared_surface.PART_BYTES for m in messages)
    for message in reversed(messages):  # out of order, and twice
        guest.receive(message)
    got = guest.receive(messages[0])
    assert got is None and guest.surface.name == "Big" and len(guest.surface.controls) == 64
    assert guest.owner == 0 and guest.id == host.id
    # the guest shares another one: newer, everyone takes it; the old layout is ignored after
    for message in guest.share(_surface("Mine")):
        found = host.receive(message)
    assert isinstance(found, model.Surface) and host.surface.name == "Mine" and host.owner == 1
    assert all(host.receive(m) is None for m in messages)
    assert host.receive({"k": "srf", "id": 3}) is None  # junk


def test_moves_are_played_once_and_buttons_release():
    host, guest = shared_surface.SharedSurface(0), shared_surface.SharedSurface(1)
    for message in host.share(_surface()):
        guest.receive(message)
    pad, knob = host.surface.controls
    sent = host.play(pad, 127)
    assert len(sent) == shared_surface.REPEATS
    move = guest.receive(sent[0])
    assert move.sender == 0 and move.midi() == ("Note On", pad.channel, pad.number, 127)
    assert guest.receive(sent[1]) is None  # the repeat
    assert guest.receive(host.play(pad, 0)[0]).midi()[0] == "Note Off"
    assert guest.receive(host.play(knob, 300)[0]).midi() == ("Control Change", knob.channel, knob.number, 127)
    assert host.receive(host.play(pad, 127)[0]) is None  # my own
    assert host.control_for("Note Off", pad.channel, pad.number) is pad


class _Session:
    def __init__(self):
        self.sent = []

    def send(self, message):
        self.sent.append(message)


def _panel(tmp_path, ports_seen):
    from djmidi.gui.remote_mix_surface import SharedSurfacePanel

    @contextmanager
    def opener(port):
        ports_seen.append(("open", port))
        yield lambda **message: ports_seen.append(message)

    model.save(_surface(), tmp_path)
    return SharedSurfacePanel(surfaces_dir=lambda: tmp_path, outputs=lambda: ["IAC Driver Bus 1"], opener=opener)


def test_the_panel_shares_plays_and_follows_the_others(tmp_path):
    seen, other = [], []
    host_session, guest_session = _Session(), _Session()
    host = _panel(tmp_path, seen)
    guest = _panel(tmp_path, other)
    assert not host.share_button.isEnabled()  # not connected yet
    host.attach(0, host_session.send)
    guest.attach(1, guest_session.send)
    assert host.port_combo.currentText() == "IAC Driver Bus 1"
    surface = host.share("Shared")
    assert surface is not None and host.canvas.playing and not host.board.isHidden()
    for message in host_session.sent:
        guest.receive(message)
    assert guest.shared.surface.name == "Shared" and "DJ 1" in guest.status_label.text()
    host_session.sent.clear()

    pad = host.canvas.surface.controls[0]
    host.canvas.played.emit(pad, 127)  # a click on the board
    assert seen[-1] == {"event_type": "Note On", "channel_1_based": pad.channel, "data1": pad.number, "data2": 127}
    for message in host_session.sent:
        guest.receive(message)
    assert other[-1]["event_type"] == "Note On" and guest.canvas.flashing is guest.shared.surface.controls[0]

    # my controller touches the knob: the others play it, my software already has it
    knob = guest.shared.surface.controls[1]
    count = len(other)
    event = MidiEvent("in", str(knob.channel), "Control Change", str(knob.number), "90", 0.0, "XP2")
    assert guest.feed_midi_event(event) and len(other) == count
    assert guest.canvas.values[id(knob)] == 90
    host.sync_checkbox.setChecked(False)  # the others' moves only light up here
    before = len(seen)
    for message in guest_session.sent:
        host.receive(message)
    assert len(seen) == before and host.canvas.values[id(host.canvas.surface.controls[1])] == 90
    line = host.dashboard_line(("DJ 2",))  # the Live Dashboard's view of it
    assert line.name == "Shared" and line.shared_by == "" and line.djs == ("DJ 2",) and line.active
    assert line.last_move.endswith("· 90 · DJ 2") and line.port == "IAC Driver Bus 1" and not line.plays_others
    assert guest.dashboard_line().shared_by == "DJ 1"
    echo = MidiEvent("in", str(knob.channel), "Control Change", str(knob.number), "1", 0.0, "IAC Driver Bus 1")
    guest.canvas.played.emit(knob, 5)  # opens the IAC port
    assert not guest.feed_midi_event(echo)  # our own message coming back through the bus

    host.detach()
    assert host.shared is None and host.board.isHidden() and host.dashboard_line() is None
    assert not host.feed_midi_event(event)


def test_the_canvas_plays_buttons_and_turns_knobs():
    from PySide6.QtCore import QPoint

    from djmidi.gui.surface_designer import SurfaceCanvas

    canvas = SurfaceCanvas()
    canvas.set_surface(_surface())
    canvas.set_playing(True)
    played = []
    canvas.played.connect(lambda control, value: played.append((control.kind, value)))
    pad, knob = canvas.surface.controls
    canvas._play_press(canvas.control_rect(pad).center().toPoint())
    canvas._play_release()
    centre = canvas.control_rect(knob).center().toPoint()
    canvas._play_press(centre)
    canvas._play_drag(centre - QPoint(0, 40))
    canvas._play_release()
    assert played == [("pad", 127), ("pad", 0), ("knob", 40)]
    assert not canvas.acceptDrops()


def test_the_hub_relays_the_shared_controller():
    import inspect

    from djmidi.remote_mix import probe

    source = inspect.getsource(probe.ProbeSession._handle)
    assert all(f'"{kind}"' in source for kind in shared_surface.KINDS)


def test_the_designer_and_mix_together_lead_to_each_other(tmp_path):
    from djmidi.gui import main_window as mw
    from djmidi.gui.remote_mix_surface import SharedSurfacePanel

    empty = SharedSurfacePanel(surfaces_dir=lambda: tmp_path, outputs=list)
    asked = []
    empty.designerRequested.connect(lambda: asked.append(True))
    assert not empty.designer_button.isHidden()  # no surface yet: the way to the Designer
    empty.designer_button.click()
    assert asked == [True]

    window = mw.MainWindow()
    designer = window.surface_designer
    surface = designer.new_surface()
    designer.play_together()
    assert window.left_tabs.currentIndex() == window._tab_indexes["mix"]
    panel = window._remote_mix_dialog.surface_panel
    assert panel.surface_combo.currentText() == surface.name
    assert surface.name in panel.status_label.text() and panel.designer_button.isHidden()
    panel.designer_button.click()
    assert window.left_tabs.currentIndex() == window._tab_indexes["designer"]


def test_the_sharer_s_own_look_travels_with_the_layout():
    from djmidi import looks

    red = looks.STARTS[4][1].with_colour("name", "Club red")
    host, guest = shared_surface.SharedSurface(0), shared_surface.SharedSurface(1)
    surface = _surface()
    surface.skin = "custom:club-red"
    for message in host.share(surface, red):
        guest.receive(message)
    assert guest.look == red.with_colour("file", "") and guest.surface.skin == "custom:club-red"
    for message in host.share(_surface("Plain")):  # no look of my own: none travels
        guest.receive(message)
    assert guest.look is None


def test_the_others_see_my_look_and_can_keep_it(tmp_path):
    from djmidi import looks, user_paths
    from djmidi.gui import machine

    saved = looks.save(user_paths.subfolder(looks.FOLDER), looks.STARTS[4][1].with_colour("name", "Club red"))
    machine.load_custom_looks()
    mine = _surface()
    mine.skin = saved.id
    host_session, guest_session = _Session(), _Session()
    host, guest = _panel(tmp_path, []), _panel(tmp_path, [])
    model.save(mine, tmp_path)  # after the panels' own sample
    host.attach(0, host_session.send)
    guest.attach(1, guest_session.send)
    host.share("Shared")
    assert host.keep_look_button.isHidden() and host.canvas.surface.skin == saved.id
    looks.delete(user_paths.subfolder(looks.FOLDER), saved)  # the other DJ doesn't have it
    machine.load_custom_looks()
    for message in host_session.sent:
        guest.receive(message)
    skin = guest.canvas.surface.skin
    assert skin.startswith(machine.GUEST) and "plate" in guest.canvas.palette_colours()
    assert guest.canvas.palette_colours()["ink"] == saved.key_text  # their colours, not Machines
    assert not guest.keep_look_button.isHidden() and "Club red" in guest.keep_look_button.text()
    assert skin not in [look.id for look in machine.faceplate_looks()]  # not offered as mine
    kept = guest.keep_look()
    assert kept.name == "Club red" and kept in machine.custom_looks() and guest.keep_look_button.isHidden()
    machine.set_custom_looks([])
