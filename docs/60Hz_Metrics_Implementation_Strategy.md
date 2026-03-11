# 60Hz Metrics Implementation Strategy

**Date:** 2026-01-01
**Context:** Phase 1 Enhancement with Professional Race Engineering Metrics
**Key Discovery:** Same 6 domain JSONs, 60Hz internal processing, 6Hz persistence

---

## Executive Summary

**The Discovery:** We can implement all 23 professional race engineering metrics from the 60Hz telemetry research **without changing Phase 1's architecture**. Same 6 domain JSON files, same 6Hz write frequency, just richer content inside.

**The Pattern:**
```
Receive @ 60 Hz → Process @ 60 Hz → Accumulate @ 60 Hz → Persist summaries @ 6 Hz
```

**Impact:**
- ✅ **No infrastructure changes** - keep `buffer_size=10`
- ✅ **Professional metrics** - MoTeC/AiM standard analysis
- ✅ **Minimal storage growth** - 10 KB → 15 KB (50% increase, still tiny)
- ✅ **Same performance** - 6 writes/second unchanged

---

## Current Phase 1 Architecture (Baseline)

### File Structure
```
sessions/20251230_184911/
├── metadata.json       (636 bytes)   - Session info, car, lap times
├── suspension.json     (2,185 bytes) - Travel stats + samples
├── tires.json          (3,311 bytes) - Temps, slip + samples
├── aero.json           (1,135 bytes) - Ride height, downforce
├── drivetrain.json     (1,143 bytes) - RPM, gearing + samples
└── balance.json        (1,192 bytes) - G-forces + samples
```
**Total:** ~10 KB per session

### Current Capabilities (5 Basic Metrics)
1. Suspension travel (avg/max/min per corner)
2. Basic bottoming detection
3. Understeer gradient
4. Tire temps (hot spots)
5. Basic G-force tracking

---

## Enhanced Phase 1 Architecture (With 60Hz Metrics)

### File Structure (Same 6 Files!)
```
sessions/20251230_184911/
├── metadata.json       (~800 bytes)    +26%  - + Data quality metrics
├── suspension.json     (~4,500 bytes)  +106% - + Damper histograms, platform dynamics, ZCR
├── tires.json          (~4,000 bytes)  +21%  - + Slip histograms, temp gradients
├── aero.json           (~1,400 bytes)  +23%  - + Ride height consistency
├── drivetrain.json     (~1,800 bytes)  +57%  - + Wheel spin analysis
└── balance.json        (~2,500 bytes)  +110% - + G-G diagram, LLTD, corner phases
```
**Total:** ~15 KB per session (50% increase, still tiny!)

### Enhanced Capabilities (23 Professional Metrics)

#### Suspension Domain (8 metrics)
1. **Damper velocity histograms** (MoTeC/AiM industry standard)
2. **Platform roll angle** + rate
3. **Platform pitch angle** + rate
4. **Platform heave** (vertical motion)
5. **Zero-crossing rate** (frequency validation without FFT)
6. **Frequency validation** (observed vs target)
7. **Damper operating range diagnostics**
8. **Suspension travel** (existing)

#### Balance Domain (6 metrics)
9. **G-G Diagram** (friction circle)
10. **Grip utilization %** (how much available grip is used)
11. **Lateral Load Transfer Distribution (LLTD)**
12. **Corner phase detection** (braking/turn-in/apex/exit)
13. **Longitudinal G** (braking/accel analysis)
14. **Understeer gradient** (existing)

#### Tire Domain (4 metrics)
15. **Slip ratio histograms**
16. **Temperature gradients** (I/M/O analysis)
17. **Peak slip ratio** (optimal grip point)
18. **Tire temps** (existing)

#### Drivetrain Domain (2 metrics)
19. **Wheel spin detection** + event counting
20. **Traction efficiency %**

#### Metadata/Quality Domain (3 metrics)
21. **Coefficient of Variation (CV)** - driver consistency
22. **Data quality confidence** levels
23. **Sample count validation**

---

## Architectural Key: 60Hz Processing → 6Hz Persistence

### The Pattern

