# Parity Test Quickstart Guide

**What is this?** Three scripts that let you record a GT7 telemetry session once, then replay it through two different versions of the telemetry logger (`src/gt7_1r.py` vs `src-phase1/gt7_1r.py`) to see if they produce the same results.

**Where are the scripts?** `tools/parity_test/`

---

## Step 1: Record a GT7 Session

Make sure GT7 is running on your PlayStation and you know your PlayStation's IP address.

```bash
python3 tools/parity_test/raw_capture.py 192.168.1.XXX
```

Replace `192.168.1.XXX` with your PlayStation's actual IP address.

- Drive your laps like normal
- The script will show you a live counter of packets, speed, and lap number
- When you're done driving, press **Ctrl+C** to stop
- It will tell you where it saved the file (something like `captures/capture_20260415_143000.gt7cap`)

**Write down or copy that filename — you need it for the next two steps.**

---

## Step 2: Replay Through the Current Version (src/)

```bash
python3 tools/parity_test/replay_src.py captures/capture_YYYYMMDD_HHMMSS.gt7cap
```

Replace the filename with whatever Step 1 gave you.

This produces a folder called `replay_src_YYYYMMDD_HHMMSS/` containing:
- One CSV file per lap (spreadsheet-style data)
- A session summary

This is what the **current** `src/gt7_1r.py` would have produced.

---

## Step 3: Replay Through the Phase 1 Version (src-phase1/)

```bash
python3 tools/parity_test/replay_phase1.py captures/capture_YYYYMMDD_HHMMSS.gt7cap
```

Same capture file as Step 2.

This produces a folder called `replay_phase1_YYYYMMDD_HHMMSS/` containing:
- 6 JSON files (metadata, suspension, tires, aero, drivetrain, balance)
- A session summary

This is what the **Phase 1** `src-phase1/gt7_1r.py` would have produced.

---

## Step 4: Compare

Open both output folders and compare. The session summaries in each folder list exactly how many packets were processed and any differences.

---

## Known Differences Between the Two Versions

These are intentional changes Phase 1 made. The replay scripts will show you how much they affect your real data.

| What | Current (src/) | Phase 1 (src-phase1/) |
|------|---------------|----------------------|
| Paused/menu packets | Processes them | Throws them away |
| Suspension units | Meters | Millimeters |
| Slip ratio at low speed | Calculates even near 0 kph | Ignores below 1.0 kph |
| Data storage | Every single reading | Rolling average of last 10 |
| Output format | CSV file per lap | 6 JSON files by category |

---

## Requirements

These scripts need the same Python packages as the rest of ClaudeTunes:

```bash
pip install pycryptodome
```

(`numpy` and `pyyaml` are NOT needed for these scripts.)

Only `raw_capture.py` needs `pycryptodome` (for decrypting GT7 packets). The two replay scripts have no special dependencies.

---

## Troubleshooting

**"Connection timed out" or no data coming in:**
- Make sure GT7 is running and you're on a track (not in menus)
- Double-check your PlayStation's IP address
- Make sure nothing else is using UDP port 33740

**"Not a valid .gt7cap file":**
- Make sure you're pointing at the right file from Step 1
- The file should be in the `captures/` folder

**Scripts not found:**
- Run from your main CTPython folder: `cd ~/Desktop/CTPython`
- Then use the full path: `python3 tools/parity_test/raw_capture.py ...`

---

*Created: 2026-04-15*
*Scripts location: tools/parity_test/*
