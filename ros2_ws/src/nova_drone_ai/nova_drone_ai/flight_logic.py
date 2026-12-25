"""Pure-Python flight-state logic for NOVA (no ROS imports, unit-testable).

Inputs mirror fields verified in PX4 msg/versioned/VehicleStatus.msg (v4)
and VehicleLandDetected.msg on PX4 v1.18.0-beta1-302-g6f41d858b9.
Arming alone NEVER enables AI: airborne must be confirmed by the land
detector flags staying clear for `airborne_debounce_s`.
"""
from dataclasses import dataclass
from enum import Enum
from typing import Optional

ARMING_STATE_ARMED = 2
NAV_AUTO_LAND = 18


class FlightState(str, Enum):
    TELEMETRY_LOST = "TELEMETRY_LOST"
    GROUNDED = "GROUNDED"
    ARMED = "ARMED"
    TAKEOFF = "TAKEOFF"
    AIRBORNE = "AIRBORNE"
    LANDING = "LANDING"
    LANDED = "LANDED"
    FAILSAFE = "FAILSAFE"


@dataclass
class StatusSample:
    arming_state: int
    nav_state: int
    failsafe: bool


@dataclass
class LandSample:
    landed: bool
    maybe_landed: bool
    ground_contact: bool
    in_descend: bool = False


@dataclass
class Output:
    state: FlightState
    ai_enable: bool
    fault: str = ""


class FlightStateMachine:
    def __init__(self, status_timeout_s=3.0, land_timeout_s=6.0,
                 airborne_debounce_s=0.5, landed_debounce_s=0.5):
        # PX4 sends vehicle_status at >= 2 Hz and land_detected at >= 1 Hz of
        # SIMULATED time. At PX4_SIM_SPEED_FACTOR=0.5 that is 1 s and 2 s of
        # wall time, so the defaults allow about three missed messages.
        self.status_timeout_s = status_timeout_s
        self.land_timeout_s = land_timeout_s
        self.airborne_debounce_s = airborne_debounce_s
        self.landed_debounce_s = landed_debounce_s
        self._status: Optional[StatusSample] = None
        self._land: Optional[LandSample] = None
        self._status_rx = self._land_rx = None
        self._airborne_since = None
        self._landed_since = None
        self._was_flying = False
        self._has_landed = False
        self._state = FlightState.TELEMETRY_LOST

    def on_status(self, sample: StatusSample, now: float):
        self._status, self._status_rx = sample, now

    def on_land(self, sample: LandSample, now: float):
        self._land, self._land_rx = sample, now

    def _out(self, state, fault=""):
        self._state = state
        ai = state in (FlightState.AIRBORNE, FlightState.LANDING)
        return Output(state, ai, fault)

    def tick(self, now: float) -> Output:
        if self._status is None or now - self._status_rx > self.status_timeout_s:
            self._end_flight()
            # After a gap, a cached land sample may describe the past.
            self._land = None
            return self._out(FlightState.TELEMETRY_LOST, "vehicle_status stale")
        if self._land is None or now - self._land_rx > self.land_timeout_s:
            self._end_flight()
            return self._out(FlightState.TELEMETRY_LOST, "land_detected stale")
        s, land = self._status, self._land
        if s.failsafe:
            self._end_flight()
            return self._out(FlightState.FAILSAFE, "PX4 failsafe active")
        armed = s.arming_state == ARMING_STATE_ARMED
        if not armed:
            self._end_flight()
            if land.landed:
                return self._out(FlightState.GROUNDED)
            return self._out(FlightState.FAILSAFE, "disarmed while not landed")
        # armed from here on
        if self._was_flying:
            # Only a debounced 'landed' ends a flight; ground_contact or
            # maybe_landed flicker must not switch AI off mid-flight.
            if land.landed:
                if self._landed_since is None:
                    self._landed_since = now
                if now - self._landed_since >= self.landed_debounce_s:
                    self._end_flight()
                    self._has_landed = True
                    return self._out(FlightState.LANDED)
            else:
                self._landed_since = None
            if s.nav_state == NAV_AUTO_LAND or land.in_descend:
                return self._out(FlightState.LANDING)
            return self._out(FlightState.AIRBORNE)
        on_ground = land.landed or land.maybe_landed or land.ground_contact
        if on_ground:
            self._airborne_since = None
            return self._out(FlightState.LANDED if self._has_landed
                             else FlightState.ARMED)
        if self._airborne_since is None:
            self._airborne_since = now
        if now - self._airborne_since >= self.airborne_debounce_s:
            self._was_flying = True
            self._has_landed = False
            return self._out(FlightState.AIRBORNE)
        return self._out(FlightState.TAKEOFF)

    def _end_flight(self):
        """Forget the flight, so AI needs a fresh, debounced takeoff."""
        self._was_flying = False
        self._has_landed = False
        self._airborne_since = None
        self._landed_since = None
