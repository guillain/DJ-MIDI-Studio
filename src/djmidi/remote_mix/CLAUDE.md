# Mix Together (remote_mix) — working notes

<!-- Loaded only when working in this folder; the root CLAUDE.md links here. -->

- **Mix together from two places** (`remote_mix/`): phase 0 = Qt-free `remote_mix/probe.py` (`ProbeSession`, UDP
  `djmidi-mix/1` JSON ping/pong on port 47800, NTP-style round trip/offset, remote Link beat moved onto the local
  clock → phase gap; `summarise`/`verdicts`/`report_markdown`; host answers only its first peer) →
  `gui/remote_mix_dialog.py` (the Mix Together tab). Link via `link_reader_from(AalinkStateProvider)`.
  Phase 1 = `remote_mix/bridge.py`: `LinkFollower` (offset from the fastest recent round trip, tempo copy, beat
  jump ≥ 3 ms at most every 2 s, `AalinkStateProvider.set_tempo`/`force_beat`), one leader (host first, `take`
  message hands over), `phrase_position`. Phase 2 = Qt-free `remote_mix/audio.py`: 5 ms PCM16 packets (48 or 24 kHz,
  port + 1) stamped with the sender's Link beat; `BarAlignedPlayer.read(n, beat)` plays them at beat + one bar
  (cursor resyncs only beyond 8 ms); `program_mix` (constant-power crossfader) → `gui/remote_mix_audio.py`
  `RemoteAudioPanel` (injectable `AudioBackend`, real one QtMultimedia; a 5 ms timer pumps, never an audio callback).
  Phase 3 = Qt-free `remote_mix/controls.py` (`MixerControls`: Learn binds a CC or pitch bend to me / them /
  crossfader, kept in the workspace's `mix-together-controls.json`); `MainWindow._on_live_midi_event` feeds
  `RemoteMixDialog.feed_midi_event` (consumes only bound or learned events).
  Phase 4 = `remote_mix/opus.py` (PyAV libopus, 128 kb/s, 5 ms low-delay frames; `encode_opus` stamps each datagram
  with its packet `pts`, i.e. the encoder's look-ahead, so the grid holds; `audio.SendBuffer` sends whole packets;
  packet format v2 = signed positions). Bundled with `--collect-all av`, checked by `--self-check-opus`.
  Phase 5 = `remote_mix/eq.py` `ChannelStrip` (LR4 isolator 250 Hz / 4 kHz, knob 0..100 flat at 50, RBJ filter
  knob; SciPy `sosfilt` with carried state; bypass when flat) per DJ, knobs learnable (`controls.EQ_TARGETS`).
  Phase 6 = `remote_mix/table.py` `SharedTable`: the mixer's *settings* are shared over the control line
  (`ProbeSession.send` / `.inbox`, message `{"k": "mix"}`), wire names by owner (`host_*` / `guest_*`, crossfader
  0 = host), Lamport stamps (last gesture wins, host wins ties), a snapshot every second; the panel applies remote
  moves without echo and a learned controller picks up softly (`PICKUP_STEPS`). Mix Together is a top-level tab
  after Music (`MainWindow._ensure_remote_mix`, built on first visit; Tools → Mix Together… opens it), laid out
  as a `ResponsiveRow`: connection | `RemoteAudioPanel.table_widget` (vertical strips, the mixer) | sound settings.
  Phase 7 = the régie (control room): `SharedTable.claim_regie` / `regie_is_mine` (a stamped "regie" entry, host by
  default); only the régie writes the program output and records it (`remote_mix/recording.ProgramRecorder`, WAV in
  `Exports/`); `RemoteAudioPanel.makes_the_mix`.
  Phase 8 = listeners: `remote_mix/listen.py` (`ListenerServer` at the régie on port + 2: `listen` hellos, ≤ 16,
  5 s timeout, Opus program mix via `SendBuffer`/`encode_opus`; `ListenerClient` + `StreamPlayer`, 300 ms buffer) →
  `gui/remote_mix_listen.ListenerPanel`, shown by the dialog's **I listen** role instead of the three columns.
  Phase 9 = up to `probe.MAX_DJS` (4) DJs in a star: the host's `ProbeSession(max_peers=3)` admits guests, gives
  DJ ids (host 0) and a roster (`my_id`, `roster`, `peer_ids`), relays "mix" messages and keeps the lead; the
  audio header's source byte says which DJ (`AudioLink(hub=True)` stamps and relays, `PlayerBank` per DJ);
  `SharedTable(me)` names controls by DJ (`dj1_low`, `dj2_xf`, absolute crossfader, per-strip A/Thru/B assign);
  the panel maps slots me/them/x1/x2 onto DJ ids (`set_roster`, `_wire`/`_local`).
  Phase 10 = signals between DJs: Qt-free `remote_mix/signals.py` (`SignalBoard`: `{"k": "sig"}` sent 3 times,
  shown once per sender + serial; `SignalPads`: Note On pads, `mix-together-signals.json`; keys travel, never
  text) → `gui/remote_mix_signals.SignalsPanel` (banner, phrase countdown for `drop`); `SignalToast` = frameless always-on-top tool window shown when the app is not in front; the hub relays "sig" like "mix".
  Phase 11 = shared tracklist: Qt-free `remote_mix/tracklist.py` (`HistoryWatcher` re-reads only the newest
  Serato/Traktor history file when its mtime changes, plays since the session start, via `library.history`, read-only;
  `SharedTracklist` rows `{"k": "trk"}` resent every 5 s) → `gui/remote_mix_tracklist.TracklistPanel` (typed rows,
  copy, save to Exports). Tests pass `history_dirs` so the real `~/Music` is never read.
  Next-step banner (golden rule): Qt-free `remote_mix/next_step.next_step(State)` → step key, number of 4, one action;
  `RemoteMixDialog._show_next_step` / `_do_next_step`.
  Phase 12 = the tracklist for listeners: `ListenerServer.send_message` (JSON on the listening port) of
  `tracklist.for_listeners` rows (+ `who`) every 5 s from `RemoteMixDialog._tracklist_to_listeners`; `ListenerClient.inbox`
  → `ListenerPanel` list.
  Phase 13 = one track per DJ: `recording.StemsRecorder` (a WAV per DJ id, raw = before EQ/fader, padded with silence
  onto the mix timeline), written from `RemoteAudioPanel.pump` when `stems_checkbox` is ticked at record start.
  Shared controller: Qt-free `remote_mix/shared_surface.py` (`SharedSurface`: a Designer surface's layout as zlib parts `{"k": "srf"}`,
  last (version, sender) wins; moves `{"k": "ctl"}` by control index, sent twice, played once; `midi_for` = Note Off on release;
  `SurfaceDesigner.playTogetherRequested` → `MainWindow._on_play_surface_together` → `SharedSurfacePanel.pick`, `designerRequested` back) →
  `gui/remote_mix_surface.SharedSurfacePanel` (the board = `SurfaceCanvas` in play mode, `played` signal; local clicks go to the DJ's own
  software port and the others; the DJ's controller touches go to the others only; echoes from the output port ignored; the hub relays both kinds).
  Remembered choices: Qt-free `remote_mix/settings.py` (`mix-together-settings.json`, plain values) ↔
  `RemoteMixDialog._remembered_widgets` (saved on every change and at start; `settings_path` injectable).
  Phase 14 = talkback: `audio.TALK_FLAG` (0x80) in the source byte, `AudioLink.send_talk` / `talk_sink` (own Opus
  encoder and decoder per flagged source; the hub keeps the flag), Qt-free `remote_mix/talkback.py` (`TalkReceiver`:
  a 60 ms `StreamPlayer` per DJ, who talks; held pad = `pad_event` press/release) → `gui/remote_mix_talk.TalkPanel`
  inside `RemoteAudioPanel` (mic read in `pump`, voices added to the monitor output only).
  Beat without Link: Qt-free `remote_mix/beat_clock.ListeningClock` (tempo/phase heard in the sound sent) or
  `remote_mix/clock_beat.MidiClockBeat` (the DJ software's MIDI Clock, polled every 2 ms, least squares over
  four beats); both give `LinkSnapshot(quantum=1.0)`; `BarAlignedPlayer` keeps only the phase of beat numbers.
  Demo mode (Try alone): Qt-free `remote_mix/demo.py` (`DemoSession` stands for a hosting `ProbeSession` with
  "Demo DJ" as guest, `audio_link` → `DemoAudioLink` echoing your packets/voice as DJ 1, `DemoClock` without Link);
  the sound panel uses `session.audio_link` when present. `RemoteMixDialog.start_demo` / `.demo`.
  Cue / Mute: `RemoteAudioPanel.cue_buttons` (local, pre-fader to `phones_combo` output, else the monitor) and
  `mute_buttons` (shared `dj{n}_mute`, `table.HOST_ONLY`: receive ignores a mute not stamped with the host's rank;
  `_gain(side)` = 0 when muted).
  Console: per-strip `gain` (shared `dj{n}_gain`, `_trim`), `gui/led_meter.LedMeter` meters, `table.GLOBALS` (crossfader,
  master, fx_delay, fx_beats, fx_reverb), Qt-free `remote_mix/fx.py` (`BeatDelay`, Schroeder `Reverb`, chunks ≤ line
  delay) on the régie's mix; MIDI mode = `RemoteAudioPanel.eventFilter` picks a `_sliders` widget to learn.
  `tracklist.search_urls` (Find this track); `recording.FlacRecorder` / `Mp3Recorder` (LAME 320 kb/s, FIFO of 1152-sample frames) / `open_recorder` / `self_check` (FLAC and MP3 via PyAV, run by `--self-check-opus` in the packaged app).
  `RemoteAudioPanel` = `ConsoleMixin` (`gui/remote_mix_console.py`: master, FX, gain, mute, MIDI mode) +
  `SharedMixerMixin` (`gui/remote_mix_shared.py`: shared table, roster, régie, recording) + the sound engine; mixins
  use `QCoreApplication.translate("RemoteAudioPanel", …)` and are listed in `update_translations.sh`.
  Tab layout: `window_size.FoldingColumns` (3 columns, then right folds under left, then stacked).
  Controller on the console: `MixerTrigger.port` (+ `fits`: "" = any port, old files), `controls.BUTTON_TARGETS`
  (`{side}_cue/_mute/_xf`, `fx_beats`) bound by `button_from_event` (Note On), `MixerControls.presses` →
  `RemoteAudioPanel.press`; MIDI mode also picks those buttons; `export_mapping` / `import_mapping`.
  Plan and checklist: `docs/enduser/features/remote-mix.md`.
