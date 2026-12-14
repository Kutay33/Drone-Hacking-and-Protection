#!/usr/bin/env python3
"""
IDS monitor — runs the behavioral and GPS rules (see docs/04_ids_gps.md).

Reads the telemetry stream, applies both the behavioral rules (rules.py) and
the GPS consistency checks (gps_check.py) to every message, and prints and logs
any triggered alerts to logs/alerts_*.csv.

Usage:
    python ids/ids_monitor.py --connect udp:127.0.0.1:14551
"""

import argparse
import csv
import os
import sys
import time
from datetime import datetime

from pymavlink import mavutil

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rules import default_rules
from gps_check import gps_rules


def parse_args():
    p = argparse.ArgumentParser(description="MAVLink IDS monitor")
    p.add_argument("--connect", default="udp:127.0.0.1:14551")
    p.add_argument("--duration", type=float, default=0)
    p.add_argument("--logdir", default="logs")
    return p.parse_args()


def main():
    args = parse_args()
    os.makedirs(args.logdir, exist_ok=True)
    alert_path = os.path.join(
        args.logdir, f"alerts_{datetime.now():%Y%m%d_%H%M%S}.csv")

    print(f"[*] Connecting: {args.connect}")
    conn = mavutil.mavlink_connection(args.connect)
    print("[*] Waiting for heartbeat...")
    conn.wait_heartbeat()
    print(f"[+] Connected. IDS active. Alerts: {alert_path}")
    print("[*] Under normal conditions the screen stays silent; only alerts are printed.\n")

    rules = default_rules() + gps_rules()
    start = time.time()
    n_msg = 0
    n_alert = 0

    with open(alert_path, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["time", "severity", "rule", "message"])
        try:
            while True:
                if args.duration and time.time() - start > args.duration:
                    break
                msg = conn.recv_match(blocking=True, timeout=1)
                if msg is None or msg.get_type() == "BAD_DATA":
                    continue
                n_msg += 1
                for rule in rules:
                    alert = rule.check(msg)
                    if alert:
                        n_alert += 1
                        stamp = datetime.now().strftime("%H:%M:%S")
                        print(f"{stamp}  {alert}")
                        writer.writerow([f"{alert.t:.3f}", alert.severity,
                                         alert.rule, alert.message])
                        f.flush()
        except KeyboardInterrupt:
            pass

    elapsed = time.time() - start
    print(f"\n[*] {elapsed:.1f} s, {n_msg} messages processed, {n_alert} alerts raised.")
    print(f"[*] Alert log: {alert_path}")


if __name__ == "__main__":
    main()
