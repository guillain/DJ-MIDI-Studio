from djmidi.software_start import SoftwareStartWatch


def test_the_scene_is_sent_again_twice_after_the_software_starts():
    watch = SoftwareStartWatch(delays=(15.0, 45.0))
    assert not watch.feed(False, 0.0)  # first look: Serato closed
    assert not watch.feed(True, 100.0)  # just opened
    assert not watch.feed(None, 110.0)
    assert watch.feed(None, 116.0)  # 15 s later
    assert not watch.feed(True, 120.0)
    assert watch.feed(None, 146.0)  # 45 s later
    assert not watch.feed(True, 300.0)  # twice only
    assert not watch.feed(False, 400.0) and not watch.feed(True, 500.0)
    assert watch.feed(None, 516.0)  # opened again: sent again


def test_software_already_open_at_launch_is_not_a_start():
    watch = SoftwareStartWatch()
    assert not watch.feed(True, 0.0)
    assert not any(watch.feed(True, t) for t in (20.0, 60.0, 120.0))


def test_the_process_list_is_read_every_few_seconds_only():
    watch = SoftwareStartWatch(check_every=6.0)
    assert watch.check_due(0.0) and not watch.check_due(2.0) and watch.check_due(6.0)