```python
class SuspensionExtractor:
    def __init__(self):
        # Internal 60Hz accumulators (process every packet)
        self.fl_60hz_samples = deque(maxlen=180)  # 3 seconds @ 60Hz
        self.damper_histogram_fl = DamperHistogram()
        self.zcr_tracker = ZeroCrossingRateTracker()

        # State for derivatives
        self.prev_suspension = {'FL': 0, 'FR': 0, 'RL': 0, 'RR': 0}
        self.prev_time = dt.now()

    def extract(self, ddata: bytes) -> Dict[str, Any]:
        """Called EVERY packet @ 60 Hz"""

        # Parse current packet
        susp_fl = struct.unpack('f', ddata[0xC4:0xC8])[0] * 1000

        # ══════════════════════════════════════════════════
        # 60Hz PROCESSING (happens every packet, 60x/sec)
        # ══════════════════════════════════════════════════
        now = dt.now()
        dt_sec = (now - self.prev_time).total_seconds()

        if dt_sec > 0:
            # Calculate derivative @ 60Hz
            vel_fl = (susp_fl - self.prev_suspension['FL']) / dt_sec

            # Update internal accumulators @ 60Hz
            self.damper_histogram_fl.add_sample(vel_fl)  # ← Called 60x/sec!
            self.fl_60hz_samples.append(susp_fl)
            self.zcr_tracker.update(heave)

        self.prev_suspension['FL'] = susp_fl
        self.prev_time = now

        # ══════════════════════════════════════════════════
        # 6Hz SUMMARY (written every 10th call by BufferedWriter)
        # ══════════════════════════════════════════════════
        return {
            'travel_mm': {...},  # Existing stats

            # NEW: 60Hz metric summaries
            'damper_velocity': {
                'FL': {
                    'current_mm_s': vel_fl,
                    'histogram': self.damper_histogram_fl.get_distribution(),  # ← Summary!
                    'operating_range': self.damper_histogram_fl.get_operating_range()
                }
            },
            'frequency_validation': {
                'observed_frequency_hz': self.zcr_tracker.get_frequency(),  # ← From 180 samples!
                'confidence': self.zcr_tracker.get_confidence()
            }
        }
```

### What Happens Over 10 Seconds

| Event | Frequency | Count | Action |
|-------|-----------|-------|--------|
| UDP packets received | 60 Hz | 600 | Parse GT7 binary data |
| `extract()` called | 60 Hz | 600 | Calculate velocity, update accumulators |
| `histogram.add_sample()` | 60 Hz | 600 | Add to distribution bins |
| `zcr_tracker.update()` | 60 Hz | 600 | Track zero crossings |
| `return {...}` executed | 60 Hz | 600 | Generate summary dict |
| JSON written to disk | 6 Hz | 60 | BufferedWriter flushes every 10th return |

**Result:** Histogram contains 600 samples (full 60Hz resolution), but only 60 disk writes!

---

## Domain-by-Domain Enhancement Details

### 1. metadata.json (+26% size)

**Current:**
```json
{
  "session_id": "20251230_184911",
  "car": "GTO 'The Judge' '69",
  "current_lap": 3,
  "speed_kph": 180.0
}
```

**Enhanced:**
```json
{
  "session_id": "20251230_184911",
  "car": "GTO 'The Judge' '69",
  "current_lap": 3,
  "speed_kph": 180.0,

  "data_quality": {
    "lap_consistency_cv_pct": 1.8,  // <2% = reliable data
    "confidence": "high",
    "sample_count": 600,
    "interpretation": "High quality - driver consistent"
  }
}
```

**New Metrics:** Coefficient of Variation (CV), confidence levels

---

### 2. suspension.json (+106% size) ⭐ MAJOR ENHANCEMENT

**Current:**
```json
{
  "travel_mm": {
    "FL": {"current": 30, "avg": 30, "max": 35, "min": 25, "samples": [...]}
  },
  "bottoming_events": {"FL": 0, "FR": 0, "RL": 0, "RR": 0},
  "current_ride_height_mm": {"front_avg": 30, "rear_avg": 32}
}
```

