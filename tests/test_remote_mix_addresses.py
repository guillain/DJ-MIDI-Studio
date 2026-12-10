from djmidi.remote_mix import addresses


def test_the_address_to_give_comes_first_and_a_home_one_is_said_so():
    assert addresses.kind_of("192.168.1.20", "en0") == addresses.HOME
    assert addresses.kind_of("10.147.17.5", "feth1234") == addresses.SHARED  # ZeroTier on macOS
    assert addresses.kind_of("10.147.17.5", "ztabcdef") == addresses.SHARED  # ZeroTier on Linux
    assert addresses.kind_of("100.101.102.103", "utun4") == addresses.SHARED  # Tailscale
    assert addresses.kind_of("82.64.1.2", "en0") == addresses.INTERNET
    found = addresses.ordered([("192.168.1.20", addresses.HOME), ("10.147.17.5", addresses.SHARED)])
    assert found[0] == ("10.147.17.5", addresses.SHARED)


def test_copying_a_home_address_warns_it_only_works_at_home(tmp_path):
    from djmidi.gui.remote_mix_dialog import RemoteMixDialog

    dialog = RemoteMixDialog(link_factory=lambda: None, addresses=lambda: ["192.168.1.20"], report_dir=lambda: tmp_path)
    assert "home network only" in dialog.addresses_label.text()
    dialog.next_step = type("Step", (), {"action": "copy_address"})()
    dialog._do_next_step()
    assert "only works on your home network" in dialog.next_step_label.text()
    shared = RemoteMixDialog(
        link_factory=lambda: None, addresses=lambda: [("192.168.1.20", "home"), ("10.147.17.5", "shared")],
        report_dir=lambda: tmp_path,
    )
    assert shared.addresses_label.text().startswith("10.147.17.5 (private network you share")
    dialog.close()
    shared.close()
