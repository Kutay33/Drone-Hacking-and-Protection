# Step 7: Evaluation

This section consolidates all experiment and test results. Reference these
tables when placing screenshots in the report.

## 7.1 Defense 1 — MAVLink Signing (prevention)

| Experiment | Signing | Attacker key | `mode land` result | Expected | Match |
|---|---|---|---|---|---|
| A | Off | — | Accepted (drone landed) | Accepted | Yes |
| B | On | None | Rejected (stayed airborne) | Rejected | Yes |
| C1 | On | Wrong | Rejected | Rejected | Yes |
| C2 | On | Correct | Accepted | Accepted | Yes |

**Additional finding:** with signing on, the unauthorized station could not read
parameters (`FTP: request timed out`). With the correct key, both command
acceptance and the 1,436-parameter read returned — so security depends entirely
on key secrecy.

**Limit:** signing provides no confidentiality — telemetry (mode, altitude,
position) was readable in every case.

## 7.2 Defense 2 — IDS (detection)

| Test | Attack | Expected alert | Observed | False positives |
|---|---|---|---|---|
| A | Mode injection | NewSource + ModeChange (HIGH) | | |
| B | GPS spoofing | PositionJump + VelocityInconsistency | | |
| Normal | (no attack) | — (silent) | | 0 (required) |

**Metrics:**
- Attack types detected: __ / __
- False positives on normal flight: __ (0 observed over 24,181 messages)
- Approximate detection latency: within one message cycle (seconds)

## 7.3 Threat–Defense Coverage Summary

| Threat | Prevention (signing) | Detection (IDS) | Status |
|---|---|---|---|
| T1 Rogue GCS command | Yes | Yes | Covered |
| T3 Mission/parameter change | Yes | Partial | Covered |
| T11 Unauthorized critical command | Yes | Yes | Covered |
| T2 GPS spoofing | No | Yes | Covered by detection |
| T10 Flooding | No | Yes | Covered by detection |
| T6 Telemetry eavesdropping | No | No | Open (needs encryption) |
| T8 Jamming | No | Partial | Mitigated via failsafe |

## 7.4 Overall Conclusion

- No single defense suffices: signing prevents command injection but not GPS
  spoofing; the IDS detects but does not prevent. A layered defense is required.
- Signing's weakest point is key management.
- Confidentiality (T6) remains open in this project; link-layer encryption is the
  next step.

## 7.5 Future Work

- Telemetry encryption (encrypted radio or application-layer encryption).
- Anomaly/machine-learning-based detection beyond rule-based.
- Automatic response to IDS alerts (e.g., trigger a safe RTL).
- Multi-sensor fusion (IMU + optical flow) against GPS spoofing.
