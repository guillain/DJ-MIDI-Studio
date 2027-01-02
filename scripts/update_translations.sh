#!/usr/bin/env bash
# Refresh the interface translations (issue #263).
#
#   scripts/update_translations.sh
#
# 1. pyside6-lupdate re-reads every source file listed below and adds any new
#    tr() string to src/djmidi/translations/djmidi_<lang>.ts (existing
#    translations are kept; strings no longer in the code are marked obsolete
#    and dropped with -no-obsolete; -locations none keeps line numbers out of
#    the catalogue, so an unrelated edit to a source file never touches it).
# 2. Translate the new <message> entries (Qt Linguist: `uv run pyside6-linguist
#    src/djmidi/translations/djmidi_fr.ts`, or edit the XML by hand).
# 3. Re-run this script: pyside6-lrelease compiles each .ts into the .qm the app
#    loads at launch. Commit both files; tests/test_i18n.py fails when a .qm is
#    older than its .ts or a wrapped string is left untranslated.
#
# A file that gains tr() calls must be added to SOURCES -- so must a Qt-free
# module whose constants are marked with its own QT_TRANSLATE_NOOP (issue #306).
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

SOURCES=(
  src/djmidi/deck_layers.py
  src/djmidi/automations.py
  src/djmidi/sampler.py
  src/djmidi/sound_bank.py
  src/djmidi/gui/sampler_output.py
  src/djmidi/output_names.py
  src/djmidi/gui/journey_step_dialog.py
  src/djmidi/gui/remote_mix_dialog.py
  src/djmidi/gui/remote_mix_audio.py
  src/djmidi/gui/remote_mix_console.py
  src/djmidi/gui/remote_mix_shared.py
  src/djmidi/gui/remote_mix_mapping.py
  src/djmidi/gui/remote_mix_listen.py
  src/djmidi/gui/remote_mix_signals.py
  src/djmidi/gui/remote_mix_surface.py
  src/djmidi/gui/remote_mix_tracklist.py
  src/djmidi/gui/remote_mix_talk.py
  src/djmidi/remote_mix/signals.py
  src/djmidi/remote_mix/probe.py
  src/djmidi/remote_mix/addresses.py
  src/djmidi/gui/main_window.py
  src/djmidi/gui/main_window_parts/_shared.py
  src/djmidi/gui/main_window_parts/docks.py
  src/djmidi/gui/main_window_parts/files.py
  src/djmidi/gui/main_window_parts/live_midi.py
  src/djmidi/gui/main_window_parts/macros.py
  src/djmidi/gui/main_window_parts/mapping_views.py
  src/djmidi/gui/main_window_parts/tools.py
  src/djmidi/gui/preferences_dialog.py
  src/djmidi/gui/first_run_wizard.py
  src/djmidi/gui/live_ready_dialog.py
  src/djmidi/gui/midi_latency_dialog.py
  src/djmidi/gui/layer_map_dialog.py
  src/djmidi/gui/deck_copy_dialog.py
  src/djmidi/gui/snapshots_dialog.py
  src/djmidi/gui/mixxx_export_dialog.py
  src/djmidi/mixxx_export.py
  src/djmidi/gui/whats_new_dialog.py
  src/djmidi/deck_copy.py
  src/djmidi/gui/music_library_view.py
  src/djmidi/gui/samples_view.py
  src/djmidi/gui/library_stats_dialog.py
  src/djmidi/gui/rename_files_dialog.py
  src/djmidi/gui/organize_files_dialog.py
  src/djmidi/gui/change_history_dialog.py
  src/djmidi/gui/set_preparation.py
  src/djmidi/gui/set_order_dialog.py
  src/djmidi/gui/generate_set_dialog.py
  src/djmidi/gui/style_blend_dialog.py
  src/djmidi/gui/smart_export_dialog.py
  src/djmidi/gui/audio_preview.py
  src/djmidi/midi_latency.py
  src/djmidi/library/dj_playlists.py
  src/djmidi/library/keep_copy.py
  src/djmidi/library/rename.py
  src/djmidi/library/samples.py
  src/djmidi/gui/sample_picker.py
  src/djmidi/gui/sound_shape_dialog.py
  src/djmidi/sound_shape.py
  src/djmidi/gui/duplicates_dialog.py
  src/djmidi/gui/trash_confirm_dialog.py
  src/djmidi/gui/merge_copies_dialog.py
  src/djmidi/gui/health_report_dialog.py
  src/djmidi/controller_sync.py
  src/djmidi/library/set_prep.py
  src/djmidi/library/smart_playlist.py
  src/djmidi/library/health.py
  src/djmidi/gui/help_texts.py
  src/djmidi/gui/help_button.py
  src/djmidi/live_ready.py
  src/djmidi/midi_macros.py
  src/djmidi/library/change_log.py
  src/djmidi/gui/layout_view.py
  src/djmidi/gui/layer_toggles.py
  src/djmidi/gui/live_send.py
  src/djmidi/gui/tree_model.py
  src/djmidi/gui/deck_tree.py
  src/djmidi/gui/controller_tree.py
  src/djmidi/gui/edit_panel.py
  src/djmidi/midi_learn.py
  src/djmidi/gui/function_search_view.py
  src/djmidi/function_search.py
  src/djmidi/gui/controller_image_view.py
  src/djmidi/gui/controller_setup.py
  src/djmidi/gui/controller_submission_dialog.py
  src/djmidi/catalog/codegen.py
  src/djmidi/gui/introduction_view.py
  src/djmidi/gui/live_monitor.py
  src/djmidi/gui/set_analysis_dialog.py
  src/djmidi/gui/set_replay_dialog.py
  src/djmidi/gui/stems_dialog.py
  src/djmidi/gui/stems_player_dialog.py
  src/djmidi/library/stems.py
  src/djmidi/gui/set_catalogue_dialog.py
  src/djmidi/gui/set_insights_dialog.py
  src/djmidi/gui/track_index_dialog.py
  src/djmidi/set_insights.py
  src/djmidi/gui/power_on_dialog.py
  src/djmidi/live_dataset.py
  src/djmidi/gui/surface_designer.py
  src/djmidi/atelier/surface.py
  src/djmidi/atelier/serato_export.py
  src/djmidi/atelier/surface_sheet.py
  src/djmidi/atelier/surface_from_serato.py
  src/djmidi/atelier/surface_templates.py
  src/djmidi/atelier/surface_from_catalog.py
  src/djmidi/gui/startup_check_dialog.py
  src/djmidi/gui/start_hint.py
  src/djmidi/startup_check.py
  src/djmidi/controller_hub.py
  src/djmidi/pad_latency.py
  src/djmidi/gui/controller_hub_view.py
  src/djmidi/tempo_source.py
  src/djmidi/tunables.py
  src/djmidi/sync_check.py
  src/djmidi/live_overview.py
  src/djmidi/gui/midi_routing_view.py
  src/djmidi/gui/midi_route_transform_dialog.py
  src/djmidi/gui/metronome_view.py
  src/djmidi/gui/controller_emulator.py
  src/djmidi/gui/feature_card.py
  src/djmidi/gui/feature_step_dialog.py
  src/djmidi/gui/atelier_view.py
  src/djmidi/gui/current_controller.py
  src/djmidi/gui/led_probe_dialog.py
  src/djmidi/gui/colour_chart_dialog.py
  src/djmidi/gui/ring_finder_dialog.py
  src/djmidi/gui/sync_console_dialog.py
  src/djmidi/gui/live_dashboard.py
  src/djmidi/gui/machine.py
  src/djmidi/gui/look_editor.py
  src/djmidi/looks.py
  src/djmidi/gui/force_tempo.py
  src/djmidi/gui/test_center.py
  src/djmidi/atelier/actions.py
  src/djmidi/atelier/describe.py
  src/djmidi/atelier/remap.py
  src/djmidi/atelier/macro_edit.py
  src/djmidi/gui/atelier_macro_panel.py
  src/djmidi/hardware_session.py
  src/djmidi/case_edit.py
  src/djmidi/gui/hardware_session_dialog.py
  src/djmidi/serato_learn.py
  src/djmidi/gui/serato_learn_dialog.py
  src/djmidi/serato_check.py
  src/djmidi/gui/serato_check_dialog.py
  src/djmidi/gui/pad_colour_panel.py
  src/djmidi/gui/profile_library_dialog.py
  src/djmidi/gui/geometry_editor.py
  src/djmidi/gui/profile_check.py
  src/djmidi/gui/profile_check_dialog.py
  src/djmidi/atelier/captures.py
  src/djmidi/atelier/library.py
  src/djmidi/validator.py
  src/djmidi/integration_detection.py
  src/djmidi/function_names.py
  src/djmidi/atelier/function_map.py
  src/djmidi/function_categories.py
  src/djmidi/session_player.py
  src/djmidi/gui/macro_editor.py
  src/djmidi/gui/cheat_sheet.py
  src/djmidi/gui/cheat_sheet_dialog.py
  src/djmidi/gui/cheat_sheet_pdf.py
  src/djmidi/gui/cheat_sheet_html.py
  src/djmidi/mapping_diff.py
  src/djmidi/gui/mapping_diff_dialog.py
  src/djmidi/gui/command_palette.py
  src/djmidi/command_palette.py
  src/djmidi/gui/helpful_notes_dialog.py
  src/djmidi/gui/report_problem_dialog.py
  src/djmidi/gui/safe_update_dialog.py
  src/djmidi/gui/stage_window.py
  src/djmidi/stage.py
  src/djmidi/gui/sync_set_editor.py
  src/djmidi/gui/commands.py
)
LANGUAGES=(fr de)

for language in "${LANGUAGES[@]}"; do
  catalogue="src/djmidi/translations/djmidi_${language}.ts"
  uv run pyside6-lupdate -no-obsolete -locations none "${SOURCES[@]}" -ts "$catalogue"
  uv run pyside6-lrelease "$catalogue" -qm "${catalogue%.ts}.qm"
done
