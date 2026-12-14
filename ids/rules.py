#!/usr/bin/env python3
"""
IDS behavioral rules (see docs/04_ids_gps.md).

Each rule inspects one message from the telemetry stream and returns an Alert
if it observes something suspicious. The rules rest on a "normal-behaviour
profile" (the baseline telemetry capture): a single source, a stable message
rate, and no unexpected mode change or in-flight disarm.

GPS-related rules live in gps_check.py, not here.
"""

import time
from collections import deque


class Alert:
    def __init__(self, severity, rule, message):
        self.severity = severity        # "HIGH" / "MEDIUM" / "LOW"
        self.rule = rule
        self.message = message
        self.t = time.time()

    def __str__(self):
        return f"[{self.severity}] {self.rule}: {self.message}"


def _is_vehicle_heartbeat(msg):
    """Return True if this heartbeat comes from the vehicle (autopilot).
    Heartbeats from ground stations (GCS) or invalid autopilots do not
    represent the vehicle's mode, so the mode/disarm rules ignore them."""
    from pymavlink import mavutil
    if msg.get_type() != "HEARTBEAT":
        return False
    if msg.type == mavutil.mavlink.MAV_TYPE_GCS:
        return False
    if msg.autopilot == mavutil.mavlink.MAV_AUTOPILOT_INVALID:
        return False
    return True


class ModeChangeRule:
    """
    T1 / T11: an unexpected flight-mode transition, especially into a safety
    mode (LAND, RTL, BRAKE). If an attacker tries to land or recall the drone
    the mode changes. The IDS cannot know the operator's intent, so it records
    every mode transition and flags transitions into a safety mode as HIGH.
    Only the vehicle's own heartbeat is considered (not a ground station's).
    """
    SAFETY_MODES = {"LAND", "RTL", "BRAKE", "SMART_RTL"}

    def __init__(self):
        self.last_mode = None

    def check(self, msg):
        if not _is_vehicle_heartbeat(msg):
            return None
        from pymavlink import mavutil
        mode = mavutil.mode_string_v10(msg)
        if self.last_mode is None:
            self.last_mode = mode
            return None
        if mode != self.last_mode:
            prev, self.last_mode = self.last_mode, mode
            if mode in self.SAFETY_MODES:
                return Alert("HIGH", "ModeChange",
                             f"Unexpected mode transition: {prev} -> {mode} "
                             f"(safety mode; possible attack)")
            return Alert("MEDIUM", "ModeChange", f"Mode transition: {prev} -> {mode}")
        return None


class DisarmInFlightRule:
    """
    T11: the motors are disarmed while the drone is airborne. During a normal
    landing, disarm happens on the ground; a disarm at altitude means the
    motors were cut mid-flight, a serious attack indicator.
    """
    def __init__(self, alt_threshold=2.0):
        self.alt_threshold = alt_threshold
        self.last_alt = 0.0
        self.was_armed = False

    def check(self, msg):
        from pymavlink import mavutil
        t = msg.get_type()
        if t == "GLOBAL_POSITION_INT":
            self.last_alt = msg.relative_alt / 1000.0
            return None
        if t == "HEARTBEAT":
            if not _is_vehicle_heartbeat(msg):
                return None
            armed = bool(msg.base_mode & mavutil.mavlink.MAV_MODE_FLAG_SAFETY_ARMED)
            alert = None
            if self.was_armed and not armed and self.last_alt > self.alt_threshold:
                alert = Alert("HIGH", "DisarmInFlight",
                              f"Drone disarmed at {self.last_alt:.1f} m altitude "
                              f"(motors cut in flight)")
            self.was_armed = armed
            return alert
        return None


class MessageRateRule:
    """
    T10: message flooding. In the normal profile the message rate is stable at
    ~110 msg/s. If the rate exceeds a multiple of the baseline, flooding is
    suspected.
    """
    def __init__(self, window_s=2.0, baseline_rate=150, factor=3.0):
        self.window_s = window_s
        self.threshold = baseline_rate * factor
        self.times = deque()
        self.last_alert = 0.0

    def check(self, msg):
        now = time.time()
        self.times.append(now)
        while self.times and now - self.times[0] > self.window_s:
            self.times.popleft()
        rate = len(self.times) / self.window_s
        if rate > self.threshold and now - self.last_alert > 3:
            self.last_alert = now
            return Alert("MEDIUM", "MessageRate",
                         f"Abnormal message rate: {rate:.0f} msg/s "
                         f"(threshold {self.threshold:.0f})")
        return None


class NewSourceRule:
    """
    T1: in the normal profile there is a single source (system, component). If a
    previously unseen source appears on the telemetry link, an unauthorized
    device may have joined the channel.
    """
    def __init__(self):
        self.known = set()

    def check(self, msg):
        src = (msg.get_srcSystem(), msg.get_srcComponent())
        sys_id = src[0]
        known_systems = {s for s, _ in self.known}
        self.known.add(src)
        if sys_id not in known_systems and known_systems:
            return Alert("HIGH", "NewSource",
                         f"New/unknown source system id: {sys_id} "
                         f"(possible unauthorized station)")
        return None


def default_rules():
    return [ModeChangeRule(), DisarmInFlightRule(),
            MessageRateRule(), NewSourceRule()]