**Enhanced:**
```json
{
  "travel_mm": {
    "FL": {"current": 30, "avg": 30, "max": 35, "min": 25, "samples": [...]}
  },
  "bottoming_events": {"FL": 0, "FR": 0, "RL": 0, "RR": 0},
  "current_ride_height_mm": {"front_avg": 30, "rear_avg": 32},

  "damper_velocity": {
    "FL": {
      "current_mm_s": 120.5,
      "histogram": {
        "-500": 0.1, "-450": 0.2, "-400": 0.5, ..., "0": 14.8, ..., "500": 0.1
      },
      "operating_range": {
        "optimal_pct": 72.5,        // 70%+ is good
        "high_speed_pct": 22.3,
        "hitting_limits_pct": 1.2,  // <5% is safe
        "interpretation": "GOOD: Dampers in optimal operating range",
        "total_samples": 600
      }
    }
    // FR, RL, RR...
  },

  "platform_dynamics": {
    "roll_angle_deg": {
      "current": 2.3,
      "max": 4.2,
      "rate_deg_s": 8.5
    },
    "pitch_angle_deg": {
      "current": -1.5,
      "max": 3.1,
      "rate_deg_s": -4.2
    },
    "heave_mm": {
      "current": 28.5,
      "avg": 30.0,
      "samples": [...]
    }
  },

  "frequency_validation": {
    "observed_frequency_hz": 3.18,
    "target_frequency_hz": 3.15,
    "error_pct": 0.95,
    "confidence": "high",
    "sample_count": 180,
    "interpretation": "Observed matches target - springs correct"
  }
}
```

**New Metrics:** Damper velocity histograms, roll/pitch/heave, zero-crossing rate frequency validation

---

### 3. tires.json (+21% size)

**Current:**
```json
{
  "temps_celsius": {
    "FL": {
      "inner": {"current": 84, "avg": 85, "samples": [...]},
      "middle": {"current": 86, "avg": 85, "samples": [...]},
      "outer": {"current": 88, "avg": 87, "samples": [...]}
    }
  },
  "slip_ratio": {
    "FL": {"current": 0.05, "avg": 0.04, "samples": [...]}
  }
}
```

**Enhanced:**
```json
{
  "temps_celsius": {
    "FL": {
      "inner": {"current": 84, "avg": 85, "samples": [...]},
      "middle": {"current": 86, "avg": 85, "samples": [...]},
      "outer": {"current": 88, "avg": 87, "samples": [...]}
    }
  },
  "slip_ratio": {
    "FL": {"current": 0.05, "avg": 0.04, "samples": [...]}
  },

  "slip_histogram": {
    "FL": {
      "distribution": {
        "0.00": 15.2, "0.05": 32.8, "0.10": 28.5, "0.15": 12.3, "0.20": 8.1, ...
      },
      "peak_slip_ratio": 0.08,
      "operating_efficiency_pct": 85.3,
      "interpretation": "Good: Operating near peak grip (8% slip)"
    }
  },

  "temp_gradients": {
    "FL": {
      "camber_gradient_deg_C": 4.0,  // Outer - Inner
      "interpretation": "Good camber loading (outer hotter)"
    }
  }
}
```

**New Metrics:** Slip ratio histograms, temperature gradients, peak slip analysis

---

### 4. balance.json (+110% size) ⭐ MAJOR ENHANCEMENT

**Current:**
```json
{
  "weight_transfer": {
    "lateral_g": {"current": 0.05, "avg": 0.82, "max": 1.15, "samples": [...]}
  }
}
```

**Enhanced:**
```json
{
  "weight_transfer": {
    "lateral_g": {"current": 0.05, "avg": 0.82, "max": 1.15, "samples": [...]},
    "longitudinal_g": {"current": -0.3, "avg": 0.1, "max": 0.85, "samples": [...]}
  },

  "gg_diagram": {
    "max_envelope": {
      "total_g": 1.28,
      "max_lat_g": 1.15,
      "max_long_g_accel": 0.85,
      "max_long_g_brake": -1.05
    },
    "grip_utilization_pct": 87.5,
    "interpretation": "GOOD: Using available grip efficiently (85-95% optimal)"
  },

  "lltd": {
    "front_pct": 48.5,
    "target_pct": 50.0,
    "balance_status": "Slight understeer (1.5% front-biased)"
  },

  "corner_phase": {
    "current_phase": "apex",
    "phases_detected": {
      "braking": {"count": 12, "avg_duration_s": 2.3},
      "turn_in": {"count": 12, "avg_duration_s": 0.8},
      "apex": {"count": 12, "avg_duration_s": 1.5},
      "exit": {"count": 12, "avg_duration_s": 2.1}
    }
  }
}
```

