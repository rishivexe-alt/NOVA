from nova_drone_ai.vision_logic import (ACTION, STANDBY, FeedSelector,
                                        LatestFrame)


def test_action_refused_while_gate_closed():
    s = FeedSelector()
    ok, why = s.request(ACTION)
    assert not ok and 'closed' in why and s.feed == STANDBY


def test_switching_and_reset_on_gate_close():
    s = FeedSelector()
    s.set_gate(True)
    assert s.feed == STANDBY
    assert s.request(ACTION)[0] and s.feed == ACTION
    s.set_gate(True)
    assert s.feed == ACTION
    s.set_gate(False)
    s.set_gate(True)
    assert s.feed == STANDBY


def test_unknown_feed_rejected():
    s = FeedSelector()
    s.set_gate(True)
    assert not s.request(7)[0] and s.feed == STANDBY


def test_only_newest_frame_is_kept():
    box = LatestFrame()
    for i in range(5):
        box.put(i)
    assert box.take() == 4 and box.take() is None and box.dropped == 4
