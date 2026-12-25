from nova_drone_ai.flight_logic import (FlightStateMachine, FlightState,
                                        StatusSample, LandSample)

DIS, ARM = 1, 2
GROUND = LandSample(True, True, True)
AIR = LandSample(False, False, False)


def feed(m, t, arming, land, nav=4, failsafe=False):
    m.on_status(StatusSample(arming, nav, failsafe), t)
    m.on_land(land, t)
    return m.tick(t)


def test_no_data_is_telemetry_lost():
    assert FlightStateMachine().tick(0.0).state == FlightState.TELEMETRY_LOST


def test_disarmed_on_ground_is_grounded_ai_off():
    o = feed(FlightStateMachine(), 0.0, DIS, GROUND)
    assert o.state == FlightState.GROUNDED and not o.ai_enable


def test_armed_alone_does_not_enable_ai():
    m = FlightStateMachine()
    for t in (0.0, 1.0, 2.0, 3.0):
        o = feed(m, t, ARM, GROUND)
        assert o.state == FlightState.ARMED and not o.ai_enable


def test_takeoff_is_debounced_then_airborne():
    m = FlightStateMachine(airborne_debounce_s=0.5)
    feed(m, 0.0, ARM, GROUND)
    o = feed(m, 0.1, ARM, AIR)
    assert o.state == FlightState.TAKEOFF and not o.ai_enable
    o = feed(m, 0.7, ARM, AIR)
    assert o.state == FlightState.AIRBORNE and o.ai_enable


def test_brief_airborne_blip_does_not_enable_ai():
    m = FlightStateMachine(airborne_debounce_s=0.5)
    feed(m, 0.0, ARM, GROUND)
    feed(m, 0.1, ARM, AIR)
    o = feed(m, 0.2, ARM, GROUND)
    assert o.state == FlightState.ARMED and not o.ai_enable


def _airborne(m):
    feed(m, 0.0, ARM, GROUND)
    feed(m, 0.1, ARM, AIR)
    return feed(m, 0.7, ARM, AIR)


def test_ground_contact_flicker_keeps_ai_on():
    m = FlightStateMachine()
    _airborne(m)
    o = feed(m, 0.8, ARM, LandSample(False, False, True))
    assert o.state == FlightState.AIRBORNE and o.ai_enable


def test_landing_then_landed_disables_ai():
    m = FlightStateMachine(landed_debounce_s=0.5)
    _airborne(m)
    o = feed(m, 1.0, ARM, AIR, nav=18)
    assert o.state == FlightState.LANDING and o.ai_enable
    o = feed(m, 2.0, ARM, GROUND, nav=18)
    assert o.state == FlightState.LANDING and o.ai_enable
    o = feed(m, 2.6, ARM, GROUND, nav=18)
    assert o.state == FlightState.LANDED and not o.ai_enable
    o = feed(m, 3.0, DIS, GROUND)
    assert o.state == FlightState.GROUNDED and not o.ai_enable


def test_stale_status_disables_ai():
    m = FlightStateMachine(status_timeout_s=1.0)
    _airborne(m)
    o = m.tick(5.0)
    assert o.state == FlightState.TELEMETRY_LOST and not o.ai_enable
    assert "stale" in o.fault


def test_failsafe_disables_ai():
    m = FlightStateMachine()
    _airborne(m)
    o = feed(m, 0.8, ARM, AIR, failsafe=True)
    assert o.state == FlightState.FAILSAFE and not o.ai_enable


def test_telemetry_returning_on_the_ground_keeps_ai_off():
    m = FlightStateMachine()
    _airborne(m)
    assert m.tick(10.0).state == FlightState.TELEMETRY_LOST
    for t in (20.0, 20.3, 20.6, 21.0):
        assert not feed(m, t, ARM, GROUND).ai_enable


def test_telemetry_returning_in_flight_reconfirms_airborne():
    m = FlightStateMachine()
    _airborne(m)
    m.tick(10.0)
    assert not feed(m, 20.0, ARM, AIR).ai_enable
    assert feed(m, 20.6, ARM, AIR).ai_enable


def test_old_land_sample_is_not_reused_after_a_status_gap():
    m = FlightStateMachine(status_timeout_s=1.0, land_timeout_s=60.0)
    _airborne(m)
    m.tick(5.0)
    m.on_status(StatusSample(ARM, 4, False), 5.1)
    assert m.tick(5.1).state == FlightState.TELEMETRY_LOST


def test_blip_after_landing_does_not_reenable_ai():
    m = FlightStateMachine()
    _airborne(m)
    feed(m, 2.0, ARM, GROUND)
    assert feed(m, 2.6, ARM, GROUND).state == FlightState.LANDED
    assert not feed(m, 2.7, ARM, AIR).ai_enable
    assert feed(m, 2.8, ARM, GROUND).state == FlightState.LANDED
    # A real second takeoff still works.
    feed(m, 3.0, ARM, AIR)
    assert feed(m, 3.6, ARM, AIR).ai_enable


def test_default_timeouts_tolerate_half_speed_simulation():
    m = FlightStateMachine()
    _airborne(m)
    t = 0.7
    while t < 60:
        t += 0.05
        k = round(t / 0.05)
        if k % 21 == 0:
            m.on_status(StatusSample(ARM, 4, False), t)
        if k % 42 == 0:
            m.on_land(AIR, t)
        assert m.tick(t).ai_enable
