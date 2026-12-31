"""Real per-control geometry (position + shape + a semantic resting color)
for overlaying on top of a controller's actual reference photo
(``controllers/hardware/<vendor>/<Model>/``, see ``controller_image_view.py``) instead of the
abstract uniform-card schematic in ``layout_view.py``.

Coordinates are fractions (0..1) of the *full* reference image's width/height,
measured by eye against ``controllers/hardware/<vendor>/<Model>/reference.png`` at full resolution.

NOTE (v0.47.53..58): every controller now bundles a clean ``<slug>.png``
render *and* an annotated ``<slug>-midi.png`` (MIDI Message List callouts
printed over it), and every ``CONTROL_GEOMETRY`` block (plus
``layout_view._RIGHT_MIRROR_GEOMETRY`` for DDJ-XP2/XDJ-XZ) has been
re-measured against the clean render, one controller per PR: DDJ-XP2
(v0.47.54), XDJ-XZ (v0.47.55), DDJ-1000 (v0.47.57), DDJ-FLX10 / DDJ-REV1 /
Numark (v0.47.58). All ``catalog`` ``reference_image`` values name the clean
``<slug>.png``. The historical ``<file>.png`` filenames in the per-controller
notes below refer to what is now the ``-midi`` variant.
A uniform fixed-size schematic card, as used elsewhere in the app, can't
represent a giant jog wheel and a small button at their true relative scale
without overlapping neighbours once real spacing is honoured -- overlaying
directly on the real photo sidesteps that entirely, since the photo already
encodes correct proportions and spacing.

Part of the "DJ layout visual fidelity" chantier (CLAUDE.md / TODO.md /
issue #13), extended one verified batch at a time (see the project's rule
against building visual-polish features blind -- every entry here was
checked by cropping the region of the real image it claims to describe and
screenshotting the rendered overlay against it, not guessed from the PDF
callout numbers alone):

- XDJ-XZ's transport cluster: PLAY/PAUSE, CUE, SYNC, jog wheel, tempo fader.
- DDJ-XP2's pad cluster: the 16-pad grid, the 4 PAD MODE buttons, the
  SLIDE FX bank (EFFECT 1/2/3, FX LEVEL, TOUCH STRIP HOLD).
- DDJ-XP2's DECK/BROWSE/OTHER sections: LOOP (4 BEAT LOOP, 1/2X, 2X),
  QUANTIZE, BEAT SYNC, SILENT CUE, KEY -/+, the central Rotary Selector, the
  two LOAD buttons, and SHIFT -- this completes every DDJ-XP2 catalog
  section except MIDI-OUT (four output-only "Loaded (Deck N)" LEDs, not a
  user control; left for whenever an output-direction glyph exists, same
  status as the VU meter glyph on XDJ-XZ).
- XDJ-XZ's hot cue pad cluster: the 8-pad grid and the 4 PAD MODE buttons
  (HOT CUE, BEAT LOOP, SLIP LOOP, BEAT JUMP) that select what the grid does.
  XDJ-XZ's mixer strip (TRIM/EQ/faders) has no catalog entries at all --
  continuous controls are out of catalog scope entirely, see
  ``catalog/__init__.py`` -- so there is nothing discrete left to model
  there; a mixer overlay would have to be display-only, like Jog wheel/Tempo.
- XDJ-XZ's right tray (v0.47.88, issue #103): the right-tray mirror of the
  transport + hot cue pad-mode cluster above (PLAY/PAUSE, CUE, SHIFT, HOT
  CUE, BEAT LOOP, SLIP LOOP, BEAT JUMP, SYNC), plus display-only Jog wheel
  (R)/Tempo (R) markers -- this had been missing even though the pad grid's
  right side was already recorded back in v0.47.55; see the "Both
  controllers have a mirrored/repeated physical layout" note below for why
  it stayed left-tray-only until now.
- DDJ-REV1's transport + pad cluster: PLAY/PAUSE, CUE, AUTO LOOP, 1/2X, 2X,
  SYNC, and the 8-pad grid -- this covers every entry in
  ``catalog/ddj_rev1.py``. ``controllers/hardware/pioneer/DDJ-REV1/reference-midi.png`` was replaced
  with a proper flat top-down diagram cropped from the official MIDI Message
  List PDF (``controllers/hardware/pioneer/DDJ-REV1/ddj-rev1-midi-message-list-e1.pdf``) instead
  of the angled marketing photo it shipped with before -- the same
  fraction-based overlay technique used here isn't reliable against a
  perspective photo (a control further from the camera renders smaller and
  shifted in ways a flat x/y/w/h box can't correct for), so a flat diagram
  is a prerequisite for this controller's geometry, not just a nice-to-have.
- Numark Mixtrack Pro FX's transport + pad cluster: PLAY/PAUSE, CUE, SYNC,
  LOOP, and the 8-pad grid -- this covers every entry in
  ``catalog/numark_mixtrack_pro_fx.py``. Same fix as DDJ-REV1:
  ``controllers/hardware/numark/Mixtrack-Pro-FX/reference.png`` was an angled marketing
  photo, replaced with a flat top-down diagram cropped from page 3 of the
  bundled user guide (``controllers/hardware/numark/Mixtrack-Pro-FX/numark-mixtrack-pro-fx-user-guide-v1.2.pdf``,
  the "Top Panel" figure) at 300 DPI -- this PDF is a general user guide, not
  a MIDI message list, so unlike the Pioneer controllers there was no data
  table to cross-check the catalog's trigger values against (the catalog's
  own docstring already discloses this as a "conservative community
  profile"); only the geometry (control positions) came from this PDF.
  **Update (v0.47.89, issue #103):** the v0.47.58 rename above (this
  flat diagram becoming the "-midi" variant in favor of a newly-sourced
  "clean" photorealistic render) turned out to be a regression -- that
  low-res 624x390 photo couldn't be measured reliably (a tight crop of
  the shipped left "SYNC" entry didn't clearly land on the button). Every
  entry was re-measured from scratch against a freshly-cropped, higher-DPI
  version of this same PDF diagram, which is now back to being the "clean"
  primary render; the old photorealistic file and the "-midi" variant slot
  were both dropped (this controller now bundles a single image, "MIDI
  info" disabled, same as a Controller Setup attachment with no sibling).
  A right-deck (deck 2) `" (R)"` copy of every entry was added in the same
  pass -- Numark's two decks are two separate physical trays, same gap
  issue #103 flagged on DDJ-1000/DDJ-REV1/DDJ-FLX10.
- DDJ-1000's transport + pad cluster: PLAY/PAUSE, CUE, MASTER TEMPO, BEAT
  SYNC, KEY SYNC, KEY RESET, LOOP IN, LOOP OUT, 4 BEAT LOOP/EXIT, QUANTIZE,
  SLIP, SLIP REVERSE, and the 8-pad grid -- this covers every entry in
  ``catalog/ddj_1000.py`` (fixed to real MIDI values in
  ``v0.47.31-ddj-1000-catalog-fix``, see the ``pioneer-catalog-data-verification``
  project note). ``controllers/hardware/pioneer/DDJ-1000/reference-midi.png`` wasn't an angled photo
  like DDJ-REV1/Numark, but a low-DPI dump of the *entire* PDF page (title,
  device diagram, and the MIDI table below it) -- unusably imprecise for
  fraction-based measurement, with the actual device occupying a small
  fraction of the image. Replaced with a tight, 300 DPI crop of just the
  top-view device diagram from ``controllers/hardware/pioneer/DDJ-1000/ddj-1000-midi-message-list-e1.pdf``
  page 1 (the same PDF the catalog data fix used), which conveniently
  already carries the manufacturer's own Fig./UI-name callouts (D1-L, D2-L,
  ...). Each geometry entry's physical position was matched to its catalog
  name by cross-referencing this PDF's own MIDI assignment table (e.g.
  "D7-L ... BEAT SYNC ... NOTE 88" ties the button drawn at D7-L's position
  directly to the catalog's `BEAT SYNC` entry, Data1 88), not guessed from
  the drawing's layout alone.
- DDJ-FLX10's transport + pad cluster: PLAY/PAUSE, CUE, BEAT SYNC, TEMPO
  RESET, KEY SYNC, ACTIVE PART DRUMS/VOCAL/INST, CUE/LOOP CALL </>, LOOP IN,
  LOOP OUT, 4 BEAT/EXIT, MIX POINT SELECT </>, MIX POINT LINK, SLIP REVERSE,
  QUANTIZE, SLIP, 4 BEAT JUMP </>, SHIFT, and the 8-pad grid -- this covers
  every entry in ``catalog/ddj_flx10.py`` (fully re-transcribed to real MIDI
  values, see ``v0.47.32-ddj-flx10-catalog-fix``). Unlike DDJ-1000,
  ``controllers/hardware/pioneer/DDJ-FLX10/reference-midi.png`` was already a tight, flat, high-DPI
  crop of just the top-view device diagram -- no asset fix needed here,
  straight to measuring. Each geometry entry's physical position was tied to
  its catalog name the same way as DDJ-1000's, by cross-referencing this
  controller's own MIDI Message List PDF (``controllers/hardware/pioneer/DDJ-FLX10/ddj-flx10-midi-message-list-e1.pdf``)
  Fig./UI-name callouts against its MIDI assignment table.

Both controllers have a mirrored/repeated physical layout that the schematic
already collapses to one cell regardless of which copy is used:

- XDJ-XZ has two deck sides (left tray = deck 1, right tray = deck 2, each
  also switchable to deck 3/4 respectively -- see below). As of
  ``v0.47.88`` both the pad grid *and* the transport/pad-mode cluster
  (PLAY/PAUSE, CUE, SHIFT, HOT CUE, BEAT LOOP, SLIP LOOP, BEAT JUMP, SYNC)
  have both sides recorded (see "Right pad grid" below for the pad grid;
  the transport cluster's `" (R)"` entries live alongside the left copies
  in the XDJ-XZ block below), plus display-only Jog wheel (R)/Tempo (R)
  markers for the two continuous controls that already had a left-side
  entry. An earlier version of this comment claimed the rest of the mixer
  strip had no discrete catalog entries at all and so nothing was left to
  duplicate -- that was wrong; the transport cluster above is real,
  catalog-backed, and simply had no geometry recorded yet. What remains
  genuinely out of catalog scope (continuous controls with no discrete
  catalog entry at all, e.g. TRIM/EQ/channel fader) is unaffected by this
  and still has no geometry, on either side.
- DDJ-XP2 has two 4x4 pad grids, two SLIDE FX banks, and two LOOP/QUANTIZE/
  KEY clusters (one per side); only the pad grids have both sides recorded
  (see "Right pad grid" below) -- the SLIDE FX/LOOP/QUANTIZE/KEY clusters
  still only have their left copy recorded, same known limitation as before.
- A physical button shared by more than one logical trigger gets *one*
  geometry entry, labelled with every name it answers to, to avoid drawing
  identical markers stacked on top of each other:
  - DDJ-XP2's 4 PAD MODE buttons each emit a different NOTE on a single vs.
    a double click (PAD MODE 1 and PAD MODE 5 share one button, etc.).
  - DDJ-XP2 has only two physical LOAD buttons (left/right) for four
    logical "LOAD DECK 1/2/3/4" triggers, disambiguated by SHIFT the same
    way its pad channels are (see ``catalog/ddj_xp2.py``): left = decks
    1/3, right = decks 2/4.

Right pad grid (DDJ-XP2, XDJ-XZ, DDJ-1000, DDJ-FLX10, Numark Mixtrack Pro
FX): each of these controllers has a *second*, physically distinct pad grid
to the right of the one described above, which earlier revisions of this
module didn't record at all -- a live hit on that grid (deck 2 or 4 on
DDJ-XP2/DDJ-1000/DDJ-FLX10; deck 2 on XDJ-XZ/Numark) would fall back to
flashing the *left* grid's same-numbered marker instead of its own (or
nothing), which is what the maintainer reported for DDJ-XP2/XDJ-XZ (issue:
"pad rows are inverted" + "the right pad grid is absent and its hits land
on the left grid", confirmed on real DDJ-XP2 and XDJ-XZ hardware over the
Live Monitor tab) and what a later proactive audit found repeated across
every other controller with geometry (issue #103). The right grid's own
entries are recorded here under a name suffixed " (R)" (e.g. "Pad 3 (R)"),
measured the same way as everything else -- cropping the real photo and
reading off pixel bounds -- and ``resolve_geometry_label`` picks between
the plain and " (R)" labels by looking at which deck the live hit's raw
name carries (see ``_RIGHT_GRID_DECKS`` below). DDJ-XP2's left/right split
(decks 1/3 = left, 2/4 = right) is confirmed by both the official MIDI
Message List's LOAD button table and a real hardware press over Live
Monitor (deck 1 -> left grid, deck 2 -> right grid); XDJ-XZ's deck 1/2
split is likewise confirmed on real hardware, but its deck 3/4 assignment
to left/right is inferred by symmetry with DDJ-XP2, not independently
hardware-tested. DDJ-1000/DDJ-FLX10/Numark's left/right splits all come
from each controller's own channel-per-deck catalog convention (deck N maps
directly to a fixed MIDI channel per ``_DECK_CHANNELS``/``_PAD_CHANNELS``),
not hardware-tested independently of that convention either.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

from djmidi import catalog
from djmidi.gui.layout import _PAD_NUM_RE, _base_name

Shape = Literal["rect", "circle"]


@dataclass(frozen=True)
class ControlGeometry:
    """A control's bounding box, as fractions of the reference image's full
    width/height, plus a semantic resting color for the overlay."""

    x: float
    y: float
    w: float
    h: float
    shape: Shape
    color: str


# controller -> a free-form label (shown as the marker's tooltip; a
# display-only label like "Jog wheel"/"Tempo" is used for a continuous
# control with no catalog entry) -> geometry.
# v0.48.46: every reference image was normalized by
# scripts/process_controller_images.py (transparent background, margin
# cropped, 2000 px wide) and the fractions below were remapped from each
# crop box (x' = (x*W - left) / crop_w, w' = w*W / crop_w; the uniform resize
# leaves fractions unchanged), then checked on screen. Pixel sizes quoted in
# the per-controller comments refer to the images as originally measured.
CONTROL_GEOMETRY: dict[str, dict[str, ControlGeometry]] = {
    "XDJ-XZ": {
        # Re-measured against the clean render controllers/hardware/pioneer/XDJ-XZ/reference.png
        # (3024x1623) in v0.47.55 -- the earlier fractions were for the
        # callout-annotated xdj-xz-midi.png, a different crop/aspect. Left
        # tray = deck 1 (also deck 3).
        # Green: play state, matching the PLAY/PAUSE LED's real color.
        "PLAY/PAUSE": ControlGeometry(0.0269, 0.8900, 0.0400, 0.0747, "circle", "#3ea86b"),
        # Amber: matches the CUE LED's real color.
        "CUE": ControlGeometry(0.0269, 0.7924, 0.0400, 0.0747, "circle", "#e0954a"),
        # Blue: the conventional DJ-gear "sync" accent color. The white SYNC
        # ring in the BEAT SYNC pair beside the jog wheel.
        "SYNC": ControlGeometry(0.3030, 0.4742, 0.0117, 0.0217, "circle", "#4a90d9"),
        # Display-only (continuous, not a discrete catalog trigger): the
        # jog wheel and the tempo fader still deserve a place in the overlay.
        "Jog wheel": ControlGeometry(0.0509, 0.3060, 0.2448, 0.4573, "circle", "#586b82"),
        "Tempo": ControlGeometry(0.3005, 0.6899, 0.0265, 0.2683, "rect", "#6fa8c9"),
        # The two round buttons left of the centre screen, one for the whole unit (captured 2026-12-19),
        # measured on reference.png (2000x1073): TIME MODE/AUTO CUE above, DECK QUANTIZE (red lamp) below.
        "TIME MODE/AUTO CUE": ControlGeometry(0.3695, 0.2205, 0.0090, 0.0168, "circle", "#5f6b7a"),
        "DECK QUANTIZE": ControlGeometry(0.3693, 0.2572, 0.0090, 0.0168, "circle", "#c0392b"),
        # Muted neutral: a modifier key, not a function. The small [SHIFT]
        # button below DIRECTION on the left tray -- added in v0.47.68 so the
        # Controller Emulator's SHIFT-held state has a marker to click here
        # (catalog entry NOTE 63 already existed).
        "SHIFT": ControlGeometry(0.0185, 0.6218, 0.0260, 0.0340, "rect", "#5f6b7a"),
        # Gray-blue: matches DDJ-XP2's PAD MODE utility accent -- these
        # select what the 8-pad grid below does.
        "HOT CUE": ControlGeometry(0.1044, 0.7920, 0.0298, 0.0137, "rect", "#7a8aa0"),
        "BEAT LOOP": ControlGeometry(0.1406, 0.7920, 0.0295, 0.0137, "rect", "#7a8aa0"),
        "SLIP LOOP": ControlGeometry(0.1767, 0.7920, 0.0295, 0.0137, "rect", "#7a8aa0"),
        "BEAT JUMP": ControlGeometry(0.2127, 0.7920, 0.0298, 0.0137, "rect", "#7a8aa0"),
        # Salmon-pink: matches DDJ-XP2's pad grid accent -- same physical
        # role. Re-measured in the issue-#118 pass ("layout" session), twice:
        # the first pass (w 0.060->0.046, h 0.068->0.055) only fixed pad
        # *size*, not *pitch* -- it kept the old 0.057 column spacing, which
        # was itself wrong (real pads sit much closer together, pitch
        # ~0.037), so the boxes still didn't hug the real pads and the
        # maintainer reported it "tjs ko" against Controller Images. Verified
        # this time with a tight, gridlined crop of all 8 pads at once (not
        # a single-pad crop, which had been the source of the pitch error --
        # too little context to catch that the gap between pads is much
        # smaller than a pad's own width). cols x = 0.101/0.141/0.177/0.213
        # (w 0.032, pitch ~0.037), rows y = 0.830/0.898 (h 0.053).
        "Pad 1": ControlGeometry(0.1010, 0.8299, 0.0320, 0.0530, "rect", "#e0708f"),
        "Pad 2": ControlGeometry(0.1410, 0.8299, 0.0320, 0.0530, "rect", "#e0708f"),
        "Pad 3": ControlGeometry(0.1770, 0.8299, 0.0320, 0.0530, "rect", "#e0708f"),
        "Pad 4": ControlGeometry(0.2130, 0.8299, 0.0320, 0.0530, "rect", "#e0708f"),
        "Pad 5": ControlGeometry(0.1010, 0.8979, 0.0320, 0.0530, "rect", "#e0708f"),
        "Pad 6": ControlGeometry(0.1410, 0.8979, 0.0320, 0.0530, "rect", "#e0708f"),
        "Pad 7": ControlGeometry(0.1770, 0.8979, 0.0320, 0.0530, "rect", "#e0708f"),
        "Pad 8": ControlGeometry(0.2130, 0.8979, 0.0320, 0.0530, "rect", "#e0708f"),
        # The second, physically distinct pad grid on the right tray (deck
        # 2, or deck 4 by symmetry) -- see "Right pad grid" in the module
        # docstring. Same row Y's/size as the left grid; cols x =
        # 0.759/0.796/0.833/0.869 (same ~0.037 pitch, independently measured
        # against the real photo, not mirrored from the left columns).
        "Pad 1 (R)": ControlGeometry(0.7590, 0.8299, 0.0320, 0.0530, "rect", "#e0708f"),
        "Pad 2 (R)": ControlGeometry(0.7960, 0.8299, 0.0320, 0.0530, "rect", "#e0708f"),
        "Pad 3 (R)": ControlGeometry(0.8330, 0.8299, 0.0320, 0.0530, "rect", "#e0708f"),
        "Pad 4 (R)": ControlGeometry(0.8690, 0.8299, 0.0320, 0.0530, "rect", "#e0708f"),
        "Pad 5 (R)": ControlGeometry(0.7590, 0.8979, 0.0320, 0.0530, "rect", "#e0708f"),
        "Pad 6 (R)": ControlGeometry(0.7960, 0.8979, 0.0320, 0.0530, "rect", "#e0708f"),
        "Pad 7 (R)": ControlGeometry(0.8330, 0.8979, 0.0320, 0.0530, "rect", "#e0708f"),
        "Pad 8 (R)": ControlGeometry(0.8690, 0.8979, 0.0320, 0.0530, "rect", "#e0708f"),
        # Right tray transport + pad-mode cluster -- issue #103. The module
        # docstring above used to claim "the rest of the mixer strip has no
        # discrete catalog entries at all... so there is nothing left to
        # duplicate" for XDJ-XZ; that was wrong. The right tray has its own
        # physical CUE/PLAY-PAUSE/SHIFT/HOT CUE/BEAT LOOP/SLIP LOOP/BEAT
        # JUMP cluster (confirmed against the reference photo, not assumed
        # from symmetry) that simply had no geometry recorded, on top of
        # the pad grid above which already did. Plus display-only Jog wheel
        # and Tempo (continuous, no catalog entry, same as their left
        # counterparts). Each independently measured and crop-verified
        # against controllers/hardware/pioneer/XDJ-XZ/reference.png, same discipline as
        # DDJ-1000/DDJ-REV1/DDJ-FLX10's right-deck work. Live-hit flash
        # resolution stays left-tray-only for these (reachable via the
        # static overlay only): unlike the pad grid, whose names carry a
        # "Deck N" prefix that resolve_geometry_label already keys off,
        # XDJ-XZ's other DECK entries (PLAY/PAUSE, CUE, SYNC, SHIFT, HOT
        # CUE, ...) carry no deck info in their name at all -- same
        # limitation as DDJ-1000/DDJ-REV1/DDJ-FLX10's non-pad entries.
        "PLAY/PAUSE (R)": ControlGeometry(0.6801, 0.8897, 0.0403, 0.0747, "circle", "#3ea86b"),
        "CUE (R)": ControlGeometry(0.6801, 0.7922, 0.0403, 0.0747, "circle", "#e0954a"),
        "SYNC (R)": ControlGeometry(0.9561, 0.4742, 0.0117, 0.0217, "circle", "#4a90d9"),
        "Jog wheel (R)": ControlGeometry(0.7043, 0.3060, 0.2448, 0.4573, "circle", "#586b82"),
        "Tempo (R)": ControlGeometry(0.9538, 0.6899, 0.0261, 0.2683, "rect", "#6fa8c9"),
        "SHIFT (R)": ControlGeometry(0.6725, 0.6218, 0.0260, 0.0340, "rect", "#5f6b7a"),
        # x re-measured -- the previous fractions drifted further off the
        # real button the further right they went (a ~0.066 gap by BEAT
        # JUMP), not just imprecise like the left side's minor rounding.
        "HOT CUE (R)": ControlGeometry(0.7575, 0.7920, 0.0292, 0.0137, "rect", "#7a8aa0"),
        "BEAT LOOP (R)": ControlGeometry(0.7937, 0.7920, 0.0297, 0.0137, "rect", "#7a8aa0"),
        "SLIP LOOP (R)": ControlGeometry(0.8300, 0.7920, 0.0295, 0.0137, "rect", "#7a8aa0"),
        "BEAT JUMP (R)": ControlGeometry(0.8662, 0.7920, 0.0295, 0.0137, "rect", "#7a8aa0"),
        # v0.50.21: PLAY/PAUSE, CUE, SYNC, jogs, Tempo and PAD MODE re-measured the same way (the
        # old boxes overlapped TEMPO RESET, BEAT SYNC MASTER and their neighbours).
        # v0.50.20 (2026-12-18): the rest of the deck buttons, the mixer, Beat FX, Sound Color FX and
        # master, each measured on gridded crops of reference.png (fractions of the full image).
        # Mixer columns run 3-1-2-4: deck 1 = channel 1 (2nd column), deck 2 = channel 2 (3rd).
        # Long-press variants and the two selectors' positions share a physical control: no marker.
        "LOOP IN": ControlGeometry(0.0214, 0.2557, 0.0216, 0.0404, "circle", "#e0954a"),
        "LOOP IN (R)": ControlGeometry(0.6746, 0.2557, 0.0216, 0.0404, "circle", "#e0954a"),
        "LOOP OUT": ControlGeometry(0.0502, 0.2557, 0.0216, 0.0404, "circle", "#e0954a"),
        "LOOP OUT (R)": ControlGeometry(0.7034, 0.2557, 0.0216, 0.0404, "circle", "#e0954a"),
        "RELOOP/EXIT": ControlGeometry(0.0876, 0.2613, 0.0156, 0.0291, "circle", "#7a8aa0"),
        "RELOOP/EXIT (R)": ControlGeometry(0.7410, 0.2613, 0.0156, 0.0291, "circle", "#7a8aa0"),
        "CUE/LOOP CALL PREV": ControlGeometry(0.1996, 0.2658, 0.0108, 0.0202, "circle", "#7a8aa0"),
        "CUE/LOOP CALL PREV (R)": ControlGeometry(0.8530, 0.2658, 0.0108, 0.0202, "circle", "#7a8aa0"),
        "CUE/LOOP CALL NEXT": ControlGeometry(0.2234, 0.2658, 0.0108, 0.0202, "circle", "#7a8aa0"),
        "CUE/LOOP CALL NEXT (R)": ControlGeometry(0.8768, 0.2658, 0.0108, 0.0202, "circle", "#7a8aa0"),
        "CUE/LOOP DELETE": ControlGeometry(0.2482, 0.2624, 0.0144, 0.0269, "circle", "#7a8aa0"),
        "CUE/LOOP DELETE (R)": ControlGeometry(0.9012, 0.2624, 0.0144, 0.0269, "circle", "#7a8aa0"),
        "CUE/LOOP MEMORY": ControlGeometry(0.2728, 0.2658, 0.0108, 0.0202, "circle", "#7a8aa0"),
        "CUE/LOOP MEMORY (R)": ControlGeometry(0.9258, 0.2658, 0.0108, 0.0202, "circle", "#7a8aa0"),
        "4 BEAT": ControlGeometry(0.0259, 0.3274, 0.0125, 0.0233, "circle", "#7a8aa0"),
        "4 BEAT (R)": ControlGeometry(0.6792, 0.3274, 0.0125, 0.0233, "circle", "#7a8aa0"),
        "SLIP": ControlGeometry(0.0244, 0.3880, 0.0156, 0.0291, "circle", "#7a8aa0"),
        "SLIP (R)": ControlGeometry(0.6776, 0.3880, 0.0156, 0.0291, "circle", "#7a8aa0"),
        "JOG MODE": ControlGeometry(0.3050, 0.3240, 0.0256, 0.0314, "rect", "#7a8aa0"),
        "JOG MODE (R)": ControlGeometry(0.9578, 0.3240, 0.0256, 0.0314, "rect", "#7a8aa0"),
        "REVERSE": ControlGeometry(0.0246, 0.4834, 0.0158, 0.0164, "rect", "#d9534f"),
        "REVERSE (R)": ControlGeometry(0.6774, 0.4834, 0.0158, 0.0164, "rect", "#d9534f"),
        "TRACK SEARCH REV": ControlGeometry(0.0314, 0.6904, 0.0120, 0.0224, "circle", "#7a8aa0"),
        "TRACK SEARCH REV (R)": ControlGeometry(0.6848, 0.6904, 0.0120, 0.0224, "circle", "#7a8aa0"),
        "TRACK SEARCH FWD": ControlGeometry(0.0498, 0.6904, 0.0120, 0.0224, "circle", "#7a8aa0"),
        "TRACK SEARCH FWD (R)": ControlGeometry(0.7032, 0.6904, 0.0120, 0.0224, "circle", "#7a8aa0"),
        "SEARCH REV": ControlGeometry(0.0314, 0.7408, 0.0120, 0.0224, "circle", "#7a8aa0"),
        "SEARCH REV (R)": ControlGeometry(0.6848, 0.7408, 0.0120, 0.0224, "circle", "#7a8aa0"),
        "SEARCH FWD": ControlGeometry(0.0498, 0.7408, 0.0120, 0.0224, "circle", "#7a8aa0"),
        "SEARCH FWD (R)": ControlGeometry(0.7032, 0.7408, 0.0120, 0.0224, "circle", "#7a8aa0"),
        "MASTER": ControlGeometry(0.3210, 0.4742, 0.0117, 0.0217, "circle", "#e0954a"),
        "MASTER (R)": ControlGeometry(0.9743, 0.4742, 0.0117, 0.0217, "circle", "#e0954a"),
        "TEMPO RANGE": ControlGeometry(0.3094, 0.6007, 0.0092, 0.0171, "circle", "#7a8aa0"),
        "TEMPO RANGE (R)": ControlGeometry(0.9628, 0.6007, 0.0092, 0.0171, "circle", "#7a8aa0"),
        "MASTER TEMPO": ControlGeometry(0.3094, 0.6481, 0.0092, 0.0171, "circle", "#7a8aa0"),
        "MASTER TEMPO (R)": ControlGeometry(0.9628, 0.6481, 0.0092, 0.0171, "circle", "#7a8aa0"),
        "TEMPO RESET": ControlGeometry(0.2688, 0.8119, 0.0126, 0.0233, "circle", "#7a8aa0"),
        "TEMPO RESET (R)": ControlGeometry(0.9222, 0.8119, 0.0126, 0.0233, "circle", "#7a8aa0"),
        "LOAD": ControlGeometry(0.6049, 0.2479, 0.0175, 0.0198, "rect", "#7a8aa0"),
        "LOAD (R)": ControlGeometry(0.6310, 0.2479, 0.0175, 0.0198, "rect", "#7a8aa0"),
        "TRIM · Deck 1": ControlGeometry(0.4679, 0.3175, 0.0157, 0.0292, "circle", "#8a8f99"),
        "TRIM · Deck 2": ControlGeometry(0.5165, 0.3175, 0.0157, 0.0292, "circle", "#8a8f99"),
        "EQ HIGH · Deck 1": ControlGeometry(0.4669, 0.3772, 0.0177, 0.0330, "circle", "#8a8f99"),
        "EQ HIGH · Deck 2": ControlGeometry(0.5155, 0.3772, 0.0177, 0.0330, "circle", "#8a8f99"),
        "EQ MID · Deck 1": ControlGeometry(0.4669, 0.4381, 0.0177, 0.0330, "circle", "#8a8f99"),
        "EQ MID · Deck 2": ControlGeometry(0.5155, 0.4381, 0.0177, 0.0330, "circle", "#8a8f99"),
        "EQ LOW · Deck 1": ControlGeometry(0.4669, 0.4997, 0.0177, 0.0330, "circle", "#8a8f99"),
        "EQ LOW · Deck 2": ControlGeometry(0.5155, 0.4997, 0.0177, 0.0330, "circle", "#8a8f99"),
        "COLOR · Deck 1": ControlGeometry(0.4641, 0.5644, 0.0231, 0.0432, "circle", "#8a8f99"),
        "COLOR · Deck 2": ControlGeometry(0.5127, 0.5644, 0.0231, 0.0432, "circle", "#8a8f99"),
        "CH CUE (Headphone) · Deck 1": ControlGeometry(0.4646, 0.6318, 0.0221, 0.0178, "rect", "#e0954a"),
        "CH CUE (Headphone) · Deck 2": ControlGeometry(0.5133, 0.6318, 0.0221, 0.0178, "rect", "#e0954a"),
        "CH FADER · Deck 1": ControlGeometry(0.4643, 0.6965, 0.0225, 0.1067, "rect", "#6fa8c9"),
        "CH FADER · Deck 2": ControlGeometry(0.5130, 0.6965, 0.0225, 0.1067, "rect", "#6fa8c9"),
        "CROSSFADER ASSIGN · Deck 1": ControlGeometry(0.4616, 0.8451, 0.0283, 0.0311, "rect", "#7a8aa0"),
        "CROSSFADER ASSIGN · Deck 2": ControlGeometry(0.5102, 0.8451, 0.0283, 0.0311, "rect", "#7a8aa0"),
        "CROSSFADER": ControlGeometry(0.4693, 0.9125, 0.0620, 0.0525, "rect", "#6fa8c9"),
        "MASTER LEVEL": ControlGeometry(0.6889, 0.1073, 0.0133, 0.0249, "circle", "#8a8f99"),
        "MASTER CUE (Headphone)": ControlGeometry(0.6840, 0.1832, 0.0237, 0.0192, "rect", "#e0954a"),
        "MASTER EQ LOW": ControlGeometry(0.7205, 0.1683, 0.0181, 0.0338, "circle", "#8a8f99"),
        "MASTER EQ MID": ControlGeometry(0.7545, 0.1683, 0.0181, 0.0338, "circle", "#8a8f99"),
        "MASTER EQ HI": ControlGeometry(0.7885, 0.1683, 0.0181, 0.0338, "circle", "#8a8f99"),
        "BOOTH MONITOR LEVEL": ControlGeometry(0.8296, 0.1770, 0.0155, 0.0289, "circle", "#8a8f99"),
        "HEADPHONES MIXING": ControlGeometry(0.3640, 0.7539, 0.0175, 0.0325, "circle", "#8a8f99"),
        "HEADPHONES LEVEL": ControlGeometry(0.3640, 0.8276, 0.0175, 0.0325, "circle", "#8a8f99"),
        "Sound Color FX: SPACE": ControlGeometry(0.3472, 0.5577, 0.0129, 0.0177, "rect", "#7a8aa0"),
        "Sound Color FX: DUB ECHO": ControlGeometry(0.3666, 0.5577, 0.0129, 0.0177, "rect", "#7a8aa0"),
        "Sound Color FX: SWEEP": ControlGeometry(0.3860, 0.5577, 0.0129, 0.0177, "rect", "#7a8aa0"),
        "Sound Color FX: NOISE": ControlGeometry(0.3472, 0.5997, 0.0129, 0.0177, "rect", "#7a8aa0"),
        "Sound Color FX: CRUSH": ControlGeometry(0.3666, 0.5997, 0.0129, 0.0177, "rect", "#7a8aa0"),
        "Sound Color FX: FILTER": ControlGeometry(0.3860, 0.5997, 0.0129, 0.0177, "rect", "#7a8aa0"),
        "PARAMETER": ControlGeometry(0.3640, 0.6551, 0.0175, 0.0325, "circle", "#8a8f99"),
        "BEAT LEFT": ControlGeometry(0.6030, 0.4773, 0.0155, 0.0168, "rect", "#7a8aa0"),
        "BEAT RIGHT": ControlGeometry(0.6358, 0.4773, 0.0155, 0.0168, "rect", "#7a8aa0"),
        "AUTO/TAP": ControlGeometry(0.6030, 0.5238, 0.0090, 0.0168, "circle", "#7a8aa0"),
        "TAP": ControlGeometry(0.6177, 0.5080, 0.0190, 0.0354, "circle", "#3ea86b"),
        "FX QUANTIZE": ControlGeometry(0.6423, 0.5238, 0.0090, 0.0168, "circle", "#7a8aa0"),
        "FREQUENCY LOW": ControlGeometry(0.6015, 0.5782, 0.0130, 0.0179, "rect", "#4a90d9"),
        "FREQUENCY MID": ControlGeometry(0.6207, 0.5782, 0.0130, 0.0179, "rect", "#4a90d9"),
        "FREQUENCY HI": ControlGeometry(0.6400, 0.5782, 0.0130, 0.0179, "rect", "#4a90d9"),
        "LEVEL DEPTH": ControlGeometry(0.6182, 0.8256, 0.0180, 0.0335, "circle", "#8a8f99"),
        # v0.50.23: the Beat FX selectors (one marker per knob, every position on it) and ON/OFF.
        "EFFECT SELECT": ControlGeometry(0.6190, 0.6241, 0.0163, 0.0304, "circle", "#8a8f99"),
        "CH SELECT": ControlGeometry(0.6190, 0.6884, 0.0163, 0.0304, "circle", "#8a8f99"),
        "BEAT EFFECT ON/OFF": ControlGeometry(0.6145, 0.9036, 0.0250, 0.0466, "circle", "#4a90d9"),
        # VINYL SPEED ADJUST and the X-PAD (continuous_controls), measured on the photo
        "VINYL SPEED ADJUST": ControlGeometry(0.3063, 0.2564, 0.0213, 0.0396, "circle", "#8a8f99"),
        "VINYL SPEED ADJUST (R)": ControlGeometry(0.9587, 0.2564, 0.0213, 0.0396, "circle", "#8a8f99"),
        "X-PAD": ControlGeometry(0.6000, 0.3881, 0.0550, 0.0688, "rect", "#6fa8c9"),
        # MIC EQ, AUX TRIM and the ROTARY SELECTOR (continuous_controls), measured on the photo
        "MIC 1 EQ LOW": ControlGeometry(0.1880, 0.0997, 0.0190, 0.0354, "circle", "#8a8f99"),
        "MIC 1 EQ MID": ControlGeometry(0.2205, 0.0997, 0.0190, 0.0354, "circle", "#8a8f99"),
        "MIC 1 EQ HI": ControlGeometry(0.2530, 0.0997, 0.0190, 0.0354, "circle", "#8a8f99"),
        "MIC 2 EQ LOW": ControlGeometry(0.1880, 0.1733, 0.0190, 0.0354, "circle", "#8a8f99"),
        "MIC 2 EQ MID": ControlGeometry(0.2205, 0.1733, 0.0190, 0.0354, "circle", "#8a8f99"),
        "MIC 2 EQ HI": ControlGeometry(0.2530, 0.1733, 0.0190, 0.0354, "circle", "#8a8f99"),
        "AUX TRIM": ControlGeometry(0.3615, 0.4623, 0.0220, 0.0410, "circle", "#8a8f99"),
        "ROTARY SELECTOR (rotate)": ControlGeometry(0.6100, 0.1174, 0.0260, 0.0485, "circle", "#8a8f99"),
    },
    "DDJ-REV1": {
        # Re-measured against the clean render controllers/hardware/pioneer/DDJ-REV1/reference.png
        # (1792x1316) in v0.47.58 -- the earlier fractions were for the
        # callout-annotated ddj-rev1-midi.png, a different crop/aspect. Deck 1
        # (left jog, top-left LOOP/SYNC cluster, centre-left pad bank).
        # Display-only continuous control (see the note above): the (large,
        # battle-style) left jog platter. Blue-grey, matching the other
        # controllers' "Jog wheel". Turned by ControllerLayoutView.spin_jog
        # from live relative jog MIDI (v0.47.66, gui/jog.py) -- decorative,
        # no catalog entry.
        "Jog wheel": ControlGeometry(0.0240, 0.2726, 0.3060, 0.6175, "circle", "#586b82"),
        # Green: matches PLAY/PAUSE's accent color on the other controllers.
        # x re-measured (issue #118, "layout" session): both PLAY/PAUSE and
        # CUE below sat far to the left of the real buttons -- close to the
        # AUTO LOOP/2X cluster's x instead of where PLAY/PAUSE and CUE
        # actually are, in front of the jog wheel's lower-right edge.
        "PLAY/PAUSE": ControlGeometry(0.2815, 0.8525, 0.0455, 0.0936, "circle", "#3ea86b"),
        # Amber: matches CUE's accent color on the other controllers.
        "CUE": ControlGeometry(0.2310, 0.9125, 0.0285, 0.0264, "rect", "#e0954a"),
        # Gray-blue: utility accent, matches PAD MODE-style buttons
        # elsewhere. Height re-measured (issue #118, "layout" session): all
        # four of these ran roughly double the real button's height,
        # reaching down into the "RELOOP/EXIT"/"IN"/"OUT"/"OFF" labels below.
        "AUTO LOOP": ControlGeometry(0.1060, 0.1923, 0.0290, 0.0254, "rect", "#7a8aa0"),
        "1/2X": ControlGeometry(0.1550, 0.1913, 0.0150, 0.0285, "rect", "#7a8aa0"),
        "2X": ControlGeometry(0.1825, 0.1913, 0.0150, 0.0285, "rect", "#7a8aa0"),
        # Blue: matches SYNC's accent color on the other controllers.
        "SYNC": ControlGeometry(0.2180, 0.1923, 0.0290, 0.0254, "rect", "#4a90d9"),
        # Salmon-pink: matches the pad grid accent used on the other
        # controllers. Re-measured in the issue-#118 ("layout") pass: height
        # ran noticeably taller than the real pad (0.048 vs 0.031), reaching
        # past its bottom edge, and row 2 sat a further 0.022 too low on top
        # of that. cols x = 0.360/0.400/0.440/0.481 (w 0.039), rows y =
        # 0.470/0.510 (h 0.031).
        "Pad 1": ControlGeometry(0.3455, 0.4405, 0.0335, 0.0682, "rect", "#e0708f"),
        "Pad 2": ControlGeometry(0.3830, 0.4405, 0.0335, 0.0682, "rect", "#e0708f"),
        "Pad 3": ControlGeometry(0.4200, 0.4405, 0.0335, 0.0682, "rect", "#e0708f"),
        "Pad 4": ControlGeometry(0.4575, 0.4405, 0.0335, 0.0682, "rect", "#e0708f"),
        "Pad 5": ControlGeometry(0.3455, 0.5158, 0.0335, 0.0682, "rect", "#e0708f"),
        "Pad 6": ControlGeometry(0.3830, 0.5158, 0.0335, 0.0682, "rect", "#e0708f"),
        "Pad 7": ControlGeometry(0.4200, 0.5158, 0.0335, 0.0682, "rect", "#e0708f"),
        "Pad 8": ControlGeometry(0.4575, 0.5158, 0.0335, 0.0682, "rect", "#e0708f"),
        # Right deck (deck 2/4) -- issue #103, same treatment as DDJ-1000
        # (v0.47.83): every entry above only ever had its left-deck (deck
        # 1/3) copy recorded. Every entry below was independently measured
        # and crop-verified against controllers/hardware/pioneer/DDJ-REV1/reference.png, not
        # mirrored around a single axis -- same lesson as DDJ-1000's
        # right-deck PR: an axis that fits one control doesn't reliably fit
        # the rest. The pad grid's right-deck copy (the 8-pad grid showing
        # HOT CUE/AUTO LOOP/TRACKING/SAMPLER mode labels, a different pad
        # mode than the left deck's BEAT JUMP/ROLL/TRANS/SCRATCH BANK, but
        # the same physical 8-pad grid) was a known-remaining gap (issue
        # #103) -- filled in the issue-#118 ("layout") pass, the same one
        # that fixed the left grid's oversized height above. Measured off
        # the SAMPLER/jog-wheel boundary (the one edge that cropped
        # unambiguously against the platter) and walked left in the same
        # 0.040 pitch confirmed on the left grid, since a direct per-pad
        # crop kept landing on a pad boundary rather than a pad center, same
        # difficulty the original attempt ran into. cols x =
        # 0.502/0.542/0.582/0.622 (w 0.039), rows y = 0.470/0.510 (h 0.031,
        # same rows as the left grid -- both banks sit at the same height).
        # Live-hit flash resolution stays left-deck-only for these, same
        # reason as DDJ-1000: resolve_geometry_label only keys off deck
        # number for pad-numbered hits, and DDJ-REV1's non-pad ControlInfo
        # names carry no "Deck N" prefix to resolve a deck from.
        "Pad 1 (R)": ControlGeometry(0.5090, 0.4405, 0.0335, 0.0682, "rect", "#e0708f"),
        "Pad 2 (R)": ControlGeometry(0.5460, 0.4405, 0.0335, 0.0682, "rect", "#e0708f"),
        "Pad 3 (R)": ControlGeometry(0.5835, 0.4405, 0.0335, 0.0682, "rect", "#e0708f"),
        "Pad 4 (R)": ControlGeometry(0.6205, 0.4405, 0.0335, 0.0682, "rect", "#e0708f"),
        "Pad 5 (R)": ControlGeometry(0.5090, 0.5158, 0.0335, 0.0682, "rect", "#e0708f"),
        "Pad 6 (R)": ControlGeometry(0.5460, 0.5158, 0.0335, 0.0682, "rect", "#e0708f"),
        "Pad 7 (R)": ControlGeometry(0.5835, 0.5158, 0.0335, 0.0682, "rect", "#e0708f"),
        "Pad 8 (R)": ControlGeometry(0.6205, 0.5158, 0.0335, 0.0682, "rect", "#e0708f"),
        "Jog wheel (R)": ControlGeometry(0.6700, 0.2726, 0.3065, 0.6175, "circle", "#586b82"),
        # Re-measured with the left copies above in the issue-#118 pass --
        # same over-tall AUTO LOOP/1-2X/2X/SYNC bug, plus SYNC (R) itself
        # had drifted 0.042 left of the real button (nearly on top of where
        # 2X (R) actually is).
        "PLAY/PAUSE (R)": ControlGeometry(0.9290, 0.8525, 0.0455, 0.0936, "circle", "#3ea86b"),
        "CUE (R)": ControlGeometry(0.8785, 0.9125, 0.0285, 0.0264, "rect", "#e0954a"),
        "AUTO LOOP (R)": ControlGeometry(0.7540, 0.1923, 0.0285, 0.0254, "rect", "#7a8aa0"),
        "1/2X (R)": ControlGeometry(0.8025, 0.1913, 0.0150, 0.0285, "rect", "#7a8aa0"),
        "2X (R)": ControlGeometry(0.8305, 0.1913, 0.0150, 0.0285, "rect", "#7a8aa0"),
        "SYNC (R)": ControlGeometry(0.8655, 0.1923, 0.0285, 0.0254, "rect", "#4a90d9"),
        # v0.50.62: the knobs and faders its MIDI Message List names (`continuous_controls`), measured
        # on reference.png (2000 px wide) and checked overlaid on it. Front-panel knobs aren't on the photo.
        "GAIN (TRIM) · Deck 1": ControlGeometry(0.2923, 0.0708, 0.0276, 0.0562, "circle", "#8a8f99"),
        "GAIN (TRIM) · Deck 2": ControlGeometry(0.6801, 0.0708, 0.0276, 0.0562, "circle", "#8a8f99"),
        "EQ HI · Deck 1": ControlGeometry(0.3482, 0.0708, 0.0276, 0.0562, "circle", "#8a8f99"),
        "EQ HI · Deck 2": ControlGeometry(0.6242, 0.0708, 0.0276, 0.0562, "circle", "#8a8f99"),
        "EQ MID · Deck 1": ControlGeometry(0.3482, 0.1711, 0.0276, 0.0562, "circle", "#8a8f99"),
        "EQ MID · Deck 2": ControlGeometry(0.6242, 0.1711, 0.0276, 0.0562, "circle", "#8a8f99"),
        "EQ LOW · Deck 1": ControlGeometry(0.3482, 0.2727, 0.0276, 0.0562, "circle", "#8a8f99"),
        "EQ LOW · Deck 2": ControlGeometry(0.6242, 0.2727, 0.0276, 0.0562, "circle", "#8a8f99"),
        "FILTER · Deck 1": ControlGeometry(0.2884, 0.1644, 0.0342, 0.0695, "circle", "#8a8f99"),
        "FILTER · Deck 2": ControlGeometry(0.6768, 0.1644, 0.0342, 0.0695, "circle", "#8a8f99"),
        "LEVEL/DEPTH": ControlGeometry(0.4862, 0.2045, 0.0276, 0.0562, "circle", "#8a8f99"),
        "HEADPHONES LEVEL": ControlGeometry(0.0400, 0.0741, 0.0271, 0.0552, "circle", "#8a8f99"),
        "MASTER LEVEL": ControlGeometry(0.9329, 0.0741, 0.0271, 0.0552, "circle", "#8a8f99"),
        "Tempo": ControlGeometry(0.0964, 0.0654, 0.1607, 0.0727, "rect", "#6fa8c9"),
        "Tempo (R)": ControlGeometry(0.7429, 0.0654, 0.1607, 0.0727, "rect", "#6fa8c9"),
        "CH FADER · Deck 1": ControlGeometry(0.3964, 0.6511, 0.0321, 0.2064, "rect", "#6fa8c9"),
        "CH FADER · Deck 2": ControlGeometry(0.5557, 0.6511, 0.0321, 0.2064, "rect", "#6fa8c9"),
        "CROSSFADER": ControlGeometry(0.4536, 0.8647, 0.0857, 0.0945, "rect", "#6fa8c9"),
        # v0.50.67: the browse knob (Rotary Selector) between the LOAD buttons
        "Rotary Selector (rotate)": ControlGeometry(0.4783, 0.0593, 0.0443, 0.0917, "circle", "#8a8f99"),
    },
    "DDJ-XP2": {
        # Re-measured against the clean render controllers/hardware/pioneer/DDJ-XP2/reference.png
        # (3950x2900) in v0.47.54 -- the earlier fractions were for the
        # callout-annotated ddj-xp2-midi.png, a different crop/aspect.
        # Salmon-pink: matches the pad grid's own highlight color.
        # Pads re-measured in v0.48.174 on the processed 2000x1413 image: each
        # pad's lit face located as a run of saturated pixels (exact pixel
        # bounds, both grids), since the v0.48.46 remap had left the left grid
        # too wide and the right grid ~35 px to the right. Rows 605-757,
        # 793-945, 981-1136, 1169-1323 px on both grids.
        "Pad 1": ControlGeometry(0.1200, 0.4282, 0.0785, 0.1083, "rect", "#e0708f"),
        "Pad 2": ControlGeometry(0.2150, 0.4282, 0.0765, 0.1083, "rect", "#e0708f"),
        "Pad 3": ControlGeometry(0.3080, 0.4282, 0.0785, 0.1083, "rect", "#e0708f"),
        "Pad 4": ControlGeometry(0.4030, 0.4282, 0.0765, 0.1083, "rect", "#e0708f"),
        "Pad 5": ControlGeometry(0.1200, 0.5612, 0.0785, 0.1083, "rect", "#e0708f"),
        "Pad 6": ControlGeometry(0.2150, 0.5612, 0.0765, 0.1083, "rect", "#e0708f"),
        "Pad 7": ControlGeometry(0.3080, 0.5612, 0.0785, 0.1083, "rect", "#e0708f"),
        "Pad 8": ControlGeometry(0.4030, 0.5612, 0.0765, 0.1083, "rect", "#e0708f"),
        "Pad 9": ControlGeometry(0.1200, 0.6943, 0.0785, 0.1104, "rect", "#e0708f"),
        "Pad 10": ControlGeometry(0.2150, 0.6943, 0.0765, 0.1104, "rect", "#e0708f"),
        "Pad 11": ControlGeometry(0.3080, 0.6943, 0.0785, 0.1104, "rect", "#e0708f"),
        "Pad 12": ControlGeometry(0.4030, 0.6943, 0.0765, 0.1104, "rect", "#e0708f"),
        "Pad 13": ControlGeometry(0.1200, 0.8273, 0.0785, 0.1097, "rect", "#e0708f"),
        "Pad 14": ControlGeometry(0.2150, 0.8273, 0.0765, 0.1097, "rect", "#e0708f"),
        "Pad 15": ControlGeometry(0.3080, 0.8273, 0.0785, 0.1097, "rect", "#e0708f"),
        "Pad 16": ControlGeometry(0.4030, 0.8273, 0.0765, 0.1097, "rect", "#e0708f"),
        # The second, physically distinct pad grid to the right (decks 2/4)
        # -- see "Right pad grid" in the module docstring. Same row Y's/size
        # as the left grid; cols x = 0.535/0.622/0.709/0.796.
        "Pad 1 (R)": ControlGeometry(0.5200, 0.4282, 0.0775, 0.1083, "rect", "#e0708f"),
        "Pad 2 (R)": ControlGeometry(0.6140, 0.4282, 0.0775, 0.1083, "rect", "#e0708f"),
        "Pad 3 (R)": ControlGeometry(0.7080, 0.4282, 0.0775, 0.1083, "rect", "#e0708f"),
        "Pad 4 (R)": ControlGeometry(0.8020, 0.4282, 0.0775, 0.1083, "rect", "#e0708f"),
        "Pad 5 (R)": ControlGeometry(0.5200, 0.5612, 0.0775, 0.1083, "rect", "#e0708f"),
        "Pad 6 (R)": ControlGeometry(0.6140, 0.5612, 0.0775, 0.1083, "rect", "#e0708f"),
        "Pad 7 (R)": ControlGeometry(0.7080, 0.5612, 0.0775, 0.1083, "rect", "#e0708f"),
        "Pad 8 (R)": ControlGeometry(0.8020, 0.5612, 0.0775, 0.1083, "rect", "#e0708f"),
        "Pad 9 (R)": ControlGeometry(0.5200, 0.6943, 0.0775, 0.1104, "rect", "#e0708f"),
        "Pad 10 (R)": ControlGeometry(0.6140, 0.6943, 0.0775, 0.1104, "rect", "#e0708f"),
        "Pad 11 (R)": ControlGeometry(0.7080, 0.6943, 0.0775, 0.1104, "rect", "#e0708f"),
        "Pad 12 (R)": ControlGeometry(0.8020, 0.6943, 0.0775, 0.1104, "rect", "#e0708f"),
        "Pad 13 (R)": ControlGeometry(0.5200, 0.8273, 0.0775, 0.1097, "rect", "#e0708f"),
        "Pad 14 (R)": ControlGeometry(0.6140, 0.8273, 0.0775, 0.1097, "rect", "#e0708f"),
        "Pad 15 (R)": ControlGeometry(0.7080, 0.8273, 0.0775, 0.1097, "rect", "#e0708f"),
        "Pad 16 (R)": ControlGeometry(0.8020, 0.8273, 0.0775, 0.1097, "rect", "#e0708f"),
        # Re-measured in the issue-#118 pass ("layout" session): every entry
        # below this point (everything except the pad grid) had drifted well
        # off the real button on the clean render -- some by up to a third
        # of the image's width (QUANTIZE/BEAT SYNC/SILENT CUE/KEY -/KEY +/
        # LOAD were sitting over an unrelated neighbouring control entirely,
        # not just imprecise) -- and the whole right-hand cluster (decks
        # 2/4) had no entries here at all outside the pad grid; the
        # schematic/emulator view got a right cluster only via
        # layout_view._RIGHT_MIRROR_GEOMETRY, and Controller Images got none.
        # That mirror table's own theory for why it had to live apart from
        # this one (a same-named "(R)" entry here would collide with the
        # left one in _reverse_index) didn't hold up on inspection -- see
        # its own comment -- so the right cluster now lives here directly,
        # as ordinary "X (R)" entries, covering both views at once; the
        # DDJ-XP2 entry was removed from _RIGHT_MIRROR_GEOMETRY once this
        # table's right cluster existed, to avoid double-drawing every
        # marker in the schematic view. One physical button answers to both
        # a single- and double-click name -- see the module docstring.
        "PAD MODE 1/5": ControlGeometry(0.1082, 0.3485, 0.0934, 0.0558, "rect", "#7a8aa0"),
        "PAD MODE 2/6": ControlGeometry(0.2017, 0.3485, 0.0934, 0.0558, "rect", "#7a8aa0"),
        "PAD MODE 3/7": ControlGeometry(0.2951, 0.3485, 0.0934, 0.0558, "rect", "#7a8aa0"),
        "PAD MODE 4/8": ControlGeometry(0.3885, 0.3485, 0.0934, 0.0558, "rect", "#7a8aa0"),
        # Right-tray copy (decks 2/4) -- previously entirely unmodeled here.
        "PAD MODE 1/5 (R)": ControlGeometry(0.5216, 0.3485, 0.0934, 0.0558, "rect", "#7a8aa0"),
        "PAD MODE 2/6 (R)": ControlGeometry(0.6150, 0.3485, 0.0934, 0.0558, "rect", "#7a8aa0"),
        "PAD MODE 3/7 (R)": ControlGeometry(0.7084, 0.3485, 0.0934, 0.0558, "rect", "#7a8aa0"),
        "PAD MODE 4/8 (R)": ControlGeometry(0.8018, 0.3485, 0.0934, 0.0558, "rect", "#7a8aa0"),
        # Purple: the conventional DJ-gear "effect" accent color. The SLIDE
        # FX 1 panel's 1/2/3 buttons (far-left column).
        "EFFECT 1": ControlGeometry(0.0363, 0.0730, 0.0429, 0.0379, "circle", "#9b6fd9"),
        "EFFECT 2": ControlGeometry(0.0363, 0.1667, 0.0429, 0.0379, "circle", "#9b6fd9"),
        "EFFECT 3": ControlGeometry(0.0363, 0.2603, 0.0429, 0.0379, "circle", "#9b6fd9"),
        "TOUCH STRIP HOLD": ControlGeometry(0.0360, 0.9000, 0.0423, 0.0387, "rect", "#8fa0b3"),
        # Display-only (continuous, not a discrete catalog trigger).
        "FX LEVEL": ControlGeometry(0.0333, 0.4316, 0.0483, 0.4245, "rect", "#6fa8c9"),
        # SLIDE FX 2 bank (right, decks 2/4) -- previously entirely unmodeled.
        "EFFECT 1 (R)": ControlGeometry(0.9199, 0.0730, 0.0429, 0.0379, "circle", "#9b6fd9"),
        "EFFECT 2 (R)": ControlGeometry(0.9199, 0.1667, 0.0429, 0.0379, "circle", "#9b6fd9"),
        "EFFECT 3 (R)": ControlGeometry(0.9199, 0.2603, 0.0429, 0.0379, "circle", "#9b6fd9"),
        "TOUCH STRIP HOLD (R)": ControlGeometry(0.9200, 0.9000, 0.0440, 0.0387, "rect", "#8fa0b3"),
        # Named "Slide FX 2" directly, not "FX LEVEL (R)": the schematic's
        # own cell_key_for_geometry_label() strips a trailing " (R)" *before*
        # consulting _LABEL_ALIASES, so a "FX LEVEL (R)" label would resolve
        # through the "FX LEVEL" -> "Slide FX 1" alias above and land on the
        # left fader's cell instead of its own -- same reason the previous
        # layout_view._RIGHT_MIRROR_GEOMETRY copy of this fader used this
        # exact name rather than an " (R)" suffix.
        "Slide FX 2": ControlGeometry(0.9183, 0.4316, 0.0483, 0.4245, "rect", "#6fa8c9"),
        # Amber: loop/quantize cluster (left, decks 1/3).
        "4 BEAT LOOP": ControlGeometry(0.1168, 0.0730, 0.0977, 0.0368, "rect", "#d9954a"),
        "1/2X": ControlGeometry(0.1168, 0.1667, 0.0419, 0.0368, "rect", "#d9954a"),
        "2X": ControlGeometry(0.1727, 0.1667, 0.0419, 0.0368, "rect", "#d9954a"),
        # Teal: a distinct utility accent, separate from the loop/effect/sync families.
        "QUANTIZE": ControlGeometry(0.2392, 0.0663, 0.0440, 0.0457, "circle", "#4ab8a0"),
        # Blue: matches XDJ-XZ's SYNC accent color -- same function family.
        "BEAT SYNC": ControlGeometry(0.3606, 0.1667, 0.0429, 0.0379, "rect", "#4a90d9"),
        # Amber: matches XDJ-XZ's CUE accent color -- same function family.
        "SILENT CUE": ControlGeometry(0.2383, 0.2604, 0.0433, 0.0392, "rect", "#e0954a"),
        "KEY -": ControlGeometry(0.3047, 0.2603, 0.0429, 0.0379, "rect", "#7a8aa0"),
        "KEY +": ControlGeometry(0.3606, 0.2603, 0.0429, 0.0379, "rect", "#7a8aa0"),
        # Loop/quantize cluster (right, decks 2/4) -- previously entirely
        # unmodeled here (layout_view._RIGHT_MIRROR_GEOMETRY used to carry
        # an imprecise copy for the schematic view only -- see the comment
        # above and that table's own updated comment).
        "4 BEAT LOOP (R)": ControlGeometry(0.7814, 0.0730, 0.0977, 0.0368, "rect", "#d9954a"),
        "1/2X (R)": ControlGeometry(0.7836, 0.1667, 0.0440, 0.0390, "rect", "#d9954a"),
        "2X (R)": ControlGeometry(0.8394, 0.1667, 0.0440, 0.0390, "rect", "#d9954a"),
        "QUANTIZE (R)": ControlGeometry(0.7181, 0.0663, 0.0440, 0.0457, "circle", "#4ab8a0"),
        "BEAT SYNC (R)": ControlGeometry(0.6515, 0.1667, 0.0429, 0.0390, "rect", "#4a90d9"),
        "SILENT CUE (R)": ControlGeometry(0.7173, 0.2604, 0.0433, 0.0392, "rect", "#e0954a"),
        "KEY - (R)": ControlGeometry(0.5957, 0.2603, 0.0440, 0.0379, "rect", "#7a8aa0"),
        "KEY + (R)": ControlGeometry(0.6515, 0.2603, 0.0429, 0.0379, "rect", "#7a8aa0"),
        # Magenta: a slate/gray marker is nearly invisible against this
        # knob's bright chrome finish, unlike every other DDJ-XP2 button.
        # Single physical control, centered between the two decks/pad banks
        # -- no right-side copy.
        "Rotary Selector": ControlGeometry(0.4620, 0.0425, 0.0760, 0.1076, "circle", "#c9548f"),
        # Green: matches PLAY/PAUSE's accent color -- loading leads to playback.
        "LOAD DECK 1/3": ControlGeometry(0.3047, 0.0730, 0.0977, 0.0368, "rect", "#3ea86b"),
        "LOAD DECK 2/4": ControlGeometry(0.5957, 0.0730, 0.0988, 0.0379, "rect", "#3ea86b"),
        # Muted neutral: a modifier key, not a function. Single physical
        # button (channel 7, shared by all 4 decks) -- no right-side copy.
        "SHIFT": ControlGeometry(0.4780, 0.2605, 0.0440, 0.0391, "rect", "#5f6b7a"),
    },
    "Numark Mixtrack (Pro) 3": {
        # v0.50.69: every control, measured on the numbered diagram (reference.png, 2000 x 891)
        "PITCH BEND -": ControlGeometry(0.0356, 0.1052, 0.0125, 0.0281, "circle", "#7a8aa0"),
        "PITCH BEND +": ControlGeometry(0.0606, 0.1052, 0.0125, 0.0281, "circle", "#7a8aa0"),
        "FX1": ControlGeometry(0.0925, 0.1739, 0.0213, 0.0252, "rect", "#7a8aa0"),
        "FX2": ControlGeometry(0.1613, 0.1739, 0.0213, 0.0252, "rect", "#7a8aa0"),
        "FX3": ControlGeometry(0.2300, 0.1739, 0.0213, 0.0252, "rect", "#7a8aa0"),
        "TAP": ControlGeometry(0.2988, 0.1739, 0.0213, 0.0252, "rect", "#7a8aa0"),
        "SCRATCH MODE": ControlGeometry(0.3300, 0.2987, 0.0187, 0.0421, "circle", "#7a8aa0"),
        "SHIFT": ControlGeometry(0.3319, 0.5905, 0.0300, 0.0673, "circle", "#7a8aa0"),
        "PAD MODE": ControlGeometry(0.1156, 0.6971, 0.0187, 0.0224, "rect", "#7a8aa0"),
        "SYNC": ControlGeometry(0.3231, 0.7181, 0.0325, 0.0295, "rect", "#7a8aa0"),
        "CUE": ControlGeometry(0.3231, 0.7826, 0.0325, 0.0491, "rect", "#7a8aa0"),
        "PLAY/PAUSE": ControlGeometry(0.3231, 0.8668, 0.0325, 0.0491, "rect", "#7a8aa0"),
        "Pad 1": ControlGeometry(0.1138, 0.7784, 0.0413, 0.0589, "rect", "#c9548f"),
        "Pad 5": ControlGeometry(0.1138, 0.8612, 0.0413, 0.0589, "rect", "#c9548f"),
        "Pad 2": ControlGeometry(0.1638, 0.7784, 0.0413, 0.0589, "rect", "#c9548f"),
        "Pad 6": ControlGeometry(0.1638, 0.8612, 0.0413, 0.0589, "rect", "#c9548f"),
        "Pad 3": ControlGeometry(0.2137, 0.7784, 0.0413, 0.0589, "rect", "#c9548f"),
        "Pad 7": ControlGeometry(0.2137, 0.8612, 0.0413, 0.0589, "rect", "#c9548f"),
        "Pad 4": ControlGeometry(0.2637, 0.7784, 0.0413, 0.0589, "rect", "#c9548f"),
        "Pad 8": ControlGeometry(0.2637, 0.8612, 0.0413, 0.0589, "rect", "#c9548f"),
        "Pitch Fader · Deck 1": ControlGeometry(0.0387, 0.2244, 0.0394, 0.5119, "rect", "#6fa8c9"),
        "BEATS · Deck 1": ControlGeometry(0.3006, 0.0954, 0.0175, 0.0393, "circle", "#8a8f99"),
        "TOUCH STRIP · Deck 1": ControlGeometry(0.0906, 0.0771, 0.1969, 0.0701, "rect", "#6fa8c9"),
        "PITCH BEND - (R)": ControlGeometry(0.9250, 0.1052, 0.0125, 0.0281, "circle", "#7a8aa0"),
        "PITCH BEND + (R)": ControlGeometry(0.9481, 0.1052, 0.0125, 0.0281, "circle", "#7a8aa0"),
        "FX1 (R)": ControlGeometry(0.6787, 0.1739, 0.0213, 0.0252, "rect", "#7a8aa0"),
        "FX2 (R)": ControlGeometry(0.7475, 0.1739, 0.0213, 0.0252, "rect", "#7a8aa0"),
        "FX3 (R)": ControlGeometry(0.8163, 0.1739, 0.0213, 0.0252, "rect", "#7a8aa0"),
        "TAP (R)": ControlGeometry(0.8850, 0.1739, 0.0213, 0.0252, "rect", "#7a8aa0"),
        "SCRATCH MODE (R)": ControlGeometry(0.6469, 0.2987, 0.0187, 0.0421, "circle", "#7a8aa0"),
        "SHIFT (R)": ControlGeometry(0.6381, 0.5905, 0.0300, 0.0673, "circle", "#7a8aa0"),
        "PAD MODE (R)": ControlGeometry(0.8625, 0.6971, 0.0187, 0.0224, "rect", "#7a8aa0"),
        "SYNC (R)": ControlGeometry(0.6412, 0.7181, 0.0325, 0.0295, "rect", "#7a8aa0"),
        "CUE (R)": ControlGeometry(0.6412, 0.7826, 0.0325, 0.0491, "rect", "#7a8aa0"),
        "PLAY/PAUSE (R)": ControlGeometry(0.6412, 0.8668, 0.0325, 0.0491, "rect", "#7a8aa0"),
        "Pad 1 (R)": ControlGeometry(0.6981, 0.7784, 0.0413, 0.0589, "rect", "#c9548f"),
        "Pad 5 (R)": ControlGeometry(0.6981, 0.8612, 0.0413, 0.0589, "rect", "#c9548f"),
        "Pad 2 (R)": ControlGeometry(0.7481, 0.7784, 0.0413, 0.0589, "rect", "#c9548f"),
        "Pad 6 (R)": ControlGeometry(0.7481, 0.8612, 0.0413, 0.0589, "rect", "#c9548f"),
        "Pad 3 (R)": ControlGeometry(0.7981, 0.7784, 0.0413, 0.0589, "rect", "#c9548f"),
        "Pad 7 (R)": ControlGeometry(0.7981, 0.8612, 0.0413, 0.0589, "rect", "#c9548f"),
        "Pad 4 (R)": ControlGeometry(0.8481, 0.7784, 0.0413, 0.0589, "rect", "#c9548f"),
        "Pad 8 (R)": ControlGeometry(0.8481, 0.8612, 0.0413, 0.0589, "rect", "#c9548f"),
        "Pitch Fader · Deck 2": ControlGeometry(0.9219, 0.2244, 0.0406, 0.5119, "rect", "#6fa8c9"),
        "BEATS · Deck 2": ControlGeometry(0.8850, 0.0954, 0.0175, 0.0393, "circle", "#8a8f99"),
        "TOUCH STRIP · Deck 2": ControlGeometry(0.6750, 0.0771, 0.1969, 0.0701, "rect", "#6fa8c9"),
        "TREBLE · Deck 1": ControlGeometry(0.4144, 0.0954, 0.0175, 0.0393, "circle", "#8a8f99"),
        "MID · Deck 1": ControlGeometry(0.4144, 0.1978, 0.0175, 0.0393, "circle", "#8a8f99"),
        "BASS · Deck 1": ControlGeometry(0.4144, 0.2987, 0.0175, 0.0393, "circle", "#8a8f99"),
        "FILTER · Deck 1": ControlGeometry(0.4144, 0.3969, 0.0175, 0.0393, "circle", "#8a8f99"),
        "PFL · Deck 1": ControlGeometry(0.4138, 0.4937, 0.0125, 0.0281, "circle", "#7a8aa0"),
        "TREBLE · Deck 2": ControlGeometry(0.5694, 0.0954, 0.0175, 0.0393, "circle", "#8a8f99"),
        "MID · Deck 2": ControlGeometry(0.5694, 0.1978, 0.0175, 0.0393, "circle", "#8a8f99"),
        "BASS · Deck 2": ControlGeometry(0.5694, 0.2987, 0.0175, 0.0393, "circle", "#8a8f99"),
        "FILTER · Deck 2": ControlGeometry(0.5694, 0.3969, 0.0175, 0.0393, "circle", "#8a8f99"),
        "PFL · Deck 2": ControlGeometry(0.5737, 0.4937, 0.0125, 0.0281, "circle", "#7a8aa0"),
        "Channel Fader · Deck 1": ControlGeometry(0.4031, 0.5820, 0.0375, 0.2034, "rect", "#6fa8c9"),
        "Channel Fader · Deck 2": ControlGeometry(0.5594, 0.5820, 0.0375, 0.2034, "rect", "#6fa8c9"),
        "LOAD DECK 1": ControlGeometry(0.4425, 0.2034, 0.0125, 0.0281, "circle", "#7a8aa0"),
        "LOAD DECK 2": ControlGeometry(0.5419, 0.2034, 0.0125, 0.0281, "circle", "#7a8aa0"),
        "BROWSE (press)": ControlGeometry(0.4844, 0.1445, 0.0312, 0.0701, "circle", "#7a8aa0"),
        "BROWSE (rotate)": ControlGeometry(0.4844, 0.1445, 0.0312, 0.0701, "circle", "#8a8f99"),
        "MASTER GAIN": ControlGeometry(0.4913, 0.2679, 0.0175, 0.0393, "circle", "#8a8f99"),
        "CUE MIX": ControlGeometry(0.4913, 0.3590, 0.0175, 0.0393, "circle", "#8a8f99"),
        "CUE GAIN": ControlGeometry(0.4913, 0.4502, 0.0175, 0.0393, "circle", "#8a8f99"),
        "CROSSFADER": ControlGeometry(0.4375, 0.8317, 0.1250, 0.0771, "rect", "#6fa8c9"),
    },
    "Numark Mixtrack Pro FX": {
        # v0.47.89 (issue #103): re-measured from scratch against a brand new
        # reference image. The old "clean" render (624x390, photorealistic)
        # proved too low-resolution to measure reliably -- a tight crop of
        # even the shipped left "SYNC" entry didn't clearly land on the
        # button. Swapped it for a flat, high-DPI top-view diagram cropped
        # from the bundled user guide PDF (controllers/hardware/numark/Mixtrack-Pro-FX/
        # numark-mixtrack-pro-fx-user-guide-v1.2.pdf page 3, 300 DPI,
        # tight-cropped to just the device) -- the same source this controller's geometry already
        # used once before, in v0.47.33, prior to the v0.47.58 rename that
        # demoted it to the "-midi" variant in favor of the (now-removed)
        # low-res photo. That PDF diagram has its own numbered legend
        # circles baked into the raster (not a separate overlay), so unlike
        # every other controller's "clean" render this one isn't callout-
        # free -- a deliberate, user-approved trade-off to get a reliable
        # measurement source (see issue #103). The controller's `-midi`
        # variant was dropped rather than kept as a second, semantically-
        # backwards "MIDI info" view; "MIDI info" is disabled for this
        # controller now (single bundled variant), matching how a Controller
        # Setup attachment with no `-midi` sibling already behaves.
        #
        # Unlike the previous single-marker-only measurement, this pass also
        # added a right-deck (deck 2) " (R)" copy of every entry -- Numark's
        # two decks are two separate physical trays (left = deck 1, right =
        # deck 2), the same shape of gap issue #103 flagged on DDJ-1000/
        # DDJ-REV1/DDJ-FLX10. Non-pad entries stay static-overlay-only, same
        # known limitation as those three: the catalog's _STATIC ControlInfo
        # entries (catalog/numark_mixtrack_pro_fx.py) collapse both channels
        # into one shared name ("PLAY/PAUSE", not "Deck 2 PLAY/PAUSE"), so
        # there's no per-deck name for resolve_geometry_label to key live-hit
        # flash resolution off. Pad names *do* already carry a "Deck N"
        # prefix (_pad_lookup), so the pad grid's right side works for free
        # once _RIGHT_GRID_DECKS carries an entry for this controller (see
        # below) -- same mechanism as DDJ-1000/DDJ-FLX10.
        #
        # Blue: matches SYNC's accent color on the other controllers.
        # x/y re-measured twice in the issue-#118 ("layout") pass: the
        # first fix landed on the "30/31" pad-mode legend circles instead
        # of the real SYNC/CUE/PLAY-PAUSE buttons (confirmed wrong by
        # screenshotting the actual running app, not just a PIL render) --
        # the real buttons sit tight against the "27/28/29" circles
        # immediately to their right, not the "30/31" pair one column over.
        "SYNC": ControlGeometry(0.0269, 0.6987, 0.0475, 0.0428, "rect", "#4a90d9"),
        "SYNC (R)": ControlGeometry(0.6253, 0.6987, 0.0475, 0.0428, "rect", "#4a90d9"),
        # Amber: matches CUE's accent color on the other controllers.
        "CUE": ControlGeometry(0.0269, 0.7598, 0.0475, 0.0326, "rect", "#e0954a"),
        "CUE (R)": ControlGeometry(0.6253, 0.7598, 0.0475, 0.0326, "rect", "#e0954a"),
        # Green: matches PLAY/PAUSE's accent color on the other controllers.
        "PLAY/PAUSE": ControlGeometry(0.0269, 0.8342, 0.0475, 0.0408, "rect", "#3ea86b"),
        "PLAY/PAUSE (R)": ControlGeometry(0.6253, 0.8342, 0.0475, 0.0408, "rect", "#3ea86b"),
        # Gray-blue: utility accent, matches loop-style buttons elsewhere.
        # x re-measured (issue #118 pass): sat a full button-width left of
        # the real "LOOP" button, over blank panel.
        "LOOP": ControlGeometry(0.3130, 0.7968, 0.0370, 0.0347, "rect", "#7a8aa0"),
        "LOOP (R)": ControlGeometry(0.9095, 0.7968, 0.0370, 0.0347, "rect", "#7a8aa0"),
        # Salmon-pink: matches the pad grid accent used on the other
        # controllers. x re-measured (issue #118 pass): columns had drifted
        # up to 0.028 left of the real pad by column 4.
        "Pad 1": ControlGeometry(0.0945, 0.7537, 0.0405, 0.0611, "rect", "#e0708f"),
        "Pad 2": ControlGeometry(0.1425, 0.7537, 0.0405, 0.0611, "rect", "#e0708f"),
        "Pad 3": ControlGeometry(0.1910, 0.7537, 0.0405, 0.0611, "rect", "#e0708f"),
        "Pad 4": ControlGeometry(0.2395, 0.7537, 0.0405, 0.0611, "rect", "#e0708f"),
        "Pad 5": ControlGeometry(0.0945, 0.8358, 0.0405, 0.0611, "rect", "#e0708f"),
        "Pad 6": ControlGeometry(0.1425, 0.8358, 0.0405, 0.0611, "rect", "#e0708f"),
        "Pad 7": ControlGeometry(0.1910, 0.8358, 0.0405, 0.0611, "rect", "#e0708f"),
        "Pad 8": ControlGeometry(0.2395, 0.8358, 0.0405, 0.0611, "rect", "#e0708f"),
        "Pad 1 (R)": ControlGeometry(0.6900, 0.7537, 0.0405, 0.0611, "rect", "#e0708f"),
        "Pad 2 (R)": ControlGeometry(0.7385, 0.7537, 0.0405, 0.0611, "rect", "#e0708f"),
        "Pad 3 (R)": ControlGeometry(0.7870, 0.7537, 0.0405, 0.0611, "rect", "#e0708f"),
        "Pad 4 (R)": ControlGeometry(0.8355, 0.7537, 0.0405, 0.0611, "rect", "#e0708f"),
        "Pad 5 (R)": ControlGeometry(0.6900, 0.8358, 0.0405, 0.0611, "rect", "#e0708f"),
        "Pad 6 (R)": ControlGeometry(0.7385, 0.8358, 0.0405, 0.0611, "rect", "#e0708f"),
        "Pad 7 (R)": ControlGeometry(0.7870, 0.8358, 0.0405, 0.0611, "rect", "#e0708f"),
        "Pad 8 (R)": ControlGeometry(0.8355, 0.8358, 0.0405, 0.0611, "rect", "#e0708f"),
        # Issue #372 follow-up: the controls the Mixxx-derived profile added,
        # measured on this same diagram (2000x950) on 3-5x zoomed crops with a
        # 5-10 px grid, each side on its own (the drawing isn't a mirror), then
        # checked on the running app's Controller Images overlay. The CUE/PFL
        # buttons (13) stay unmarked: the diagram's numbered badge covers them.
        "SHIFT": ControlGeometry(0.0460, 0.5895, 0.0380, 0.0821, "circle", "#9aa4b2"),
        "SHIFT (R)": ControlGeometry(0.6430, 0.5895, 0.0380, 0.0821, "circle", "#9aa4b2"),
        "SCRATCH": ControlGeometry(0.2890, 0.5874, 0.0385, 0.0821, "circle", "#7a8aa0"),
        "SCRATCH (R)": ControlGeometry(0.8855, 0.5821, 0.0370, 0.0821, "circle", "#7a8aa0"),
        "PITCH BEND DOWN": ControlGeometry(0.3355, 0.6537, 0.0175, 0.0368, "circle", "#7a8aa0"),
        "PITCH BEND UP": ControlGeometry(0.3605, 0.6537, 0.0175, 0.0368, "circle", "#7a8aa0"),
        "PITCH BEND DOWN (R)": ControlGeometry(0.9315, 0.6526, 0.0175, 0.0368, "circle", "#7a8aa0"),
        "PITCH BEND UP (R)": ControlGeometry(0.9565, 0.6526, 0.0175, 0.0368, "circle", "#7a8aa0"),
        # Pad-mode buttons: the row above the pads, in the pads' own columns.
        "HOT CUE": ControlGeometry(0.0940, 0.6968, 0.0400, 0.0316, "rect", "#c9a227"),
        "AUTO LOOP": ControlGeometry(0.1425, 0.6968, 0.0400, 0.0316, "rect", "#c9a227"),
        "FADER CUTS": ControlGeometry(0.1900, 0.6968, 0.0400, 0.0316, "rect", "#c9a227"),
        "SAMPLE": ControlGeometry(0.2390, 0.6968, 0.0400, 0.0316, "rect", "#c9a227"),
        "HOT CUE (R)": ControlGeometry(0.6910, 0.6968, 0.0400, 0.0316, "rect", "#c9a227"),
        "AUTO LOOP (R)": ControlGeometry(0.7390, 0.6968, 0.0400, 0.0316, "rect", "#c9a227"),
        "FADER CUTS (R)": ControlGeometry(0.7865, 0.6968, 0.0400, 0.0316, "rect", "#c9a227"),
        "SAMPLE (R)": ControlGeometry(0.8350, 0.6968, 0.0400, 0.0316, "rect", "#c9a227"),
        "LOOP HALF": ControlGeometry(0.3100, 0.8611, 0.0240, 0.0337, "rect", "#7a8aa0"),
        "LOOP DOUBLE": ControlGeometry(0.3460, 0.8611, 0.0240, 0.0337, "rect", "#7a8aa0"),
        "LOOP HALF (R)": ControlGeometry(0.9060, 0.8611, 0.0240, 0.0337, "rect", "#7a8aa0"),
        "LOOP DOUBLE (R)": ControlGeometry(0.9420, 0.8611, 0.0240, 0.0337, "rect", "#7a8aa0"),
        "LOAD DECK 1": ControlGeometry(0.4565, 0.0684, 0.0150, 0.0316, "circle", "#4a90d9"),
        "LOAD DECK 2": ControlGeometry(0.5400, 0.0684, 0.0150, 0.0316, "circle", "#4a90d9"),
        # v0.50.22: the channel CUE (PFL) buttons, under the manual's callouts 13 (measured on the visible edge).
        "PFL": ControlGeometry(0.4548, 0.5442, 0.0276, 0.0568, "circle", "#e0954a"),
        "PFL (R)": ControlGeometry(0.5285, 0.5442, 0.0276, 0.0568, "circle", "#e0954a"),
        # v0.50.68: knobs and faders (continuous_controls), measured on the guide's drawing under its callouts
        "LEVEL · Deck 1": ControlGeometry(0.4051, 0.0501, 0.0260, 0.0550, "circle", "#8a8f99"),
        "TREBLE · Deck 1": ControlGeometry(0.4051, 0.1422, 0.0260, 0.0550, "circle", "#8a8f99"),
        "MID · Deck 1": ControlGeometry(0.4051, 0.2360, 0.0260, 0.0550, "circle", "#8a8f99"),
        "BASS · Deck 1": ControlGeometry(0.4051, 0.3295, 0.0260, 0.0550, "circle", "#8a8f99"),
        "FILTER · Deck 1": ControlGeometry(0.4011, 0.4520, 0.0340, 0.0700, "circle", "#8a8f99"),
        "LEVEL · Deck 2": ControlGeometry(0.5804, 0.0501, 0.0260, 0.0550, "circle", "#8a8f99"),
        "TREBLE · Deck 2": ControlGeometry(0.5804, 0.1422, 0.0260, 0.0550, "circle", "#8a8f99"),
        "MID · Deck 2": ControlGeometry(0.5804, 0.2360, 0.0260, 0.0550, "circle", "#8a8f99"),
        "BASS · Deck 2": ControlGeometry(0.5804, 0.3295, 0.0260, 0.0550, "circle", "#8a8f99"),
        "FILTER · Deck 2": ControlGeometry(0.5764, 0.4520, 0.0340, 0.0700, "circle", "#8a8f99"),
        "Channel Fader · Deck 1": ControlGeometry(0.3980, 0.5630, 0.0394, 0.2000, "rect", "#6fa8c9"),
        "Channel Fader · Deck 2": ControlGeometry(0.5732, 0.5630, 0.0394, 0.2000, "rect", "#6fa8c9"),
        "FX On/Off · Deck 1": ControlGeometry(0.4537, 0.4025, 0.0377, 0.1192, "rect", "#6fa8c9"),
        "FX On/Off · Deck 2": ControlGeometry(0.5197, 0.4025, 0.0377, 0.1192, "rect", "#6fa8c9"),
        "Pitch Fader": ControlGeometry(0.3384, 0.1724, 0.0368, 0.4548, "rect", "#6fa8c9"),
        "Pitch Fader (R)": ControlGeometry(0.9349, 0.1724, 0.0368, 0.4548, "rect", "#6fa8c9"),
        "CROSSFADER": ControlGeometry(0.4563, 0.8050, 0.0951, 0.0777, "rect", "#6fa8c9"),
        "BROWSE (rotate)": ControlGeometry(0.4862, 0.0487, 0.0377, 0.0794, "circle", "#8a8f99"),
        "DRY/WET": ControlGeometry(0.4606, 0.1700, 0.0240, 0.0500, "circle", "#8a8f99"),
        "BEATS": ControlGeometry(0.5260, 0.1700, 0.0240, 0.0500, "circle", "#8a8f99"),
        "CUE GAIN": ControlGeometry(0.4983, 0.5905, 0.0240, 0.0500, "circle", "#8a8f99"),
        "CUE MIX": ControlGeometry(0.4983, 0.6772, 0.0240, 0.0500, "circle", "#8a8f99"),
        "MASTER": ControlGeometry(0.9403, 0.0635, 0.0250, 0.0526, "circle", "#8a8f99"),
    },
    "DDJ-1000": {
        # Re-measured against the clean render controllers/hardware/pioneer/DDJ-1000/reference.png
        # (3129x1652) in v0.47.57 -- the earlier fractions were for the
        # callout-annotated ddj-1000-midi.png, a different crop/aspect. Left
        # deck (deck 1/3).
        # Display-only continuous control (see the note above): the left jog
        # platter. Blue-grey, matching XDJ-XZ's "Jog wheel". Turned by
        # ControllerLayoutView.spin_jog from live relative jog MIDI
        # (v0.47.64, gui/jog.py) -- decorative, no catalog entry.
        "Jog wheel": ControlGeometry(0.0210, 0.1213, 0.2850, 0.5444, "circle", "#586b82"),
        # Green: matches PLAY/PAUSE's accent color on the other controllers.
        "PLAY/PAUSE": ControlGeometry(0.0185, 0.8138, 0.0485, 0.0926, "circle", "#3ea86b"),
        # Amber: matches CUE's accent color on the other controllers.
        "CUE": ControlGeometry(0.0185, 0.6886, 0.0485, 0.0926, "circle", "#e0954a"),
        # Teal: matches DDJ-XP2's MASTER TEMPO-adjacent utility accent.
        "MASTER TEMPO": ControlGeometry(0.2610, 0.6905, 0.0185, 0.0220, "rect", "#4ab8a0"),
        # Blue: matches XDJ-XZ/DDJ-XP2's SYNC/BEAT SYNC accent color.
        "BEAT SYNC": ControlGeometry(0.3055, 0.5320, 0.0160, 0.0306, "circle", "#4a90d9"),
        # Gray-blue: utility accent, matches PAD MODE-style buttons elsewhere.
        "KEY SYNC": ControlGeometry(0.2610, 0.7851, 0.0185, 0.0229, "rect", "#7a8aa0"),
        "KEY RESET": ControlGeometry(0.2610, 0.8367, 0.0185, 0.0220, "rect", "#7a8aa0"),
        # Amber: loop cluster, matches DDJ-XP2's loop accent family.
        "LOOP IN": ControlGeometry(0.0125, 0.0516, 0.0245, 0.0478, "circle", "#d9954a"),
        "LOOP OUT": ControlGeometry(0.0470, 0.0516, 0.0250, 0.0478, "circle", "#d9954a"),
        "4 BEAT LOOP/EXIT": ControlGeometry(0.0805, 0.0621, 0.0470, 0.0267, "rect", "#d9954a"),
        # Teal: a distinct utility accent, separate from the loop/effect/sync
        # families. y re-measured (issue #118, "layout" session): QUANTIZE/
        # SLIP sat a whole button-height below the real buttons, and SLIP
        # REVERSE two button-heights below (landing past "REVERSE"'s own
        # label, into blank space near the jog wheel edge) -- found by
        # cropping the whole IN/OUT/4 BEAT LOOP/QUANTIZE/SLIP/SLIP REVERSE
        # row together rather than one control at a time.
        "QUANTIZE": ControlGeometry(0.2085, 0.0621, 0.0215, 0.0258, "rect", "#4ab8a0"),
        # Muted neutral: DDJ-1000's SLIP/SLIP REVERSE aren't a modifier key
        # like SHIFT, but a distinct playback-state toggle family of their own.
        "SLIP": ControlGeometry(0.2370, 0.0621, 0.0215, 0.0258, "rect", "#8f6fae"),
        "SLIP REVERSE": ControlGeometry(0.0145, 0.1347, 0.0345, 0.0191, "rect", "#8f6fae"),
        # Salmon-pink: matches the pad grid accent used on the other
        # controllers. Re-measured in v0.47.86 (issue #103): the fractions
        # below (v0.47.57) turned out imprecise -- a tight crop of the
        # shipped "Pad 1" entry comfortably spanned into "Pad 2" -- found
        # while measuring the right grid and re-verified against this
        # left grid with the same clean-crop technique (four columns +
        # both rows individually corner-checked, not eyeballed from a
        # cluttered wide shot). cols x = 0.081/0.127/0.172/0.217 (w
        # 0.038-0.040), rows y = 0.741/0.820 (h 0.070).
        "Pad 1": ControlGeometry(0.0840, 0.7459, 0.0365, 0.0697, "rect", "#e0708f"),
        "Pad 2": ControlGeometry(0.1275, 0.7459, 0.0365, 0.0697, "rect", "#e0708f"),
        "Pad 3": ControlGeometry(0.1705, 0.7459, 0.0365, 0.0697, "rect", "#e0708f"),
        "Pad 4": ControlGeometry(0.2140, 0.7459, 0.0365, 0.0697, "rect", "#e0708f"),
        "Pad 5": ControlGeometry(0.0840, 0.8281, 0.0365, 0.0697, "rect", "#e0708f"),
        "Pad 6": ControlGeometry(0.1275, 0.8281, 0.0365, 0.0697, "rect", "#e0708f"),
        "Pad 7": ControlGeometry(0.1705, 0.8281, 0.0365, 0.0697, "rect", "#e0708f"),
        "Pad 8": ControlGeometry(0.2140, 0.8281, 0.0365, 0.0697, "rect", "#e0708f"),
        # Right deck (deck 2/4) -- issue #103: every entry above only ever
        # had its left-deck (deck 1/3) copy recorded, so a deck 2/4 hit had
        # no marker of its own on the real-position overlay at all (worse
        # than the DDJ-XP2/XDJ-XZ "right pad grid" gap the module docstring
        # already covers -- there, only the pad grid was missing; here nothing
        # on the right deck was modeled). Measured independently, control by
        # control, NOT by mirroring the left deck's fractions around a single
        # axis: an automated symmetry-axis detector found one that fit the
        # jog wheel well (it's huge and forgiving) but was off by several
        # percent for CUE/PLAY-PAUSE and the loop cluster once checked with a
        # tight crop -- this image's two decks are not a rigid mirror of each
        # other, so each entry below was independently cropped and confirmed
        # against controllers/hardware/pioneer/DDJ-1000/reference.png, same discipline as the
        # left deck. Live-hit flash resolution for these is also a known
        # follow-up: resolve_geometry_label only picks the " (R)" variant by
        # deck number for *pad*-numbered hits (_RIGHT_GRID_DECKS) -- DDJ-1000
        # non-pad ControlInfo names (e.g. "PLAY/PAUSE") carry no "Deck N"
        # prefix to key off at all, so a deck 2/4 press of these still
        # flashes the left marker. These entries are reachable today only via
        # the static "Show real layout" overlay, which draws every entry
        # unconditionally regardless of deck -- the specific gap issue #103
        # reported.
        "Jog wheel (R)": ControlGeometry(0.6490, 0.1213, 0.2850, 0.5444, "circle", "#586b82"),
        "PLAY/PAUSE (R)": ControlGeometry(0.6430, 0.8138, 0.0485, 0.0926, "circle", "#3ea86b"),
        "CUE (R)": ControlGeometry(0.6430, 0.6886, 0.0485, 0.0926, "circle", "#e0954a"),
        "MASTER TEMPO (R)": ControlGeometry(0.8855, 0.6905, 0.0185, 0.0220, "rect", "#4ab8a0"),
        "BEAT SYNC (R)": ControlGeometry(0.9290, 0.5320, 0.0155, 0.0306, "circle", "#4a90d9"),
        "KEY SYNC (R)": ControlGeometry(0.8855, 0.7851, 0.0185, 0.0229, "rect", "#7a8aa0"),
        "KEY RESET (R)": ControlGeometry(0.8855, 0.8367, 0.0185, 0.0220, "rect", "#7a8aa0"),
        "LOOP IN (R)": ControlGeometry(0.6360, 0.0516, 0.0250, 0.0478, "circle", "#d9954a"),
        "LOOP OUT (R)": ControlGeometry(0.6710, 0.0516, 0.0250, 0.0478, "circle", "#d9954a"),
        "4 BEAT LOOP/EXIT (R)": ControlGeometry(0.7055, 0.0621, 0.0455, 0.0267, "rect", "#d9954a"),
        # y re-measured alongside the left copy above -- same row-below bug.
        "QUANTIZE (R)": ControlGeometry(0.8335, 0.0621, 0.0200, 0.0258, "rect", "#4ab8a0"),
        "SLIP (R)": ControlGeometry(0.8625, 0.0621, 0.0195, 0.0258, "rect", "#8f6fae"),
        "SLIP REVERSE (R)": ControlGeometry(0.6400, 0.1356, 0.0325, 0.0181, "rect", "#8f6fae"),
        # Right pad grid -- v0.47.86 (issue #103), same clean-crop technique
        # as the left grid's re-measurement above, not a mirror of it (the
        # right grid's own columns measure ~0.033 wide vs the left's
        # ~0.038-0.040 -- close, but a mirror would have been off). cols x =
        # 0.710/0.753/0.795/0.838 (w 0.033), rows y = 0.741/0.820 (h 0.070,
        # same rows as the left grid).
        "Pad 1 (R)": ControlGeometry(0.7080, 0.7459, 0.0365, 0.0697, "rect", "#e0708f"),
        "Pad 2 (R)": ControlGeometry(0.7515, 0.7459, 0.0365, 0.0697, "rect", "#e0708f"),
        "Pad 3 (R)": ControlGeometry(0.7950, 0.7459, 0.0365, 0.0697, "rect", "#e0708f"),
        "Pad 4 (R)": ControlGeometry(0.8380, 0.7459, 0.0365, 0.0697, "rect", "#e0708f"),
        "Pad 5 (R)": ControlGeometry(0.7080, 0.8281, 0.0365, 0.0697, "rect", "#e0708f"),
        "Pad 6 (R)": ControlGeometry(0.7515, 0.8281, 0.0365, 0.0697, "rect", "#e0708f"),
        "Pad 7 (R)": ControlGeometry(0.7950, 0.8281, 0.0365, 0.0697, "rect", "#e0708f"),
        "Pad 8 (R)": ControlGeometry(0.8380, 0.8281, 0.0365, 0.0697, "rect", "#e0708f"),
        # v0.50.62: the knobs and faders its MIDI Message List names (`continuous_controls`), measured
        # on reference.png (2000 px wide) and checked overlaid on it. Front-panel knobs aren't on the photo.
        "GAIN (TRIM) · Deck 1": ControlGeometry(0.4440, 0.1245, 0.0213, 0.0406, "circle", "#8a8f99"),
        "GAIN (TRIM) · Deck 2": ControlGeometry(0.4928, 0.1245, 0.0213, 0.0406, "circle", "#8a8f99"),
        "EQ HI · Deck 1": ControlGeometry(0.4440, 0.1985, 0.0213, 0.0406, "circle", "#8a8f99"),
        "EQ HI · Deck 2": ControlGeometry(0.4928, 0.1985, 0.0213, 0.0406, "circle", "#8a8f99"),
        "EQ MID · Deck 1": ControlGeometry(0.4440, 0.2725, 0.0213, 0.0406, "circle", "#8a8f99"),
        "EQ MID · Deck 2": ControlGeometry(0.4928, 0.2725, 0.0213, 0.0406, "circle", "#8a8f99"),
        "EQ LOW · Deck 1": ControlGeometry(0.4440, 0.3487, 0.0213, 0.0406, "circle", "#8a8f99"),
        "EQ LOW · Deck 2": ControlGeometry(0.4928, 0.3487, 0.0213, 0.0406, "circle", "#8a8f99"),
        "COLOR FX Parameter · Deck 1": ControlGeometry(0.4418, 0.4311, 0.0257, 0.0491, "circle", "#8a8f99"),
        "COLOR FX Parameter · Deck 2": ControlGeometry(0.4905, 0.4311, 0.0257, 0.0491, "circle", "#8a8f99"),
        "MIC EQ HI": ControlGeometry(0.3466, 0.2725, 0.0213, 0.0406, "circle", "#8a8f99"),
        "MIC EQ LOW": ControlGeometry(0.3466, 0.3487, 0.0213, 0.0406, "circle", "#8a8f99"),
        "MASTER LEVEL": ControlGeometry(0.5906, 0.0716, 0.0213, 0.0406, "circle", "#8a8f99"),
        "BOOTH LEVEL": ControlGeometry(0.5906, 0.3487, 0.0213, 0.0406, "circle", "#8a8f99"),
        "LEVEL/DEPTH": ControlGeometry(0.5906, 0.7505, 0.0213, 0.0406, "circle", "#8a8f99"),
        "SAMPLER VOL": ControlGeometry(0.3451, 0.5783, 0.0244, 0.0465, "circle", "#8a8f99"),
        "HEADPHONES MIXING": ControlGeometry(0.3466, 0.6701, 0.0213, 0.0406, "circle", "#8a8f99"),
        "HEADPHONES LEVEL": ControlGeometry(0.3466, 0.7526, 0.0213, 0.0406, "circle", "#8a8f99"),
        "CH FADER · Deck 1": ControlGeometry(0.4385, 0.5952, 0.0332, 0.1396, "rect", "#6fa8c9"),
        "CH FADER · Deck 2": ControlGeometry(0.4872, 0.5952, 0.0332, 0.1396, "rect", "#6fa8c9"),
        "CROSSFADER": ControlGeometry(0.4418, 0.8554, 0.0753, 0.0571, "rect", "#6fa8c9"),
        "Tempo": ControlGeometry(0.2870, 0.5770, 0.0320, 0.3230, "rect", "#6fa8c9"),
        "Tempo (R)": ControlGeometry(0.9130, 0.5770, 0.0320, 0.3230, "rect", "#6fa8c9"),
        # v0.50.66: the left Rotary Selector (B1-L); B1-R sends the same message
        "Rotary Selector (rotate)": ControlGeometry(0.2788, 0.0418, 0.0353, 0.0649, "circle", "#8a8f99"),
    },
    "DDJ-FLX10": {
        # Re-measured against the clean render controllers/hardware/pioneer/DDJ-FLX10/reference.png
        # (1792x1316) in v0.47.58 -- the earlier fractions were for the
        # callout-annotated ddj-flx10-midi.png, a different crop/aspect. Left
        # deck (deck 1/3).
        # Display-only continuous control (see the note above): the left jog
        # platter. Blue-grey, matching XDJ-XZ/DDJ-1000's "Jog wheel". Turned
        # by ControllerLayoutView.spin_jog from live relative jog MIDI
        # (v0.47.65, gui/jog.py) -- decorative, no catalog entry.
        "Jog wheel": ControlGeometry(0.0312, 0.1990, 0.2976, 0.5304, "circle", "#586b82"),
        # Green: matches PLAY/PAUSE's accent color on the other controllers.
        "PLAY/PAUSE": ControlGeometry(0.0300, 0.8644, 0.0480, 0.0851, "circle", "#3ea86b"),
        # Amber: matches CUE's accent color on the other controllers.
        "CUE": ControlGeometry(0.0300, 0.7527, 0.0480, 0.0851, "circle", "#e0954a"),
        # Blue: matches XDJ-XZ/DDJ-XP2's SYNC/BEAT SYNC accent color.
        "BEAT SYNC": ControlGeometry(0.2775, 0.7145, 0.0180, 0.0213, "rect", "#4a90d9"),
        # Teal: matches DDJ-XP2's MASTER TEMPO-adjacent utility accent.
        "TEMPO RESET": ControlGeometry(0.2775, 0.7846, 0.0180, 0.0319, "circle", "#4ab8a0"),
        # Gray-blue: utility accent, matches PAD MODE-style buttons elsewhere.
        "KEY SYNC": ControlGeometry(0.2775, 0.8661, 0.0180, 0.0222, "rect", "#7a8aa0"),
        # Purple: rekordbox stem control -- a distinct function family from
        # the loop/effect/sync accents used elsewhere.
        "ACTIVE PART DRUMS": ControlGeometry(0.0230, 0.0851, 0.0265, 0.0177, "rect", "#9b6fd9"),
        "ACTIVE PART VOCAL": ControlGeometry(0.0580, 0.0851, 0.0265, 0.0177, "rect", "#9b6fd9"),
        "ACTIVE PART INST": ControlGeometry(0.0930, 0.0851, 0.0265, 0.0177, "rect", "#9b6fd9"),
        # Muted neutral: browse/navigation-style buttons, not a function family.
        "CUE/LOOP CALL <": ControlGeometry(0.2070, 0.0833, 0.0125, 0.0222, "circle", "#5f6b7a"),
        "CUE/LOOP CALL >": ControlGeometry(0.2355, 0.0833, 0.0125, 0.0222, "circle", "#5f6b7a"),
        # Amber: loop cluster, matches DDJ-XP2/DDJ-1000's loop accent family.
        "LOOP IN / 1/2X": ControlGeometry(0.0235, 0.1374, 0.0250, 0.0443, "circle", "#d9954a"),
        "LOOP OUT / 2X": ControlGeometry(0.0585, 0.1374, 0.0250, 0.0443, "circle", "#d9954a"),
        "4 BEAT/EXIT": ControlGeometry(0.0930, 0.1374, 0.0250, 0.0443, "circle", "#d9954a"),
        # Muted neutral: mix-point navigation, not a function family.
        "MIX POINT SELECT <": ControlGeometry(0.2070, 0.1472, 0.0125, 0.0222, "circle", "#5f6b7a"),
        "MIX POINT SELECT >": ControlGeometry(0.2355, 0.1472, 0.0125, 0.0222, "circle", "#5f6b7a"),
        "MIX POINT LINK": ControlGeometry(0.2625, 0.1445, 0.0165, 0.0293, "circle", "#5f6b7a"),
        # Muted neutral: a distinct playback-state toggle family, matching
        # DDJ-1000's SLIP/SLIP REVERSE coloring.
        "SLIP REVERSE": ControlGeometry(0.0235, 0.2163, 0.0340, 0.0177, "rect", "#8f6fae"),
        "SLIP": ControlGeometry(0.3175, 0.2163, 0.0200, 0.0177, "rect", "#8f6fae"),
        # Teal: a distinct utility accent, separate from the loop/effect/sync families.
        "QUANTIZE": ControlGeometry(0.2905, 0.2163, 0.0205, 0.0177, "rect", "#4ab8a0"),
        # Muted neutral: browse/navigation-style buttons, not a function family.
        "4 BEAT JUMP <": ControlGeometry(0.0350, 0.6941, 0.0150, 0.0257, "rect", "#5f6b7a"),
        "4 BEAT JUMP >": ControlGeometry(0.0575, 0.6941, 0.0150, 0.0257, "rect", "#5f6b7a"),
        # Muted neutral: a modifier key, not a function.
        "SHIFT": ControlGeometry(0.0305, 0.6383, 0.0180, 0.0115, "rect", "#5f6b7a"),
        # Salmon-pink: matches the pad grid accent used on the other
        # controllers. Re-measured in v0.47.87 (issue #103) alongside the
        # right grid, with the clean-uncluttered-crop-per-grid technique
        # established for DDJ-1000's re-measurement -- the values below
        # (v0.47.58) checked out close but not identical under a tight
        # crop, refined slightly rather than left approximate now that a
        # precise right grid needs a precise left one to sit next to.
        # Height re-measured again in the issue-#118 ("layout") pass: 0.053
        # ran noticeably taller than the real pad (0.038), reaching past its
        # bottom edge toward the next row.
        # cols x = 0.122/0.164/0.204/0.245 (w 0.036), rows y = 0.723/0.774
        # (h 0.038).
        "Pad 1": ControlGeometry(0.0965, 0.8059, 0.0365, 0.0647, "rect", "#e0708f"),
        "Pad 2": ControlGeometry(0.1405, 0.8059, 0.0365, 0.0647, "rect", "#e0708f"),
        "Pad 3": ControlGeometry(0.1840, 0.8059, 0.0365, 0.0647, "rect", "#e0708f"),
        "Pad 4": ControlGeometry(0.2280, 0.8059, 0.0365, 0.0647, "rect", "#e0708f"),
        "Pad 5": ControlGeometry(0.0965, 0.8830, 0.0365, 0.0647, "rect", "#e0708f"),
        "Pad 6": ControlGeometry(0.1405, 0.8830, 0.0365, 0.0647, "rect", "#e0708f"),
        "Pad 7": ControlGeometry(0.1840, 0.8830, 0.0365, 0.0647, "rect", "#e0708f"),
        "Pad 8": ControlGeometry(0.2280, 0.8830, 0.0365, 0.0647, "rect", "#e0708f"),
        # Right pad grid -- v0.47.87 (issue #103), same clean-crop technique,
        # measured independently, not mirrored (its columns land a hair
        # narrower than the left grid's, ~0.035 vs ~0.036, consistent with
        # what DDJ-1000's independent left/right measurements also showed).
        # Height re-measured with the left grid in the issue-#118 pass, same
        # over-tall bug. cols x = 0.743/0.784/0.825/0.865 (w 0.035), rows
        # y = 0.723/0.774 (h 0.038, same rows as the left grid).
        "Pad 1 (R)": ControlGeometry(0.7355, 0.8059, 0.0365, 0.0647, "rect", "#e0708f"),
        "Pad 2 (R)": ControlGeometry(0.7790, 0.8059, 0.0365, 0.0647, "rect", "#e0708f"),
        "Pad 3 (R)": ControlGeometry(0.8230, 0.8059, 0.0365, 0.0647, "rect", "#e0708f"),
        "Pad 4 (R)": ControlGeometry(0.8665, 0.8059, 0.0365, 0.0647, "rect", "#e0708f"),
        "Pad 5 (R)": ControlGeometry(0.7355, 0.8830, 0.0365, 0.0647, "rect", "#e0708f"),
        "Pad 6 (R)": ControlGeometry(0.7790, 0.8830, 0.0365, 0.0647, "rect", "#e0708f"),
        "Pad 7 (R)": ControlGeometry(0.8230, 0.8830, 0.0365, 0.0647, "rect", "#e0708f"),
        "Pad 8 (R)": ControlGeometry(0.8665, 0.8830, 0.0365, 0.0647, "rect", "#e0708f"),
        # Right deck (deck 2/4) -- issue #103, same treatment as DDJ-1000
        # (v0.47.83) and DDJ-REV1 (v0.47.84): every entry above only ever
        # had its left-deck (deck 1/3) copy recorded. Every entry below was
        # independently measured and crop-verified against
        # controllers/hardware/pioneer/DDJ-FLX10/reference.png, not derived from a
        # symmetry-axis mirror -- same lesson carried over from DDJ-1000.
        # The pad grid's right-deck copy is a known-remaining gap, same
        # category as DDJ-REV1's (the shipped left "Pad 1" here checked out
        # fine under a tight crop, but the right grid's own bounds weren't
        # attempted this round given the size of this controller's non-pad
        # set alone) -- left for a follow-up (issue #103). Live-hit flash
        # resolution stays left-deck-only for these, same reason as
        # DDJ-1000/DDJ-REV1: resolve_geometry_label only keys off deck
        # number for pad-numbered hits, and DDJ-FLX10's non-pad ControlInfo
        # names carry no "Deck N" prefix to resolve a deck from.
        "Jog wheel (R)": ControlGeometry(0.6712, 0.1990, 0.2964, 0.5304, "circle", "#586b82"),
        "PLAY/PAUSE (R)": ControlGeometry(0.6690, 0.8644, 0.0480, 0.0851, "circle", "#3ea86b"),
        "CUE (R)": ControlGeometry(0.6690, 0.7527, 0.0480, 0.0851, "circle", "#e0954a"),
        "BEAT SYNC (R)": ControlGeometry(0.9160, 0.7145, 0.0180, 0.0213, "rect", "#4a90d9"),
        "TEMPO RESET (R)": ControlGeometry(0.9160, 0.7846, 0.0180, 0.0319, "circle", "#4ab8a0"),
        "KEY SYNC (R)": ControlGeometry(0.9160, 0.8661, 0.0180, 0.0222, "rect", "#7a8aa0"),
        # x re-measured (issue #118, "layout" session): VOCAL/INST sat far
        # enough left of the real buttons to overlap DRUMS -- reported by
        # the maintainer as messy overlapping boxes here.
        "ACTIVE PART DRUMS (R)": ControlGeometry(0.6630, 0.0851, 0.0250, 0.0177, "rect", "#9b6fd9"),
        "ACTIVE PART VOCAL (R)": ControlGeometry(0.6975, 0.0851, 0.0255, 0.0177, "rect", "#9b6fd9"),
        "ACTIVE PART INST (R)": ControlGeometry(0.7325, 0.0851, 0.0255, 0.0177, "rect", "#9b6fd9"),
        "CUE/LOOP CALL < (R)": ControlGeometry(0.8460, 0.0833, 0.0125, 0.0222, "circle", "#5f6b7a"),
        "CUE/LOOP CALL > (R)": ControlGeometry(0.8750, 0.0833, 0.0125, 0.0222, "circle", "#5f6b7a"),
        "LOOP IN / 1/2X (R)": ControlGeometry(0.6635, 0.1383, 0.0245, 0.0426, "circle", "#d9954a"),
        "LOOP OUT / 2X (R)": ControlGeometry(0.6980, 0.1383, 0.0245, 0.0426, "circle", "#d9954a"),
        "4 BEAT/EXIT (R)": ControlGeometry(0.7330, 0.1383, 0.0240, 0.0426, "circle", "#d9954a"),
        "MIX POINT SELECT < (R)": ControlGeometry(0.8465, 0.1480, 0.0120, 0.0213, "circle", "#5f6b7a"),
        "MIX POINT SELECT > (R)": ControlGeometry(0.8750, 0.1480, 0.0120, 0.0213, "circle", "#5f6b7a"),
        "MIX POINT LINK (R)": ControlGeometry(0.9020, 0.1463, 0.0155, 0.0275, "circle", "#5f6b7a"),
        "SLIP REVERSE (R)": ControlGeometry(0.6625, 0.2172, 0.0335, 0.0168, "rect", "#8f6fae"),
        "SLIP (R)": ControlGeometry(0.9560, 0.2172, 0.0200, 0.0168, "rect", "#8f6fae"),
        "QUANTIZE (R)": ControlGeometry(0.9305, 0.2172, 0.0200, 0.0168, "rect", "#4ab8a0"),
        "4 BEAT JUMP < (R)": ControlGeometry(0.6735, 0.6941, 0.0150, 0.0257, "rect", "#5f6b7a"),
        "4 BEAT JUMP > (R)": ControlGeometry(0.6965, 0.6941, 0.0150, 0.0257, "rect", "#5f6b7a"),
        "SHIFT (R)": ControlGeometry(0.6710, 0.6383, 0.0175, 0.0115, "rect", "#5f6b7a"),
        # v0.50.62: the knobs and faders its MIDI Message List names (`continuous_controls`), measured
        # on reference.png (2000 px wide) and checked overlaid on it. Front-panel knobs aren't on the photo.
        "TRIM · Deck 1": ControlGeometry(0.4643, 0.1504, 0.0219, 0.0389, "circle", "#8a8f99"),
        "TRIM · Deck 2": ControlGeometry(0.5135, 0.1504, 0.0219, 0.0389, "circle", "#8a8f99"),
        "EQ HI · Deck 1": ControlGeometry(0.4643, 0.2213, 0.0219, 0.0389, "circle", "#8a8f99"),
        "EQ HI · Deck 2": ControlGeometry(0.5135, 0.2213, 0.0219, 0.0389, "circle", "#8a8f99"),
        "EQ MID · Deck 1": ControlGeometry(0.4643, 0.2942, 0.0219, 0.0389, "circle", "#8a8f99"),
        "EQ MID · Deck 2": ControlGeometry(0.5135, 0.2942, 0.0219, 0.0389, "circle", "#8a8f99"),
        "EQ LOW · Deck 1": ControlGeometry(0.4643, 0.3672, 0.0219, 0.0389, "circle", "#8a8f99"),
        "EQ LOW · Deck 2": ControlGeometry(0.5135, 0.3672, 0.0219, 0.0389, "circle", "#8a8f99"),
        "COLOR · Deck 1": ControlGeometry(0.4621, 0.4584, 0.0265, 0.0470, "circle", "#8a8f99"),
        "COLOR · Deck 2": ControlGeometry(0.5112, 0.4584, 0.0265, 0.0470, "circle", "#8a8f99"),
        "MIC EQ HI": ControlGeometry(0.3647, 0.2472, 0.0192, 0.0340, "circle", "#8a8f99"),
        "MIC EQ LOW": ControlGeometry(0.3647, 0.3015, 0.0192, 0.0340, "circle", "#8a8f99"),
        "MASTER LEVEL": ControlGeometry(0.6147, 0.0713, 0.0219, 0.0389, "circle", "#8a8f99"),
        "BOOTH LEVEL": ControlGeometry(0.6147, 0.1362, 0.0219, 0.0389, "circle", "#8a8f99"),
        "LEVEL/DEPTH": ControlGeometry(0.6147, 0.8332, 0.0219, 0.0389, "circle", "#8a8f99"),
        "SAMPLER VOL": ControlGeometry(0.3617, 0.6197, 0.0251, 0.0446, "circle", "#8a8f99"),
        "HEADPHONES MIX": ControlGeometry(0.3633, 0.7299, 0.0219, 0.0389, "circle", "#8a8f99"),
        "HEADPHONES LEVEL": ControlGeometry(0.3633, 0.8049, 0.0219, 0.0389, "circle", "#8a8f99"),
        "CH FADER · Deck 1": ControlGeometry(0.4593, 0.6521, 0.0320, 0.1236, "rect", "#6fa8c9"),
        "CH FADER · Deck 2": ControlGeometry(0.5085, 0.6521, 0.0320, 0.1236, "rect", "#6fa8c9"),
        "CROSSFADER": ControlGeometry(0.4623, 0.8973, 0.0754, 0.0648, "rect", "#6fa8c9"),
        "TEMPO": ControlGeometry(0.3040, 0.6480, 0.0290, 0.3010, "rect", "#6fa8c9"),
        "TEMPO (R)": ControlGeometry(0.9430, 0.6480, 0.0300, 0.3010, "rect", "#6fa8c9"),
        # v0.50.67: the left BROWSE knob (one message for both)
        "BROWSE (rotate)": ControlGeometry(0.2959, 0.0627, 0.0366, 0.0646, "circle", "#8a8f99"),
    },
    "Korg nanoPAD2": {
        # Measured against controllers/hardware/korg/nanoPAD2/reference.png
        # (1200x800): the pads are unlit, so each one's thin black outline
        # was located on luminance profiles through every pad row and column
        # (exact pixel bounds). The catalog models the 4 scenes as pad modes
        # ("Pad N (SCENE S)"), so these 16 markers resolve a live hit from
        # any scene through the usual pad-number path. Pink: the pad color
        # every other controller's pad grid uses.
        "Pad 1": ControlGeometry(0.2818, 0.2697, 0.0733, 0.2762, "rect", "#e0708f"),
        "Pad 2": ControlGeometry(0.3685, 0.2697, 0.0723, 0.2762, "rect", "#e0708f"),
        "Pad 3": ControlGeometry(0.4542, 0.2697, 0.0733, 0.2762, "rect", "#e0708f"),
        "Pad 4": ControlGeometry(0.5410, 0.2697, 0.0723, 0.2762, "rect", "#e0708f"),
        "Pad 5": ControlGeometry(0.6360, 0.2697, 0.0723, 0.2762, "rect", "#e0708f"),
        "Pad 6": ControlGeometry(0.7217, 0.2697, 0.0723, 0.2762, "rect", "#e0708f"),
        "Pad 7": ControlGeometry(0.8084, 0.2697, 0.0723, 0.2762, "rect", "#e0708f"),
        "Pad 8": ControlGeometry(0.8931, 0.2697, 0.0723, 0.2762, "rect", "#e0708f"),
        "Pad 9": ControlGeometry(0.2818, 0.5980, 0.0733, 0.2736, "rect", "#e0708f"),
        "Pad 10": ControlGeometry(0.3685, 0.5980, 0.0723, 0.2736, "rect", "#e0708f"),
        "Pad 11": ControlGeometry(0.4542, 0.5980, 0.0733, 0.2736, "rect", "#e0708f"),
        "Pad 12": ControlGeometry(0.5410, 0.5980, 0.0723, 0.2736, "rect", "#e0708f"),
        "Pad 13": ControlGeometry(0.6360, 0.5980, 0.0723, 0.2736, "rect", "#e0708f"),
        "Pad 14": ControlGeometry(0.7217, 0.5980, 0.0723, 0.2736, "rect", "#e0708f"),
        "Pad 15": ControlGeometry(0.8084, 0.5980, 0.0723, 0.2736, "rect", "#e0708f"),
        "Pad 16": ControlGeometry(0.8931, 0.5980, 0.0723, 0.2736, "rect", "#e0708f"),
    },
    "Behringer CMD Micro": {
        # Measured against controllers/hardware/behringer/CMD-micro/reference.png
        # (974x267, flat top-down render): every button's lit outline was
        # located as a connected component of saturated pixels, so these are
        # the outline's own pixel bounds, not eyeballed. Labels are the
        # catalog names themselves, which already carry their deck ("Deck A
        # SYNC", "LOAD B"), so live hits resolve on both decks without any
        # _RIGHT_GRID_DECKS entry. Colors follow the hardware LEDs: green
        # PLAY, blue CUE, amber for the rest; the browse arrows are neutral.
        # Jog wheels (issue #442): the outer ring's bounds on the same render.
        "Jog wheel": ControlGeometry(0.0975, 0.0920, 0.1635, 0.6050, "circle", "#586b82"),
        "Jog wheel (R)": ControlGeometry(0.7400, 0.0920, 0.1640, 0.6050, "circle", "#586b82"),
        "Deck A 1": ControlGeometry(0.2820, 0.0756, 0.0440, 0.1021, "rect", "#e0954a"),
        "Deck A 2": ControlGeometry(0.2820, 0.2647, 0.0470, 0.1021, "rect", "#e0954a"),
        "Deck A SYNC": ControlGeometry(0.2820, 0.4579, 0.0440, 0.1780, "rect", "#e0954a"),
        "Deck A PLAY/PAUSE": ControlGeometry(0.2170, 0.7350, 0.0440, 0.1628, "rect", "#3ea86b"),
        "Deck A CUE": ControlGeometry(0.2820, 0.7350, 0.0440, 0.1628, "rect", "#4a90d9"),
        "Deck A PITCHBEND -": ControlGeometry(0.0620, 0.7876, 0.0450, 0.0870, "rect", "#e0954a"),
        "Deck A PITCHBEND +": ControlGeometry(0.1270, 0.7876, 0.0450, 0.0910, "rect", "#e0954a"),
        "LOAD A": ControlGeometry(0.3490, 0.0756, 0.0470, 0.1133, "rect", "#e0954a"),
        "CUE A": ControlGeometry(0.3490, 0.7957, 0.0460, 0.0981, "rect", "#e0954a"),
        "LEFT": ControlGeometry(0.4200, 0.3254, 0.0440, 0.1021, "rect", "#7a8aa0"),
        "RIGHT": ControlGeometry(0.5380, 0.3254, 0.0440, 0.1021, "rect", "#7a8aa0"),
        "LOAD B": ControlGeometry(0.6090, 0.0716, 0.0480, 0.1062, "rect", "#e0954a"),
        "CUE B": ControlGeometry(0.6090, 0.7957, 0.0440, 0.0981, "rect", "#e0954a"),
        "Deck B 1": ControlGeometry(0.6740, 0.0756, 0.0460, 0.1021, "rect", "#e0954a"),
        "Deck B 2": ControlGeometry(0.6740, 0.2647, 0.0460, 0.1102, "rect", "#e0954a"),
        "Deck B SYNC": ControlGeometry(0.6760, 0.4579, 0.0440, 0.1780, "rect", "#e0954a"),
        "Deck B PLAY/PAUSE": ControlGeometry(0.6760, 0.7350, 0.0440, 0.1628, "rect", "#3ea86b"),
        "Deck B CUE": ControlGeometry(0.7410, 0.7350, 0.0440, 0.1628, "rect", "#4a90d9"),
        "Deck B PITCHBEND -": ControlGeometry(0.8300, 0.7917, 0.0450, 0.0870, "rect", "#e0954a"),
        "Deck B PITCHBEND +": ControlGeometry(0.8950, 0.7917, 0.0450, 0.0870, "rect", "#e0954a"),
        # knobs and faders (continuous_controls: its Traktor export), measured on the photo
        "PITCH FADER · Deck 1": ControlGeometry(0.0321, 0.1319, 0.0450, 0.5145, "rect", "#6fa8c9"),
        "PITCH FADER · Deck 2": ControlGeometry(0.9214, 0.1451, 0.0514, 0.5013, "rect", "#6fa8c9"),
        "TRACK VOLUME · Deck 1": ControlGeometry(0.3443, 0.2375, 0.0529, 0.5066, "rect", "#6fa8c9"),
        "TRACK VOLUME · Deck 2": ControlGeometry(0.6036, 0.2375, 0.0536, 0.5066, "rect", "#6fa8c9"),
        "MAIN LEVEL": ControlGeometry(0.4229, 0.0818, 0.0371, 0.1372, "circle", "#8a8f99"),
        "CUE LEVEL": ControlGeometry(0.5414, 0.0818, 0.0371, 0.1372, "circle", "#8a8f99"),
        "BROWSE (rotate)": ControlGeometry(0.4821, 0.3034, 0.0371, 0.1372, "circle", "#8a8f99"),
        "CROSSFADER": ControlGeometry(0.4321, 0.6280, 0.1371, 0.2032, "rect", "#6fa8c9"),
    },
    "Behringer CMD LC-1": {
        # Measured against controllers/hardware/behringer/CMD-LC-1/reference.png
        # after scripts/process_controller_images.py (2000x4027): every one of
        # the 52 buttons is lit in the photo, so each outline is a connected
        # component of saturated pixels (exact pixel bounds), 13 rows of 4.
        # Labels are the catalog names. Amber: the numbered and MUTE/SOLO/
        # RECORD buttons; pink: the 8x4 clip grid, like every pad grid.
        # The 8 encoders (continuous_controls, captured): their knob tops are transparent in the photo,
        # each outline the bounding box of an alpha-0 component (2026-12-20).
        "Encoder 1": ControlGeometry(0.1660, 0.0926, 0.0835, 0.0415, "circle", "#8a8f99"),
        "Encoder 2": ControlGeometry(0.3675, 0.0926, 0.0820, 0.0415, "circle", "#8a8f99"),
        "Encoder 3": ControlGeometry(0.5670, 0.0921, 0.0825, 0.0422, "circle", "#8a8f99"),
        "Encoder 4": ControlGeometry(0.7670, 0.0926, 0.0830, 0.0415, "circle", "#8a8f99"),
        "Encoder 5": ControlGeometry(0.1665, 0.1877, 0.0835, 0.0415, "circle", "#8a8f99"),
        "Encoder 6": ControlGeometry(0.3660, 0.1880, 0.0840, 0.0417, "circle", "#8a8f99"),
        "Encoder 7": ControlGeometry(0.5675, 0.1877, 0.0825, 0.0417, "circle", "#8a8f99"),
        "Encoder 8": ControlGeometry(0.7660, 0.1882, 0.0835, 0.0412, "circle", "#8a8f99"),
        "Button 1": ControlGeometry(0.1420, 0.2754, 0.1345, 0.0340, "rect", "#e0954a"),
        "Button 2": ControlGeometry(0.3415, 0.2754, 0.1340, 0.0340, "rect", "#e0954a"),
        "Button 3": ControlGeometry(0.5420, 0.2754, 0.1340, 0.0340, "rect", "#e0954a"),
        "Button 4": ControlGeometry(0.7410, 0.2754, 0.1350, 0.0343, "rect", "#e0954a"),
        "Button 5": ControlGeometry(0.1420, 0.3206, 0.1350, 0.0345, "rect", "#e0954a"),
        "Button 6": ControlGeometry(0.3415, 0.3208, 0.1340, 0.0340, "rect", "#e0954a"),
        "Button 7": ControlGeometry(0.5420, 0.3206, 0.1340, 0.0345, "rect", "#e0954a"),
        "Button 8": ControlGeometry(0.7410, 0.3206, 0.1345, 0.0343, "rect", "#e0954a"),
        "Row 1 Button 1": ControlGeometry(0.1380, 0.3673, 0.1425, 0.0444, "rect", "#e0708f"),
        "Row 1 Button 2": ControlGeometry(0.3385, 0.3675, 0.1410, 0.0440, "rect", "#e0708f"),
        "Row 1 Button 3": ControlGeometry(0.5380, 0.3673, 0.1415, 0.0444, "rect", "#e0708f"),
        "Row 1 Button 4": ControlGeometry(0.7375, 0.3675, 0.1420, 0.0440, "rect", "#e0708f"),
        "Row 2 Button 1": ControlGeometry(0.1385, 0.4254, 0.1415, 0.0440, "rect", "#e0708f"),
        "Row 2 Button 2": ControlGeometry(0.3370, 0.4251, 0.1420, 0.0442, "rect", "#e0708f"),
        "Row 2 Button 3": ControlGeometry(0.5380, 0.4251, 0.1415, 0.0442, "rect", "#e0708f"),
        "Row 2 Button 4": ControlGeometry(0.7380, 0.4254, 0.1415, 0.0440, "rect", "#e0708f"),
        "Row 3 Button 1": ControlGeometry(0.1385, 0.4837, 0.1415, 0.0437, "rect", "#e0708f"),
        "Row 3 Button 2": ControlGeometry(0.3385, 0.4835, 0.1410, 0.0442, "rect", "#e0708f"),
        "Row 3 Button 3": ControlGeometry(0.5385, 0.4837, 0.1405, 0.0437, "rect", "#e0708f"),
        "Row 3 Button 4": ControlGeometry(0.7375, 0.4835, 0.1420, 0.0442, "rect", "#e0708f"),
        "Row 4 Button 1": ControlGeometry(0.1380, 0.5413, 0.1425, 0.0447, "rect", "#e0708f"),
        "Row 4 Button 2": ControlGeometry(0.3370, 0.5416, 0.1420, 0.0444, "rect", "#e0708f"),
        "Row 4 Button 3": ControlGeometry(0.5385, 0.5416, 0.1405, 0.0444, "rect", "#e0708f"),
        "Row 4 Button 4": ControlGeometry(0.7380, 0.5416, 0.1410, 0.0444, "rect", "#e0708f"),
        "Row 5 Button 1": ControlGeometry(0.1385, 0.5990, 0.1415, 0.0447, "rect", "#e0708f"),
        "Row 5 Button 2": ControlGeometry(0.3380, 0.5990, 0.1415, 0.0447, "rect", "#e0708f"),
        "Row 5 Button 3": ControlGeometry(0.5380, 0.5990, 0.1415, 0.0449, "rect", "#e0708f"),
        "Row 5 Button 4": ControlGeometry(0.7380, 0.5990, 0.1415, 0.0447, "rect", "#e0708f"),
        "Row 6 Button 1": ControlGeometry(0.1385, 0.6573, 0.1415, 0.0437, "rect", "#e0708f"),
        "Row 6 Button 2": ControlGeometry(0.3370, 0.6573, 0.1420, 0.0440, "rect", "#e0708f"),
        "Row 6 Button 3": ControlGeometry(0.5385, 0.6573, 0.1410, 0.0440, "rect", "#e0708f"),
        "Row 6 Button 4": ControlGeometry(0.7380, 0.6576, 0.1410, 0.0437, "rect", "#e0708f"),
        "Row 7 Button 1": ControlGeometry(0.1385, 0.7144, 0.1420, 0.0449, "rect", "#e0708f"),
        "Row 7 Button 2": ControlGeometry(0.3385, 0.7144, 0.1410, 0.0447, "rect", "#e0708f"),
        "Row 7 Button 3": ControlGeometry(0.5385, 0.7144, 0.1410, 0.0449, "rect", "#e0708f"),
        "Row 7 Button 4": ControlGeometry(0.7375, 0.7144, 0.1420, 0.0449, "rect", "#e0708f"),
        "Row 8 Button 1": ControlGeometry(0.1385, 0.7720, 0.1420, 0.0449, "rect", "#e0708f"),
        "Row 8 Button 2": ControlGeometry(0.3370, 0.7720, 0.1420, 0.0454, "rect", "#e0708f"),
        "Row 8 Button 3": ControlGeometry(0.5380, 0.7718, 0.1415, 0.0457, "rect", "#e0708f"),
        "Row 8 Button 4": ControlGeometry(0.7375, 0.7720, 0.1420, 0.0452, "rect", "#e0708f"),
        "MUTE 1": ControlGeometry(0.1420, 0.8351, 0.1345, 0.0345, "rect", "#e0954a"),
        "MUTE 2": ControlGeometry(0.3420, 0.8349, 0.1335, 0.0348, "rect", "#e0954a"),
        "MUTE 3": ControlGeometry(0.5420, 0.8351, 0.1340, 0.0345, "rect", "#e0954a"),
        "MUTE 4": ControlGeometry(0.7415, 0.8349, 0.1340, 0.0348, "rect", "#e0954a"),
        "SOLO 1": ControlGeometry(0.1425, 0.8845, 0.1340, 0.0345, "rect", "#e0954a"),
        "SOLO 2": ControlGeometry(0.3415, 0.8845, 0.1340, 0.0345, "rect", "#e0954a"),
        "SOLO 3": ControlGeometry(0.5425, 0.8845, 0.1335, 0.0345, "rect", "#e0954a"),
        "SOLO 4": ControlGeometry(0.7415, 0.8845, 0.1340, 0.0345, "rect", "#e0954a"),
        "RECORD 1": ControlGeometry(0.1420, 0.9342, 0.1345, 0.0345, "rect", "#e0954a"),
        "RECORD 2": ControlGeometry(0.3420, 0.9342, 0.1335, 0.0348, "rect", "#e0954a"),
        "RECORD 3": ControlGeometry(0.5420, 0.9342, 0.1345, 0.0345, "rect", "#e0954a"),
        "RECORD 4": ControlGeometry(0.7415, 0.9342, 0.1340, 0.0348, "rect", "#e0954a"),
    },
    "Behringer CMD Studio 4a": {
        # Measured against controllers/hardware/behringer/CMD-studio-4a/reference.png
        # (971x615, flat top-down render) the same way as the CMD Micro: each
        # lit button outline's exact pixel bounds. Labels are the catalog
        # names; each side's names cover both of its deck layers ("(A/C)",
        # "(B/D)"), so a live hit resolves on either layer. The right LOOP
        # arrows are placed by their printed arrow, matching the catalog's
        # reversed notes (55 = ">", 56 = "<").
        "<": ControlGeometry(0.0230, 0.1190, 0.0380, 0.0310, "rect", "#7a8aa0"),
        ">": ControlGeometry(0.0700, 0.1190, 0.0380, 0.0310, "rect", "#7a8aa0"),
        "ENTER": ControlGeometry(0.0460, 0.1670, 0.0380, 0.0310, "rect", "#7a8aa0"),
        "DECK A": ControlGeometry(0.0460, 0.2340, 0.0380, 0.0520, "rect", "#4a90d9"),
        "DECK C": ControlGeometry(0.0460, 0.3120, 0.0380, 0.0520, "rect", "#e0954a"),
        "DECK B": ControlGeometry(0.9130, 0.2340, 0.0390, 0.0520, "rect", "#4a90d9"),
        "DECK D": ControlGeometry(0.9130, 0.3120, 0.0390, 0.0520, "rect", "#e0954a"),
        "FX 1 1 (A/C)": ControlGeometry(0.1460, 0.1190, 0.0380, 0.0310, "rect", "#e0954a"),
        "FX 1 2 (A/C)": ControlGeometry(0.2060, 0.1190, 0.0380, 0.0310, "rect", "#e0954a"),
        "FX 1 3 (A/C)": ControlGeometry(0.2660, 0.1190, 0.0380, 0.0310, "rect", "#e0954a"),
        "FX 1 4 (A/C)": ControlGeometry(0.3250, 0.1190, 0.0380, 0.0310, "rect", "#e0954a"),
        "LOOP < (A/C)": ControlGeometry(0.2060, 0.1850, 0.0380, 0.0310, "rect", "#e0954a"),
        "LOOP > (A/C)": ControlGeometry(0.2660, 0.1850, 0.0380, 0.0310, "rect", "#e0954a"),
        "LOOP ON/OFF (A/C)": ControlGeometry(0.3250, 0.1870, 0.0380, 0.0520, "rect", "#e0954a"),
        "SCRATCH (A/C)": ControlGeometry(0.1160, 0.2390, 0.0280, 0.0420, "circle", "#e0954a"),
        "LOCK (A/C)": ControlGeometry(0.0490, 0.4230, 0.0330, 0.0280, "rect", "#e0954a"),
        # Jog wheels (issue #442): the outer ring's bounds on the same render.
        "Jog wheel": ControlGeometry(0.1000, 0.2450, 0.3110, 0.4930, "circle", "#586b82"),
        "Jog wheel (R)": ControlGeometry(0.5875, 0.2450, 0.3125, 0.4930, "circle", "#586b82"),
        "PITCH BEND - (A/C)": ControlGeometry(0.0290, 0.8850, 0.0330, 0.0280, "rect", "#e0954a"),
        "PITCH BEND + (A/C)": ControlGeometry(0.0700, 0.8850, 0.0320, 0.0280, "rect", "#e0954a"),
        "CUE (A/C)": ControlGeometry(0.1570, 0.8680, 0.0460, 0.0600, "rect", "#e0708f"),
        "PLAY/PAUSE (A/C)": ControlGeometry(0.2320, 0.8680, 0.0460, 0.0600, "rect", "#3ea86b"),
        "SYNC (A/C)": ControlGeometry(0.3070, 0.8680, 0.0460, 0.0600, "rect", "#e0954a"),
        "HOT CUE 1 (A/C)": ControlGeometry(0.1570, 0.7740, 0.0330, 0.0260, "rect", "#e0954a"),
        "HOT CUE 2 (A/C)": ControlGeometry(0.1980, 0.7740, 0.0330, 0.0260, "rect", "#e0954a"),
        "HOT CUE 3 (A/C)": ControlGeometry(0.2390, 0.7740, 0.0330, 0.0260, "rect", "#e0954a"),
        "HOT CUE 4 (A/C)": ControlGeometry(0.2800, 0.7740, 0.0330, 0.0260, "rect", "#e0954a"),
        "HOT CUE DEL (A/C)": ControlGeometry(0.3210, 0.7740, 0.0320, 0.0260, "rect", "#e0954a"),
        "HOT CUE 5 (A/C)": ControlGeometry(0.1570, 0.8210, 0.0330, 0.0260, "rect", "#e0954a"),
        "HOT CUE 6 (A/C)": ControlGeometry(0.1980, 0.8210, 0.0330, 0.0260, "rect", "#e0954a"),
        "HOT CUE 7 (A/C)": ControlGeometry(0.2390, 0.8210, 0.0330, 0.0260, "rect", "#e0954a"),
        "HOT CUE 8 (A/C)": ControlGeometry(0.2800, 0.8210, 0.0330, 0.0260, "rect", "#e0954a"),
        "LOAD (A/C)": ControlGeometry(0.4220, 0.0630, 0.0380, 0.0310, "rect", "#e0954a"),
        "FX ASSIGN 1 (A/C)": ControlGeometry(0.4050, 0.1200, 0.0330, 0.0280, "rect", "#e0954a"),
        "FX ASSIGN 2 (A/C)": ControlGeometry(0.4450, 0.1200, 0.0330, 0.0280, "rect", "#e0954a"),
        "PHONES (A/C)": ControlGeometry(0.4240, 0.5300, 0.0340, 0.0260, "rect", "#e0954a"),
        "KILL HIGH (A/C)": ControlGeometry(0.4470, 0.2620, 0.0330, 0.0280, "rect", "#e0954a"),
        "KILL MID (A/C)": ControlGeometry(0.4470, 0.3720, 0.0330, 0.0260, "rect", "#e0954a"),
        "KILL LOW (A/C)": ControlGeometry(0.4470, 0.4830, 0.0330, 0.0260, "rect", "#e0954a"),
        "FX 2 1 (B/D)": ControlGeometry(0.6340, 0.1190, 0.0390, 0.0310, "rect", "#e0954a"),
        "FX 2 2 (B/D)": ControlGeometry(0.6940, 0.1190, 0.0390, 0.0310, "rect", "#e0954a"),
        "FX 2 3 (B/D)": ControlGeometry(0.7540, 0.1190, 0.0390, 0.0310, "rect", "#e0954a"),
        "FX 2 4 (B/D)": ControlGeometry(0.8140, 0.1190, 0.0390, 0.0310, "rect", "#e0954a"),
        "LOOP ON/OFF (B/D)": ControlGeometry(0.6340, 0.1870, 0.0390, 0.0520, "rect", "#e0954a"),
        "LOOP < (B/D)": ControlGeometry(0.6940, 0.1850, 0.0390, 0.0310, "rect", "#e0954a"),
        "LOOP > (B/D)": ControlGeometry(0.7540, 0.1850, 0.0390, 0.0310, "rect", "#e0954a"),
        "SCRATCH (B/D)": ControlGeometry(0.8550, 0.2390, 0.0270, 0.0420, "circle", "#e0954a"),
        "LOCK (B/D)": ControlGeometry(0.9170, 0.4230, 0.0330, 0.0280, "rect", "#e0954a"),
        "PITCH BEND - (B/D)": ControlGeometry(0.8960, 0.8850, 0.0330, 0.0280, "rect", "#e0954a"),
        "PITCH BEND + (B/D)": ControlGeometry(0.9370, 0.8850, 0.0330, 0.0280, "rect", "#e0954a"),
        "CUE (B/D)": ControlGeometry(0.6470, 0.8680, 0.0450, 0.0600, "rect", "#e0708f"),
        "PLAY/PAUSE (B/D)": ControlGeometry(0.7210, 0.8680, 0.0460, 0.0600, "rect", "#3ea86b"),
        "SYNC (B/D)": ControlGeometry(0.7960, 0.8680, 0.0460, 0.0600, "rect", "#e0954a"),
        "HOT CUE DEL (B/D)": ControlGeometry(0.6450, 0.7740, 0.0330, 0.0260, "rect", "#e0954a"),
        "HOT CUE 1 (B/D)": ControlGeometry(0.6860, 0.7740, 0.0330, 0.0260, "rect", "#e0954a"),
        "HOT CUE 2 (B/D)": ControlGeometry(0.7270, 0.7740, 0.0330, 0.0260, "rect", "#e0954a"),
        "HOT CUE 3 (B/D)": ControlGeometry(0.7680, 0.7740, 0.0330, 0.0260, "rect", "#e0954a"),
        "HOT CUE 4 (B/D)": ControlGeometry(0.8090, 0.7740, 0.0330, 0.0260, "rect", "#e0954a"),
        "HOT CUE 5 (B/D)": ControlGeometry(0.6860, 0.8210, 0.0330, 0.0260, "rect", "#e0954a"),
        "HOT CUE 6 (B/D)": ControlGeometry(0.7270, 0.8210, 0.0330, 0.0260, "rect", "#e0954a"),
        "HOT CUE 7 (B/D)": ControlGeometry(0.7680, 0.8210, 0.0330, 0.0260, "rect", "#e0954a"),
        "HOT CUE 8 (B/D)": ControlGeometry(0.8090, 0.8210, 0.0330, 0.0260, "rect", "#e0954a"),
        "LOAD (B/D)": ControlGeometry(0.5380, 0.0630, 0.0390, 0.0310, "rect", "#e0954a"),
        "FX ASSIGN 1 (B/D)": ControlGeometry(0.5210, 0.1200, 0.0330, 0.0280, "rect", "#e0954a"),
        "FX ASSIGN 2 (B/D)": ControlGeometry(0.5600, 0.1200, 0.0340, 0.0280, "rect", "#e0954a"),
        "PHONES (B/D)": ControlGeometry(0.5410, 0.5300, 0.0330, 0.0260, "rect", "#e0954a"),
        "KILL HIGH (B/D)": ControlGeometry(0.5190, 0.2620, 0.0330, 0.0280, "rect", "#e0954a"),
        "KILL MID (B/D)": ControlGeometry(0.5190, 0.3720, 0.0330, 0.0260, "rect", "#e0954a"),
        "KILL LOW (B/D)": ControlGeometry(0.5190, 0.4830, 0.0330, 0.0260, "rect", "#e0954a"),
        # knobs and faders (continuous_controls: its Traktor export), measured on the photo
        "BROWSE (rotate)": ControlGeometry(0.0493, 0.0541, 0.0314, 0.0496, "circle", "#8a8f99"),
        "MAIN": ControlGeometry(0.9164, 0.0541, 0.0314, 0.0496, "circle", "#8a8f99"),
        "FX 1 KNOB 1 · Deck 1": ControlGeometry(0.1500, 0.0564, 0.0286, 0.0451, "circle", "#8a8f99"),
        "FX 1 KNOB 2 · Deck 1": ControlGeometry(0.2100, 0.0564, 0.0286, 0.0451, "circle", "#8a8f99"),
        "FX 1 KNOB 3 · Deck 1": ControlGeometry(0.2700, 0.0564, 0.0286, 0.0451, "circle", "#8a8f99"),
        "FX 1 KNOB 4 · Deck 1": ControlGeometry(0.3300, 0.0564, 0.0286, 0.0451, "circle", "#8a8f99"),
        "FX 2 KNOB 1 · Deck 2": ControlGeometry(0.6393, 0.0564, 0.0286, 0.0451, "circle", "#8a8f99"),
        "FX 2 KNOB 2 · Deck 2": ControlGeometry(0.6993, 0.0564, 0.0286, 0.0451, "circle", "#8a8f99"),
        "FX 2 KNOB 3 · Deck 2": ControlGeometry(0.7593, 0.0564, 0.0286, 0.0451, "circle", "#8a8f99"),
        "FX 2 KNOB 4 · Deck 2": ControlGeometry(0.8186, 0.0564, 0.0286, 0.0451, "circle", "#8a8f99"),
        "HIGH · Deck 1": ControlGeometry(0.4264, 0.1838, 0.0286, 0.0451, "circle", "#8a8f99"),
        "MID · Deck 1": ControlGeometry(0.4264, 0.2954, 0.0286, 0.0451, "circle", "#8a8f99"),
        "LOW · Deck 1": ControlGeometry(0.4264, 0.4059, 0.0286, 0.0451, "circle", "#8a8f99"),
        "HIGH · Deck 2": ControlGeometry(0.5429, 0.1838, 0.0286, 0.0451, "circle", "#8a8f99"),
        "MID · Deck 2": ControlGeometry(0.5429, 0.2954, 0.0286, 0.0451, "circle", "#8a8f99"),
        "LOW · Deck 2": ControlGeometry(0.5429, 0.4059, 0.0286, 0.0451, "circle", "#8a8f99"),
        "VOLUME · Deck 1": ControlGeometry(0.4179, 0.6088, 0.0464, 0.2029, "rect", "#6fa8c9"),
        "VOLUME · Deck 2": ControlGeometry(0.5343, 0.6088, 0.0457, 0.2029, "rect", "#6fa8c9"),
        "CROSSFADER": ControlGeometry(0.4464, 0.8399, 0.1050, 0.0676, "rect", "#6fa8c9"),
        # The pitch faders (issue #442): they send Pitch Bend (continuous_controls.pitch_bend_name).
        "PITCH FADER · Deck 1": ControlGeometry(0.0475, 0.4970, 0.0350, 0.3410, "rect", "#6fa8c9"),
        "PITCH FADER · Deck 2": ControlGeometry(0.9150, 0.4970, 0.0350, 0.3410, "rect", "#6fa8c9"),
    },
    # ---- DDJ-FLX4 (issue #338) -------------------------------------------
    "DDJ-FLX4": {
        # Measured against controllers/hardware/pioneer/DDJ-FLX4/reference.png
        # (2000x1139, flat top-down render) like the CMD Micro: the lit
        # (orange) buttons and pad outlines as connected components of
        # saturated pixels, the black buttons (4 BEAT/EXIT, CUE/LOOP CALL,
        # SHIFT, CUE, PLAY/PAUSE, LOAD, BROWSE, FX SELECT, BEAT </>) as
        # components of near-black pixels; each box crop-checked. The two
        # CUE/LOOP CALL and two BEAT buttons touch through a printed line, so
        # their shared component was split at the button pitch. Identity:
        # the MIDI Message List PDF's Fig. callouts (1-1 PLAY/PAUSE ... 5-4
        # SAMPLER MODE, 3-6 CH CUE, 4-2/4-3 LOAD deck 1/2). The PDF gives
        # the pad grid one callout (5-5); pads 1-4 are the top row, 5-8 the
        # bottom, as the DDJ-800 PDF's per-pad callouts number them. Right
        # deck (deck 2) entries carry " (R)", pads included
        # (_RIGHT_GRID_DECKS), measured on the right deck itself. Jog wheels
        # and the two mixer CUE buttons are display/side markers; continuous
        # controls (faders, knobs) stay out.
        "IN": ControlGeometry(0.0400, 0.1001, 0.0305, 0.0544, "circle", "#e0954a"),
        "OUT": ControlGeometry(0.0920, 0.1001, 0.0305, 0.0544, "circle", "#e0954a"),
        "4 BEAT/EXIT": ControlGeometry(0.1485, 0.1089, 0.0210, 0.0369, "circle", "#e0954a"),
        "CUE/LOOP CALL <": ControlGeometry(0.2025, 0.1133, 0.0185, 0.0325, "circle", "#7a8aa0"),
        "CUE/LOOP CALL >": ControlGeometry(0.2455, 0.1133, 0.0185, 0.0325, "circle", "#7a8aa0"),
        "BEAT SYNC": ControlGeometry(0.2895, 0.1045, 0.0260, 0.0457, "circle", "#4a90d9"),
        "Jog wheel": ControlGeometry(0.0355, 0.1782, 0.2815, 0.4934, "circle", "#586b82"),
        "SHIFT": ControlGeometry(0.0485, 0.6664, 0.0165, 0.0290, "rect", "#5f6b7a"),
        "HOT CUE MODE": ControlGeometry(0.0950, 0.7234, 0.0350, 0.0219, "rect", "#7a8aa0"),
        "PAD FX 1 MODE": ControlGeometry(0.1400, 0.7234, 0.0350, 0.0219, "rect", "#7a8aa0"),
        "BEAT JUMP MODE": ControlGeometry(0.1850, 0.7234, 0.0350, 0.0219, "rect", "#7a8aa0"),
        "SAMPLER MODE": ControlGeometry(0.2305, 0.7234, 0.0345, 0.0219, "rect", "#7a8aa0"),
        "CUE": ControlGeometry(0.0325, 0.7340, 0.0465, 0.0817, "circle", "#e0954a"),
        "PLAY/PAUSE": ControlGeometry(0.0325, 0.8341, 0.0465, 0.0817, "circle", "#3ea86b"),
        "Pad 1": ControlGeometry(0.0950, 0.7849, 0.0350, 0.0615, "rect", "#e0708f"),
        "Pad 2": ControlGeometry(0.1400, 0.7849, 0.0350, 0.0615, "rect", "#e0708f"),
        "Pad 3": ControlGeometry(0.1850, 0.7849, 0.0355, 0.0615, "rect", "#e0708f"),
        "Pad 4": ControlGeometry(0.2300, 0.7849, 0.0355, 0.0615, "rect", "#e0708f"),
        "Pad 5": ControlGeometry(0.0950, 0.8639, 0.0350, 0.0615, "rect", "#e0708f"),
        "Pad 6": ControlGeometry(0.1400, 0.8639, 0.0350, 0.0615, "rect", "#e0708f"),
        "Pad 7": ControlGeometry(0.1850, 0.8639, 0.0355, 0.0615, "rect", "#e0708f"),
        "Pad 8": ControlGeometry(0.2300, 0.8639, 0.0355, 0.0615, "rect", "#e0708f"),
        "CH CUE": ControlGeometry(0.4445, 0.5944, 0.0295, 0.0237, "rect", "#e0954a"),
        "CH CUE (R)": ControlGeometry(0.5260, 0.5944, 0.0295, 0.0237, "rect", "#e0954a"),
        "LOAD DECK 1": ControlGeometry(0.4180, 0.0799, 0.0315, 0.0272, "rect", "#7a8aa0"),
        "LOAD DECK 2": ControlGeometry(0.5500, 0.0799, 0.0315, 0.0272, "rect", "#7a8aa0"),
        "BROWSE": ControlGeometry(0.4820, 0.0500, 0.0355, 0.0623, "circle", "#7a8aa0"),
        "MASTER CUE": ControlGeometry(0.6010, 0.2432, 0.0295, 0.0237, "rect", "#e0954a"),
        "SMART CFX": ControlGeometry(0.3735, 0.4987, 0.0215, 0.0369, "circle", "#e0954a"),
        "SMART FADER": ControlGeometry(0.3735, 0.8007, 0.0215, 0.0369, "circle", "#e0954a"),
        "FX SELECT": ControlGeometry(0.5995, 0.5031, 0.0320, 0.0272, "rect", "#7a8aa0"),
        "BEAT <": ControlGeometry(0.5895, 0.5926, 0.0210, 0.0272, "rect", "#7a8aa0"),
        "BEAT >": ControlGeometry(0.6205, 0.5926, 0.0210, 0.0272, "rect", "#7a8aa0"),
        "FX ON/OFF": ControlGeometry(0.6030, 0.7963, 0.0255, 0.0457, "circle", "#e0954a"),
        "IN (R)": ControlGeometry(0.6795, 0.1001, 0.0305, 0.0544, "circle", "#e0954a"),
        "OUT (R)": ControlGeometry(0.7315, 0.1001, 0.0305, 0.0544, "circle", "#e0954a"),
        "4 BEAT/EXIT (R)": ControlGeometry(0.7880, 0.1089, 0.0210, 0.0369, "circle", "#e0954a"),
        "CUE/LOOP CALL < (R)": ControlGeometry(0.8425, 0.1133, 0.0185, 0.0325, "circle", "#7a8aa0"),
        "CUE/LOOP CALL > (R)": ControlGeometry(0.8850, 0.1133, 0.0185, 0.0325, "circle", "#7a8aa0"),
        "BEAT SYNC (R)": ControlGeometry(0.9290, 0.1045, 0.0260, 0.0457, "circle", "#4a90d9"),
        "Jog wheel (R)": ControlGeometry(0.6755, 0.1782, 0.2815, 0.4934, "circle", "#586b82"),
        "SHIFT (R)": ControlGeometry(0.6880, 0.6664, 0.0165, 0.0290, "rect", "#5f6b7a"),
        "HOT CUE MODE (R)": ControlGeometry(0.7350, 0.7234, 0.0350, 0.0219, "rect", "#7a8aa0"),
        "PAD FX 1 MODE (R)": ControlGeometry(0.7800, 0.7234, 0.0350, 0.0219, "rect", "#7a8aa0"),
        "BEAT JUMP MODE (R)": ControlGeometry(0.8250, 0.7234, 0.0350, 0.0219, "rect", "#7a8aa0"),
        "SAMPLER MODE (R)": ControlGeometry(0.8700, 0.7234, 0.0345, 0.0219, "rect", "#7a8aa0"),
        "CUE (R)": ControlGeometry(0.6710, 0.7340, 0.0465, 0.0817, "circle", "#e0954a"),
        "PLAY/PAUSE (R)": ControlGeometry(0.6715, 0.8341, 0.0465, 0.0817, "circle", "#3ea86b"),
        "Pad 1 (R)": ControlGeometry(0.7345, 0.7849, 0.0350, 0.0615, "rect", "#e0708f"),
        "Pad 2 (R)": ControlGeometry(0.7795, 0.7849, 0.0350, 0.0615, "rect", "#e0708f"),
        "Pad 3 (R)": ControlGeometry(0.8245, 0.7849, 0.0355, 0.0615, "rect", "#e0708f"),
        "Pad 4 (R)": ControlGeometry(0.8700, 0.7849, 0.0355, 0.0615, "rect", "#e0708f"),
        "Pad 5 (R)": ControlGeometry(0.7345, 0.8639, 0.0350, 0.0615, "rect", "#e0708f"),
        "Pad 6 (R)": ControlGeometry(0.7795, 0.8639, 0.0350, 0.0615, "rect", "#e0708f"),
        "Pad 7 (R)": ControlGeometry(0.8245, 0.8639, 0.0355, 0.0615, "rect", "#e0708f"),
        "Pad 8 (R)": ControlGeometry(0.8700, 0.8639, 0.0355, 0.0615, "rect", "#e0708f"),
        # v0.50.62: the knobs and faders its MIDI Message List names (`continuous_controls`), measured
        # on reference.png (2000 px wide) and checked overlaid on it. Front-panel knobs aren't on the photo.
        "TRIM · Deck 1": ControlGeometry(0.4459, 0.1428, 0.0266, 0.0467, "circle", "#8a8f99"),
        "TRIM · Deck 2": ControlGeometry(0.5271, 0.1428, 0.0266, 0.0467, "circle", "#8a8f99"),
        "EQ HI · Deck 1": ControlGeometry(0.4415, 0.2225, 0.0354, 0.0622, "circle", "#8a8f99"),
        "EQ HI · Deck 2": ControlGeometry(0.5227, 0.2225, 0.0354, 0.0622, "circle", "#8a8f99"),
        "EQ MID · Deck 1": ControlGeometry(0.4415, 0.3100, 0.0354, 0.0622, "circle", "#8a8f99"),
        "EQ MID · Deck 2": ControlGeometry(0.5227, 0.3100, 0.0354, 0.0622, "circle", "#8a8f99"),
        "EQ LOW · Deck 1": ControlGeometry(0.4415, 0.3974, 0.0354, 0.0622, "circle", "#8a8f99"),
        "EQ LOW · Deck 2": ControlGeometry(0.5227, 0.3974, 0.0354, 0.0622, "circle", "#8a8f99"),
        "CFX · Deck 1": ControlGeometry(0.4415, 0.4849, 0.0354, 0.0622, "circle", "#8a8f99"),
        "CFX · Deck 2": ControlGeometry(0.5227, 0.4849, 0.0354, 0.0622, "circle", "#8a8f99"),
        "MIC LEVEL": ControlGeometry(0.3688, 0.3166, 0.0301, 0.0529, "circle", "#8a8f99"),
        "HEADPHONE MIX": ControlGeometry(0.3688, 0.5985, 0.0301, 0.0529, "circle", "#8a8f99"),
        "HEADPHONE LEVEL": ControlGeometry(0.3688, 0.6898, 0.0301, 0.0529, "circle", "#8a8f99"),
        "MASTER LEVEL": ControlGeometry(0.5980, 0.1369, 0.0354, 0.0622, "circle", "#8a8f99"),
        "LEVEL/DEPTH": ControlGeometry(0.5980, 0.6832, 0.0354, 0.0622, "circle", "#8a8f99"),
        "CH FADER · Deck 1": ControlGeometry(0.4357, 0.6696, 0.0472, 0.1614, "rect", "#6fa8c9"),
        "CH FADER · Deck 2": ControlGeometry(0.5172, 0.6696, 0.0472, 0.1614, "rect", "#6fa8c9"),
        "CROSSFADER": ControlGeometry(0.4519, 0.8776, 0.0974, 0.0933, "rect", "#6fa8c9"),
        "TEMPO": ControlGeometry(0.2860, 0.6690, 0.0370, 0.2390, "rect", "#6fa8c9"),
        "TEMPO (R)": ControlGeometry(0.9240, 0.6690, 0.0370, 0.2390, "rect", "#6fa8c9"),
    },
    # ---- end DDJ-FLX4 -----------------------------------------------------
    # ---- DDJ-S1 ----------------------------------------------------------
    "DDJ-S1": {
        # Measured against controllers/hardware/pioneer/DDJ-S1/reference.png
        # (2000x945, flat top-down photo, after process_controller_images):
        # the lit buttons (HOT CUE, REC MODE, LOOP IN/OUT, RELOOP/EXIT, REV,
        # SLIP, VINYL, MASTER TEMPO, SYNC, FX ON/OFF, CRATES/FILES/BROWSE/
        # PREPARE) as connected components of saturated pixels; the dark
        # and silver ones (LOOP SELECT, AUTO LOOP, TEMPO RANGE, LOAD, BACK,
        # LOAD PREPARE, AREA MOVE, the BROWSE knob, TAP, CUE, PLAY/PAUSE)
        # from 4x crops, each box overlay-checked. Identity: the printed
        # panel labels and the manual's callouts. Deck B entries carry
        # " (R)", FX2 too (channel 4); jog wheels are display markers.
        "HOT CUE 1": ControlGeometry(0.0430, 0.1937, 0.0195, 0.0254, "rect", "#e0954a"),
        "HOT CUE 2": ControlGeometry(0.0435, 0.2550, 0.0190, 0.0254, "rect", "#e0954a"),
        "HOT CUE 3": ControlGeometry(0.0435, 0.3153, 0.0190, 0.0254, "rect", "#e0954a"),
        "HOT CUE 4": ControlGeometry(0.0435, 0.3767, 0.0195, 0.0254, "rect", "#e0954a"),
        "HOT CUE 5": ControlGeometry(0.0435, 0.4370, 0.0195, 0.0254, "rect", "#e0954a"),
        "REC MODE": ControlGeometry(0.0475, 0.4995, 0.0115, 0.0233, "rect", "#e0954a"),
        "LOOP IN": ControlGeometry(0.1050, 0.3386, 0.0200, 0.0402, "circle", "#e0954a"),
        "LOOP OUT": ControlGeometry(0.1370, 0.3386, 0.0200, 0.0402, "circle", "#e0954a"),
        "RELOOP/EXIT": ControlGeometry(0.1780, 0.3481, 0.0170, 0.0212, "rect", "#e0954a"),
        "LOOP SELECT": ControlGeometry(0.2120, 0.3460, 0.0110, 0.0233, "rect", "#7a8aa0"),
        "AUTO LOOP": ControlGeometry(0.2450, 0.3333, 0.0250, 0.0487, "circle", "#7a8aa0"),
        "CENSOR": ControlGeometry(0.0800, 0.4063, 0.0195, 0.0265, "rect", "#d9534f"),
        "SLIP": ControlGeometry(0.2750, 0.4074, 0.0180, 0.0243, "rect", "#d9534f"),
        "VINYL": ControlGeometry(0.3090, 0.2984, 0.0195, 0.0265, "rect", "#4a90d9"),
        "TEMPO RANGE": ControlGeometry(0.3130, 0.3767, 0.0110, 0.0233, "rect", "#7a8aa0"),
        "MASTER TEMPO": ControlGeometry(0.3125, 0.4370, 0.0125, 0.0254, "rect", "#d9534f"),
        "LOAD": ControlGeometry(0.3095, 0.0487, 0.0180, 0.0275, "rect", "#4a90d9"),
        "CUE": ControlGeometry(0.0335, 0.6889, 0.0380, 0.0804, "circle", "#e0954a"),
        "PLAY/PAUSE": ControlGeometry(0.0335, 0.8095, 0.0380, 0.0804, "circle", "#3ea86b"),
        "SYNC": ControlGeometry(0.2670, 0.8497, 0.0190, 0.0265, "rect", "#e0954a"),
        "Jog wheel": ControlGeometry(0.0785, 0.4127, 0.2100, 0.4444, "circle", "#586b82"),
        "HOT CUE 1 (R)": ControlGeometry(0.6335, 0.1937, 0.0190, 0.0254, "rect", "#e0954a"),
        "HOT CUE 2 (R)": ControlGeometry(0.6335, 0.2540, 0.0190, 0.0265, "rect", "#e0954a"),
        "HOT CUE 3 (R)": ControlGeometry(0.6335, 0.3153, 0.0190, 0.0254, "rect", "#e0954a"),
        "HOT CUE 4 (R)": ControlGeometry(0.6335, 0.3767, 0.0190, 0.0243, "rect", "#e0954a"),
        "HOT CUE 5 (R)": ControlGeometry(0.6335, 0.4370, 0.0190, 0.0243, "rect", "#e0954a"),
        "REC MODE (R)": ControlGeometry(0.6370, 0.4984, 0.0115, 0.0243, "rect", "#e0954a"),
        "LOOP IN (R)": ControlGeometry(0.6940, 0.3386, 0.0200, 0.0402, "circle", "#e0954a"),
        "LOOP OUT (R)": ControlGeometry(0.7260, 0.3376, 0.0200, 0.0413, "circle", "#e0954a"),
        "RELOOP/EXIT (R)": ControlGeometry(0.7675, 0.3481, 0.0170, 0.0212, "rect", "#e0954a"),
        "LOOP SELECT (R)": ControlGeometry(0.8020, 0.3460, 0.0110, 0.0233, "rect", "#7a8aa0"),
        "AUTO LOOP (R)": ControlGeometry(0.8360, 0.3333, 0.0250, 0.0487, "circle", "#7a8aa0"),
        "CENSOR (R)": ControlGeometry(0.6690, 0.4063, 0.0195, 0.0254, "rect", "#d9534f"),
        "SLIP (R)": ControlGeometry(0.8635, 0.4063, 0.0190, 0.0254, "rect", "#d9534f"),
        "VINYL (R)": ControlGeometry(0.9005, 0.2974, 0.0195, 0.0265, "rect", "#4a90d9"),
        "TEMPO RANGE (R)": ControlGeometry(0.9045, 0.3767, 0.0110, 0.0233, "rect", "#7a8aa0"),
        "MASTER TEMPO (R)": ControlGeometry(0.9035, 0.4370, 0.0120, 0.0254, "rect", "#d9534f"),
        "LOAD (R)": ControlGeometry(0.6345, 0.0487, 0.0180, 0.0275, "rect", "#4a90d9"),
        "CUE (R)": ControlGeometry(0.6240, 0.6868, 0.0380, 0.0804, "circle", "#e0954a"),
        "PLAY/PAUSE (R)": ControlGeometry(0.6240, 0.8074, 0.0380, 0.0804, "circle", "#3ea86b"),
        "SYNC (R)": ControlGeometry(0.8570, 0.8519, 0.0195, 0.0254, "rect", "#e0954a"),
        "Jog wheel (R)": ControlGeometry(0.6685, 0.4106, 0.2100, 0.4444, "circle", "#586b82"),
        "FX ON/OFF": ControlGeometry(0.3665, 0.4593, 0.0195, 0.0413, "circle", "#e0954a"),
        "TAP": ControlGeometry(0.3675, 0.5323, 0.0180, 0.0381, "circle", "#7a8aa0"),
        "FX ON/OFF (R)": ControlGeometry(0.5755, 0.4593, 0.0195, 0.0413, "circle", "#e0954a"),
        "TAP (R)": ControlGeometry(0.5765, 0.5323, 0.0180, 0.0381, "circle", "#7a8aa0"),
        "CRATES": ControlGeometry(0.3555, 0.0508, 0.0120, 0.0254, "rect", "#e0954a"),
        "FILES": ControlGeometry(0.3845, 0.0508, 0.0120, 0.0254, "rect", "#e0954a"),
        "BACK": ControlGeometry(0.4250, 0.0508, 0.0180, 0.0233, "rect", "#7a8aa0"),
        "BROWSE (push)": ControlGeometry(0.4680, 0.0190, 0.0320, 0.0677, "circle", "#7a8aa0"),
        "AREA MOVE": ControlGeometry(0.4715, 0.1365, 0.0180, 0.0233, "rect", "#7a8aa0"),
        "LOAD PREPARE": ControlGeometry(0.5175, 0.0508, 0.0180, 0.0233, "rect", "#7a8aa0"),
        "BROWSE": ControlGeometry(0.5660, 0.0508, 0.0120, 0.0254, "rect", "#e0954a"),
        "PREPARE": ControlGeometry(0.5950, 0.0508, 0.0120, 0.0254, "rect", "#e0954a"),
        # v0.50.63: the knobs, faders and NEEDLE SEARCH strips of the unit's capture (`continuous_controls`),
        # measured on reference.png and checked overlaid on it.
        "TRIM · Deck 1": ControlGeometry(0.4241, 0.1266, 0.0206, 0.0435, "circle", "#8a8f99"),
        "TRIM · Deck 2": ControlGeometry(0.5162, 0.1266, 0.0206, 0.0435, "circle", "#8a8f99"),
        "EQ HI · Deck 1": ControlGeometry(0.4230, 0.2040, 0.0229, 0.0484, "circle", "#8a8f99"),
        "EQ HI · Deck 2": ControlGeometry(0.5151, 0.2040, 0.0229, 0.0484, "circle", "#8a8f99"),
        "EQ MID · Deck 1": ControlGeometry(0.4230, 0.2862, 0.0229, 0.0484, "circle", "#8a8f99"),
        "EQ MID · Deck 2": ControlGeometry(0.5151, 0.2862, 0.0229, 0.0484, "circle", "#8a8f99"),
        "EQ LOW · Deck 1": ControlGeometry(0.4230, 0.3685, 0.0229, 0.0484, "circle", "#8a8f99"),
        "EQ LOW · Deck 2": ControlGeometry(0.5151, 0.3685, 0.0229, 0.0484, "circle", "#8a8f99"),
        "FX1 LEVEL/DEPTH": ControlGeometry(0.3645, 0.3694, 0.0219, 0.0464, "circle", "#8a8f99"),
        "FX2 LEVEL/DEPTH (R)": ControlGeometry(0.5747, 0.3694, 0.0219, 0.0464, "circle", "#8a8f99"),
        "CH FADER · Deck 1": ControlGeometry(0.4166, 0.5354, 0.0366, 0.1572, "rect", "#6fa8c9"),
        "CH FADER · Deck 2": ControlGeometry(0.5087, 0.5354, 0.0366, 0.1572, "rect", "#6fa8c9"),
        "CROSSFADER": ControlGeometry(0.4429, 0.8256, 0.0754, 0.0822, "rect", "#6fa8c9"),
        "TEMPO": ControlGeometry(0.3070, 0.5140, 0.0290, 0.3700, "rect", "#6fa8c9"),
        "TEMPO (R)": ControlGeometry(0.8990, 0.5140, 0.0310, 0.3700, "rect", "#6fa8c9"),
        "NEEDLE SEARCH": ControlGeometry(0.0890, 0.2110, 0.2000, 0.0530, "rect", "#6fa8c9"),
        "NEEDLE SEARCH (R)": ControlGeometry(0.6790, 0.2110, 0.1960, 0.0530, "rect", "#6fa8c9"),
        # the rest of its capture's knobs, encoders and switches, measured on the photo
        "VINYL SPEED ADJUST · Deck 1": ControlGeometry(0.3056, 0.2050, 0.0225, 0.0476, "circle", "#8a8f99"),
        "VINYL SPEED ADJUST · Deck 2": ControlGeometry(0.9006, 0.2037, 0.0225, 0.0476, "circle", "#8a8f99"),
        "FX1 CH SELECT": ControlGeometry(0.3650, 0.1310, 0.0175, 0.0370, "circle", "#8a8f99"),
        "FX2 CH SELECT (R)": ControlGeometry(0.5763, 0.1310, 0.0175, 0.0370, "circle", "#8a8f99"),
        "FX1 EFFECT SELECT": ControlGeometry(0.3669, 0.2077, 0.0187, 0.0397, "circle", "#8a8f99"),
        "FX2 EFFECT SELECT (R)": ControlGeometry(0.5769, 0.2077, 0.0187, 0.0397, "circle", "#8a8f99"),
        "FX1 PARAMETER": ControlGeometry(0.3663, 0.2923, 0.0187, 0.0397, "circle", "#8a8f99"),
        "FX2 PARAMETER (R)": ControlGeometry(0.5763, 0.2923, 0.0187, 0.0397, "circle", "#8a8f99"),
        "FADER START · Deck 1": ControlGeometry(0.4250, 0.7341, 0.0131, 0.0304, "rect", "#6fa8c9"),
        "FADER START · Deck 2": ControlGeometry(0.5212, 0.7341, 0.0131, 0.0304, "rect", "#6fa8c9"),
        "C.F.REV": ControlGeometry(0.4556, 0.7341, 0.0131, 0.0304, "rect", "#6fa8c9"),
        "CROSSFADER CURVE": ControlGeometry(0.4881, 0.7341, 0.0131, 0.0304, "rect", "#6fa8c9"),
    },
    # ---- end DDJ-S1 -------------------------------------------------------
    # ---- DDJ-800 (issue #338) ----------------------------------------------
    "DDJ-800": {
        # Measured against controllers/hardware/pioneer/DDJ-800/reference.png
        # (2000x1059) the same way: saturated components for the lit IN/OUT,
        # RELOOP/EXIT, QUANTIZE, SLIP, SLIP REVERSE, KEY SYNC, pad-mode
        # buttons, pads and mixer CUE buttons; near-black components and
        # grid-overlay crops for the rest. Identity: the MIDI Message List
        # PDF's callouts (D1-D21, P1-P12, B1/B3/B4, F2-F7/F11, M7-1/M7-2,
        # M9). The left deck answers to decks 1/3 and the right one to 2/4
        # (the LOAD rows' "deck1/3 selected on left deck"); right-deck
        # entries carry " (R)". LOAD, PAGE </> and LINE/PHONO (a rear
        # switch) have no catalog entry or no top-view position.
        "LOOP IN": ControlGeometry(0.0370, 0.1039, 0.0200, 0.0378, "circle", "#e0954a"),
        "LOOP OUT": ControlGeometry(0.0765, 0.1039, 0.0200, 0.0378, "circle", "#e0954a"),
        "RELOOP/EXIT": ControlGeometry(0.1225, 0.1039, 0.0190, 0.0359, "circle", "#e0954a"),
        "QUANTIZE": ControlGeometry(0.1670, 0.1133, 0.0285, 0.0189, "rect", "#d9534f"),
        "CUE/LOOP CALL <": ControlGeometry(0.2085, 0.1086, 0.0150, 0.0283, "circle", "#7a8aa0"),
        "CUE/LOOP CALL >": ControlGeometry(0.2410, 0.1086, 0.0150, 0.0283, "circle", "#7a8aa0"),
        "DELETE": ControlGeometry(0.2735, 0.1076, 0.0165, 0.0293, "circle", "#7a8aa0"),
        "MEMORY": ControlGeometry(0.3085, 0.1086, 0.0150, 0.0283, "circle", "#7a8aa0"),
        "SLIP REVERSE": ControlGeometry(0.0355, 0.1889, 0.0380, 0.0189, "rect", "#d9534f"),
        "SLIP": ControlGeometry(0.0355, 0.2531, 0.0285, 0.0189, "rect", "#d9534f"),
        "Jog wheel": ControlGeometry(0.0545, 0.2030, 0.2535, 0.4797, "circle", "#586b82"),
        "BEAT SYNC": ControlGeometry(0.3185, 0.3097, 0.0170, 0.0321, "circle", "#4a90d9"),
        "KEY SYNC": ControlGeometry(0.3185, 0.3787, 0.0165, 0.0312, "circle", "#4a90d9"),
        "TEMPO RANGE": ControlGeometry(0.3195, 0.4523, 0.0150, 0.0274, "circle", "#7a8aa0"),
        "MASTER TEMPO": ControlGeometry(0.3195, 0.5024, 0.0150, 0.0274, "circle", "#d9534f"),
        "SHIFT": ControlGeometry(0.0325, 0.5940, 0.0320, 0.0321, "rect", "#5f6b7a"),
        "SEARCH <": ControlGeometry(0.0285, 0.6657, 0.0200, 0.0359, "circle", "#7a8aa0"),
        "SEARCH >": ControlGeometry(0.0535, 0.6657, 0.0200, 0.0359, "circle", "#7a8aa0"),
        "HOT CUE MODE": ControlGeometry(0.0925, 0.7195, 0.0255, 0.0189, "rect", "#7a8aa0"),
        "PAD FX MODE": ControlGeometry(0.1275, 0.7195, 0.0255, 0.0189, "rect", "#7a8aa0"),
        "BEAT JUMP MODE": ControlGeometry(0.1625, 0.7195, 0.0255, 0.0189, "rect", "#7a8aa0"),
        "SAMPLER MODE": ControlGeometry(0.1975, 0.7195, 0.0255, 0.0189, "rect", "#7a8aa0"),
        "CUE": ControlGeometry(0.0250, 0.7347, 0.0540, 0.1020, "circle", "#e0954a"),
        "PLAY/PAUSE": ControlGeometry(0.0250, 0.8527, 0.0540, 0.1010, "circle", "#3ea86b"),
        "Pad 1": ControlGeometry(0.0925, 0.7838, 0.0380, 0.0718, "rect", "#e0708f"),
        "Pad 2": ControlGeometry(0.1390, 0.7838, 0.0375, 0.0718, "rect", "#e0708f"),
        "Pad 3": ControlGeometry(0.1855, 0.7838, 0.0375, 0.0718, "rect", "#e0708f"),
        "Pad 4": ControlGeometry(0.2320, 0.7838, 0.0375, 0.0718, "rect", "#e0708f"),
        "Pad 5": ControlGeometry(0.0925, 0.8716, 0.0380, 0.0718, "rect", "#e0708f"),
        "Pad 6": ControlGeometry(0.1390, 0.8716, 0.0375, 0.0718, "rect", "#e0708f"),
        "Pad 7": ControlGeometry(0.1855, 0.8716, 0.0375, 0.0718, "rect", "#e0708f"),
        "Pad 8": ControlGeometry(0.2320, 0.8716, 0.0375, 0.0718, "rect", "#e0708f"),
        "BROWSE": ControlGeometry(0.4800, 0.0954, 0.0400, 0.0755, "circle", "#7a8aa0"),
        "BACK": ControlGeometry(0.4785, 0.1974, 0.0170, 0.0217, "rect", "#7a8aa0"),
        "VIEW": ControlGeometry(0.5040, 0.1974, 0.0170, 0.0217, "rect", "#7a8aa0"),
        "MASTER CUE": ControlGeometry(0.6005, 0.2238, 0.0375, 0.0189, "rect", "#e0954a"),
        "HEADPHONES CUE": ControlGeometry(0.4255, 0.6128, 0.0375, 0.0189, "rect", "#e0954a"),
        "HEADPHONES CUE (R)": ControlGeometry(0.5370, 0.6128, 0.0375, 0.0189, "rect", "#e0954a"),
        "COLOR FX D-ECHO": ControlGeometry(0.3585, 0.5212, 0.0180, 0.0283, "rect", "#7a8aa0"),
        "COLOR FX PITCH": ControlGeometry(0.3850, 0.5212, 0.0185, 0.0283, "rect", "#7a8aa0"),
        "COLOR FX NOISE": ControlGeometry(0.3585, 0.5694, 0.0180, 0.0283, "rect", "#7a8aa0"),
        "COLOR FX FILTER": ControlGeometry(0.3850, 0.5694, 0.0185, 0.0283, "rect", "#7a8aa0"),
        "BEAT <": ControlGeometry(0.5995, 0.4457, 0.0170, 0.0217, "rect", "#7a8aa0"),
        "BEAT >": ControlGeometry(0.6220, 0.4457, 0.0170, 0.0217, "rect", "#7a8aa0"),
        "BEAT FX ON/OFF": ControlGeometry(0.6010, 0.7696, 0.0360, 0.0680, "circle", "#4a90d9"),
        "LOOP IN (R)": ControlGeometry(0.6750, 0.1039, 0.0200, 0.0378, "circle", "#e0954a"),
        "LOOP OUT (R)": ControlGeometry(0.7145, 0.1039, 0.0200, 0.0378, "circle", "#e0954a"),
        "RELOOP/EXIT (R)": ControlGeometry(0.7605, 0.1039, 0.0190, 0.0359, "circle", "#e0954a"),
        "QUANTIZE (R)": ControlGeometry(0.8045, 0.1133, 0.0285, 0.0189, "rect", "#d9534f"),
        "CUE/LOOP CALL < (R)": ControlGeometry(0.8465, 0.1086, 0.0150, 0.0283, "circle", "#7a8aa0"),
        "CUE/LOOP CALL > (R)": ControlGeometry(0.8790, 0.1086, 0.0150, 0.0283, "circle", "#7a8aa0"),
        "DELETE (R)": ControlGeometry(0.9115, 0.1076, 0.0165, 0.0293, "circle", "#7a8aa0"),
        "MEMORY (R)": ControlGeometry(0.9465, 0.1086, 0.0150, 0.0283, "circle", "#7a8aa0"),
        "SLIP REVERSE (R)": ControlGeometry(0.6735, 0.1889, 0.0380, 0.0189, "rect", "#d9534f"),
        "SLIP (R)": ControlGeometry(0.6735, 0.2531, 0.0285, 0.0189, "rect", "#d9534f"),
        "Jog wheel (R)": ControlGeometry(0.6925, 0.2030, 0.2535, 0.4797, "circle", "#586b82"),
        "BEAT SYNC (R)": ControlGeometry(0.9560, 0.3097, 0.0170, 0.0321, "circle", "#4a90d9"),
        "KEY SYNC (R)": ControlGeometry(0.9560, 0.3787, 0.0165, 0.0312, "circle", "#4a90d9"),
        "TEMPO RANGE (R)": ControlGeometry(0.9570, 0.4523, 0.0150, 0.0274, "circle", "#7a8aa0"),
        "MASTER TEMPO (R)": ControlGeometry(0.9570, 0.5024, 0.0150, 0.0274, "circle", "#d9534f"),
        "SHIFT (R)": ControlGeometry(0.6705, 0.5940, 0.0320, 0.0321, "rect", "#5f6b7a"),
        "SEARCH < (R)": ControlGeometry(0.6665, 0.6657, 0.0200, 0.0359, "circle", "#7a8aa0"),
        "SEARCH > (R)": ControlGeometry(0.6915, 0.6657, 0.0200, 0.0359, "circle", "#7a8aa0"),
        "HOT CUE MODE (R)": ControlGeometry(0.7300, 0.7195, 0.0255, 0.0189, "rect", "#7a8aa0"),
        "PAD FX MODE (R)": ControlGeometry(0.7655, 0.7195, 0.0255, 0.0189, "rect", "#7a8aa0"),
        "BEAT JUMP MODE (R)": ControlGeometry(0.8005, 0.7195, 0.0255, 0.0189, "rect", "#7a8aa0"),
        "SAMPLER MODE (R)": ControlGeometry(0.8355, 0.7195, 0.0255, 0.0189, "rect", "#7a8aa0"),
        "CUE (R)": ControlGeometry(0.6630, 0.7347, 0.0540, 0.1020, "circle", "#e0954a"),
        "PLAY/PAUSE (R)": ControlGeometry(0.6630, 0.8527, 0.0540, 0.1010, "circle", "#3ea86b"),
        "Pad 1 (R)": ControlGeometry(0.7305, 0.7838, 0.0380, 0.0718, "rect", "#e0708f"),
        "Pad 2 (R)": ControlGeometry(0.7770, 0.7838, 0.0375, 0.0718, "rect", "#e0708f"),
        "Pad 3 (R)": ControlGeometry(0.8235, 0.7838, 0.0375, 0.0718, "rect", "#e0708f"),
        "Pad 4 (R)": ControlGeometry(0.8700, 0.7838, 0.0375, 0.0718, "rect", "#e0708f"),
        "Pad 5 (R)": ControlGeometry(0.7305, 0.8716, 0.0380, 0.0718, "rect", "#e0708f"),
        "Pad 6 (R)": ControlGeometry(0.7770, 0.8716, 0.0375, 0.0718, "rect", "#e0708f"),
        "Pad 7 (R)": ControlGeometry(0.8235, 0.8716, 0.0375, 0.0718, "rect", "#e0708f"),
        "Pad 8 (R)": ControlGeometry(0.8700, 0.8716, 0.0375, 0.0718, "rect", "#e0708f"),
        # v0.50.22: the channel input switches (PHONO/LINE) above each TRIM.
        "LINE/PHONO SW": ControlGeometry(0.4288, 0.1556, 0.0296, 0.0236, "rect", "#7a8aa0"),
        "LINE/PHONO SW (R)": ControlGeometry(0.5424, 0.1556, 0.0272, 0.0236, "rect", "#7a8aa0"),
        # v0.50.62: the knobs and faders its MIDI Message List names (`continuous_controls`), measured
        # on reference.png (2000 px wide) and checked overlaid on it. Front-panel knobs aren't on the photo.
        "GAIN (TRIM) · Deck 1": ControlGeometry(0.4330, 0.2119, 0.0219, 0.0414, "circle", "#8a8f99"),
        "GAIN (TRIM) · Deck 2": ControlGeometry(0.5446, 0.2119, 0.0219, 0.0414, "circle", "#8a8f99"),
        "EQ HI · Deck 1": ControlGeometry(0.4321, 0.2879, 0.0238, 0.0449, "circle", "#8a8f99"),
        "EQ HI · Deck 2": ControlGeometry(0.5437, 0.2879, 0.0238, 0.0449, "circle", "#8a8f99"),
        "EQ MID · Deck 1": ControlGeometry(0.4321, 0.3699, 0.0238, 0.0449, "circle", "#8a8f99"),
        "EQ MID · Deck 2": ControlGeometry(0.5437, 0.3699, 0.0238, 0.0449, "circle", "#8a8f99"),
        "EQ LOW · Deck 1": ControlGeometry(0.4321, 0.4520, 0.0238, 0.0449, "circle", "#8a8f99"),
        "EQ LOW · Deck 2": ControlGeometry(0.5437, 0.4520, 0.0238, 0.0449, "circle", "#8a8f99"),
        "COLOR FX Parameter · Deck 1": ControlGeometry(0.4307, 0.5335, 0.0265, 0.0501, "circle", "#8a8f99"),
        "COLOR FX Parameter · Deck 2": ControlGeometry(0.5423, 0.5335, 0.0265, 0.0501, "circle", "#8a8f99"),
        "SAMPLER VOL": ControlGeometry(0.4874, 0.4507, 0.0251, 0.0475, "circle", "#8a8f99"),
        "MIC1 LEVEL": ControlGeometry(0.3711, 0.1973, 0.0192, 0.0363, "circle", "#8a8f99"),
        "MIC2 LEVEL": ControlGeometry(0.3711, 0.2534, 0.0192, 0.0363, "circle", "#8a8f99"),
        "MIC EQ HI": ControlGeometry(0.3711, 0.3073, 0.0192, 0.0363, "circle", "#8a8f99"),
        "MIC EQ LOW": ControlGeometry(0.3711, 0.3622, 0.0192, 0.0363, "circle", "#8a8f99"),
        "MASTER LEVEL": ControlGeometry(0.6079, 0.1386, 0.0219, 0.0414, "circle", "#8a8f99"),
        "BOOTH LEVEL": ControlGeometry(0.6079, 0.2832, 0.0219, 0.0414, "circle", "#8a8f99"),
        "LEVEL/DEPTH": ControlGeometry(0.6079, 0.6933, 0.0219, 0.0414, "circle", "#8a8f99"),
        "HEADPHONES MIXING": ControlGeometry(0.3697, 0.6587, 0.0219, 0.0414, "circle", "#8a8f99"),
        "HEADPHONES LEVEL": ControlGeometry(0.3697, 0.7408, 0.0219, 0.0414, "circle", "#8a8f99"),
        "CH FADER · Deck 1": ControlGeometry(0.4257, 0.6795, 0.0370, 0.1489, "rect", "#6fa8c9"),
        "CH FADER · Deck 2": ControlGeometry(0.5373, 0.6795, 0.0370, 0.1489, "rect", "#6fa8c9"),
        "CROSSFADER": ControlGeometry(0.4570, 0.8845, 0.0857, 0.0648, "rect", "#6fa8c9"),
        "Tempo": ControlGeometry(0.2990, 0.5800, 0.0280, 0.3580, "rect", "#6fa8c9"),
        "Tempo (R)": ControlGeometry(0.9360, 0.5800, 0.0300, 0.3580, "rect", "#6fa8c9"),
    },
    # ---- end DDJ-800 -------------------------------------------------------
    # ---- DDJ-REV5 (issue #339) -------------------------------------------
    "DDJ-REV5": {
        # Measured against controllers/hardware/pioneer/DDJ-REV5/reference.png
        # (2000x1037, flat top-down render): the lit pads, pad-mode, FX
        # SELECT, KEY LOCK, BPM TRANSITION START and headphone CUE outlines
        # are connected components of saturated pixels (exact pixel bounds);
        # the unlit buttons, knobs and jogs were read off gridded 2-6x crops.
        # Every marker is tied to its catalog name through the bundled MIDI
        # Message List's Fig. callouts (page 1) and its assignment table,
        # rendered at 300 DPI: D1 PLAY/PAUSE, D2 CUE, D5 TEMPO RANGE, D6 KEY
        # LOCK, D7 SYNC, D9 BPM TRANSITION SELECT, D10 BPM TRANSITION START,
        # D12 LOOP 1/2X, D13 LOOP 2X, D14 SLIP, D15 CENSOR, D16/D17 KEY -/+,
        # D18 STEMS, B1 BROWSE (the rotary's push), B2 BACK, P1-P4 the pad
        # mode buttons, P5 the pads, E1-E6 FX1-1..FX2-3, E7/E8 BEAT </>,
        # M11/M12 HEADPHONES CUE CH1/CH3 and CH2/CH4, E12 SHIFT (the table
        # prints SHIFT under Fig. "M12", a typo: the figure's E12 callout and
        # the button's own printed label both say SHIFT). The PDF only calls
        # out the left deck; each right-deck control carries the same printed
        # label, so it gets a " (R)" copy, measured on its own (the render's
        # right deck sits ~1270 px right of the left one throughout). Pad
        # order is the printed one (1-4 top row, 5-8 bottom). Left = decks
        # 1/3 and right = decks 2/4, as printed on each jog's centre display.
        # Issue #350 added D24 HOT CUE, D25 SCRATCH BANK and B3 LOAD (one
        # button per side, "LOAD DECK 1/3" / "LOAD DECK 2/4" like DDJ-XP2's),
        # read off 4x crops of the same render (they sit on the KEY -/+
        # columns, so their x matches those entries exactly).
        # Not drawn: CROSSFADER REVERSE (M20) is on the front panel, and the
        # catalog's other controls (AUTO LOOP, DECK 1/3, ...) are out of its
        # scope (see catalog/ddj_rev5.py). Colors follow the other
        # Pioneer blocks: green PLAY, amber CUE/loop, blue SYNC/transition,
        # purple STEMS (as DDJ-FLX10's stem buttons), pink pads.
        "Jog wheel": ControlGeometry(0.0395, 0.3394, 0.2860, 0.5419, "circle", "#586b82"),
        "PLAY/PAUSE": ControlGeometry(0.2925, 0.8322, 0.0430, 0.0839, "circle", "#3ea86b"),
        "CUE": ControlGeometry(0.3130, 0.7686, 0.0200, 0.0405, "circle", "#e0954a"),
        "TEMPO RANGE": ControlGeometry(0.0350, 0.1553, 0.0155, 0.0289, "circle", "#4ab8a0"),
        "KEY LOCK": ControlGeometry(0.0650, 0.1553, 0.0150, 0.0289, "circle", "#4ab8a0"),
        "SYNC": ControlGeometry(0.0940, 0.1553, 0.0155, 0.0289, "circle", "#4a90d9"),
        "BPM TRANSITION SELECT": ControlGeometry(0.1830, 0.1610, 0.0245, 0.0174, "rect", "#4a90d9"),
        "BPM TRANSITION START": ControlGeometry(0.2235, 0.1524, 0.0180, 0.0347, "circle", "#4a90d9"),
        "LOOP 1/2X": ControlGeometry(0.1170, 0.2266, 0.0210, 0.0251, "rect", "#e0954a"),
        "LOOP 2X": ControlGeometry(0.1420, 0.2266, 0.0205, 0.0251, "rect", "#e0954a"),
        "SLIP": ControlGeometry(0.2025, 0.2266, 0.0205, 0.0251, "rect", "#e0954a"),
        "CENSOR": ControlGeometry(0.2275, 0.2266, 0.0205, 0.0251, "rect", "#e0954a"),
        "KEY -": ControlGeometry(0.2840, 0.2266, 0.0200, 0.0251, "rect", "#4ab8a0"),
        "KEY +": ControlGeometry(0.3095, 0.2266, 0.0200, 0.0251, "rect", "#4ab8a0"),
        "STEMS": ControlGeometry(0.0355, 0.2816, 0.0455, 0.0251, "rect", "#9b6fd9"),
        "BROWSE": ControlGeometry(0.2900, 0.0636, 0.0330, 0.0656, "circle", "#5f6b7a"),
        "BACK": ControlGeometry(0.2840, 0.1591, 0.0165, 0.0241, "rect", "#5f6b7a"),
        "LOAD DECK 1/3": ControlGeometry(0.3050, 0.1514, 0.0250, 0.0386, "rect", "#5f6b7a"),
        "HOT CUE": ControlGeometry(0.2845, 0.2825, 0.0200, 0.0231, "rect", "#4a90d9"),
        "SCRATCH BANK": ControlGeometry(0.3095, 0.2825, 0.0200, 0.0231, "rect", "#4a90d9"),
        "HOT CUE MODE": ControlGeometry(0.3540, 0.4368, 0.0310, 0.0193, "rect", "#7a8aa0"),
        "ROLL MODE": ControlGeometry(0.3900, 0.4368, 0.0310, 0.0193, "rect", "#7a8aa0"),
        "SAVED LOOP MODE": ControlGeometry(0.4260, 0.4368, 0.0310, 0.0193, "rect", "#7a8aa0"),
        "SAMPLER MODE": ControlGeometry(0.4620, 0.4368, 0.0310, 0.0193, "rect", "#7a8aa0"),
        "HEADPHONES CUE": ControlGeometry(0.6120, 0.6365, 0.0145, 0.0193, "rect", "#e0954a"),
        "Jog wheel (R)": ControlGeometry(0.6745, 0.3394, 0.2860, 0.5419, "circle", "#586b82"),
        "PLAY/PAUSE (R)": ControlGeometry(0.9275, 0.8322, 0.0430, 0.0839, "circle", "#3ea86b"),
        "CUE (R)": ControlGeometry(0.9480, 0.7686, 0.0200, 0.0405, "circle", "#e0954a"),
        "TEMPO RANGE (R)": ControlGeometry(0.6705, 0.1553, 0.0155, 0.0289, "circle", "#4ab8a0"),
        "KEY LOCK (R)": ControlGeometry(0.6995, 0.1553, 0.0155, 0.0289, "circle", "#4ab8a0"),
        "SYNC (R)": ControlGeometry(0.7290, 0.1553, 0.0155, 0.0289, "circle", "#4a90d9"),
        "BPM TRANSITION SELECT (R)": ControlGeometry(0.8180, 0.1610, 0.0245, 0.0174, "rect", "#4a90d9"),
        "BPM TRANSITION START (R)": ControlGeometry(0.8585, 0.1524, 0.0180, 0.0347, "circle", "#4a90d9"),
        "LOOP 1/2X (R)": ControlGeometry(0.7525, 0.2266, 0.0205, 0.0251, "rect", "#e0954a"),
        "LOOP 2X (R)": ControlGeometry(0.7775, 0.2266, 0.0200, 0.0251, "rect", "#e0954a"),
        "SLIP (R)": ControlGeometry(0.8375, 0.2266, 0.0205, 0.0251, "rect", "#e0954a"),
        "CENSOR (R)": ControlGeometry(0.8630, 0.2266, 0.0200, 0.0251, "rect", "#e0954a"),
        "KEY - (R)": ControlGeometry(0.9195, 0.2266, 0.0200, 0.0251, "rect", "#4ab8a0"),
        "KEY + (R)": ControlGeometry(0.9445, 0.2266, 0.0205, 0.0251, "rect", "#4ab8a0"),
        "STEMS (R)": ControlGeometry(0.6705, 0.2816, 0.0460, 0.0251, "rect", "#9b6fd9"),
        "BROWSE (R)": ControlGeometry(0.9250, 0.0636, 0.0335, 0.0656, "circle", "#5f6b7a"),
        "BACK (R)": ControlGeometry(0.9195, 0.1591, 0.0160, 0.0241, "rect", "#5f6b7a"),
        "LOAD DECK 2/4": ControlGeometry(0.9400, 0.1514, 0.0250, 0.0386, "rect", "#5f6b7a"),
        "HOT CUE (R)": ControlGeometry(0.9195, 0.2825, 0.0200, 0.0231, "rect", "#4a90d9"),
        "SCRATCH BANK (R)": ControlGeometry(0.9445, 0.2825, 0.0200, 0.0231, "rect", "#4a90d9"),
        "HOT CUE MODE (R)": ControlGeometry(0.5070, 0.4368, 0.0310, 0.0193, "rect", "#7a8aa0"),
        "ROLL MODE (R)": ControlGeometry(0.5430, 0.4368, 0.0310, 0.0193, "rect", "#7a8aa0"),
        "SAVED LOOP MODE (R)": ControlGeometry(0.5790, 0.4368, 0.0310, 0.0193, "rect", "#7a8aa0"),
        "SAMPLER MODE (R)": ControlGeometry(0.6150, 0.4368, 0.0310, 0.0193, "rect", "#7a8aa0"),
        "HEADPHONES CUE (R)": ControlGeometry(0.6315, 0.6365, 0.0145, 0.0193, "rect", "#e0954a"),
        "FX1-1": ControlGeometry(0.3540, 0.2806, 0.0155, 0.0289, "rect", "#e0954a"),
        "FX1-2": ControlGeometry(0.3730, 0.2806, 0.0150, 0.0289, "rect", "#e0954a"),
        "FX1-3": ControlGeometry(0.3920, 0.2806, 0.0150, 0.0289, "rect", "#e0954a"),
        "FX2-1": ControlGeometry(0.5930, 0.2806, 0.0150, 0.0289, "rect", "#e0954a"),
        "FX2-2": ControlGeometry(0.6120, 0.2806, 0.0150, 0.0289, "rect", "#e0954a"),
        "FX2-3": ControlGeometry(0.6305, 0.2806, 0.0155, 0.0289, "rect", "#e0954a"),
        "BEAT <": ControlGeometry(0.4660, 0.2353, 0.0205, 0.0251, "rect", "#e0954a"),
        "BEAT >": ControlGeometry(0.5140, 0.2353, 0.0205, 0.0251, "rect", "#e0954a"),
        "SHIFT": ControlGeometry(0.4900, 0.3780, 0.0205, 0.0193, "rect", "#5f6b7a"),
        "Pad 1": ControlGeometry(0.3550, 0.4841, 0.0295, 0.0482, "rect", "#e0708f"),
        "Pad 2": ControlGeometry(0.3905, 0.4841, 0.0300, 0.0482, "rect", "#e0708f"),
        "Pad 3": ControlGeometry(0.4265, 0.4841, 0.0300, 0.0482, "rect", "#e0708f"),
        "Pad 4": ControlGeometry(0.4625, 0.4841, 0.0295, 0.0482, "rect", "#e0708f"),
        "Pad 5": ControlGeometry(0.3550, 0.5439, 0.0295, 0.0473, "rect", "#e0708f"),
        "Pad 6": ControlGeometry(0.3905, 0.5439, 0.0300, 0.0473, "rect", "#e0708f"),
        "Pad 7": ControlGeometry(0.4265, 0.5439, 0.0300, 0.0473, "rect", "#e0708f"),
        "Pad 8": ControlGeometry(0.4625, 0.5439, 0.0300, 0.0473, "rect", "#e0708f"),
        "Pad 1 (R)": ControlGeometry(0.5080, 0.4841, 0.0295, 0.0482, "rect", "#e0708f"),
        "Pad 2 (R)": ControlGeometry(0.5435, 0.4841, 0.0300, 0.0482, "rect", "#e0708f"),
        "Pad 3 (R)": ControlGeometry(0.5795, 0.4841, 0.0300, 0.0482, "rect", "#e0708f"),
        "Pad 4 (R)": ControlGeometry(0.6155, 0.4841, 0.0295, 0.0482, "rect", "#e0708f"),
        "Pad 5 (R)": ControlGeometry(0.5080, 0.5439, 0.0295, 0.0473, "rect", "#e0708f"),
        "Pad 6 (R)": ControlGeometry(0.5435, 0.5439, 0.0300, 0.0473, "rect", "#e0708f"),
        "Pad 7 (R)": ControlGeometry(0.5795, 0.5439, 0.0295, 0.0473, "rect", "#e0708f"),
        "Pad 8 (R)": ControlGeometry(0.6155, 0.5439, 0.0300, 0.0473, "rect", "#e0708f"),
        # v0.50.62: the knobs and faders its MIDI Message List names (`continuous_controls`), measured
        # on reference.png (2000 px wide) and checked overlaid on it. Front-panel knobs aren't on the photo.
        "TRIM · Deck 1": ControlGeometry(0.3608, 0.1337, 0.0192, 0.0370, "circle", "#8a8f99"),
        "TRIM · Deck 2": ControlGeometry(0.6195, 0.1337, 0.0192, 0.0370, "circle", "#8a8f99"),
        "EQ HI · Deck 1": ControlGeometry(0.4122, 0.0681, 0.0210, 0.0406, "circle", "#8a8f99"),
        "EQ HI · Deck 2": ControlGeometry(0.5661, 0.0681, 0.0210, 0.0406, "circle", "#8a8f99"),
        "EQ MID · Deck 1": ControlGeometry(0.4122, 0.1320, 0.0210, 0.0406, "circle", "#8a8f99"),
        "EQ MID · Deck 2": ControlGeometry(0.5661, 0.1320, 0.0210, 0.0406, "circle", "#8a8f99"),
        "EQ LOW · Deck 1": ControlGeometry(0.4122, 0.1959, 0.0210, 0.0406, "circle", "#8a8f99"),
        "EQ LOW · Deck 2": ControlGeometry(0.5661, 0.1959, 0.0210, 0.0406, "circle", "#8a8f99"),
        "FILTER · Deck 1": ControlGeometry(0.3578, 0.1910, 0.0238, 0.0458, "circle", "#8a8f99"),
        "FILTER · Deck 2": ControlGeometry(0.6173, 0.1910, 0.0238, 0.0458, "circle", "#8a8f99"),
        "MASTER LEVEL": ControlGeometry(0.4895, 0.0681, 0.0210, 0.0406, "circle", "#8a8f99"),
        "BOOTH LEVEL": ControlGeometry(0.4895, 0.1342, 0.0210, 0.0406, "circle", "#8a8f99"),
        "SAMPLER LEVEL": ControlGeometry(0.3607, 0.6268, 0.0186, 0.0358, "circle", "#8a8f99"),
        "CH FADER · Deck 1": ControlGeometry(0.4271, 0.6585, 0.0300, 0.1157, "rect", "#6fa8c9"),
        "CH FADER · Deck 2": ControlGeometry(0.5407, 0.6585, 0.0300, 0.1157, "rect", "#6fa8c9"),
        "CROSSFADER": ControlGeometry(0.4643, 0.8403, 0.0714, 0.0689, "rect", "#6fa8c9"),
        "TEMPO": ControlGeometry(0.0393, 0.0689, 0.1643, 0.0551, "rect", "#6fa8c9"),
        "TEMPO (R)": ControlGeometry(0.6750, 0.0689, 0.1643, 0.0551, "rect", "#6fa8c9"),
        "LEVEL/DEPTH": ControlGeometry(0.4875, 0.2989, 0.0250, 0.0482, "circle", "#8a8f99"),  # one knob for both FX units (continuous_controls)
    },
    # ---- end of DDJ-REV5 ----
    # ---- Hercules DJControl Inpulse 500 (issue #339) ---------------------
    "Hercules DJControl Inpulse 500": {
        # Measured against controllers/hardware/hercules/DJControl-Inpulse-500/
        # reference.png (2000x1571; the top ~500 px is the USB cable, the
        # device starts below it). Pads are connected components of
        # saturated pixels (exact bounds); the unlit buttons, the browse
        # encoder's red ring and the jogs were read off gridded 2-3x crops.
        # Each marker is tied to its catalog name through the bundled "MIDI
        # COMMANDS" sheet's figure (page 1) and tables, rendered at 300 DPI:
        # D1-1 Play, D1-2 Cue, D1-3 Shift, D1-4 In, D1-5 Out, D1-6 Autoloop
        # (the encoder's push), D1-10 Sync, D1-17/18/19 Vinyl/Slip/Quant,
        # P1-1..P1-4 the mode buttons (each selects mode N, and N+4 with
        # SHIFT, hence the combined labels), P1-5..P1-12 Pads 1-8 (1-4 top
        # row), and the same D2-x/P2-x on deck 2; M-5/M-7 Deck 1/2 pfl,
        # M-30 Master pfl, M-10..M-13 Fx1..Fx4 (FX1/FX2 top, FX3/FX4
        # bottom, as printed), M-2 Xfader curve (the switch above the
        # crossfader), B-1/B-2 Load 1/2, B-3 Browse. Deck-2 controls carry
        # the deck-1 names plus " (R)". Not drawn: Guides (M-6) and
        # Assistant (B4), which the catalog drops because the sheet gives
        # both the same address.
        "Jog wheel": ControlGeometry(0.0355, 0.3813, 0.2845, 0.3647, "circle", "#586b82"),
        "PLAY/PAUSE": ControlGeometry(0.0335, 0.9083, 0.0440, 0.0490, "rect", "#3ea86b"),
        "CUE": ControlGeometry(0.0335, 0.8511, 0.0440, 0.0490, "rect", "#e0954a"),
        "SHIFT": ControlGeometry(0.0335, 0.8154, 0.0420, 0.0185, "rect", "#5f6b7a"),
        "LOOP IN": ControlGeometry(0.0330, 0.7683, 0.0170, 0.0191, "rect", "#e0954a"),
        "LOOP OUT": ControlGeometry(0.0580, 0.7683, 0.0175, 0.0191, "rect", "#e0954a"),
        "AUTOLOOP (press)": ControlGeometry(0.0370, 0.7174, 0.0265, 0.0331, "circle", "#e0954a"),
        "SYNC": ControlGeometry(0.2750, 0.7467, 0.0355, 0.0185, "rect", "#4a90d9"),
        "VINYL": ControlGeometry(0.0380, 0.3488, 0.0345, 0.0204, "rect", "#4ab8a0"),
        "SLIP": ControlGeometry(0.0765, 0.3488, 0.0340, 0.0204, "rect", "#4ab8a0"),
        "QUANTIZE": ControlGeometry(0.1140, 0.3488, 0.0345, 0.0204, "rect", "#4ab8a0"),
        "PAD MODE 1/5": ControlGeometry(0.0900, 0.8154, 0.0365, 0.0191, "rect", "#7a8aa0"),
        "PAD MODE 2/6": ControlGeometry(0.1350, 0.8154, 0.0365, 0.0191, "rect", "#7a8aa0"),
        "PAD MODE 3/7": ControlGeometry(0.1805, 0.8154, 0.0365, 0.0191, "rect", "#7a8aa0"),
        "PAD MODE 4/8": ControlGeometry(0.2260, 0.8154, 0.0360, 0.0191, "rect", "#7a8aa0"),
        "Jog wheel (R)": ControlGeometry(0.6785, 0.3813, 0.2805, 0.3647, "circle", "#586b82"),
        "PLAY/PAUSE (R)": ControlGeometry(0.6780, 0.9096, 0.0450, 0.0490, "rect", "#3ea86b"),
        "CUE (R)": ControlGeometry(0.6780, 0.8523, 0.0445, 0.0477, "rect", "#e0954a"),
        "SHIFT (R)": ControlGeometry(0.6790, 0.8160, 0.0430, 0.0197, "rect", "#5f6b7a"),
        "LOOP IN (R)": ControlGeometry(0.6790, 0.7689, 0.0180, 0.0191, "rect", "#e0954a"),
        "LOOP OUT (R)": ControlGeometry(0.7045, 0.7689, 0.0180, 0.0191, "rect", "#e0954a"),
        "AUTOLOOP (press) (R)": ControlGeometry(0.6890, 0.7167, 0.0265, 0.0331, "circle", "#e0954a"),
        "SYNC (R)": ControlGeometry(0.9210, 0.7473, 0.0360, 0.0185, "rect", "#4a90d9"),
        "VINYL (R)": ControlGeometry(0.6830, 0.3488, 0.0315, 0.0204, "rect", "#4ab8a0"),
        "SLIP (R)": ControlGeometry(0.7205, 0.3488, 0.0305, 0.0204, "rect", "#4ab8a0"),
        "QUANTIZE (R)": ControlGeometry(0.7585, 0.3488, 0.0310, 0.0204, "rect", "#4ab8a0"),
        "PAD MODE 1/5 (R)": ControlGeometry(0.7365, 0.8160, 0.0365, 0.0191, "rect", "#7a8aa0"),
        "PAD MODE 2/6 (R)": ControlGeometry(0.7820, 0.8160, 0.0365, 0.0191, "rect", "#7a8aa0"),
        "PAD MODE 3/7 (R)": ControlGeometry(0.8275, 0.8160, 0.0365, 0.0191, "rect", "#7a8aa0"),
        "PAD MODE 4/8 (R)": ControlGeometry(0.8730, 0.8160, 0.0365, 0.0191, "rect", "#7a8aa0"),
        "LOAD DECK 1": ControlGeometry(0.4365, 0.3425, 0.0380, 0.0216, "rect", "#5f6b7a"),
        "LOAD DECK 2": ControlGeometry(0.5250, 0.3425, 0.0380, 0.0216, "rect", "#5f6b7a"),
        "BROWSE (press)": ControlGeometry(0.4725, 0.3565, 0.0545, 0.0675, "circle", "#5f6b7a"),
        "FX 1": ControlGeometry(0.4790, 0.6754, 0.0160, 0.0204, "rect", "#e0954a"),
        "FX 2": ControlGeometry(0.5045, 0.6754, 0.0160, 0.0204, "rect", "#e0954a"),
        "FX 3": ControlGeometry(0.4790, 0.7072, 0.0160, 0.0204, "rect", "#e0954a"),
        "FX 4": ControlGeometry(0.5045, 0.7072, 0.0160, 0.0204, "rect", "#e0954a"),
        "DECK 1 PFL": ControlGeometry(0.4045, 0.7530, 0.0385, 0.0223, "rect", "#e0954a"),
        "DECK 2 PFL": ControlGeometry(0.5565, 0.7530, 0.0370, 0.0223, "rect", "#e0954a"),
        "MASTER PFL": ControlGeometry(0.6160, 0.5856, 0.0365, 0.0204, "rect", "#e0954a"),
        "XFADER CURVE ON/OFF": ControlGeometry(0.4850, 0.8784, 0.0275, 0.0318, "rect", "#5f6b7a"),
        "Pad 1": ControlGeometry(0.0895, 0.8511, 0.0385, 0.0496, "rect", "#e0708f"),
        "Pad 2": ControlGeometry(0.1345, 0.8511, 0.0390, 0.0496, "rect", "#e0708f"),
        "Pad 3": ControlGeometry(0.1800, 0.8517, 0.0380, 0.0490, "rect", "#e0708f"),
        "Pad 4": ControlGeometry(0.2250, 0.8517, 0.0385, 0.0490, "rect", "#e0708f"),
        "Pad 5": ControlGeometry(0.0895, 0.9083, 0.0390, 0.0496, "rect", "#e0708f"),
        "Pad 6": ControlGeometry(0.1350, 0.9090, 0.0385, 0.0490, "rect", "#e0708f"),
        "Pad 7": ControlGeometry(0.1795, 0.9090, 0.0390, 0.0496, "rect", "#e0708f"),
        "Pad 8": ControlGeometry(0.2250, 0.9096, 0.0385, 0.0490, "rect", "#e0708f"),
        "Pad 1 (R)": ControlGeometry(0.7355, 0.8517, 0.0390, 0.0496, "rect", "#e0708f"),
        "Pad 2 (R)": ControlGeometry(0.7805, 0.8517, 0.0390, 0.0496, "rect", "#e0708f"),
        "Pad 3 (R)": ControlGeometry(0.8265, 0.8517, 0.0380, 0.0490, "rect", "#e0708f"),
        "Pad 4 (R)": ControlGeometry(0.8715, 0.8517, 0.0385, 0.0490, "rect", "#e0708f"),
        "Pad 5 (R)": ControlGeometry(0.7355, 0.9096, 0.0390, 0.0496, "rect", "#e0708f"),
        "Pad 6 (R)": ControlGeometry(0.7805, 0.9102, 0.0390, 0.0484, "rect", "#e0708f"),
        "Pad 7 (R)": ControlGeometry(0.8260, 0.9096, 0.0385, 0.0490, "rect", "#e0708f"),
        "Pad 8 (R)": ControlGeometry(0.8710, 0.9090, 0.0390, 0.0496, "rect", "#e0708f"),
        # v0.50.70: knobs and faders (continuous_controls), measured on the photo
        "GAIN · Deck 1": ControlGeometry(0.4100, 0.3707, 0.0275, 0.0350, "circle", "#8a8f99"),
        "HIGH · Deck 1": ControlGeometry(0.4100, 0.4439, 0.0275, 0.0350, "circle", "#8a8f99"),
        "MID · Deck 1": ControlGeometry(0.4100, 0.5195, 0.0275, 0.0350, "circle", "#8a8f99"),
        "LOW · Deck 1": ControlGeometry(0.4100, 0.5951, 0.0275, 0.0350, "circle", "#8a8f99"),
        "FILTER · Deck 1": ControlGeometry(0.4075, 0.6778, 0.0350, 0.0446, "circle", "#8a8f99"),
        "GAIN · Deck 2": ControlGeometry(0.5600, 0.3707, 0.0275, 0.0350, "circle", "#8a8f99"),
        "HIGH · Deck 2": ControlGeometry(0.5600, 0.4439, 0.0275, 0.0350, "circle", "#8a8f99"),
        "MID · Deck 2": ControlGeometry(0.5600, 0.5195, 0.0275, 0.0350, "circle", "#8a8f99"),
        "LOW · Deck 2": ControlGeometry(0.5600, 0.5951, 0.0275, 0.0350, "circle", "#8a8f99"),
        "FILTER · Deck 2": ControlGeometry(0.5563, 0.6778, 0.0350, 0.0446, "circle", "#8a8f99"),
        "VOL · Deck 1": ControlGeometry(0.4031, 0.7995, 0.0419, 0.1774, "rect", "#6fa8c9"),
        "VOL · Deck 2": ControlGeometry(0.5531, 0.7995, 0.0437, 0.1774, "rect", "#6fa8c9"),
        "TEMPO · Deck 1": ControlGeometry(0.2750, 0.8051, 0.0375, 0.1774, "rect", "#6fa8c9"),
        "TEMPO · Deck 2": ControlGeometry(0.9219, 0.8051, 0.0375, 0.1774, "rect", "#6fa8c9"),
        "XFADER": ControlGeometry(0.4594, 0.9212, 0.0794, 0.0589, "rect", "#6fa8c9"),
        "MIC VOL": ControlGeometry(0.3488, 0.4057, 0.0312, 0.0398, "circle", "#8a8f99"),
        "MIC HIGH": ControlGeometry(0.3519, 0.4853, 0.0250, 0.0318, "circle", "#8a8f99"),
        "MIC LOW": ControlGeometry(0.3519, 0.5585, 0.0250, 0.0318, "circle", "#8a8f99"),
        "AUX VOL": ControlGeometry(0.3488, 0.6468, 0.0312, 0.0398, "circle", "#8a8f99"),
        "AUX FILTER": ControlGeometry(0.3519, 0.7255, 0.0250, 0.0318, "circle", "#8a8f99"),
        "MASTER VOL": ControlGeometry(0.6219, 0.4057, 0.0250, 0.0318, "circle", "#8a8f99"),
        "CUE/MASTER": ControlGeometry(0.6219, 0.6508, 0.0250, 0.0318, "circle", "#8a8f99"),
        "HEADPHONES VOL": ControlGeometry(0.6219, 0.7239, 0.0250, 0.0318, "circle", "#8a8f99"),
    },
    # ---- end of Hercules DJControl Inpulse 500 ----
    # ---- Hercules DJControl Inpulse 300: Hercules' official top-down product photo (as on Serato's hardware page) ----
    "Hercules DJControl Inpulse 300": {
        "Browser knob (rotate)": ControlGeometry(0.4702, 0.0663, 0.0602, 0.0994, "circle", "#8a8f99"),
        "Crossfader": ControlGeometry(0.4582, 0.8597, 0.0849, 0.0729, "rect", "#6fa8c9"),
        "Gain · Deck 1": ControlGeometry(0.3987, 0.0983, 0.0388, 0.0641, "circle", "#8a8f99"),
        "EQ High · Deck 1": ControlGeometry(0.3987, 0.1978, 0.0388, 0.0641, "circle", "#8a8f99"),
        "EQ Mid · Deck 1": ControlGeometry(0.3987, 0.2972, 0.0388, 0.0641, "circle", "#8a8f99"),
        "EQ Low · Deck 1": ControlGeometry(0.3987, 0.3967, 0.0388, 0.0641, "circle", "#8a8f99"),
        "Filter · Deck 1": ControlGeometry(0.3960, 0.4917, 0.0441, 0.0729, "circle", "#8a8f99"),
        "Volume · Deck 1": ControlGeometry(0.4007, 0.6608, 0.0348, 0.1591, "rect", "#6fa8c9"),
        "Tempo · Deck 1": ControlGeometry(0.3104, 0.7624, 0.0348, 0.1547, "rect", "#6fa8c9"),
        "FX · Deck 1": ControlGeometry(0.1365, 0.0630, 0.0375, 0.0619, "circle", "#8a8f99"),
        "DRY/WET · Deck 1": ControlGeometry(0.2154, 0.0630, 0.0375, 0.0619, "circle", "#8a8f99"),
        "Gain · Deck 2": ControlGeometry(0.5625, 0.0983, 0.0388, 0.0641, "circle", "#8a8f99"),
        "EQ High · Deck 2": ControlGeometry(0.5625, 0.1978, 0.0388, 0.0641, "circle", "#8a8f99"),
        "EQ Mid · Deck 2": ControlGeometry(0.5625, 0.2972, 0.0388, 0.0641, "circle", "#8a8f99"),
        "EQ Low · Deck 2": ControlGeometry(0.5625, 0.3967, 0.0388, 0.0641, "circle", "#8a8f99"),
        "Filter · Deck 2": ControlGeometry(0.5599, 0.4917, 0.0441, 0.0729, "circle", "#8a8f99"),
        "Volume · Deck 2": ControlGeometry(0.5645, 0.6608, 0.0348, 0.1591, "rect", "#6fa8c9"),
        "Tempo · Deck 2": ControlGeometry(0.9177, 0.7624, 0.0348, 0.1547, "rect", "#6fa8c9"),
        "FX · Deck 2": ControlGeometry(0.7438, 0.0630, 0.0375, 0.0619, "circle", "#8a8f99"),
        "DRY/WET · Deck 2": ControlGeometry(0.8207, 0.0630, 0.0375, 0.0619, "circle", "#8a8f99"),
    },
    # ---- Hercules DJControl Inpulse 200: Hercules' official top-down product photo (as on Serato's hardware page) ----
    "Hercules DJControl Inpulse 200": {
        "Browser knob (rotate)": ControlGeometry(0.4635, 0.0546, 0.0736, 0.1202, "circle", "#8a8f99"),
        "Crossfader": ControlGeometry(0.4401, 0.8798, 0.1217, 0.0842, "rect", "#6fa8c9"),
        "Gain · Deck 1": ControlGeometry(0.3632, 0.1027, 0.0508, 0.0831, "circle", "#8a8f99"),
        "EQ High · Deck 1": ControlGeometry(0.3632, 0.2240, 0.0508, 0.0831, "circle", "#8a8f99"),
        "EQ Low · Deck 1": ControlGeometry(0.3632, 0.3432, 0.0508, 0.0831, "circle", "#8a8f99"),
        "Filter · Deck 1": ControlGeometry(0.3592, 0.4546, 0.0589, 0.0962, "circle", "#8a8f99"),
        "Volume · Deck 1": ControlGeometry(0.3672, 0.6689, 0.0428, 0.2164, "rect", "#6fa8c9"),
        "Tempo · Deck 1": ControlGeometry(0.2635, 0.6831, 0.0441, 0.2153, "rect", "#6fa8c9"),
        "Gain · Deck 2": ControlGeometry(0.5886, 0.1027, 0.0508, 0.0831, "circle", "#8a8f99"),
        "EQ High · Deck 2": ControlGeometry(0.5886, 0.2240, 0.0508, 0.0831, "circle", "#8a8f99"),
        "EQ Low · Deck 2": ControlGeometry(0.5886, 0.3432, 0.0508, 0.0831, "circle", "#8a8f99"),
        "Filter · Deck 2": ControlGeometry(0.5846, 0.4546, 0.0589, 0.0962, "circle", "#8a8f99"),
        "Volume · Deck 2": ControlGeometry(0.5926, 0.6689, 0.0428, 0.2164, "rect", "#6fa8c9"),
        "Tempo · Deck 2": ControlGeometry(0.9191, 0.6831, 0.0441, 0.2153, "rect", "#6fa8c9"),
    },
    "Korg nanoKONTROL2": {
        # Measured against controllers/hardware/korg/nanoKONTROL2/reference.png (Korg's top-down
        # product shot, 1162x310): strips 1-8 left to right, transport on the left.
        "Knob 1": ControlGeometry(0.3365, 0.1226, 0.0379, 0.1419, "circle", "#8a8f99"),
        "Fader 1": ControlGeometry(0.3425, 0.3806, 0.0258, 0.4516, "rect", "#6fa8c9"),
        "S 1": ControlGeometry(0.3012, 0.3903, 0.0275, 0.0968, "rect", "#5f6b7a"),
        "M 1": ControlGeometry(0.3012, 0.5581, 0.0275, 0.0968, "rect", "#5f6b7a"),
        "R 1": ControlGeometry(0.3012, 0.7290, 0.0275, 0.0968, "rect", "#5f6b7a"),
        "Knob 2": ControlGeometry(0.4194, 0.1226, 0.0379, 0.1419, "circle", "#8a8f99"),
        "Fader 2": ControlGeometry(0.4254, 0.3806, 0.0258, 0.4516, "rect", "#6fa8c9"),
        "S 2": ControlGeometry(0.3841, 0.3903, 0.0275, 0.0968, "rect", "#5f6b7a"),
        "M 2": ControlGeometry(0.3841, 0.5581, 0.0275, 0.0968, "rect", "#5f6b7a"),
        "R 2": ControlGeometry(0.3841, 0.7290, 0.0275, 0.0968, "rect", "#5f6b7a"),
        "Knob 3": ControlGeometry(0.5022, 0.1226, 0.0379, 0.1419, "circle", "#8a8f99"),
        "Fader 3": ControlGeometry(0.5083, 0.3806, 0.0258, 0.4516, "rect", "#6fa8c9"),
        "S 3": ControlGeometry(0.4670, 0.3903, 0.0275, 0.0968, "rect", "#5f6b7a"),
        "M 3": ControlGeometry(0.4670, 0.5581, 0.0275, 0.0968, "rect", "#5f6b7a"),
        "R 3": ControlGeometry(0.4670, 0.7290, 0.0275, 0.0968, "rect", "#5f6b7a"),
        "Knob 4": ControlGeometry(0.5851, 0.1226, 0.0379, 0.1419, "circle", "#8a8f99"),
        "Fader 4": ControlGeometry(0.5911, 0.3806, 0.0258, 0.4516, "rect", "#6fa8c9"),
        "S 4": ControlGeometry(0.5498, 0.3903, 0.0275, 0.0968, "rect", "#5f6b7a"),
        "M 4": ControlGeometry(0.5498, 0.5581, 0.0275, 0.0968, "rect", "#5f6b7a"),
        "R 4": ControlGeometry(0.5498, 0.7290, 0.0275, 0.0968, "rect", "#5f6b7a"),
        "Knob 5": ControlGeometry(0.6680, 0.1226, 0.0379, 0.1419, "circle", "#8a8f99"),
        "Fader 5": ControlGeometry(0.6740, 0.3806, 0.0258, 0.4516, "rect", "#6fa8c9"),
        "S 5": ControlGeometry(0.6327, 0.3903, 0.0275, 0.0968, "rect", "#5f6b7a"),
        "M 5": ControlGeometry(0.6327, 0.5581, 0.0275, 0.0968, "rect", "#5f6b7a"),
        "R 5": ControlGeometry(0.6327, 0.7290, 0.0275, 0.0968, "rect", "#5f6b7a"),
        "Knob 6": ControlGeometry(0.7509, 0.1226, 0.0379, 0.1419, "circle", "#8a8f99"),
        "Fader 6": ControlGeometry(0.7569, 0.3806, 0.0258, 0.4516, "rect", "#6fa8c9"),
        "S 6": ControlGeometry(0.7156, 0.3903, 0.0275, 0.0968, "rect", "#5f6b7a"),
        "M 6": ControlGeometry(0.7156, 0.5581, 0.0275, 0.0968, "rect", "#5f6b7a"),
        "R 6": ControlGeometry(0.7156, 0.7290, 0.0275, 0.0968, "rect", "#5f6b7a"),
        "Knob 7": ControlGeometry(0.8337, 0.1226, 0.0379, 0.1419, "circle", "#8a8f99"),
        "Fader 7": ControlGeometry(0.8398, 0.3806, 0.0258, 0.4516, "rect", "#6fa8c9"),
        "S 7": ControlGeometry(0.7985, 0.3903, 0.0275, 0.0968, "rect", "#5f6b7a"),
        "M 7": ControlGeometry(0.7985, 0.5581, 0.0275, 0.0968, "rect", "#5f6b7a"),
        "R 7": ControlGeometry(0.7985, 0.7290, 0.0275, 0.0968, "rect", "#5f6b7a"),
        "Knob 8": ControlGeometry(0.9166, 0.1226, 0.0379, 0.1419, "circle", "#8a8f99"),
        "Fader 8": ControlGeometry(0.9226, 0.3806, 0.0258, 0.4516, "rect", "#6fa8c9"),
        "S 8": ControlGeometry(0.8813, 0.3903, 0.0275, 0.0968, "rect", "#5f6b7a"),
        "M 8": ControlGeometry(0.8813, 0.5581, 0.0275, 0.0968, "rect", "#5f6b7a"),
        "R 8": ControlGeometry(0.8813, 0.7290, 0.0275, 0.0968, "rect", "#5f6b7a"),
        "TRACK ◀": ControlGeometry(0.0465, 0.4323, 0.0327, 0.0645, "rect", "#5f6b7a"),
        "TRACK ▶": ControlGeometry(0.0938, 0.4323, 0.0327, 0.0645, "rect", "#5f6b7a"),
        "CYCLE": ControlGeometry(0.0456, 0.5742, 0.0344, 0.0645, "rect", "#5f6b7a"),
        "MARKER SET": ControlGeometry(0.1420, 0.5742, 0.0327, 0.0645, "rect", "#5f6b7a"),
        "MARKER ◀": ControlGeometry(0.1893, 0.5742, 0.0327, 0.0645, "rect", "#5f6b7a"),
        "MARKER ▶": ControlGeometry(0.2367, 0.5742, 0.0327, 0.0645, "rect", "#5f6b7a"),
        "REW": ControlGeometry(0.0465, 0.7161, 0.0327, 0.1226, "rect", "#5f6b7a"),
        "FF": ControlGeometry(0.0947, 0.7161, 0.0327, 0.1226, "rect", "#5f6b7a"),
        "STOP": ControlGeometry(0.1420, 0.7161, 0.0327, 0.1226, "rect", "#5f6b7a"),
        "PLAY": ControlGeometry(0.1893, 0.7161, 0.0327, 0.1226, "rect", "#5f6b7a"),
        "REC": ControlGeometry(0.2367, 0.7161, 0.0327, 0.1226, "rect", "#5f6b7a"),
    },
}


# A combined-label suffix like "PAD MODE 1/5" or "LOAD DECK 1/3" names two
# (or more) full logical names sharing one physical marker (see the module
# docstring); this pulls both back out so a live catalog.lookup() hit's raw
# name -- "PAD MODE 5", never "PAD MODE 1/5" -- can find its marker.
_COMBINED_LABEL_RE = re.compile(r"^(?P<prefix>.+ )(?P<numbers>\d+(?:/\d+)+)$")


def _label_alternatives(label: str) -> tuple[str, ...]:
    match = _COMBINED_LABEL_RE.match(label)
    if match is None:
        return (label,)
    prefix = match.group("prefix")
    return tuple(f"{prefix}{n}" for n in match.group("numbers").split("/"))


_DECK_NUM_RE = re.compile(r"^Deck (\d+)")

# Which decks land on the physically distinct RIGHT pad grid/tray, for
# controllers with " (R)" geometry entries recorded (see "Right pad grid"
# in the module docstring). Any deck not listed here (or any controller not
# listed at all) resolves to the plain, left-side "Pad N" label.
_RIGHT_GRID_DECKS: dict[str, frozenset[int]] = {
    "DDJ-XP2": frozenset({2, 4}),
    "XDJ-XZ": frozenset({2, 4}),
    # v0.47.86 (issue #103): DDJ-1000's pad_lookup() names already carry a
    # "Deck N" prefix (unlike its other DECK entries, which don't -- see
    # this controller's " (R)" comment above), so now that the right pad
    # grid has its own geometry, this existing pad-specific resolution path
    # picks it up for free. Deck 2/4 = right tray, confirmed both by the
    # reference photo's own "DECK SELECT 2/4" label on that side and by
    # catalog/ddj_1000.py's channel-per-deck convention (_DECK_CHANNELS =
    # "1","2","3","4" maps 1:1 to deck number).
    "DDJ-1000": frozenset({2, 4}),
    # v0.47.87: same story as DDJ-1000 -- DDJ-FLX10's _pad_lookup() names
    # already carry a "Deck N" prefix, and _PAD_CHANNELS maps channels
    # 8/9->deck 1, 10/11->deck 2, 12/13->deck 3, 14/15->deck 4, so deck 2/4
    # is the right tray by the same convention.
    "DDJ-FLX10": frozenset({2, 4}),
    # v0.47.89: Numark Mixtrack Pro FX has only two decks (not four), and
    # its _pad_lookup() names already carry a "Deck N" prefix the same way
    # DDJ-1000/DDJ-FLX10's do, so deck 2 (right tray) resolves for free once
    # the right pad grid's geometry exists.
    "Numark Mixtrack Pro FX": frozenset({2}),
    "Numark Mixtrack (Pro) 3": frozenset({2}),
    # issue-#118 ("layout") pass: DDJ-REV1's _pad_lookup() names already
    # carry a "Deck N" prefix too, and _PAD_CHANNELS maps channels
    # 8/9->deck 1, 10/11->deck 2, 12/13->deck 3, 14/15->deck 4, same
    # channel-per-deck convention as DDJ-1000/DDJ-FLX10 -- deck 2/4 is the
    # right tray, and now that its pad grid has geometry, resolves for free.
    "DDJ-REV1": frozenset({2, 4}),
    # issue #338: both pad_lookup()s name their deck ("Deck N Pad P (...)").
    # DDJ-FLX4 has two decks (pads on channels 8/9 = deck 1, 10/11 = deck
    # 2); the DDJ-800's right deck answers to decks 2 and 4.
    "DDJ-FLX4": frozenset({2}),
    "DDJ-800": frozenset({2, 4}),
    # issue #339: both name their pads "Deck N Pad P (...)". DDJ-REV5's
    # right grid is decks 2/4 (its pad channels 10/11 and 14/15, the right
    # jog's printed "2/4"); the Inpulse 500 has two decks, deck 2 on the
    # right (pad channel 8).
    "DDJ-REV5": frozenset({2, 4}),
    "Hercules DJControl Inpulse 500": frozenset({2}),
}


_REVERSE_INDEX_CACHE: dict[str, dict[str, str]] = {}


def _reverse_index(controller: str) -> dict[str, str]:
    index = _REVERSE_INDEX_CACHE.get(controller)
    if index is None:
        index = {}
        for label in CONTROL_GEOMETRY.get(controller, {}):
            for alternative in _label_alternatives(label):
                index[alternative] = label
        _REVERSE_INDEX_CACHE[controller] = index
    return index


_SHIFT_PRESS_SUFFIX = " (+SHIFT press)"

# Catalog controls with no marker of their own that sit on another control's: the jog touch is the jog
# (the light check framed nothing for it, 2026-12-31). Matched on the name without its "(+SHIFT)" suffix.
_SAME_PLACE: dict[str, dict[str, str]] = {
    "XDJ-XZ": {"Jog dial touch": "Jog wheel"},
}


def resolve_geometry_label(controller: str, hit_name: str, right: bool = False) -> str | None:
    """`resolve_label` on the side the hit came from: with `right` (a deck 2/4 hit, per
    `layout.is_definitively_right_side`), the label's " (R)" copy when the photo has one."""
    label = resolve_label(controller, hit_name)
    if right and label is not None and not label.endswith(" (R)"):
        right_label = f"{label} (R)"
        if right_label in CONTROL_GEOMETRY.get(controller, {}):
            return right_label
    return label


