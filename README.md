# Drone Security: Attack Analysis and Defense

A Computer Security course project that studies the security of a MAVLink-based
UAV and implements a layered defense, entirely in simulation. Using ArduPilot
SITL (software-in-the-loop), it analyzes the vulnerabilities of MAVLink
communication and builds two defense layers against them: MAVLink 2 message
signing (prevention) and a rule-based intrusion detection system with GPS
consistency checks (detection).

**All work is performed in a local simulation environment only.** No physical
drone, no radio transmission, and no third-party system are involved.

## Features

- STRIDE threat model of a MAVLink UAV (11 threats mapped to countermeasures).
- MAVLink 2 message signing experiments (signing on/off, wrong/correct key).
- Passive, rule-based IDS with four behavioral rules and three GPS checks.
- Reproducible ArduPilot SITL testbed; no physical hardware required.
- Telemetry capture and CSV logging for baseline and attack scenarios.

## Architecture

```
  SITL vehicle (ArduCopter) --MAVLink--> telemetry port --> ids_monitor.py
                                                               |
                 +---------------------------------------------+-----------------+
                 |                                                               |
            rules.py (behavioral)                                   gps_check.py (navigation)
   - ModeChange (T1/T11)                                   - PositionJump (T2)
   - DisarmInFlight (T11)                                  - VelocityInconsistency (T2)
   - MessageRate (T10)                                     - SatelliteDrop (jamming)
   - NewSource (T1)
```

The IDS is **passive**: it only listens and never transmits to the vehicle, so
it does not affect flight and is safe to run on a real system.

## Repository Layout

```
drone-security/
├── README.md
├── requirements.txt
├── docs/          # setup, threat model, experiments, evaluation
└── ids/           # defense / detection code
```

## Installation

Recommended OS: Ubuntu 22.04+ (on Windows, use WSL2). See `docs/01_setup.md`
for the full ArduPilot SITL installation.

```bash
pip install -r requirements.txt
```

## Usage

After starting SITL (see `docs/01_setup.md`):

```bash
# Baseline telemetry capture
python ids/telemetry_monitor.py --connect udp:127.0.0.1:14551

# Intrusion detection
python ids/ids_monitor.py --connect udp:127.0.0.1:14551
```

Under normal flight the IDS stays silent (no false positives). Alerts are
printed and written to `logs/alerts_*.csv`.

## Reproducing the Results

The exact commands for each experiment (signing on/off, mode injection, GPS
spoofing) are in `docs/`. In summary:

- **Signing (prevention):** `docs/03_mavlink_signing.md` — Experiments A/B/C.
- **IDS (detection):** `docs/04_ids_gps.md` — mode-injection and GPS-spoofing tests.
- **Results summary:** `docs/05_evaluation.md`.

## Results Summary

- With signing disabled, an unauthorized station changed the vehicle's mode and
  read all 1,436 parameters. With signing enabled, the same unsigned command was
  rejected. Security reduces entirely to key secrecy.
- The IDS detected the unauthorized source, the mode injection, and a simulated
  GPS spoofing event, with **zero false positives** over a baseline flight of
  24,181 messages.

## Documentation

| File | Content |
|---|---|
| `docs/01_setup.md` | ArduPilot SITL setup and first flight |
| `docs/02_threat_model.md` | STRIDE threat model and risk matrix |
| `docs/03_mavlink_signing.md` | Message signing experiments (A/B/C) |
| `docs/04_ids_gps.md` | IDS rules, mode-injection and GPS-spoofing tests |
| `docs/05_evaluation.md` | Consolidated results and discussion |

## Citation

If you use this work, please cite the accompanying chapter (see the repository
release and its archived DOI).

## License

MIT License — see `LICENSE`.
