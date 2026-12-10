"""Which of this computer's addresses another DJ can reach. Qt-free.

A home address (192.168.…, 10.…, 172.16-31.…) only works for a DJ on the same network; a DJ in
another town needs the address of a private network you share (ZeroTier, or Tailscale), or your
internet address with the ports forwarded on the router. The address on top is the one to give.
"""

from __future__ import annotations

import ipaddress

from djmidi.i18n import QT_TRANSLATE_NOOP

SHARED, INTERNET, HOME = "shared", "internet", "home"
ORDER = {SHARED: 0, INTERNET: 1, HOME: 2}
KIND_TEXT = {
    SHARED: QT_TRANSLATE_NOOP("RemoteMixAddresses", "{address} (private network you share: works from anywhere)"),
    INTERNET: QT_TRANSLATE_NOOP("RemoteMixAddresses", "{address} (internet)"),
    HOME: QT_TRANSLATE_NOOP("RemoteMixAddresses", "{address} (home network only)"),
}
_CGNAT = ipaddress.ip_network("100.64.0.0/10")  # Tailscale gives its addresses there


def kind_of(address: str, interface: str = "") -> str:
    """shared (a ZeroTier / Tailscale interface), internet (a public address) or home (a private one)."""
    name = interface.casefold()
    if name.startswith(("zt", "feth")) or "zerotier" in name or "tailscale" in name:
        return SHARED
    try:
        ip = ipaddress.ip_address(address)
    except ValueError:
        return HOME
    if ip in _CGNAT:
        return SHARED
    return HOME if ip.is_private else INTERNET


def ordered(found: list[tuple[str, str]]) -> list[tuple[str, str]]:
    """(address, kind) pairs, the one to give first."""
    return sorted(found, key=lambda pair: ORDER.get(pair[1], 3))


__all__ = ["HOME", "INTERNET", "KIND_TEXT", "SHARED", "kind_of", "ordered"]
