# Security Policy

DJ MIDI Studio is a desktop app: it reads your mappings, your music folders and your MIDI devices,
and it talks to the network only for what you start yourself (Mix together, Ableton Link, the
update check). This page says which versions get fixes and how to report a vulnerability privately.

## Supported versions

Only the **latest release** gets security fixes. Releases come out often (every merge to `main`
builds one), so the fix for a report ships in the next release rather than as a back-port.

| Version | Supported |
| --- | --- |
| Latest [release](https://github.com/guillain/DJ-MIDI-Studio/releases/latest) | ✅ |
| Anything older | ❌ — please update |

## Reporting a vulnerability

**Please do not open a public issue for a security problem.**

Use GitHub's private reporting: on the repository, open the **Security** tab and click
**Report a vulnerability** ([direct link](https://github.com/guillain/DJ-MIDI-Studio/security/advisories/new)).
Only the maintainer sees the report.

Helpful in a report:

- the version (`Help → Report a Problem…` shows it) and your system (macOS, Windows, Linux);
- what an attacker can do, and what they need first (a crafted mapping file, a peer on the same
  network during Mix together, a file in a scanned music folder…);
- steps or a sample file that show it. Please strip anything personal from logs and files.

What happens next:

- an acknowledgement within **7 days**;
- an assessment and, when it is confirmed, a fix in a release, with credit in the advisory
  if you want it;
- the advisory is published once the fixed release is out.

## Scope

In scope: the app and its release builds — parsing of mapping and library files (Serato, Traktor,
rekordbox, Mixxx, VirtualDJ), the music and sample scanners, the Mix together network protocol, the
plugin loading, the build and release workflows.

Out of scope: vulnerabilities in DJ software, controllers' firmware or operating systems
themselves; issues that need an attacker who already controls your user account.

## What the app never does

These are design rules, and a way to tell if something is wrong:

- it never writes your Serato, Traktor, rekordbox or VirtualDJ files, or your audio files, unless
  you click the feature made for exactly that;
- it never sends anything by itself: problem reports and controller submissions open a
  pre-filled GitHub page that **you** review and submit;
- the update check only reads the latest release number; it never downloads or installs anything.