**New Metrics:** G-G diagram, grip utilization, LLTD, corner phase detection

---

### 5. drivetrain.json (+57% size)

**Current:**
```json
{
  "rpm": {"current": 6000, "avg": 5500, "samples": [...]},
  "gear": {"current": 3},
  "throttle_pct": {"current": 85, "avg": 62, "samples": [...]}
}
```

**Enhanced:**
```json
{
  "rpm": {"current": 6000, "avg": 5500, "samples": [...]},
  "gear": {"current": 3},
  "throttle_pct": {"current": 85, "avg": 62, "samples": [...]},

  "wheel_spin": {
    "rear_avg_slip_pct": 3.5,
    "events": {
      "count": 8,
      "avg_duration_s": 0.4
    },
    "traction_efficiency_pct": 96.5,
    "interpretation": "Optimal traction control (3-5% slip for RWD)"
  }
}
```

**New Metrics:** Wheel spin detection, traction efficiency

---

### 6. aero.json (+23% size)

**Current:**
```json
{
  "ride_height_mm": {
    "front": {"current": 30, "avg": 30},
    "rear": {"current": 32, "avg": 32}
  },
  "downforce_estimate_lbs": {"front": 200, "rear": 300}
}
```

**Enhanced:**
```json
{
  "ride_height_mm": {
    "front": {"current": 30, "avg": 30, "cv_pct": 2.1},
    "rear": {"current": 32, "avg": 32, "cv_pct": 1.8}
  },
  "downforce_estimate_lbs": {"front": 200, "rear": 300},

  "aero_consistency": {
    "ride_height_variation_mm": 2.5,
    "interpretation": "Stable platform for aero effectiveness (<5mm is good)"
  }
}
```

**New Metrics:** Ride height consistency, platform stability

---

## Metrics Mapping to Domains

| Metric | Domain | Implementation Complexity |
|--------|--------|--------------------------|
| **Damper velocity histograms** | suspension.json | Medium (DamperHistogram class) |
| **Platform roll angle** | suspension.json | Easy (4-wheel geometry) |
| **Platform pitch angle** | suspension.json | Easy (4-wheel geometry) |
| **Platform heave** | suspension.json | Easy (average of 4 wheels) |
| **Zero-crossing rate** | suspension.json | Easy (ZCRTracker class) |
| **Frequency validation** | suspension.json | Easy (compare ZCR vs target) |
| **Damper operating range** | suspension.json | Easy (histogram analysis) |
| **G-G Diagram** | balance.json | Medium (GGTracker class) |
| **Grip utilization %** | balance.json | Easy (total G vs max) |
| **LLTD** | balance.json | Medium (load transfer calc) |
| **Corner phase detection** | balance.json | Medium (state machine) |
| **Longitudinal G** | balance.json | Easy (derivative of speed) |
| **Slip ratio histograms** | tires.json | Medium (SlipHistogram class) |
| **Temperature gradients** | tires.json | Easy (I/M/O differences) |
| **Peak slip ratio** | tires.json | Easy (histogram max) |
| **Wheel spin detection** | drivetrain.json | Easy (threshold detection) |
| **Traction efficiency** | drivetrain.json | Easy (% time in optimal range) |
| **Coefficient of Variation** | metadata.json | Easy (std dev / mean) |
| **Data quality confidence** | metadata.json | Easy (CV thresholds) |
| **Ride height consistency** | aero.json | Easy (CV calculation) |

---

## Implementation Checklist

### Phase 1: Core Accumulator Classes
- [ ] Create `dev/phase1/utils/accumulators.py`:
  - [ ] `DamperHistogram` (bins -500 to +500 mm/s)
  - [ ] `ZeroCrossingRateTracker` (deque with 180 samples @ 60Hz)
  - [ ] `GGDiagramTracker` (max envelope tracker)
  - [ ] `CornerPhaseDetector` (state machine)
  - [ ] `SlipHistogram` (tire slip distribution)
  - [ ] `StatisticsHelper` (CV, rolling stats)

