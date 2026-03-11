# ClaudeTunes - GT7 Telemetry & Tuning Toolkit

**ClaudeTunes** is a Gran Turismo 7 (GT7) telemetry analysis and physics-based suspension tuning toolkit. It converts real-time racing data into optimized vehicle setups using a rigorous scientific approach defined by a "YAML Protocol."

## Project Status: Transition to v2 Architecture
**Current Date:** 2025-12-30
**Active Version:** v8.5.3c (Phase 0 & 1 Complete, awaiting deployment)

The project has recently undergone massive architectural refactoring:
1.  **Phase 0 (Physics):** COMPLETE. All physics constants moved from Python code to `ClaudeTunes_v8.5.3c.yaml`.
2.  **Phase 1 (Telemetry):** COMPLETE. Replaced CSV->Monolithic JSON pipeline with a real-time Domain JSON architecture. `gt7_2r.py` is now obsolete.
3.  **Phase 2 (Agents):** NEXT. Building specialized sub-agents to analyze the domain JSONs.

## Core Architecture

### 1. The Protocol (Source of Truth)
*   **File:** `config/ClaudeTunes_v8.5.3c.yaml`
*   **Role:** Defines ALL physics constants, formulas, and tuning logic. The Python code now reads these values at runtime.
*   **Rule:** Never hardcode physics values in Python. Update the YAML, then restart.

### 2. The Telemetry Pipeline (Phase 1 Architecture)
*   **Logger (`gt7_1r.py`):** Captures UDP packets, extracts data into 6 domains, and writes atomic JSON updates (6Hz).
    *   **Domains:** `metadata`, `suspension`, `tires`, `aero`, `drivetrain`, `balance`.
    *   **Location:** `sessions/YYYYMMDD_HHMMSS/*.json`
*   **Analyzer (`gt7_2r.py`):** **OBSOLETE/DEPRECATED.** Removed in favor of direct domain extraction.
*   **Generator (`claudetunes_cli.py`):** Reads the 6 domain JSONs directly to calculate setups.

### 3. The 4-Phase Tuning Workflow
(Preserved logic, now powered by YAML values)
1.  **Phase A (Intake):** Parse `suspension.json`, `tires.json`, etc.
2.  **Phase B (Physics):** Calculate natural frequencies, bias, and stability using YAML constants.
3.  **Phase C (Constraints):** Apply car limits and compensations.
4.  **Phase D (Output):** Generate GT7 setup sheet.

## Current Directory Structure

*   `src/`: Production code (Target for deployment).
*   `dev/phase0/`: **COMPLETE**. Contains `claudetunes_cli_v8.5.3c.py` (YAML-driven).
*   `dev/phase1/`: **COMPLETE**. Contains `gt7_1r_phase1.py` and `utils/` (Domain JSONs).
*   `config/`: Contains the active YAML protocol.
*   `sessions/`: Stores telemetry sessions (folders with JSONs).

## Critical Development Context

### Immediate Goal: Deployment
We need to promote the code from `dev/phase0` and `dev/phase1` into `src/` to finalize the v8.5.3c release.
1.  `dev/phase1/gt7_1r_phase1.py` -> `src/gt7_1r.py`
2.  `dev/phase1/utils/` -> `src/utils/`
3.  `dev/phase0/claudetunes_cli_v8.5.3c.py` -> `src/claudetunes_cli.py` (Must merge Phase 1 CLI changes if any overlap, or ensure Phase 0 CLI supports Phase 1 JSONs). **NOTE:** Check for merge conflicts between Phase 0 (YAML) and Phase 1 (JSON reading) changes in the CLI.

### Safety & Physics Constraints
*   **Rake Rule:** Front Ride Height ≤ Rear Ride Height.
*   **Stability Index:** Target -0.90 to -0.40.
*   **Drivetrain Bias:** Strictly follow YAML-defined frequency biases.

## Recent Memories
- **Phase 0 Success:** All hardcoded values (tire freqs, bias, CG, downforce, diffs, roll center) are successfully refactored to YAML. 94/94 tests passed.
- **Phase 1 Success:** 983 lines of `gt7_2r.py` eliminated. Telemetry is now real-time (6Hz) and agent-ready.
- **Integration Risk:** We must ensure the `claudetunes_cli.py` in `dev/phase0` (YAML refactor) and `dev/phase1` (JSON refactor) are correctly merged before deploying to `src/`.