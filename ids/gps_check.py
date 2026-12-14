#!/usr/bin/env python3
"""
GPS consistency checks (see docs/04_ids_gps.md).

Detection of T2 (GPS spoofing). A spoofed GPS signal shifts the reported
position abruptly. These rules catch physically impossible position jumps and
inconsistencies between the position-derived speed and the vehicle's own
reported velocity.
"""

import math
import time


def haversine_m(lat1, lon1, lat2, lon2):
    """Distance between two latitude/longitude points, in metres."""
    R = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * R * math.asin(math.sqrt(a))


class Alert:
    def __init__(self, severity, rule, message):
        self.severity = severity
        self.rule = rule
        self.message = message
        self.t = time.time()

    def __str__(self):
        return f"[{self.severity}] {self.rule}: {self.message}"


class PositionJumpRule:
    """
    If the distance between two consecutive positions exceeds what is reachable
    in the elapsed time (i.e. the implied speed exceeds a sane limit), a
    position jump has occurred. For a multirotor, anything above ~30 m/s is
    not realistic.
    """
    def __init__(self, max_speed=30.0):
        self.max_speed = max_speed
        self.last = None   # (t, lat, lon)

    def check(self, msg):
        if msg.get_type() != "GLOBAL_POSITION_INT":
            return None
        now = time.time()
        lat, lon = msg.lat / 1e7, msg.lon / 1e7
        if self.last is not None:
            t0, lat0, lon0 = self.last
            dt = max(now - t0, 1e-3)
            dist = haversine_m(lat0, lon0, lat, lon)
            implied = dist / dt
            if implied > self.max_speed and dist > 5.0:
                self.last = (now, lat, lon)
                return Alert("HIGH", "PositionJump",
                             f"Position jump: {dist:.0f} m / {dt:.2f} s = "
                             f"{implied:.0f} m/s (possible GPS spoofing)")
        self.last = (now, lat, lon)
        return None


class VelocityConsistencyRule:
    """
    GLOBAL_POSITION_INT carries both the position (lat/lon) and the vehicle's
    own velocity estimate (vx, vy). If spoofing jumps the position, the
    position-derived speed will not match the reported speed. A large gap
    between them is suspicious.
    """
    def __init__(self, tolerance=15.0):
        self.tolerance = tolerance
        self.last = None   # (t, lat, lon)

    def check(self, msg):
        if msg.get_type() != "GLOBAL_POSITION_INT":
            return None
        now = time.time()
        lat, lon = msg.lat / 1e7, msg.lon / 1e7
        reported = math.hypot(msg.vx / 100.0, msg.vy / 100.0)
        alert = None
        if self.last is not None:
            t0, lat0, lon0 = self.last
            dt = max(now - t0, 1e-3)
            derived = haversine_m(lat0, lon0, lat, lon) / dt
            if abs(derived - reported) > self.tolerance:
                alert = Alert("MEDIUM", "VelocityInconsistency",
                              f"Position-derived speed {derived:.0f} m/s, reported "
                              f"{reported:.0f} m/s (gap {abs(derived-reported):.0f})")
        self.last = (now, lat, lon)
        return alert


class SatelliteDropRule:
    """
    A sudden drop in satellite count or a worsening fix type can indicate the
    onset of jamming or spoofing.
    """
    def __init__(self, min_sats=6):
        self.min_sats = min_sats
        self.last_sats = None

    def check(self, msg):
        if msg.get_type() != "GPS_RAW_INT":
            return None
        sats = msg.satellites_visible
        alert = None
        if self.last_sats is not None and self.last_sats >= self.min_sats \
                and sats < self.min_sats:
            alert = Alert("MEDIUM", "SatelliteDrop",
                          f"Satellite count {self.last_sats} -> {sats} "
                          f"(possible signal loss/jamming)")
        self.last_sats = sats
        return alert


def gps_rules():
    return [PositionJumpRule(), VelocityConsistencyRule(), SatelliteDropRule()]