def resolve_label(controller: str, hit_name: str) -> str | None:
    """Maps a live ``catalog.lookup()`` hit's raw ``ControlInfo.name`` (e.g.
    ``"PLAY/PAUSE"``, ``"Deck 1 Pad 3 (PAD MODE 2)"``, ``"PAD MODE 5"``) to
    the ``CONTROL_GEOMETRY`` label it should flash, or ``None`` if that
    control isn't modeled yet. Used to drive a live-MIDI flash on the real
    photo overlay, mirroring ``ControllerLayoutView.flash_key`` on the
    schematic tabs (see ``controller_image_view.ControllerImageView.flash_key``)."""
    index = _reverse_index(controller)
    if hit_name in index:
        return index[hit_name]
    pad_match = _PAD_NUM_RE.search(hit_name)
    if pad_match is not None:
        pad_num = pad_match.group(1)
        deck_match = _DECK_NUM_RE.match(hit_name)
        if deck_match is not None and int(deck_match.group(1)) in _RIGHT_GRID_DECKS.get(
            controller, frozenset()
        ):
            right_candidate = f"Pad {pad_num} (R)"
            if right_candidate in index:
                return index[right_candidate]
        candidate = f"Pad {pad_num}"
        if candidate in index:
            return index[candidate]
    base = _base_name(hit_name)
    if base in index:
        return index[base]
    shared = _SAME_PLACE.get(controller, {}).get(base) or _SAME_PLACE.get(controller, {}).get(hit_name)
    if shared is not None and shared in index:
        return index[shared]
    # An encoder push whose plain entry keeps "(press)" in its name (the
    # Inpulse 500's "AUTOLOOP (press)" / "BROWSE (press)", issue #347): its
    # "(+SHIFT press)" variant strips to the bare name, so retry with it.
    if hit_name.endswith(_SHIFT_PRESS_SUFFIX):
        return index.get(f"{hit_name.removesuffix(_SHIFT_PRESS_SUFFIX)} (press)")
    return None


