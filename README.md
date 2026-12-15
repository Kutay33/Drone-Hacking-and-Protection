# Drone Security: Attack Analysis and Defense

A Computer Security course project (Gazi University, CENG374) that studies the
security of a MAVLink-based UAV and implements a layered, standards-based
defense, entirely in simulation. Using ArduPilot SITL (software-in-the-loop),
it analyzes the vulnerabilities of MAVLink communication and builds two
independent defense layers: **MAVLink 2 message signing** (prevention) and a
passive, rule-based **intrusion detection system** with GPS-consistency checks
(detection).

**All work is performed in a local simulation environment only.** No physical
drone, no radio transmission, and no third-party system are involved.

## Features

- STRIDE threat model of a MAVLink UAV (11 threats mapped to countermeasures).
- MAVLink 2 message signing experiments (signing on/off, wrong/correct key).
- Passive, training-free IDS: four behavioural rules + three GPS checks.
- Reproducible benchmark harness (detection rate, false-positive rate, latency,
  per-message cost) over 30 independent trials per attack class.
- Fully simulated ArduPilot SITL testbed; no physical hardware required.

## Architecture

![Architecture](docs/architecture.png)

The IDS is **passive**: it only listens and never transmits to the vehicle, so
it does not affect flight and is safe to run on a real system.

## Repository Layout

```
.
├── README.md
├── LICENSE                 # MIT
├── CITATION.cff            # how to cite the chapter and software
├── requirements.txt
├── docs/                   # setup, threat model, experiments, evaluation, architecture figure
├── ids/                    # defense / detection code (rules, GPS checks, monitors)
├── tests/                  # unit tests for the rules
├── benchmarks/             # benchmark harness + raw results (CSV)
│   └── results/
├── data/                   # data note (no external dataset; synthetic/live telemetry)
├── docker/                 # Dockerfile for the IDS/benchmark
└── .github/workflows/      # CI: tests + benchmark smoke run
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

## Reproducing the Benchmark

The quantitative results in the chapter (Section X.7) are reproduced by a
single, seeded command — no SITL or hardware required:

```bash
python benchmarks/run_benchmark.py            # 30 trials/class, seed 0
```

It writes `benchmarks/results/detection_summary.csv`, `per_trial.csv` and
`processing_time.csv`. Unit tests:

```bash
python -m pytest tests/        # or: python tests/test_rules.py
```

## Results Summary

- With signing disabled, an unauthorized station changed the vehicle's mode and
  read all 1,436 parameters. With signing enabled, the same unsigned command was
  rejected — security reduces entirely to key secrecy.
- Over 30 independent trials per attack class, the IDS detected command
  injection and GPS spoofing in **30/30** trials (95% Clopper–Pearson interval
  **[88.4, 100]%**), with **0** false positives over 4,800 normal-flight
  messages, at **3.5 µs/message**.

## Documentation

| File | Content |
|---|---|
| `docs/01_setup.md` | ArduPilot SITL setup and first flight |
| `docs/02_threat_model.md` | STRIDE threat model and risk matrix |
| `docs/03_mavlink_signing.md` | Message signing experiments (A/B/C) |
| `docs/04_ids_gps.md` | IDS rules, mode-injection and GPS-spoofing tests |
| `docs/05_evaluation.md` | Consolidated results and discussion |

## Citation

See `CITATION.cff`. Archived release DOI: **10.5281/zenodo.25201598**.

## License

MIT License — see `LICENSE`.
