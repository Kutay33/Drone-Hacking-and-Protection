#!/usr/bin/env python3
"""
IDS benchmark harness (see docs/04_ids_gps.md and the chapter, Section X.6).

Runs the intrusion-detection rules over N independent, randomized trials for
three workloads — a normal flight, a command-injection attack, and a GPS-
spoofing attack — and reports, for each attack class, the detection rate with a
95% Clopper–Pearson confidence interval, the detection latency (mean ± std), and
the false-positive rate on normal flight.

Each trial generates a fresh synthetic MAVLink telemetry stream at a realistic
per-message-type cadence (4 Hz) with randomized start position, heading drift and
timing jitter, so trials are independent. A virtual clock drives the rules' time
calculations, so timing is deterministic and reproducible via --seed.

Usage:
    python benchmarks/run_benchmark.py                 # 30 trials, seed 0
    python benchmarks/run_benchmark.py --trials 30 --seed 0 --out benchmarks/results
"""

import argparse
import csv
import math
import os
import random
import statistics
import sys

from pymavlink import mavutil

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "ids"))
import rules as rules_mod
import gps_check as gps_mod

mavlib = mavutil.mavlink

# ---- virtual clock: patch time.time used inside the rule modules ----
class Clock:
    def __init__(self):
        self.t = 0.0
    def time(self):
        return self.t

CLOCK = Clock()
rules_mod.time.time = CLOCK.time
gps_mod.time.time = CLOCK.time

# ---- message generation (encode -> pack -> decode so headers are set) ----
_mav_vehicle = mavutil.mavlink.MAVLink(None, srcSystem=1, srcComponent=1)
_mav_attacker = mavutil.mavlink.MAVLink(None, srcSystem=200, srcComponent=230)

def _mk(mav, enc):
    return mav.decode(bytearray(enc.pack(mav)))

def hb_vehicle(mode, armed=True):
    base = mavlib.MAV_MODE_FLAG_CUSTOM_MODE_ENABLED | (mavlib.MAV_MODE_FLAG_SAFETY_ARMED if armed else 0)
    return _mk(_mav_vehicle, _mav_vehicle.heartbeat_encode(
        mavlib.MAV_TYPE_QUADROTOR, mavlib.MAV_AUTOPILOT_ARDUPILOTMEGA, base, mode, mavlib.MAV_STATE_ACTIVE))

def hb_attacker():
    return _mk(_mav_attacker, _mav_attacker.heartbeat_encode(
        mavlib.MAV_TYPE_GCS, mavlib.MAV_AUTOPILOT_INVALID, 0, 0, mavlib.MAV_STATE_ACTIVE))

def pos_vehicle(lat, lon, alt_m, vx=0.0, vy=0.0):
    return _mk(_mav_vehicle, _mav_vehicle.global_position_int_encode(
        0, int(lat * 1e7), int(lon * 1e7), int(alt_m * 1000), int(alt_m * 1000),
        int(vx * 100), int(vy * 100), 0, 0))

def gps_raw(sats, fix=6):
    return _mk(_mav_vehicle, _mav_vehicle.gps_raw_int_encode(
        0, fix, int(-35.363 * 1e7), int(149.165 * 1e7), 584000, 100, 100, 65535, 65535, sats))

GUIDED, LAND = 4, 9
DT = 0.25  # 4 Hz per message type


def fresh_rules():
    return rules_mod.default_rules() + gps_mod.gps_rules()


def run_trial(kind, rng):
    """Run one trial. Returns (detected: bool, latency_s: float|None, false_positives: int)."""
    CLOCK.t = 0.0
    rset = fresh_rules()
    lat = -35.363262 + rng.uniform(-0.01, 0.01)
    lon = 149.165237 + rng.uniform(-0.01, 0.01)
    alt = 10.0
    rounds = 40
    inject_round = rng.randint(12, 24) if kind != "normal" else None
    inject_time = None
    first_alert_time = None
    false_positives = 0

    # which alert rules count as a correct detection for each attack
    want = {
        "injection": {"NewSource", "ModeChange"},
        "spoofing": {"PositionJump", "VelocityInconsistency"},
        "normal": set(),
    }[kind]

    mode = GUIDED
    for r in range(rounds):
        # small realistic drift (< ~1 m) + heading jitter
        lat += rng.uniform(-0.000004, 0.000004)
        lon += rng.uniform(-0.000004, 0.000004)
        vx = rng.uniform(-0.4, 0.4)
        vy = rng.uniform(-0.4, 0.4)

        attack_now = (inject_round is not None and r == inject_round)
        if attack_now:
            inject_time = CLOCK.t
            if kind == "spoofing":
                offset_deg = rng.uniform(0.002, 0.004)  # ~220–440 m
                ang = rng.uniform(0, 2 * math.pi)
                lat += offset_deg * math.cos(ang)
                lon += offset_deg * math.sin(ang)
            elif kind == "injection":
                mode = LAND

        msgs = [hb_vehicle(mode), pos_vehicle(lat, lon, alt, vx, vy),
                gps_raw(10), gps_raw(10)]
        if kind == "injection" and inject_round is not None and r >= inject_round:
            msgs.insert(0, hb_attacker())  # unauthorized station now present

        for m in msgs:
            for rule in rset:
                a = rule.check(m)
                if not a:
                    continue
                if kind == "normal":
                    false_positives += 1
                elif a.rule in want and first_alert_time is None and inject_time is not None:
                    first_alert_time = CLOCK.t
        CLOCK.t += DT

    detected = first_alert_time is not None
    latency = (first_alert_time - inject_time) if (detected and inject_time is not None) else None
    return detected, latency, false_positives


