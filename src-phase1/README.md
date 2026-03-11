# ClaudeTunes Phase 1 - Domain JSON Architecture

This is the Phase 1 version of ClaudeTunes. It runs alongside `src/` (the current production code) without affecting it.

## What's Different?

**Current (`src/`)** uses a 3-step pipeline:
```
GT7 (PS5) → gt7_1r.py → CSV files → gt7_2r.py → one big JSON → claudetunes_cli.py → Setup
```

**Phase 1 (`src-phase1/`)** cuts out the middle step:
```
GT7 (PS5) → gt7_1r.py → 6 small JSON files → claudetunes_cli.py → Setup
```

The 983-line `gt7_2r.py` analyzer is no longer needed. Instead, `gt7_1r.py` writes telemetry directly into 6 domain-specific JSON files that the CLI reads.

## The 6 Domain JSON Files

When you capture telemetry, Phase 1 creates a session folder with these files:

| File | What's In It |
|------|-------------|
| `metadata.json` | Car name, session ID, lap times, speed |
| `suspension.json` | Wheel travel per corner (FL/FR/RL/RR), bottoming events, ride height |
| `tires.json` | Temperatures (inner/middle/outer), slip ratios, wear |
| `aero.json` | Ride height, downforce estimate, rake |
| `drivetrain.json` | RPM, gear usage, throttle, wheel spin events |
| `balance.json` | Lateral/longitudinal G-forces, understeer/oversteer events |

Each file contains rolling stats (avg/min/max) plus the last 10 samples for pattern recognition. They update every 10 packets (~6 times per second) instead of once per lap.

## How to Run It

### Quick Test (Sample Data)

From the project root:

```bash
# Legacy mode (same monolithic JSON as src/)
python3 src-phase1/claudetunes_cli.py templates/car_data_with_ranges_MASTER.txt templates/sample_telemetry.json

# Domain JSON mode (reads from a session folder)
python3 src-phase1/claudetunes_cli.py templates/car_data_with_ranges_MASTER.txt dev/phase1/sessions/20251230_184911
```

Both produce a full GT7 setup sheet. The CLI auto-detects whether you gave it a JSON file or a session folder.

### Track-Type Optimization

```bash
# High-speed tracks (Monza, Le Mans)
python3 src-phase1/claudetunes_cli.py templates/car_data_with_ranges_MASTER.txt templates/sample_telemetry.json -t high_speed

# Technical tracks (Monaco, Suzuka)
python3 src-phase1/claudetunes_cli.py templates/car_data_with_ranges_MASTER.txt templates/sample_telemetry.json -t technical
```

### Save Output to File

```bash
python3 src-phase1/claudetunes_cli.py templates/car_data_with_ranges_MASTER.txt templates/sample_telemetry.json -o my_setup.txt
```

### Live Telemetry Capture (Requires PS5 Running GT7)

```bash
# Start the telemetry listener (replace with your PS5's IP address)
python3 src-phase1/gt7_1r.py <PS5_IP_ADDRESS>

# This creates a session folder like: sessions/20260311_143022/
# with all 6 domain JSON files updating in real time.

# Then generate a setup from that session:
python3 src-phase1/claudetunes_cli.py templates/car_data_with_ranges_MASTER.txt sessions/20260311_143022
```

### Mock Test (No PS5 Needed)

You can simulate GT7 telemetry using the mock UDP sender. Requires two terminal windows:

**Terminal 1 - Start the listener:**
```bash
python3 src-phase1/gt7_1r.py 127.0.0.1
```

**Terminal 2 - Send fake packets:**
```bash
python3 dev/phase1/test_gt7_1r_mock_udp.py
```

Then verify the generated files:
```bash
python3 dev/phase1/verify_domain_jsons.py
```

## Comparing src/ vs src-phase1/

You can run both on the same data to verify they produce identical results:

```bash
# Current version
python3 src/claudetunes_cli.py templates/car_data_with_ranges_MASTER.txt templates/sample_telemetry.json

# Phase 1 version
python3 src-phase1/claudetunes_cli.py templates/car_data_with_ranges_MASTER.txt templates/sample_telemetry.json
```

The setup sheets should be identical. Phase 1 only changes how data gets *into* the system, not how setups get calculated (Phases B/C/D are unchanged).

## File Structure

```
src-phase1/
├── claudetunes_cli.py          # Setup generator (reads both legacy JSON and domain folders)
├── gt7_1r.py                   # Telemetry logger (writes 6 domain JSONs instead of CSV)
├── gt7_2r.py                   # Carried over but no longer needed
└── utils/
    ├── __init__.py
    ├── domain_extractors.py    # 6 extractor classes + StatBuffer
    └── json_writers.py         # Atomic crash-safe JSON writers
```

## Why Phase 1 Matters

| Before | After |
|--------|-------|
| Data updates once per lap (60-90 sec) | Data updates 6x per second |
| ~100 KB of CSVs per session | ~10 KB of JSONs per session |
| Need gt7_2r.py to process CSVs (983 lines) | Direct extraction, no middleman |
| One big JSON blob | 6 clean domain files |
| Hard for AI agents to parse | Each agent reads only what it needs |

This is the foundation for Phase 2, where specialized AI agents will monitor each domain in real time.
