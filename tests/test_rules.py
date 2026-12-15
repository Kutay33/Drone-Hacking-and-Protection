"""Minimal unit tests for the IDS rules. Run: python -m pytest tests/  (or python tests/test_rules.py)"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "ids"))
from pymavlink import mavutil
import rules, gps_check
mavlib = mavutil.mavlink

def _hb(mav, mode, armed=True):
    base = mavlib.MAV_MODE_FLAG_CUSTOM_MODE_ENABLED | (mavlib.MAV_MODE_FLAG_SAFETY_ARMED if armed else 0)
    e = mav.heartbeat_encode(mavlib.MAV_TYPE_QUADROTOR, mavlib.MAV_AUTOPILOT_ARDUPILOTMEGA, base, mode, mavlib.MAV_STATE_ACTIVE)
    return mav.decode(bytearray(e.pack(mav)))

def _pos(mav, lat, lon, alt=10.0):
    e = mav.global_position_int_encode(0, int(lat*1e7), int(lon*1e7), int(alt*1000), int(alt*1000), 0,0,0,0)
    return mav.decode(bytearray(e.pack(mav)))

def test_mode_change_detected():
    mav = mavutil.mavlink.MAVLink(None, srcSystem=1)
    r = rules.ModeChangeRule()
    assert r.check(_hb(mav, 4)) is None           # GUIDED baseline
    a = r.check(_hb(mav, 9))                        # LAND
    assert a and a.rule == "ModeChange" and a.severity == "HIGH"

def test_new_source_detected():
    v = mavutil.mavlink.MAVLink(None, srcSystem=1)
    k = mavutil.mavlink.MAVLink(None, srcSystem=200)
    r = rules.NewSourceRule()
    assert r.check(_hb(v, 4)) is None
    a = r.check(_hb(k, 0))
    assert a and a.rule == "NewSource"

def test_position_jump_detected():
    mav = mavutil.mavlink.MAVLink(None, srcSystem=1)
    r = gps_check.PositionJumpRule()
    assert r.check(_pos(mav, -35.3632, 149.1652)) is None
    a = r.check(_pos(mav, -35.3632 + 0.003, 149.1652))   # ~330 m jump
    assert a and a.rule == "PositionJump"

def test_no_false_positive_on_drift():
    mav = mavutil.mavlink.MAVLink(None, srcSystem=1)
    r = gps_check.PositionJumpRule()
    lat = -35.3632
    for _ in range(20):
        lat += 0.000003            # < 1 m drift
        assert r.check(_pos(mav, lat, 149.1652)) is None

if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn(); print("PASS", name)
    print("all tests passed")
