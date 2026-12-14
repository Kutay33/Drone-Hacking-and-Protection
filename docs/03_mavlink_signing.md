# Step 4: Defense 1 — MAVLink 2 Message Signing

## 4.1 Purpose

Threats T1 (rogue GCS), T3 (mission/parameter change) and T11 (unauthorized
critical command) share one root cause: the drone does not verify **who** a
MAVLink command comes from. Here we first demonstrate this weakness in a
controlled way, then enable MAVLink 2 signing and measure its effect.

## 4.2 How MAVLink Signing Works

- The GCS and drone share a **32-byte secret key** (MAVProxy derives it as the
  SHA-256 digest of a passphrase).
- A **13-byte signature block** is appended to each message:
  - 1 byte link id
  - 6 bytes timestamp (10 µs units since 1 Jan 2015)
  - 6 bytes signature: first 48 bits of
    `SHA-256(key + header + payload + CRC + link id + timestamp)`
- The receiver recomputes the signature; if it does not match, or the timestamp
  is older than one already seen, the message is dropped.

| Property | Provided? | Note |
|---|---|---|
| Authentication | Yes | Only key holders can produce a valid signature |
| Integrity | Yes | A modified message fails verification |
| Replay protection | Yes | Timestamps cannot go backward |
| **Confidentiality** | **No** | **Messages are not encrypted** (T6 stays open) |
| Key distribution | No | Key must be pre-loaded over a trusted link |

## 4.3 Experiment Setup

Three terminals:

| Terminal | Role | Command |
|---|---|---|
| T-1 | **Legitimate GCS** | MAVProxy from `sim_vehicle.py`, source system 255 |
| T-2 | **Monitor / IDS** | `python ids/ids_monitor.py --connect udp:127.0.0.1:14551` |
| T-3 | **Unauthorized GCS** | a second MAVProxy, source system 200 |

Start the unauthorized GCS (T-3):

```bash
mavproxy.py --master=tcp:127.0.0.1:5762 --source-system=200
```

> SITL exposes the FC's SERIAL1 on `tcp:5762`. In the real world this is a
> second device able to reach the same radio or Wi-Fi channel.

## 4.4 Experiment A — signing OFF (showing the vulnerability)

1. On T-1, fly the drone to 10 m (`mode guided`, `arm throttle`, `takeoff 10`).
2. On T-2, start the IDS.
3. On T-3, send: `mode land`
4. **Observation:** the drone lands; `Got COMMAND_ACK: DO_SET_MODE: ACCEPTED`.

The drone obeyed a command from a second station it never authenticated, without
the legitimate operator's knowledge.

## 4.5 Experiment B — signing ON

1. Close T-3 (`Ctrl+C`).
2. On T-1, set up signing: `signing setup <passphrase>` (expect `Setup signing key`).
3. On T-1, fly again (`mode guided`, `arm throttle`, `takeoff 10`). The legitimate
   (signed) commands still work.
4. Restart T-3 and send `mode land`.
5. **Expected:** the drone does **not** land; the mode stays GUIDED. The unsigned
   command is dropped, and the parameter read times out (`FTP: request timed out`).

## 4.6 Experiment C — wrong vs correct key

1. On T-3: `signing key wrongpass` then `mode land` → **rejected**.
2. On T-3: `signing key <correct passphrase>` then `mode land` → **accepted**.

Security reduces entirely to key secrecy. An attacker who learns the key behaves
exactly like the legitimate operator, including reading all parameters.

## 4.7 Results Table

| Experiment | Signing | Attacker key | `mode land` result | Expected | Match |
|---|---|---|---|---|---|
| A | Off | — | Accepted | Accepted | Yes |
| B | On | None | Rejected | Rejected | Yes |
| C1 | On | Wrong | Rejected | Rejected | Yes |
| C2 | On | Correct | Accepted | Accepted | Yes |

Take a screenshot of each experiment as evidence for the report.

## 4.8 Cleanup

To remove signing from the drone, on T-1: `signing remove`.

## 4.9 Discussion Points

- Signing is **optional and off by default**, which is why many deployed systems
  are unprotected.
- Signing prevents replay via timestamps.
- Signing provides **no confidentiality**; telemetry is still readable.
- Signing does nothing against jamming (T8); correct failsafe configuration does.
- Overhead: 13 bytes per message plus one SHA-256 computation — negligible on
  modern flight controllers.
