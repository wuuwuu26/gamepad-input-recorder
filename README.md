# XInput Recorder

[中文文档](README.zh-CN.md)

A **read-only, high-frequency Xbox controller input recorder** for academic and behavioral research, with a live web dashboard.

It polls `XInputGetState()` in the background (no input injection, no focus stealing, no game modification) and records a player's controller activity in **any game** at up to 1000 Hz with microsecond timestamps. The core package has **zero mandatory third-party dependencies**.

> Windows only (`xinput1_4.dll`), XInput-compatible controllers. No keyboard/mouse capture, no key injection or macros.

![Live dashboard: controller highlights, per-button waveforms, trigger bars and measured latency](docs/images/dashboard.png)

---

## How it works

XInput is a shared-polling API: a game reads the controller each frame, and an independent process can read the same state at the same time. `XInputGetState()` returns a read-only state snapshot with no side effects — it neither consumes the game's button events nor changes what the game sees (verified against MSDN). This makes the recorder a true measuring instrument: the game runs normally while recording.

## Install

```bash
pip install .
# development / analysis extras
pip install -e ".[dev,analysis]"
```

## Usage

### Python API

```python
from xinput_recorder import ControllerRecorder, analyze_file

with ControllerRecorder(hz=1000, user_index=0, out="session.csv",
                        dashboard=True) as rec:   # play your game during this block
    ...

session = rec.session
result = analyze_file("session.csv")
print(result["stats"])
print(result["events"][:3])
```

### CLI

```bash
# Record at 1000 Hz with a live dashboard
xinput-record --hz 1000 --out session.csv --user 0 --dashboard

# LAN access (phone / tablet / second screen)
xinput-record --out session.csv --dashboard --host 0.0.0.0

# No-controller demo
xinput-record --source fake --seconds 3 --dashboard

# Measure actual sampling performance
xinput-selftest --seconds 2
```

With `--dashboard`, open `http://127.0.0.1:8765/` in a browser (use the machine's IP for LAN). The dashboard shows button highlights, both sticks, trigger pressure, a live waveform for every button, and measured end-to-end latency. Highlights stay responsive while the waveform is throttled to 30 fps for smoothness.

It is also fully responsive, so the same page works on a phone or tablet over the LAN:

<img src="docs/images/dashboard-mobile.png" alt="Dashboard on a narrow screen: stacked controller and live signals" width="320">

### Persistent dashboard

```bash
python run_dashboard.py --out dashboard_live.csv    # runs until Ctrl-C
python run_dashboard.py --user 1                     # controller on slot 1
python run_dashboard.py --no-record                  # dashboard only
```

## CSV columns

| Column | Meaning |
|---|---|
| `timestamp_us` | Microsecond monotonic timestamp |
| `packet` | XInput packet number (increments on state change) |
| `buttons` | 16-bit button bitmask |
| `lt` / `rt` | Left/right trigger pressure, 0–255 |
| `ls_x,ls_y,rs_x,rs_y` | Stick coordinates, -32768…32767 |
| `connected` | Connection state (1/0) |
| `held_us` | State duration (meaningful in `change_only` mode) |

`--change-only` writes one row per state change instead of every sample — a full 1 kHz recording is roughly 60–100 MB/hour, so this can shrink files considerably.

## Analysis API

- `events(session)` — button press/release events and durations
- `trigger_curves(session)` — trigger force curves, peaks, rise times
- `stick_trajectory(session, side)` — stick path length, tremor RMS
- `stats(session)` — achieved sample rate, interval mean/max, jitter
- `analyze_file(path)` — all of the above in one dict

## Accuracy

Windows `time.sleep()` resolution is about 1 ms. The sampler uses an adaptive "sleep most of the interval, spin for the remainder" strategy to approach 1 kHz. `xinput-selftest` **measures** the achieved rate, mean/max interval and jitter and reports them honestly rather than claiming a guaranteed rate. Enabling the dashboard does not reduce recording fidelity (its push loop is decoupled).

Note: the Xbox Guide and Share/Capture buttons are not exposed by `XInputGetState()`; they are marked on the dashboard as unsupported.

## Tests

```bash
python -m pytest -q
```

All tests inject a fake source: no real controller needed, and they run on any platform.

## License

[MIT](LICENSE) © 2026 wuuwuu26
