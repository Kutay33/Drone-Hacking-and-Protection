#!/usr/bin/env python3
"""
Telemetry monitor — baseline telemetry capture (see docs/01_setup.md).

Reads MAVLink messages from the drone, prints a summary, and saves them to CSV.
This is the basis of our intrusion detection system (IDS): the rules added
later run on every message received in this loop.

Usage:
    python ids/telemetry_monitor.py --connect udp:127.0.0.1:14551
    python ids/telemetry_monitor.py --connect udp:127.0.0.1:14551 --duration 60
"""

import argparse
import csv
import os
import time
from collections import Counter
from datetime import datetime

from pymavlink import mavutil

WATCHED = {"HEARTBEAT", "GLOBAL_POSITION_INT", "GPS_RAW_INT", "ATTITUDE",
           "SYS_STATUS", "COMMAND_LONG", "COMMAND_ACK", "STATUSTEXT"}


def parse_args():
    p = argparse.ArgumentParser(description="MAVLink telemetry monitor")
    p.add_argument("--connect", default="udp:127.0.0.1:14551",
                   help="MAVLink connection string (default: udp:127.0.0.1:14551)")
    p.add_argument("--duration", type=float, default=0,
                   help="Duration in seconds; 0 = until Ctrl+C")
    p.add_argument("--logdir", default="logs", help="CSV output directory")
    p.add_argument("--quiet", action="store_true", help="Do not print to screen")
    return p.parse_args()


def summarize(msg):
    """Turn a message into a single readable line."""
    t = msg.get_type()
    if t == "HEARTBEAT":
        mode = mavutil.mode_string_v10(msg)
        armed = bool(msg.base_mode & mavutil.mavlink.MAV_MODE_FLAG_SAFETY_ARMED)
        return f"mode={mode} armed={armed}"
    if t == "GLOBAL_POSITION_INT":
        return (f"lat={msg.lat / 1e7:.6f} lon={msg.lon / 1e7:.6f} "
                f"alt={msg.relative_alt / 1000:.1f}m "
                f"vel=({msg.vx / 100:.1f},{msg.vy / 100:.1f},{msg.vz / 100:.1f})m/s")
    if t == "GPS_RAW_INT":
        return f"fix={msg.fix_type} sats={msg.satellites_visible}"
    if t == "ATTITUDE":
        return f"roll={msg.roll:.2f} pitch={msg.pitch:.2f} yaw={msg.yaw:.2f}"
    if t == "SYS_STATUS":
        return f"battery={msg.voltage_battery / 1000:.2f}V"
    if t == "COMMAND_LONG":
        return f"command={msg.command} target={msg.target_system}"
    if t == "STATUSTEXT":
        return f"text='{msg.text}'"
    return ""


def main():
    args = parse_args()
    os.makedirs(args.logdir, exist_ok=True)
    log_path = os.path.join(
        args.logdir, f"telemetry_{datetime.now():%Y%m%d_%H%M%S}.csv")

    print(f"[*] Connecting: {args.connect}")
    conn = mavutil.mavlink_connection(args.connect)
    print("[*] Waiting for heartbeat...")
    conn.wait_heartbeat()
    print(f"[+] Connected: system={conn.target_system} component={conn.target_component}")
    print(f"[*] Log file: {log_path}\n")

    counts = Counter()
    sources = Counter()
    start = time.time()

    with open(log_path, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["time", "type", "src_sys", "src_comp", "signed", "summary"])
        try:
            while True:
                if args.duration and time.time() - start > args.duration:
                    break
                msg = conn.recv_match(blocking=True, timeout=1)
                if msg is None or msg.get_type() == "BAD_DATA":
                    continue
                t = msg.get_type()
                src = (msg.get_srcSystem(), msg.get_srcComponent())
                sources[src] += 1
                counts[t] += 1
                if t not in WATCHED:
                    continue
                # MAVLink 2 signed messages set the 'signed' flag to True.
                # When signing is enabled, this value changes (see docs/03_mavlink_signing.md).
                signed = bool(getattr(msg, "_signed", False))
                summary = summarize(msg)
                writer.writerow([f"{time.time():.3f}", t, src[0], src[1], signed, summary])
                if not args.quiet:
                    print(f"{datetime.now():%H:%M:%S} {t:<20} src={src} {summary}")
        except KeyboardInterrupt:
            pass

    elapsed = time.time() - start
    print(f"\n[*] Monitored {elapsed:.1f} s. Message counts:")
    for t, n in counts.most_common(10):
        print(f"    {t:<24} {n}")
    print("[*] Sources seen (system, component):")
    for s, n in sources.most_common():
        print(f"    {s}: {n} messages")
    print(f"[*] Log: {log_path}")


if __name__ == "__main__":
    main()
