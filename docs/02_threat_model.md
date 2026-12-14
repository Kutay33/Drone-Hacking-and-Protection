# Step 3: Threat Model

## 3.1 System Description

The system under study is a multirotor drone running ArduPilot (ArduCopter) and
the ground control station (GCS) that commands it.

| Component | Role | In this project |
|---|---|---|
| Flight controller (FC) | Sensor reading, stabilization, autonomy | ArduCopter SITL |
| Telemetry link | Command/state between FC and GCS | MAVLink over UDP/TCP |
| Ground control station | Operator's command software | MAVProxy / QGroundControl |
| GNSS receiver | Position and time | SITL simulated GPS |
| Firmware | Software on the FC | ArduPilot source |

### Trust boundaries

1. **Wireless channel between GCS and FC:** anyone in range can listen and send.
2. **GNSS signal:** unauthenticated signal from satellites.
3. **Firmware update path:** the source of software loaded onto the FC.

## 3.2 Adversary Model

| Adversary | Capability | Goal |
|---|---|---|
| A1: Passive eavesdropper | Can listen to the channel | Capture position, mission, video |
| A2: Active on-path attacker | Can send packets, in range | Hijack, disrupt, down the drone |
| A3: RF attacker | Can transmit on GNSS/telemetry bands | Jam or spoof |
| A4: Supply-chain / insider | Access to firmware or GCS | Persistent backdoor |

This project focuses on A1–A3. A4 is discussed but not implemented.

## 3.3 STRIDE Analysis

| # | Category | Threat | Source of the weakness | Impact |
|---|---|---|---|---|
| T1 | Spoofing | Rogue GCS sends commands | MAVLink has no authentication by default | Vehicle hijacked |
| T2 | Spoofing | GPS spoofing | Civil GPS (L1 C/A) is unauthenticated | Misnavigation / crash |
| T3 | Tampering | Mission/parameter change | PARAM_SET / mission accepted unauthenticated | Failsafe disabled, route changed |
| T4 | Tampering | Malicious firmware | Firmware signing not mandatory by default | Persistent compromise |
| T5 | Repudiation | No command attribution | No signing or audit | No post-incident analysis |
| T6 | Information disclosure | Telemetry eavesdropping | MAVLink provides no encryption | Operator/vehicle position leaks |
| T7 | Information disclosure | Video eavesdropping | Unencrypted stream on many drones | Privacy breach |
| T8 | Denial of service | Telemetry/GNSS jamming | RF-layer disruption | Link loss → failsafe |
| T9 | Denial of service | Wi-Fi deauthentication | 802.11 mgmt frames unprotected without PMF | Operator disconnected |
| T10 | Denial of service | Message flooding | Unbounded message processing | FC/GCS unresponsive |
| T11 | Elevation of privilege | Unauthorized critical command | No role/privilege separation in MAVLink | Motors cut in flight |

## 3.4 Risk Assessment

Likelihood (L) and impact (I) scored 1–3; Risk = L × I.

| # | Threat | L | I | Risk | Addressed? |
|---|---|---|---|---|---|
| T1 | Rogue GCS command | 3 | 3 | **9** | Yes — signing + IDS |
| T11 | Unauthorized critical command | 3 | 3 | **9** | Yes — signing + IDS |
| T3 | Mission/parameter change | 3 | 3 | **9** | Yes — signing + IDS |
| T2 | GPS spoofing | 2 | 3 | **6** | Yes — GPS consistency checks |
| T6 | Telemetry eavesdropping | 3 | 2 | **6** | Partial (encryption recommended) |
| T10 | Flooding | 2 | 2 | 4 | Yes — IDS message-rate rule |
| T8 | Jamming | 2 | 2 | 4 | Partial (failsafe configuration) |

## 3.5 Defense Mapping

| Defense | Threats addressed | Step |
|---|---|---|
| **D1: MAVLink 2 message signing** (HMAC-SHA256, 32-byte shared key, timestamp replay protection) | T1, T3, T5, T11 | 4 |
| **D2: Rule-based IDS** (new source, mode change, message rate, in-flight disarm) | T1, T3, T10, T11 | 5 |
| **D3: GPS consistency checks** (position jump, velocity inconsistency, satellite drop) | T2 | 6 |
| **D4: Failsafe configuration** (RTL/Land on GCS or radio loss) | T8, T9 | Discussion |
| **D5: Link-layer recommendations** (WPA3 + PMF, encrypted telemetry, signed firmware) | T4, T6, T9 | Discussion |

**Important:** MAVLink signing provides integrity and authentication, **not
confidentiality**. Signed messages are still readable (T6 remains open).

## 3.6 Examples from the Literature

> Verify each source and add it to the references before submission.

- **Rogue-GCS / injection:** unauthenticated MAVLink lets any channel participant
  issue standard GCS commands (documented in vendor hardening guides and CVEs).
- **GPS spoofing:** controlled demonstrations have shown a spoofed signal can
  steer or capture a UAV (e.g., the University of Texas demonstration).
- **MAVLink security analyses:** several academic studies examine MAVLink's
  unauthenticated design and the limits of signing.