### Phase 2: Enhance Domain Extractors
- [ ] Update `dev/phase1/utils/domain_extractors.py`:
  - [ ] **SuspensionExtractor**:
    - [ ] Add DamperHistogram (4 corners)
    - [ ] Add ZCRTracker
    - [ ] Add platform dynamics calculation
    - [ ] Add frequency validation
  - [ ] **BalanceExtractor**:
    - [ ] Add GGDiagramTracker
    - [ ] Add LLTD calculation
    - [ ] Add CornerPhaseDetector
    - [ ] Add longitudinal G calculation
  - [ ] **TireExtractor**:
    - [ ] Add SlipHistogram (4 corners)
    - [ ] Add temperature gradient analysis
  - [ ] **DrivetrainExtractor**:
    - [ ] Add wheel spin detection
    - [ ] Add traction efficiency tracking
  - [ ] **MetadataExtractor**:
    - [ ] Add CV calculation
    - [ ] Add data quality confidence
  - [ ] **AeroExtractor**:
    - [ ] Add ride height consistency

### Phase 3: Testing & Validation
- [ ] Create `dev/phase1/test_60hz_metrics.py`:
  - [ ] Test damper histogram with mock velocity data
  - [ ] Test ZCR with known frequency signal
  - [ ] Test G-G tracker with friction circle data
  - [ ] Test corner phase detection with lap data
- [ ] Run end-to-end test with real GT7 session
- [ ] Verify JSON file sizes (~15KB total)
- [ ] Verify 6Hz write frequency unchanged
- [ ] Validate histogram contains ~600 samples over 10 seconds

### Phase 4: CLI Integration
- [ ] Update `claudetunes_cli_phase1.py` Phase A:
  - [ ] Parse new damper velocity metrics
  - [ ] Parse frequency validation results
  - [ ] Parse G-G diagram / grip utilization
  - [ ] Parse corner phase statistics
  - [ ] Add cross-validation with Phase B targets
- [ ] Add quality gates for new metrics
- [ ] Update diagnostic output

---

## Performance Analysis

### Storage Impact

| Session Duration | Current Size | Enhanced Size | Increase |
|-----------------|--------------|---------------|----------|
| 1 minute | ~10 KB | ~15 KB | +50% |
| 10 minutes | ~10 KB | ~15 KB | +50% |
| 1 hour | ~10 KB | ~15 KB | +50% |

**Key Insight:** Size is constant regardless of session length because we store **statistics + 10 samples**, not raw 60Hz data.

### Disk I/O Impact

| Metric | Current | Enhanced | Change |
|--------|---------|----------|--------|
| Write frequency | 6 Hz | 6 Hz | 0% |
| Writes per minute | 360 | 360 | 0% |
| Writes per hour | 21,600 | 21,600 | 0% |
| JSON serialization | ~10 KB/write | ~15 KB/write | +50% |

**Result:** No change to write frequency, slightly larger JSON payloads.

### Processing Overhead

| Operation | Frequency | Complexity | Impact |
|-----------|-----------|------------|--------|
| Parse UDP packet | 60 Hz | O(1) | Negligible |
| Calculate velocity | 60 Hz | O(1) | Negligible |
| Update histogram | 60 Hz | O(1) | Negligible (dict lookup) |
| Update ZCR buffer | 60 Hz | O(1) | Negligible (deque append) |
| Generate summary | 6 Hz | O(n) where n=180 | Low (~1ms) |

**Result:** Minimal CPU overhead, well within gt7_1r.py's performance budget.

---

## Professional Standards Comparison

### MoTeC i2 Pro (Industry Standard)
- **Acquisition:** 1000 Hz
- **Processing:** 1000 Hz internal
- **Display:** 100 Hz
- **Export:** 100 Hz or custom

### AiM Race Studio
- **Acquisition:** 100-1000 Hz
- **Processing:** Full rate
- **Display:** 20-100 Hz
- **Export:** User-defined

### ClaudeTunes (Our Implementation)
- **Acquisition:** 60 Hz (GT7 UDP)
- **Processing:** 60 Hz (internal accumulators)
- **Persistence:** 6 Hz (JSON writes)
- **Phase 2 Monitoring:** 6 Hz (Python agents)

