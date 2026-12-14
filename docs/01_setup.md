# Steps 1–2: Environment Setup and Baseline Telemetry

Goal: run a simulated drone (ArduCopter) on your computer and read its MAVLink
telemetry from Python. Step 1 is the SITL setup (Sections 1–4); Step 2 is the
baseline telemetry capture used by the IDS (Section 5).

**Recommended OS:** Ubuntu 22.04/24.04. On Windows, install **WSL2 + Ubuntu**.

## 1. Download ArduPilot and build tools

```bash
sudo apt update && sudo apt install -y git
git clone --recurse-submodules https://github.com/ArduPilot/ardupilot.git
cd ardupilot
Tools/environment_install/install-prereqs-ubuntu.sh -y
. ~/.profile          # refresh PATH (or close and reopen the terminal)
```

## 2. Start the simulated drone (SITL)

```bash
cd ardupilot/ArduCopter
sim_vehicle.py -v ArduCopter --console --map -w
```

- The first run compiles the firmware and may take 5–15 minutes.
- `-w` resets parameters to defaults; it is only needed on the first run.
- When you see a `STABILIZE>` prompt in the MAVProxy console, it is running.

## 3. Test flight (in the MAVProxy console)

```
mode guided
arm throttle
takeoff 10
```

The drone should climb to 10 metres on the map. To land: `mode land`

## 4. Open a second telemetry output

SITL publishes telemetry by default. To feed our Python tools, add an output:

```
output add 127.0.0.1:14551
```

## 5. Run the telemetry monitor (Step 2 — baseline)

In the project directory:

```bash
pip install -r requirements.txt
python ids/telemetry_monitor.py --connect udp:127.0.0.1:14551
```

Heartbeat, position, altitude and mode should stream to the screen, and a CSV
is written under `logs/`. These logs become the IDS "normal-behaviour" baseline.

## Common issues

| Issue | Fix |
|---|---|
| `sim_vehicle.py: command not found` | run `. ~/.profile` or reopen the terminal |
| Monitor stuck on "waiting for heartbeat" | check the port number; ensure SITL is running |
| Map window does not open on WSL | start without `--map`, or ensure WSLg is enabled |