def measure_processing_time(runs=10, per_run=5000, warmup=500, seed=0):
    """Mean +/- std microseconds to evaluate all rules on one message, over `runs`
    independent runs. Uses a real timer (perf_counter), not the virtual clock."""
    from time import perf_counter
    rng = random.Random(seed)
    # pre-build a representative message cycle
    base_lat, base_lon, alt = -35.363262, 149.165237, 10.0
    means = []
    for _ in range(runs):
        rset = fresh_rules()
        CLOCK.t = 0.0
        lat, lon = base_lat, base_lon
        # build a pool of messages
        pool = []
        for i in range(per_run + warmup):
            lat += rng.uniform(-4e-6, 4e-6); lon += rng.uniform(-4e-6, 4e-6)
            pool.append([hb_vehicle(GUIDED), pos_vehicle(lat, lon, alt,
                         rng.uniform(-.4, .4), rng.uniform(-.4, .4)), gps_raw(10)])
        # warm-up
        for grp in pool[:warmup]:
            for m in grp:
                for r in rset:
                    r.check(m)
            CLOCK.t += DT
        # timed
        t0 = perf_counter(); nmsg = 0
        for grp in pool[warmup:]:
            for m in grp:
                for r in rset:
                    r.check(m)
                nmsg += 1
            CLOCK.t += DT
        dt = perf_counter() - t0
        means.append(dt / nmsg * 1e6)  # microseconds per message
    return statistics.mean(means), (statistics.pstdev(means) if len(means) > 1 else 0.0)


def clopper_pearson(k, n, alpha=0.05):
    """95% Clopper–Pearson interval for a binomial proportion."""
    try:
        from scipy.stats import beta
        lo = 0.0 if k == 0 else beta.ppf(alpha / 2, k, n - k + 1)
        hi = 1.0 if k == n else beta.ppf(1 - alpha / 2, k + 1, n - k)
        return lo, hi
    except Exception:
        p = k / n
        se = math.sqrt(p * (1 - p) / n)
        return max(0.0, p - 1.96 * se), min(1.0, p + 1.96 * se)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--trials", type=int, default=30)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", default=os.path.join(ROOT, "benchmarks", "results"))
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)

    scenarios = ["normal", "injection", "spoofing"]
    rows = []
    per_trial = []
    for kind in scenarios:
        rng = random.Random(args.seed if kind == "normal" else args.seed + hash(kind) % 1000)
        det = 0
        lats = []
        fps = 0
        total_norm_msgs = 0
        for i in range(args.trials):
            d, l, fp = run_trial(kind, rng)
            per_trial.append([kind, i, int(d), "" if l is None else f"{l:.3f}", fp])
            if d:
                det += 1
            if l is not None:
                lats.append(l)
            fps += fp
            if kind == "normal":
                total_norm_msgs += 40 * 4
        n = args.trials
        lo, hi = clopper_pearson(det if kind != "normal" else n - min(fps, n), n)
        if kind == "normal":
            rows.append(["Normal flight", f"{fps} FP / {total_norm_msgs} msgs",
                         f"{100*fps/max(total_norm_msgs,1):.2f}%", "—", "—"])
        else:
            mean_l = statistics.mean(lats) if lats else float("nan")
            std_l = statistics.pstdev(lats) if len(lats) > 1 else 0.0
            dlo, dhi = clopper_pearson(det, n)
            lat_str = f"{mean_l:.2f} ± {std_l:.2f}" if mean_l > 0.005 else "< 0.25 (1 cycle)"
            rows.append([kind.capitalize(), f"{det}/{n}",
                         f"[{100*dlo:.1f}, {100*dhi:.1f}]",
                         lat_str, f"{std_l:.3f}"])

    # write CSVs
    with open(os.path.join(args.out, "detection_summary.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["scenario", "detected", "95% CI (%)", "latency_s mean±std", "latency_std"])
        w.writerows(rows)
    with open(os.path.join(args.out, "per_trial.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["scenario", "trial", "detected", "latency_s", "false_positives"])
        w.writerows(per_trial)

    # processing-time benchmark
    pt_mean, pt_std = measure_processing_time(seed=args.seed)
    with open(os.path.join(args.out, "processing_time.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["metric", "value"])
        w.writerow(["us_per_message_mean", f"{pt_mean:.3f}"])
        w.writerow(["us_per_message_std", f"{pt_std:.3f}"])

    # print summary
    print(f"IDS benchmark — {args.trials} trials/scenario, seed {args.seed}\n")
    print(f"{'Scenario':<16}{'Detected':<14}{'95% CI (%)':<18}{'Latency s (mean±std)':<22}")
    for r in rows:
        print(f"{r[0]:<16}{r[1]:<14}{r[2]:<18}{r[3]:<22}")
    print(f"\nIDS processing time: {pt_mean:.2f} ± {pt_std:.2f} us/message (10 runs)")
    print(f"Results written to {args.out}/")


if __name__ == "__main__":
    main()
