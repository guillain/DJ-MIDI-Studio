# Contributing 🤝

> Contributions are welcome: fixes, tests, controller profiles, documentation,
> and carefully scoped experiments.

📍 [Docs](../README.md) › [Developer](README.md) › Contributing

## Table of Contents

- [What to contribute](#what-to-contribute)
- [Branch and change proposal](#branch-and-change-proposal)
- [Pull request checklist](#pull-request-checklist)
- [Accessibility](#accessibility)
- [Controller and MIDI contributions](#controller-and-midi-contributions)
- [AI-assisted contributions](#ai-assisted-contributions)
- [Review expectations](#review-expectations)

## What to contribute

The short version for newcomers is the root [CONTRIBUTING.md](../../CONTRIBUTING.md); this page is the
full guide. Issues use the forms in `.github/ISSUE_TEMPLATE/` and pull requests the checklist in
`.github/PULL_REQUEST_TEMPLATE.md`.


- 🐛 Reproducible bug fixes with a regression test.
- ✨ Focused features aligned with the current architecture.
- 🎛️ Controller profiles backed by official documentation or clearly labeled
  hardware captures.
- 🧪 Tests, fixtures, accessibility improvements, and CI fixes.
- 📚 English documentation, diagrams, screenshots, and examples.

## Branch and change proposal

```bash
git switch -c fix/short-description
```

Keep commits focused. Explain the problem, proposed behavior, alternatives
considered, and validation in the pull request. For a release preparation
branch, use [`scripts/scm_release.sh`](../../scripts/scm_release.sh) as
described in [Build and Release](cicd/build-and-release.md).

## Pull request checklist

- [ ] The change has a clear user or maintainer benefit.
- [ ] Focused tests were added or updated.
- [ ] `bash scripts/test.sh quick` passes.
- [ ] `bash scripts/test.sh quality` was run when relevant.
- [ ] Documentation and the appropriate index were updated.
- [ ] No private mappings, credentials, generated caches, or unrelated files
      are included.
- [ ] Hardware claims identify their evidence and limitations.

## Accessibility

`tests/test_accessibility.py` keeps three things true; a new window or
widget should too:

- **Every button has a name a screen reader can announce.** A button with
  readable text is named by it; an icon or a bare glyph (`⚙`, `☰`, `⟳`)
  needs a tooltip saying what it does, and
  `gui.accessibility.name_icon_buttons(widget)` (called at the end of the
  window's construction) copies it into the accessible name and keeps it
  in step when the tooltip changes. New dialogs join
  `tests/test_small_windows.py`'s list, which this test also walks.
- **Every control is reachable with Tab** (no `Qt.NoFocus`), except the two
  on purpose: the command palette's result list (the search field drives
  it) and Stage Mode's log.
- **Theme text reaches WCAG AA contrast** (4.5:1) in both themes, for every
  text/background pair in `gui.accessibility.TEXT_PAIRS`. Add the pair when
  the QSS draws text with a new token.

## Controller and MIDI contributions

Use [Controller Setup](../enduser/user-guide.md) to learn or import triggers. Preserve
the raw channel/type/data values, cite the official source in
[Controller Documentation](../../controllers/README.md), and mark profiles as
provisional when they have not been checked on target hardware. Do not infer a
complete MIDI map from a product image.

Support for **another DJ program** is a software plugin: see
[Writing a software plugin](design/software-plugins.md), start from
[`examples/software-plugin`](../../examples/software-plugin/README.md), and
run `scripts/check_software_plugin.py` on real sample files before opening
the pull request.

## AI-assisted contributions

AI tools may help explore, draft, test, or review code, but the contributor is
accountable for the final patch. Follow [AI-Assisted Development](agent/ai-assisted-development.md)
and keep reusable prompts/context in [Agent Assets](agent/assets/README.md).

## Review expectations

Reviewers look for correctness, backwards compatibility, test quality,
maintainability, user-facing documentation, and safe MIDI behavior. A clean
CI result is necessary but does not replace human review of mappings or release
artifacts.
