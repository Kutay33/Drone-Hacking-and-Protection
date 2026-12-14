# Steps 5 & 6: Intrusion Detection System (IDS) and GPS Checks

## 5.1 Purpose

Signing (Step 4) prevents attacks, but it is not always enabled and does not
cover some threats (GPS spoofing, jamming). The IDS instead detects attacks: it
watches telemetry and flags abnormal behaviour. The IDS is passive — it only
listens — so it is safe to run alongside a real system. Together, signing and
the IDS form defense in depth.

## 5.2 Architecture

```
   SITL (drone)  --MAVLink-->  udp:14551  -->  ids_monitor.py
                                                 |
                      +--------------------------+--------------------------+
                      |                                                     |
                  rules.py (behavioral)                            gps_check.py (navigation)
   - ModeChange (T1/T11)                                  - PositionJump (T2)
   - DisarmInFlight (T11)                                 - VelocityInconsistency (T2)
   - MessageRate (T10)                                    - SatelliteDrop (jamming)
   - NewSource (T1)
```

## 5.3 Rules

| Rule | Threat | Logic | Severity |
|---|---|---|---|
| ModeChange | T1, T11 | Unexpected transition into a safety mode (LAND/RTL/BRAKE) | HIGH |
| DisarmInFlight | T11 | Disarm while altitude > 2 m | HIGH |
| MessageRate | T10 | Rate exceeds ~3× the baseline | MEDIUM |
| NewSource | T1 | A previously unseen system id | HIGH |
| PositionJump | T2 | Implied speed > 30 m/s (impossible jump) | HIGH |
| VelocityInconsistency | T2 | Position-derived speed ≠ reported speed | MEDIUM |
| SatelliteDrop | jamming | Sudden drop in satellite count | MEDIUM |

Thresholds live in `rules.py` and `gps_check.py`. The baseline rate (~110 msg/s)
comes from the normal profile collected in Step 2.

## 5.4 Running the IDS

With SITL running and the drone airborne, in a separate terminal:

```bash
cd ~/drone-security
python ids/ids_monitor.py --connect udp:127.0.0.1:14551
```

Under normal flight the screen stays **silent** (no false positives). Alerts are
printed and written to `logs/alerts_*.csv`.

## 5.5 Test A — detecting mode injection (T1/T11)

Same setup as Step 4. With the IDS running:

1. On T-1, fly the drone (`mode guided`, `arm throttle`, `takeoff 10`).
2. Start the IDS (T-2).
3. Start the unauthorized station (T-3) and send `mode LAND`.
4. **Expected:** `[HIGH] NewSource: ... 200` and `[HIGH] ModeChange: GUIDED -> LAND`.

> Run this with signing OFF so the attack succeeds and the IDS catches it; with
> signing ON the attack is already prevented (Step 4). This demonstrates the
> prevention and detection layers separately.

## 5.6 Test B — detecting GPS spoofing (T2)

Use SITL's built-in GPS-glitch simulation; no extra tool is needed. First find
the parameter name (it varies by version). On T-1:

```
param show SIM_GPS*GL*
```

Using the name shown (e.g. `SIM_GPS1_GLTCH_X`), inject a large offset while the
drone is airborne:

```
param set SIM_GPS1_GLTCH_X 0.003
```

`0.003` degrees is roughly a 300 m northward shift.

**Expected:** `[HIGH] PositionJump` followed by `[MEDIUM] VelocityInconsistency`.
Reset afterwards:

```
param set SIM_GPS1_GLTCH_X 0
```

## 5.7 Results Table

| Test | Attack | Expected alert(s) | Observed | Detection time | False positives |
|---|---|---|---|---|---|
| A | Mode injection (LAND) | NewSource + ModeChange (HIGH) | | | |
| B | GPS spoofing | PositionJump + VelocityInconsistency | | | |
| (optional) | Jamming (satellite drop) | SatelliteDrop | | | |

Take a screenshot of the IDS console for each test.

## 5.8 Limitations of the IDS (for the discussion)

- **Rule-based:** only catches modelled patterns; may miss new attacks.
  Anomaly/learning-based approaches are future work.
- **Threshold-dependent:** tight thresholds raise false positives; loose ones
  raise misses.
- **Passive:** it detects but does not prevent; response is a separate layer.
- **Visibility-limited:** it evaluates only the traffic it can observe; some
  attacker traffic on a separate link may only be detectable via its effect
  (mode change, position jump).