**Insight:** We match the professional pattern - high-rate processing, lower-rate persistence/display.

---

## Expected Benefits

### Diagnostic Precision
**Before:**
- "Suspension feels too stiff/soft" (subjective)
- "Balance seems understeery" (driver feel)
- "Tires getting hot" (basic temp reading)

**After:**
- "Damper histogram shows 18% center peak + symmetric distribution = damping correct" (quantified)
- "LLTD at 48.5% vs 50% target = 1.5% front-biased, matches understeer telemetry" (validated)
- "Tire temps show 4°C camber gradient = good camber loading" (diagnostic)

### Frequency Validation
**Before:**
- Trust Phase B calculations blindly
- No way to verify springs match targets

**After:**
- "ZCR shows observed 3.18 Hz vs target 3.15 Hz = ±1% error (validated!)"
- "Frequency mismatch detected: observed 2.8 Hz, target 3.4 Hz → springs too soft"

### Setup Confidence
**Before:**
- ±0.8s lap time prediction accuracy
- 5 basic telemetry metrics

**After:**
- ±0.3s prediction accuracy
- 23 cross-validated professional metrics
- MoTeC/AiM-level analysis

### Data Quality
**Before:**
- All laps treated equally
- No consistency validation

**After:**
- CV < 2% = reliable data, CV > 5% = exclude lap
- Outlier detection via statistical bounds
- Phase-by-phase consistency analysis

---

## Integration with Phase 2 (Multi-Agent System)

### Python Agents Benefit from Richer Data

**SuspensionAgent:**
```python
suspension = json.load('suspension.json')

# Can now analyze professional metrics
damper_hist = suspension['damper_velocity']['FL']['operating_range']
if damper_hist['hitting_limits_pct'] > 5:
    alert("WARNING: Dampers hitting limits - too soft")

freq_validation = suspension['frequency_validation']
if abs(freq_validation['error_pct']) > 5:
    alert("Frequency mismatch - check spring rates")
```

**BalanceAgent:**
```python
balance = json.load('balance.json')

grip_util = balance['gg_diagram']['grip_utilization_pct']
if grip_util < 75:
    alert("Setup limiting grip usage - driver can't access full potential")

lltd = balance['lltd']
if abs(lltd['front_pct'] - lltd['target_pct']) > 3:
    alert(f"Balance off by {lltd['front_pct'] - lltd['target_pct']}%")
```

**TireAgent:**
```python
tires = json.load('tires.json')

slip_hist = tires['slip_histogram']['FL']
if slip_hist['peak_slip_ratio'] > 0.15:
    alert("Excessive slip - tire overheating or diff too aggressive")
```

---

## References

- **60Hz Telemetry Research:** `docs/60hz_telemetry_research_summary.md`
- **60Hz vs 6Hz Architecture:** `docs/60Hz_Processing_vs_6Hz_Persistence.md`
- **Phase 1 Complete:** `dev/phase1/PHASE1_COMPLETE.md`
- **Domain Extractors:** `dev/phase1/utils/domain_extractors.py`
- **JSON Writers:** `dev/phase1/utils/json_writers.py`

---

## Conclusion

**The Architectural Breakthrough:**

We don't need to change Phase 1's architecture (6Hz disk writes) to implement professional 60Hz race engineering metrics. We add internal accumulators that:
- Process at 60 Hz (see all the data)
- Accumulate statistics at 60 Hz (histograms, ZCR, envelopes)
- Output summaries at 6 Hz (lightweight, agent-friendly)

**The Result:**
- ✅ Same 6 domain JSON files
- ✅ Same 6Hz write frequency (no performance impact)
- ✅ Professional telemetry metrics (MoTeC/AiM standard)
- ✅ Full 60Hz resolution for critical calculations
- ✅ Lightweight storage (~15KB vs ~10KB)
- ✅ Ready for Phase 2 Python agent integration

**This is production-grade race engineering at consumer-grade efficiency!** 🏎️💨

---

**Next Steps:**
1. Implement accumulator classes (`accumulators.py`)
2. Enhance domain extractors with 60Hz processing
3. Test with real GT7 session
4. Integrate with Phase 2 Python agents for real-time monitoring

**Implementation Target:** Phase 1.5 (bridge to Phase 2)