# Controllers whose CONTROL_GEOMETRY entry came from a profile's own
# "geometry" (placed by the user, issue #363), so it can be replaced or
# dropped when that profile changes -- a built-in's entry is never touched.
_PROFILE_GEOMETRY_NAMES: set[str] = set()


def sync_profile_geometry() -> None:
    """Mirrors every registered profile's ``marker_geometry`` (a JSON
    profile's placed markers) into CONTROL_GEOMETRY, so the real-position
    views, the emulator, live flashes and the cheat sheet use it exactly
    like a built-in's measured geometry. Call after registering, editing or
    uninstalling a profile."""
    definitions = {definition.name: definition for definition in catalog.all_controller_definitions()}
    for name in list(_PROFILE_GEOMETRY_NAMES):
        definition = definitions.get(name)
        if definition is None or not definition.marker_geometry:
            CONTROL_GEOMETRY.pop(name, None)
            _PROFILE_GEOMETRY_NAMES.discard(name)
    for name, definition in definitions.items():
        if not definition.marker_geometry:
            continue
        if name in CONTROL_GEOMETRY and name not in _PROFILE_GEOMETRY_NAMES:
            continue  # a built-in's measured geometry wins
        CONTROL_GEOMETRY[name] = {
            label: ControlGeometry(x, y, w, h, shape if shape in ("rect", "circle") else "rect", color)  # type: ignore[arg-type]
            for label, x, y, w, h, shape, color in definition.marker_geometry
        }
        _PROFILE_GEOMETRY_NAMES.add(name)
    _REVERSE_INDEX_CACHE.clear()


__all__ = ["CONTROL_GEOMETRY", "ControlGeometry", "Shape", "resolve_geometry_label", "sync_profile_geometry"]
