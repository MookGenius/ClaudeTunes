# Phase 2 Execution Strategy: The "Agentic RAG" Pattern

**Date:** 2026-01-06
**Status:** Architecture Validated & Recommended
**Reference:** `docs/ClaudeTunes_Phase2_Roadmap.md`

---

## Executive Summary

The proposed **"Goldmine" Architecture** (Hybrid Python + AI) is technically sound and represents the optimal path for high-frequency telemetry analysis. It effectively implements an **Agentic RAG (Retrieval-Augmented Generation)** pattern where deterministic Python code handles the high-volume data processing ("Retrieval" & "Filtering"), and the LLM is reserved strictly for high-value reasoning ("Generation").

**Verdict:** ✅ **Proceed immediately.** This architecture solves the critical latency and cost barriers that typically make real-time AI coaching unviable.

---

## Architectural Analysis

### 1. The Core Innovation: "Context Compression"
The roadmap correctly identifies that feeding raw telemetry to an LLM is inefficient.
*   **Raw Approach:** `JSON (8k tokens) -> LLM -> Analysis` (Slow, Expensive, Noisy)
*   **Hybrid Approach:** `JSON -> Python (Feature Extraction) -> Context (50 tokens) -> LLM` (Fast, Cheap, Focused)

**Why this works:**
LLMs are reasoning engines, not calculators. Python is perfect for calculating `avg_compression > 90%`. The LLM is perfect for explaining *why* that matters in the context of a specific corner and setup.

### 2. Layer Decoupling (Stability)
*   **Layer 0 (Data Ingestion):** `gt7_1r_phase1.py` runs independently. If the AI layer hangs or crashes, telemetry capture is unaffected. This is critical for data integrity.
*   **Layer 1 (Monitoring):** Python agents run in their own process, reading the atomic JSONs. This isolation ensures the "Observer" never blocks the "Racer".

---

## Proposed Project Structure

We should organize the new components to keep the "Brain" (Agents) distinct from the "Body" (Telemetry Logger).

```text
src/
├── gt7_1r.py                 # Layer 0: The Body (Existing)
├── utils/                    # Shared utilities
└── agents/                   # Layer 1: The Brain (NEW)
    ├── __init__.py
    ├── core/                 # Core Infrastructure
    │   ├── __init__.py
    │   ├── base_agent.py     # Abstract base class (The "Monitor -> Detect -> Compress" loop)
    │   ├── orchestrator.py   # The CoachingAgent that manages sub-agents
    │   └── llm_bridge.py     # Interface to Haiku/Sonnet API
    │
    └── domains/              # Domain-Specific Logic
        ├── __init__.py
        ├── suspension.py     # SuspensionAgent
        ├── tires.py          # TireAgent
        ├── aero.py           # AeroAgent
        ├── drivetrain.py     # DrivetrainAgent
        └── balance.py        # BalanceAgent
```

---

## Execution Roadmap

### Step 1: The Python Nervous System (Week 1)
**Goal:** Build the monitoring infrastructure without AI first.
1.  **Base Agent Class:** Implement the standard loop: `Load JSON` -> `Check Thresholds` -> `Update History`.
2.  **Suspension Agent:** Implement first. It is the most critical domain (bottoming/frequency) and provides immediate value.
3.  **The Orchestrator:** A simple script that spins up the agents and prints their alerts to the console.

**Success Criteria:** Running the orchestrator prints real-time alerts like `[SUSPENSION] FL Bottoming Detected!` to the terminal while GT7 is running.

### Step 2: The AI Bridge (Week 2)
**Goal:** Connect the nervous system to the brain.
1.  **Context Definition:** Define the exact Python dict structure that `prepare_ai_context()` returns.
2.  **Haiku Integration:** Implement the API call that sends this compressed context to Claude Haiku.
3.  **Prompt Engineering:** Create the system prompts for the Haiku agents (e.g., `suspension-analyzer.md`).

**Success Criteria:** An alert triggers an API call, and we receive a coherent explanation ("Raise ride height by 5mm") in <500ms.

### Step 3: The Interface (Week 3)
**Goal:** Make it usable.
1.  **Terminal Dashboard:** Replace the scrolling log with a stable UI (using `rich` library) showing active alerts and AI recommendations.

---

## Risk Management

*   **Race Conditions:** Since `gt7_1r` writes and Agents read the same JSONs, we must ensure atomic writes (already handled in Phase 1) or handle read errors gracefully.
*   **Token Blowout:** Rigorous testing of the `prepare_ai_context()` method is needed to ensure it never accidentally leaks massive data structures to the API.

## Recommendation

Start **Step 1** immediately. We can build the entire Python monitoring layer (Layer 1) before spending a single token on API calls. This establishes the baseline value ("It alerts me when I bottom out") before adding the premium value ("It tells me *why* and how to fix it").
