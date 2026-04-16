# ClaudeTunes Phase 2 Roadmap — Comprehensive Fixes

## Document Purpose

This document identifies and corrects all roadblocks, errors, and deviations from subject matter best practices in the ClaudeTunes Phase 2 telemetry pipeline roadmap. Fixes are based on:

- ClaudeTunes v8.5.3a protocol requirements
- OptimumG race engineering principles
- Professional motorsport data acquisition standards
- Real-world telemetry system architecture patterns

---

## Executive Summary

### Original Roadmap Verdict
**Core direction is strong** — deterministic preprocessing (Python) + small-context reasoning (Haiku) + selective escalation is a production-grade pattern.

### Critical Issues Identified
| Issue | Severity | Impact |
|-------|----------|--------|
| Baseline learning methodology | CRITICAL | Corrupted baselines → wrong recommendations |
| Missing suspension frequency validation | CRITICAL | Core ClaudeTunes deliverable not validated |
| Understeer detection missing physics | HIGH | Incorrect balance diagnosis |
| JSON-on-disk race conditions | HIGH | Data corruption, duplicate processing |
| Missing common event schema | HIGH | Impossible synthesis, chaotic dashboard |
| Missing session state machine | HIGH | No coordination, inappropriate recommendations |
| Token budget too restrictive | MEDIUM | Cross-domain analysis impossible |
| Trigger policy undefined | MEDIUM | Unpredictable costs |
| Technique vs setup not separated | MEDIUM | Feedback loop corruption |
| Missing single NEXT action | MEDIUM | Driver cognitive overload |

---

## CRITICAL ISSUE #1: Baseline Learning Methodology

### Problem
"First 3 laps" baseline assumption violates race engineering fundamentals.

### Why It's Wrong
- **Lap 1:** Out-lap with cold tires, cold brakes, driver calibrating
- **Lap 2:** Tires coming to temperature, grip inconsistent  
- **Lap 3:** May still have thermal gradients across tire carcass

### OptimumG Reality
Professional teams establish baselines using *conditions*, not lap counts. Tire temps must be within operating window (typically 3 consecutive laps within 5°C of target) before data is considered valid.

### FIX: Baseline Qualification Criteria

```
BASELINE QUALIFICATION CRITERIA
═══════════════════════════════════════════════════════════════

1. TIRE TEMPERATURE STABILITY
   ├─ All 4 corners within ±5°C of each other for 2+ consecutive laps
   └─ Inside/Middle/Outside spread < 15°C (indicates proper pressure)
   
2. LAP TIME CONSISTENCY
   ├─ Lap time delta < 1.5% between consecutive laps
   └─ No off-track excursions detected (via position/speed anomalies)
   
3. CLEAN LAP DETECTION
   ├─ No significant lift events mid-corner (traffic avoidance)
   ├─ Throttle/brake traces match expected patterns
   └─ Lateral G reaches expected peaks for corner type
   
4. THERMAL EQUILIBRIUM
   ├─ Brake temps stabilized (not climbing lap-over-lap)
   └─ Engine/oil temps in operating range

BASELINE STATE MACHINE
══════════════════════
  COLD → WARMING → STABILIZING → QUALIFIED → ACTIVE_COACHING
  
  Minimum: 2 consecutive QUALIFIED laps before coaching activates
```

### Implementation

```python
def check_lap_quality(self, lap_data: dict) -> bool:
    """Determine if lap meets quality criteria for baseline."""
    
    # Tire temp stability
    temps = lap_data.get('tire_temps', {})
    if not temps:
        return False
    
    all_temps = []
    for corner in ['FL', 'FR', 'RL', 'RR']:
        corner_temps = temps.get(corner, {})
        all_temps.extend([
            corner_temps.get('inside', 0),
            corner_temps.get('middle', 0),
            corner_temps.get('outside', 0)
        ])
    
    # Cold tires check
    if not all_temps or min(all_temps) < 50:
        return False
    
    # Temperature spread check
    temp_spread = max(all_temps) - min(all_temps)
    if temp_spread > 30:  # Too much variation
        return False
    
    # Lap time consistency (if we have previous)
    if self.baseline_lap_time:
        current_time = lap_data.get('lap_time', 0)
        delta_pct = abs(current_time - self.baseline_lap_time) / self.baseline_lap_time
        if delta_pct > 0.015:  # More than 1.5% variation
            return False
    
    # No off-tracks
    if lap_data.get('off_track_count', 0) > 0:
        return False
    
    return True
```

---

## CRITICAL ISSUE #2: Missing Suspension Frequency Validation

### Problem
Roadmap focuses on tire temps and anomaly detection but doesn't validate the core ClaudeTunes deliverable — suspension frequency recommendations.

### Why It Matters
ClaudeTunes v8.5.3a calculates target frequencies. The telemetry pipeline must validate whether the *current* setup matches targets and whether changes improved behavior.

### FIX: Suspension Frequency Analyzer

```
SUSPENSION FREQUENCY ANALYZER
═══════════════════════════════════════════════════════════════

INPUT SIGNALS
─────────────
├─ Wheel displacement (FL/FR/RL/RR) @ 60Hz
├─ Sprung mass estimates from car_data
└─ Current spring rates from setup

ANALYSIS (Python Layer 0)
─────────────────────────
├─ Calculate travel utilization % per corner
├─ Identify compression patterns (avg, peak, std dev)
├─ Detect bottoming events (>90% travel)
└─ Compute F/R compression ratio as frequency proxy

VALIDATION LOGIC
────────────────
├─ Higher compression ratio = relatively softer springs
├─ Compare observed ratio to ClaudeTunes target ratio
└─ Flag mismatches > 10% as "FREQUENCY_MISMATCH"

OUTPUT EVENT
────────────
{
  "domain": "SUSPENSION",
  "type": "FREQUENCY_VALIDATION",
  "current_bias": "REAR_SOFT",      // observed
  "target_bias": "FRONT_SOFT",      // from ClaudeTunes
  "confidence": 0.85,
  "action": "Increase rear frequency or decrease front",
  "expected_impact": "0.3-0.6s"
}
```

### Implementation

```python
class SuspensionFrequencyAnalyzer:
    """
    Validates suspension behavior against ClaudeTunes targets.
    
    GT7 Limitation: 60Hz packet rate insufficient for accurate FFT
    of suspension frequencies (0.5-5Hz range needs >120Hz).
    
    Alternative: Use travel pattern analysis as frequency proxy.
    """
    
    def __init__(self, car_data: dict, claudetunes_targets: dict):
        self.car_data = car_data
        self.targets = claudetunes_targets
        self.compression_history = {
            'FL': [], 'FR': [], 'RL': [], 'RR': []
        }
    
    def analyze_lap(self, suspension_data: list[dict]) -> dict:
        """
        Analyze full lap of suspension data.
        
        Returns frequency validation assessment.
        """
        
        # Calculate compression statistics per corner
        stats = {}
        for corner in ['FL', 'FR', 'RL', 'RR']:
            displacements = [d[corner] for d in suspension_data]
            max_travel = self.car_data.get(f'{corner}_max_travel', 100)
            
            compressions = [d / max_travel * 100 for d in displacements]
            
            stats[corner] = {
                'avg_compression': sum(compressions) / len(compressions),
                'max_compression': max(compressions),
                'std_dev': self._std_dev(compressions),
                'bottoming_events': sum(1 for c in compressions if c > 90)
            }
        
        # Calculate F/R compression ratio
        front_avg = (stats['FL']['avg_compression'] + stats['FR']['avg_compression']) / 2
        rear_avg = (stats['RL']['avg_compression'] + stats['RR']['avg_compression']) / 2
        
        observed_ratio = front_avg / rear_avg if rear_avg > 0 else 1.0
        
        # Compare to target
        target_freq_f = self.targets.get('frequency_front', 2.0)
        target_freq_r = self.targets.get('frequency_rear', 2.0)
        
        # Higher frequency = stiffer = less compression
        # So target compression ratio should be inverse of frequency ratio
        target_ratio = target_freq_r / target_freq_f
        
        ratio_error = abs(observed_ratio - target_ratio) / target_ratio
        
        # Determine current bias
        if observed_ratio > 1.1:
            current_bias = 'FRONT_SOFT'
        elif observed_ratio < 0.9:
            current_bias = 'REAR_SOFT'
        else:
            current_bias = 'BALANCED'
        
        # Determine target bias
        if target_ratio > 1.1:
            target_bias = 'FRONT_SOFT'
        elif target_ratio < 0.9:
            target_bias = 'REAR_SOFT'
        else:
            target_bias = 'BALANCED'
        
        # Generate event if mismatch
        if ratio_error > 0.10:  # 10% threshold
            return {
                'domain': 'SUSPENSION',
                'type': 'FREQUENCY_VALIDATION',
                'severity': 'HIGH' if ratio_error > 0.20 else 'MEDIUM',
                'current_bias': current_bias,
                'target_bias': target_bias,
                'ratio_error_pct': ratio_error * 100,
                'confidence': min(0.95, 0.7 + (1 - ratio_error) * 0.25),
                'action': self._generate_action(current_bias, target_bias),
                'expected_impact': '0.3-0.6s',
                'details': {
                    'front_avg_compression': front_avg,
                    'rear_avg_compression': rear_avg,
                    'observed_ratio': observed_ratio,
                    'target_ratio': target_ratio,
                    'corner_stats': stats
                }
            }
        
        return {
            'domain': 'SUSPENSION',
            'type': 'FREQUENCY_VALIDATION',
            'severity': 'INFO',
            'current_bias': current_bias,
            'target_bias': target_bias,
            'message': 'Suspension behavior matches ClaudeTunes targets',
            'confidence': 0.85
        }
    
    def _generate_action(self, current: str, target: str) -> str:
        """Generate specific action recommendation."""
        
        if current == 'FRONT_SOFT' and target == 'REAR_SOFT':
            return 'Increase front frequency OR decrease rear frequency'
        elif current == 'REAR_SOFT' and target == 'FRONT_SOFT':
            return 'Increase rear frequency OR decrease front frequency'
        elif current == 'FRONT_SOFT' and target == 'BALANCED':
            return 'Increase front frequency to balance'
        elif current == 'REAR_SOFT' and target == 'BALANCED':
            return 'Increase rear frequency to balance'
        else:
            return 'Adjust frequency balance per ClaudeTunes recommendation'
    
    def _std_dev(self, values: list) -> float:
        """Calculate standard deviation."""
        if len(values) < 2:
            return 0.0
        mean = sum(values) / len(values)
        variance = sum((x - mean) ** 2 for x in values) / len(values)
        return variance ** 0.5
```

---

## CRITICAL ISSUE #3: Understeer/Oversteer Detection Missing Physics Foundation

### Problem
Roadmap mentions "balance diagnosis" but doesn't specify the physics-correct method.

### ClaudeTunes Protocol Requirement

```
Understeer Gradient = (FrontSlip - RearSlip) ÷ LatG

Classifications:
├─ Oversteer:            < 0°/G
├─ Neutral:              0-2°/G
├─ Moderate Understeer:  2-4°/G
└─ Severe Understeer:    > 4°/G
```

### The Problem
GT7 doesn't provide slip angle directly. The roadmap doesn't specify how to derive it.

### FIX: Slip Angle Proxy Calculation

```
SLIP ANGLE PROXY METHOD
═══════════════════════════════════════════════════════════════

PHYSICS BASIS
─────────────
At steady-state cornering, if front slips more than rear, car understeers.
Detectable via steering angle vs actual yaw rate.

Ackermann steering angle for neutral car:
  δ_ackermann = L / R = L × ω / V

Where:
  L = wheelbase (meters)
  ω = yaw rate (rad/s)
  V = velocity (m/s)

DETECTION LOGIC
───────────────
If actual steering > Ackermann → front slipping more → UNDERSTEER
If actual steering < Ackermann → rear slipping more → OVERSTEER

MINIMUM CONDITIONS
──────────────────
├─ Velocity > 5 m/s (~11 mph)
└─ Lateral G > 0.3 (actually cornering)
```

### Implementation

```python
import math

def calculate_slip_proxy(
    steering_angle: float,      # degrees
    yaw_rate: float,            # rad/s
    velocity: float,            # m/s
    wheelbase: float            # meters
) -> dict | None:
    """
    Estimate slip angle difference from available telemetry.
    
    Physics: At steady-state cornering, if front slips more than rear,
    car understeers. Detectable via steering vs actual yaw.
    """
    
    # Minimum velocity for valid calculation
    if velocity < 5:  # m/s, ~11 mph
        return None
    
    # Calculate theoretical neutral steering angle
    # For a neutral car: steering_angle = arctan(wheelbase × yaw_rate / velocity)
    ackermann_angle = math.degrees(math.atan(wheelbase * yaw_rate / velocity))
    
    # Slip proxy: positive = understeer, negative = oversteer
    slip_proxy = steering_angle - ackermann_angle
    
    # Normalize by lateral G for gradient
    lat_g = abs(velocity * yaw_rate / 9.81)
    
    if lat_g < 0.3:
        return None  # Not cornering hard enough for valid measurement
    
    understeer_gradient = slip_proxy / lat_g
    
    # Classify
    if understeer_gradient < 0:
        classification = 'OVERSTEER'
        severity = 'HIGH' if understeer_gradient < -2 else 'MEDIUM'
    elif understeer_gradient < 2:
        classification = 'NEUTRAL'
        severity = 'INFO'
    elif understeer_gradient < 4:
        classification = 'MODERATE_UNDERSTEER'
        severity = 'MEDIUM'
    else:
        classification = 'SEVERE_UNDERSTEER'
        severity = 'HIGH'
    
    return {
        'gradient': understeer_gradient,
        'classification': classification,
        'severity': severity,
        'confidence': min(1.0, lat_g / 0.8),  # Higher G = higher confidence
        'ackermann_angle': ackermann_angle,
        'actual_steering': steering_angle,
        'slip_proxy_degrees': slip_proxy,
        'lateral_g': lat_g
    }


class BalanceAnalyzer:
    """
    Continuous balance monitoring using slip angle proxy.
    """
    
    def __init__(self, wheelbase: float):
        self.wheelbase = wheelbase
        self.gradient_history = []
        self.corner_samples = []
    
    def process_sample(
        self,
        steering: float,
        yaw_rate: float,
        velocity: float,
        lateral_g: float
    ) -> dict | None:
        """Process single telemetry sample."""
        
        result = calculate_slip_proxy(
            steering, yaw_rate, velocity, self.wheelbase
        )
        
        if result:
            self.gradient_history.append(result['gradient'])
            
            # Keep last 300 samples (~5 seconds at 60Hz)
            if len(self.gradient_history) > 300:
                self.gradient_history.pop(0)
        
        return result
    
    def get_lap_summary(self) -> dict:
        """Summarize balance for completed lap."""
        
        if len(self.gradient_history) < 60:  # Need at least 1 second of data
            return {'status': 'INSUFFICIENT_DATA'}
        
        avg_gradient = sum(self.gradient_history) / len(self.gradient_history)
        
        # Classify overall balance
        if avg_gradient < -0.5:
            overall = 'OVERSTEER_TENDENCY'
            action = 'Increase rear frequency or soften front'
        elif avg_gradient < 1.5:
            overall = 'WELL_BALANCED'
            action = None
        elif avg_gradient < 3.0:
            overall = 'MILD_UNDERSTEER'
            action = 'Increase front frequency or soften rear'
        else:
            overall = 'SIGNIFICANT_UNDERSTEER'
            action = 'Major front frequency increase needed'
        
        return {
            'average_gradient': avg_gradient,
            'classification': overall,
            'sample_count': len(self.gradient_history),
            'confidence': min(0.95, len(self.gradient_history) / 200),
            'action': action
        }
```

---

## CRITICAL ISSUE #4: JSON-on-Disk Bus Race Conditions

### Problem
Writing JSON at 6Hz with multiple readers will cause:
- Partial reads during writes
- Timestamp drift between processes
- Duplicate processing of same data

### FIX Option A: Atomic Write Protocol

```python
import os
import json
import tempfile
import time
from pathlib import Path

class AtomicTelemetryBus:
    """Thread-safe, process-safe telemetry distribution."""
    
    def __init__(self, bus_path: Path):
        self.bus_path = bus_path
        self.sequence = 0
        
    def write(self, data: dict):
        """Atomic write with sequence number and timestamp."""
        self.sequence += 1
        
        packet = {
            'seq': self.sequence,
            'timestamp_ms': int(time.time() * 1000),
            'data': data
        }
        
        # Write to temp file first
        fd, tmp_path = tempfile.mkstemp(
            dir=self.bus_path.parent,
            prefix='.tmp_'
        )
        
        try:
            with os.fdopen(fd, 'w') as f:
                json.dump(packet, f)
                f.flush()
                os.fsync(f.fileno())  # Ensure written to disk
            
            # Atomic rename (POSIX guarantees atomicity)
            os.rename(tmp_path, self.bus_path)
            
        except Exception:
            # Clean up temp file on failure
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)
            raise
    
    def read(self, last_seq: int = 0) -> dict | None:
        """Read only if newer than last_seq."""
        try:
            with open(self.bus_path, 'r') as f:
                packet = json.load(f)
            
            if packet['seq'] <= last_seq:
                return None  # Already processed
            
            return packet
            
        except (FileNotFoundError, json.JSONDecodeError):
            return None  # File being written or doesn't exist
```

### FIX Option B: SQLite WAL Mode (RECOMMENDED)

```python
import sqlite3
import json
import time
from pathlib import Path
from contextlib import contextmanager

class SQLiteTelemetryBus:
    """
    SQLite with WAL mode handles concurrent reads/writes properly.
    Still file-based, no external dependencies.
    
    Advantages over JSON:
    - ACID compliant
    - Handles concurrent access
    - Query capability for historical data
    - Automatic cleanup via triggers
    """
    
    def __init__(self, db_path: Path):
        self.db_path = db_path
        self._init_db()
    
    def _init_db(self):
        with self._connect() as conn:
            conn.execute('''
                CREATE TABLE IF NOT EXISTS telemetry (
                    seq INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp_ms INTEGER NOT NULL,
                    domain TEXT NOT NULL,
                    event_type TEXT,
                    data JSON NOT NULL
                )
            ''')
            
            # Enable WAL mode for concurrent access
            conn.execute('PRAGMA journal_mode=WAL')
            conn.execute('PRAGMA synchronous=NORMAL')
            
            # Index for efficient queries
            conn.execute('''
                CREATE INDEX IF NOT EXISTS idx_domain_seq 
                ON telemetry(domain, seq)
            ''')
            
            # Keep only last 10 minutes of data (at 6Hz = 3600 rows)
            conn.execute('''
                CREATE TRIGGER IF NOT EXISTS cleanup_old
                AFTER INSERT ON telemetry
                BEGIN
                    DELETE FROM telemetry 
                    WHERE seq < NEW.seq - 3600;
                END
            ''')
    
    @contextmanager
    def _connect(self):
        conn = sqlite3.connect(str(self.db_path), timeout=1.0)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()
    
    def write(self, domain: str, data: dict, event_type: str = None):
        """Write telemetry event to bus."""
        with self._connect() as conn:
            conn.execute(
                '''INSERT INTO telemetry 
                   (timestamp_ms, domain, event_type, data) 
                   VALUES (?, ?, ?, ?)''',
                (int(time.time() * 1000), domain, event_type, json.dumps(data))
            )
    
    def read_since(self, last_seq: int, domain: str = None) -> list[dict]:
        """Read all events since last_seq."""
        with self._connect() as conn:
            if domain:
                rows = conn.execute(
                    '''SELECT * FROM telemetry 
                       WHERE seq > ? AND domain = ? 
                       ORDER BY seq''',
                    (last_seq, domain)
                ).fetchall()
            else:
                rows = conn.execute(
                    '''SELECT * FROM telemetry 
                       WHERE seq > ? 
                       ORDER BY seq''',
                    (last_seq,)
                ).fetchall()
            
            return [
                {
                    'seq': row['seq'],
                    'timestamp_ms': row['timestamp_ms'],
                    'domain': row['domain'],
                    'event_type': row['event_type'],
                    'data': json.loads(row['data'])
                }
                for row in rows
            ]
    
    def get_latest(self, domain: str = None) -> dict | None:
        """Get most recent event."""
        with self._connect() as conn:
            if domain:
                row = conn.execute(
                    '''SELECT * FROM telemetry 
                       WHERE domain = ? 
                       ORDER BY seq DESC LIMIT 1''',
                    (domain,)
                ).fetchone()
            else:
                row = conn.execute(
                    'SELECT * FROM telemetry ORDER BY seq DESC LIMIT 1'
                ).fetchone()
            
            if row:
                return {
                    'seq': row['seq'],
                    'timestamp_ms': row['timestamp_ms'],
                    'domain': row['domain'],
                    'event_type': row['event_type'],
                    'data': json.loads(row['data'])
                }
            return None
    
    def get_recent_by_domain(self, domain: str, count: int = 10) -> list[dict]:
        """Get recent events for specific domain."""
        with self._connect() as conn:
            rows = conn.execute(
                '''SELECT * FROM telemetry 
                   WHERE domain = ? 
                   ORDER BY seq DESC LIMIT ?''',
                (domain, count)
            ).fetchall()
            
            return [
                {
                    'seq': row['seq'],
                    'timestamp_ms': row['timestamp_ms'],
                    'domain': row['domain'],
                    'event_type': row['event_type'],
                    'data': json.loads(row['data'])
                }
                for row in reversed(rows)  # Return in chronological order
            ]
```

---

## CRITICAL ISSUE #5: Missing Common Event Schema

### Problem
Without a shared event schema, each analyzer will output different shapes, making synthesis impossible and dashboard chaotic.

### FIX: Unified Event Schema

```python
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional
import time
import uuid

class EventDomain(Enum):
    """Which vehicle system the event relates to."""
    TIRES = "TIRES"
    SUSPENSION = "SUSPENSION"
    BALANCE = "BALANCE"
    DIFFERENTIAL = "DIFFERENTIAL"
    BRAKING = "BRAKING"
    AERO = "AERO"
    SYNTHESIS = "SYNTHESIS"
    SYSTEM = "SYSTEM"  # For state machine events

class EventType(Enum):
    """What kind of event this is."""
    # Observations (no action required)
    OBSERVATION = "OBSERVATION"
    
    # Anomalies (something unexpected)
    ANOMALY = "ANOMALY"
    
    # Recommendations (action suggested)
    TECHNIQUE = "TECHNIQUE"      # Driver behavior change
    SETUP = "SETUP"              # Car setup change
    
    # Validation (checking previous recommendation)
    VALIDATION = "VALIDATION"
    
    # System events
    STATE_CHANGE = "STATE_CHANGE"

class Severity(Enum):
    """How important is this event."""
    INFO = 1       # FYI, no action needed
    LOW = 2        # Minor optimization opportunity
    MEDIUM = 3     # Noticeable performance impact
    HIGH = 4       # Significant issue
    CRITICAL = 5   # Safety or major performance problem

class Confidence(Enum):
    """How certain are we about this assessment."""
    LOW = 0.5          # Uncertain, needs more data
    MEDIUM = 0.7       # Reasonable certainty
    HIGH = 0.85        # Strong signal
    VERY_HIGH = 0.95   # Near certain


@dataclass
class ClaudeTunesEvent:
    """
    Universal event schema for all analyzers.
    
    ALL analyzer outputs MUST conform to this schema.
    """
    
    # ═══════════════════════════════════════════════════════════════
    # IDENTITY
    # ═══════════════════════════════════════════════════════════════
    event_id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    seq: int = 0                         # Sequence number (set by bus)
    timestamp_ms: int = field(default_factory=lambda: int(time.time() * 1000))
    session_id: str = ""                 # Session identifier
    lap_number: int = 0                  # Current lap
    
    # ═══════════════════════════════════════════════════════════════
    # CLASSIFICATION
    # ═══════════════════════════════════════════════════════════════
    domain: EventDomain = EventDomain.SYSTEM
    event_type: EventType = EventType.OBSERVATION
    severity: Severity = Severity.INFO
    confidence: Confidence = Confidence.MEDIUM
    
    # ═══════════════════════════════════════════════════════════════
    # CONTENT
    # ═══════════════════════════════════════════════════════════════
    title: str = ""                      # Short description (< 50 chars)
    detail: str = ""                     # Full explanation (< 200 chars)
    
    # ═══════════════════════════════════════════════════════════════
    # ACTION (for TECHNIQUE/SETUP types)
    # ═══════════════════════════════════════════════════════════════
    action: Optional[str] = None         # What to do
    expected_impact: Optional[str] = None  # "0.3-0.6s improvement"
    
    # ═══════════════════════════════════════════════════════════════
    # CONTEXT
    # ═══════════════════════════════════════════════════════════════
    trigger_values: Optional[dict] = None  # What triggered this
    related_events: Optional[list] = None  # Event IDs this relates to
    
    # ═══════════════════════════════════════════════════════════════
    # VALIDATION TRACKING
    # ═══════════════════════════════════════════════════════════════
    supersedes: Optional[str] = None       # Event ID this replaces
    validation_required: bool = False      # Should we check if this worked?
    
    def to_dict(self) -> dict:
        """Serialize to dictionary for storage/transmission."""
        return {
            'event_id': self.event_id,
            'seq': self.seq,
            'timestamp_ms': self.timestamp_ms,
            'session_id': self.session_id,
            'lap_number': self.lap_number,
            'domain': self.domain.value,
            'event_type': self.event_type.value,
            'severity': self.severity.value,
            'confidence': self.confidence.value,
            'title': self.title,
            'detail': self.detail,
            'action': self.action,
            'expected_impact': self.expected_impact,
            'trigger_values': self.trigger_values,
            'related_events': self.related_events,
            'supersedes': self.supersedes,
            'validation_required': self.validation_required
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> 'ClaudeTunesEvent':
        """Deserialize from dictionary."""
        return cls(
            event_id=data['event_id'],
            seq=data['seq'],
            timestamp_ms=data['timestamp_ms'],
            session_id=data['session_id'],
            lap_number=data['lap_number'],
            domain=EventDomain(data['domain']),
            event_type=EventType(data['event_type']),
            severity=Severity(data['severity']),
            confidence=Confidence(data['confidence']),
            title=data['title'],
            detail=data['detail'],
            action=data.get('action'),
            expected_impact=data.get('expected_impact'),
            trigger_values=data.get('trigger_values'),
            related_events=data.get('related_events'),
            supersedes=data.get('supersedes'),
            validation_required=data.get('validation_required', False)
        )
    
    def __str__(self) -> str:
        return f"[{self.domain.value}:{self.severity.name}] {self.title}"
```

### Schema Validation

```python
def validate_event(event: ClaudeTunesEvent) -> list[str]:
    """
    Validate event conforms to schema requirements.
    Returns list of errors (empty if valid).
    """
    errors = []
    
    # Required fields
    if not event.title:
        errors.append("title is required")
    elif len(event.title) > 50:
        errors.append("title must be < 50 characters")
    
    if not event.detail:
        errors.append("detail is required")
    elif len(event.detail) > 200:
        errors.append("detail must be < 200 characters")
    
    # Action requirements for recommendation types
    if event.event_type in (EventType.TECHNIQUE, EventType.SETUP):
        if not event.action:
            errors.append(f"{event.event_type.value} events require action field")
    
    # Confidence bounds
    if event.confidence.value < 0.5 or event.confidence.value > 1.0:
        errors.append("confidence must be between 0.5 and 1.0")
    
    return errors
```

---

## CRITICAL ISSUE #6: Missing Session State Machine

### Problem
Without state management, the system doesn't know when to:
- Ignore data (learning mode)
- Actively coach
- Enter cooldown after recommendation
- Validate previous recommendations

### FIX: Session State Machine

```python
from enum import Enum, auto
from dataclasses import dataclass, field
from typing import Optional
import time

class SessionState(Enum):
    """All possible session states."""
    INITIALIZING = auto()     # Just started, no data yet
    COLD_LAPS = auto()        # Warming up, data not valid
    LEARNING = auto()         # Building baseline, no recommendations
    ACTIVE_COACHING = auto()  # Normal operation, recommendations enabled
    COOLDOWN = auto()         # Recent recommendation, waiting for driver action
    VALIDATING = auto()       # Checking if last recommendation worked
    PAUSED = auto()           # User paused coaching
    SESSION_END = auto()      # Session complete


@dataclass
class SessionContext:
    """Tracks all session state and history."""
    
    # ═══════════════════════════════════════════════════════════════
    # SESSION IDENTITY
    # ═══════════════════════════════════════════════════════════════
    session_id: str = ""
    car_name: str = ""
    track_name: str = ""
    tire_compound: str = ""
    
    # ═══════════════════════════════════════════════════════════════
    # STATE
    # ═══════════════════════════════════════════════════════════════
    state: SessionState = SessionState.INITIALIZING
    state_entered_at: float = field(default_factory=time.time)
    
    # ═══════════════════════════════════════════════════════════════
    # LAP TRACKING
    # ═══════════════════════════════════════════════════════════════
    current_lap: int = 0
    qualified_laps: int = 0      # Laps meeting baseline criteria
    total_laps: int = 0
    
    # ═══════════════════════════════════════════════════════════════
    # BASELINE
    # ═══════════════════════════════════════════════════════════════
    baseline_lap_time: Optional[float] = None
    baseline_tire_temps: Optional[dict] = None
    baseline_balance: Optional[str] = None
    baseline_established_at_lap: Optional[int] = None
    
    # ═══════════════════════════════════════════════════════════════
    # RECOMMENDATION TRACKING
    # ═══════════════════════════════════════════════════════════════
    last_recommendation: Optional[dict] = None
    last_recommendation_lap: Optional[int] = None
    recommendations_this_session: int = 0
    
    # ═══════════════════════════════════════════════════════════════
    # VALIDATION
    # ═══════════════════════════════════════════════════════════════
    pending_validation: Optional[str] = None      # Event ID to validate
    validation_start_lap: Optional[int] = None
    validation_baseline_time: Optional[float] = None
    
    def transition_to(self, new_state: SessionState, reason: str = "") -> dict:
        """Execute state transition with logging."""
        old_state = self.state
        self.state = new_state
        self.state_entered_at = time.time()
        
        return {
            'type': 'STATE_TRANSITION',
            'from': old_state.name,
            'to': new_state.name,
            'reason': reason,
            'timestamp': self.state_entered_at,
            'lap': self.current_lap
        }


class SessionStateMachine:
    """
    Manages session lifecycle and state transitions.
    
    State Flow:
    ───────────
    INITIALIZING → COLD_LAPS → LEARNING → ACTIVE_COACHING
                                              ↓
                                         COOLDOWN
                                              ↓
                                         VALIDATING
                                              ↓
                                    ACTIVE_COACHING (loop)
    """
    
    # Configuration
    MIN_BASELINE_LAPS = 2       # Minimum qualified laps before coaching
    COOLDOWN_LAPS = 2           # Laps to wait after recommendation
    VALIDATION_LAPS = 2         # Laps to collect for validation
    
    def __init__(self, context: SessionContext):
        self.context = context
        self.transitions = []
    
    def process_lap_complete(self, lap_data: dict) -> list[dict]:
        """
        Process end-of-lap, potentially transition state.
        
        Returns list of events generated by state transitions.
        """
        events = []
        ctx = self.context
        ctx.current_lap += 1
        ctx.total_laps += 1
        
        # Check if lap qualifies for baseline
        lap_qualified = self._check_lap_quality(lap_data)
        if lap_qualified:
            ctx.qualified_laps += 1
        
        # ═══════════════════════════════════════════════════════════════
        # STATE MACHINE LOGIC
        # ═══════════════════════════════════════════════════════════════
        
        if ctx.state == SessionState.INITIALIZING:
            transition = ctx.transition_to(
                SessionState.COLD_LAPS, 
                "First lap started"
            )
            events.append(self._make_event(transition))
        
        elif ctx.state == SessionState.COLD_LAPS:
            if lap_qualified:
                transition = ctx.transition_to(
                    SessionState.LEARNING,
                    "First qualified lap (temps stable, clean lap)"
                )
                events.append(self._make_event(transition))
        
        elif ctx.state == SessionState.LEARNING:
            if ctx.qualified_laps >= self.MIN_BASELINE_LAPS:
                self._compute_baseline(lap_data)
                transition = ctx.transition_to(
                    SessionState.ACTIVE_COACHING,
                    f"Baseline established after {ctx.qualified_laps} qualified laps"
                )
                events.append(self._make_event(transition))
        
        elif ctx.state == SessionState.COOLDOWN:
            laps_since_rec = ctx.current_lap - ctx.last_recommendation_lap
            if laps_since_rec >= self.COOLDOWN_LAPS:
                ctx.validation_start_lap = ctx.current_lap
                ctx.validation_baseline_time = lap_data.get('lap_time')
                transition = ctx.transition_to(
                    SessionState.VALIDATING,
                    "Cooldown complete, beginning validation"
                )
                events.append(self._make_event(transition))
        
        elif ctx.state == SessionState.VALIDATING:
            laps_validating = ctx.current_lap - ctx.validation_start_lap
            if laps_validating >= self.VALIDATION_LAPS:
                validation_result = self._validate_recommendation(lap_data)
                events.append(validation_result)
                
                transition = ctx.transition_to(
                    SessionState.ACTIVE_COACHING,
                    f"Validation complete: {validation_result.get('outcome', 'UNKNOWN')}"
                )
                events.append(self._make_event(transition))
                
                # Clear validation state
                ctx.pending_validation = None
                ctx.validation_start_lap = None
        
        self.transitions.extend(events)
        return events
    
    def record_recommendation(self, event: ClaudeTunesEvent) -> Optional[dict]:
        """Record that a recommendation was made."""
        ctx = self.context
        ctx.last_recommendation = event.to_dict()
        ctx.last_recommendation_lap = ctx.current_lap
        ctx.recommendations_this_session += 1
        
        if event.validation_required:
            ctx.pending_validation = event.event_id
            transition = ctx.transition_to(
                SessionState.COOLDOWN,
                f"Recommendation made: {event.title}"
            )
            return self._make_event(transition)
        
        return None
    
    def can_make_recommendation(self) -> bool:
        """Check if system should make recommendations."""
        return self.context.state == SessionState.ACTIVE_COACHING
    
    def pause_coaching(self) -> dict:
        """User requests to pause coaching."""
        transition = self.context.transition_to(
            SessionState.PAUSED,
            "User paused coaching"
        )
        return self._make_event(transition)
    
    def resume_coaching(self) -> dict:
        """User requests to resume coaching."""
        transition = self.context.transition_to(
            SessionState.ACTIVE_COACHING,
            "User resumed coaching"
        )
        return self._make_event(transition)
    
    def _check_lap_quality(self, lap_data: dict) -> bool:
        """Determine if lap meets quality criteria for baseline."""
        
        # ─────────────────────────────────────────────────────────────
        # TIRE TEMPERATURE STABILITY
        # ─────────────────────────────────────────────────────────────
        temps = lap_data.get('tire_temps', {})
        if not temps:
            return False
        
        all_temps = []
        for corner in ['FL', 'FR', 'RL', 'RR']:
            corner_temps = temps.get(corner, {})
            all_temps.extend([
                corner_temps.get('inside', 0),
                corner_temps.get('middle', 0),
                corner_temps.get('outside', 0)
            ])
        
        # Cold tires check
        if not all_temps or min(all_temps) < 50:
            return False
        
        # Temperature spread check
        temp_spread = max(all_temps) - min(all_temps)
        if temp_spread > 30:
            return False
        
        # ─────────────────────────────────────────────────────────────
        # LAP TIME CONSISTENCY
        # ─────────────────────────────────────────────────────────────
        if self.context.baseline_lap_time:
            current_time = lap_data.get('lap_time', 0)
            if current_time <= 0:
                return False
            delta_pct = abs(current_time - self.context.baseline_lap_time) / self.context.baseline_lap_time
            if delta_pct > 0.015:  # More than 1.5% variation
                return False
        
        # ─────────────────────────────────────────────────────────────
        # CLEAN LAP CHECK
        # ─────────────────────────────────────────────────────────────
        if lap_data.get('off_track_count', 0) > 0:
            return False
        
        if lap_data.get('collision_count', 0) > 0:
            return False
        
        return True
    
    def _compute_baseline(self, lap_data: dict):
        """Establish baseline metrics from qualified lap."""
        ctx = self.context
        ctx.baseline_lap_time = lap_data.get('lap_time')
        ctx.baseline_tire_temps = lap_data.get('tire_temps')
        ctx.baseline_balance = lap_data.get('balance_classification')
        ctx.baseline_established_at_lap = ctx.current_lap
    
    def _validate_recommendation(self, lap_data: dict) -> dict:
        """Check if last recommendation improved performance."""
        ctx = self.context
        
        if not ctx.baseline_lap_time or not ctx.last_recommendation:
            return {
                'domain': 'SYSTEM',
                'type': 'VALIDATION',
                'outcome': 'INSUFFICIENT_DATA',
                'detail': 'Missing baseline or recommendation data'
            }
        
        current_time = lap_data.get('lap_time', 0)
        improvement = ctx.baseline_lap_time - current_time
        
        # Determine outcome
        if improvement > 0.1:  # More than 0.1s improvement
            outcome = 'IMPROVED'
            # Update baseline to new faster time
            ctx.baseline_lap_time = current_time
            severity = Severity.INFO
        elif improvement < -0.2:  # Got slower by 0.2s+
            outcome = 'REGRESSED'
            severity = Severity.MEDIUM
        else:
            outcome = 'NEUTRAL'
            severity = Severity.INFO
        
        return {
            'domain': 'SYSTEM',
            'type': 'VALIDATION',
            'outcome': outcome,
            'improvement_seconds': improvement,
            'detail': self._format_validation_detail(outcome, improvement),
            'recommendation_validated': ctx.pending_validation,
            'severity': severity.value,
            'baseline_updated': outcome == 'IMPROVED'
        }
    
    def _format_validation_detail(self, outcome: str, improvement: float) -> str:
        """Format human-readable validation result."""
        if outcome == 'IMPROVED':
            return f"Lap time improved by {improvement:.3f}s - baseline updated"
        elif outcome == 'REGRESSED':
            return f"Lap time slower by {abs(improvement):.3f}s - consider reverting"
        else:
            return f"No significant change ({improvement:+.3f}s)"
    
    def _make_event(self, transition: dict) -> dict:
        """Convert transition dict to full event format."""
        return {
            'domain': 'SYSTEM',
            'event_type': 'STATE_CHANGE',
            'severity': Severity.INFO.value,
            'title': f"State: {transition['to']}",
            'detail': transition.get('reason', ''),
            'timestamp_ms': int(transition['timestamp'] * 1000),
            'lap_number': transition.get('lap', self.context.current_lap),
            'trigger_values': {
                'from_state': transition['from'],
                'to_state': transition['to']
            }
        }
```

---

## CRITICAL ISSUE #7: Token Budget Too Restrictive

### Problem
50 tokens insufficient for recommendations requiring:
- Context from multiple domains
- Setup state for relevant parameters
- Historical pattern recognition

### FIX: Tiered Token Budgets

```python
class HaikuContextBuilder:
    """
    Build appropriately-sized context for different recommendation types.
    
    Philosophy: Minimize tokens while maximizing signal.
    Use compression, not truncation.
    """
    
    # Token budgets by recommendation complexity
    TOKEN_BUDGETS = {
        'single_domain': 80,      # "Rear temps high, reduce pressure"
        'cross_domain': 150,      # "Understeer from suspension + tires"
        'synthesis': 200,         # Multi-factor analysis
        'setup_change': 250,      # Full setup recommendation
    }
    
    # Setup keys relevant to each domain
    DOMAIN_SETUP_KEYS = {
        EventDomain.TIRES: ['tire_compound', 'tire_pressure_f', 'tire_pressure_r'],
        EventDomain.SUSPENSION: ['freq_f', 'freq_r', 'arb_f', 'arb_r'],
        EventDomain.BALANCE: ['freq_f', 'freq_r', 'arb_f', 'arb_r', 'diff_accel'],
        EventDomain.DIFFERENTIAL: ['diff_initial', 'diff_accel', 'diff_brake'],
        EventDomain.BRAKING: ['brake_balance', 'compression_f', 'compression_r'],
        EventDomain.AERO: ['downforce_f', 'downforce_r'],
    }
    
    def build_context(
        self, 
        events: list[ClaudeTunesEvent],
        setup_state: dict,
        complexity: str = 'single_domain'
    ) -> str:
        """
        Build compressed context string for Haiku.
        
        Strategy:
        1. Always include: current issue, relevant setup values
        2. For cross-domain: add related events from last 2 laps
        3. For synthesis: add baseline delta and trend
        """
        
        budget = self.TOKEN_BUDGETS.get(complexity, 100)
        parts = []
        
        # ─────────────────────────────────────────────────────────────
        # PRIMARY EVENT (always included)
        # ─────────────────────────────────────────────────────────────
        primary = events[0]
        parts.append(f"ISSUE:{primary.domain.value}|{primary.title}")
        
        # ─────────────────────────────────────────────────────────────
        # RELEVANT SETUP VALUES
        # ─────────────────────────────────────────────────────────────
        relevant_setup = self._extract_relevant_setup(primary.domain, setup_state)
        if relevant_setup:
            parts.append(f"SETUP:{relevant_setup}")
        
        # ─────────────────────────────────────────────────────────────
        # CROSS-DOMAIN CONTEXT
        # ─────────────────────────────────────────────────────────────
        if complexity in ('cross_domain', 'synthesis', 'setup_change'):
            related = [e for e in events[1:5] if e.domain != primary.domain]
            for event in related[:2]:  # Max 2 related
                parts.append(f"RELATED:{event.domain.value}|{event.title}")
        
        # ─────────────────────────────────────────────────────────────
        # HISTORICAL CONTEXT
        # ─────────────────────────────────────────────────────────────
        if complexity in ('synthesis', 'setup_change'):
            trend = self._compute_trend_summary(events)
            if trend:
                parts.append(f"TREND:{trend}")
        
        context = "\n".join(parts)
        
        # Verify within budget (rough estimate: 1 token ≈ 4 chars)
        estimated_tokens = len(context) / 4
        if estimated_tokens > budget:
            context = self._compress_context(context, budget)
        
        return context
    
    def _extract_relevant_setup(self, domain: EventDomain, setup: dict) -> str:
        """Extract only setup values relevant to domain."""
        keys = self.DOMAIN_SETUP_KEYS.get(domain, [])
        values = []
        for k in keys:
            if k in setup:
                # Compress key names
                short_key = k.replace('_', '').replace('front', 'f').replace('rear', 'r')
                values.append(f"{short_key}={setup[k]}")
        return "|".join(values)
    
    def _compute_trend_summary(self, events: list[ClaudeTunesEvent]) -> str:
        """Summarize trend from recent events."""
        if len(events) < 3:
            return ""
        
        # Count by severity
        high_count = sum(1 for e in events if e.severity.value >= Severity.HIGH.value)
        improving = sum(1 for e in events if 'improv' in e.title.lower())
        degrading = sum(1 for e in events if 'degrad' in e.title.lower() or 'worse' in e.title.lower())
        
        parts = []
        if high_count > 0:
            parts.append(f"H{high_count}")
        if improving > 0:
            parts.append(f"+{improving}")
        if degrading > 0:
            parts.append(f"-{degrading}")
        
        return ",".join(parts) if parts else "stable"
    
    def _compress_context(self, context: str, budget: int) -> str:
        """Compress context to fit token budget."""
        target_chars = budget * 4
        
        if len(context) <= target_chars:
            return context
        
        # Strategy: Keep first line (primary issue), truncate rest
        lines = context.split('\n')
        result = [lines[0]]  # Always keep primary
        
        remaining = target_chars - len(lines[0]) - 10
        for line in lines[1:]:
            if len(line) <= remaining:
                result.append(line)
                remaining -= len(line) + 1
            else:
                break
        
        return '\n'.join(result)
    
    def determine_complexity(self, events: list[ClaudeTunesEvent]) -> str:
        """Automatically determine appropriate complexity level."""
        
        if len(events) == 1:
            return 'single_domain'
        
        domains = set(e.domain for e in events[:5])
        
        if len(domains) >= 3:
            return 'synthesis'
        elif len(domains) >= 2:
            return 'cross_domain'
        
        # Check if setup change likely needed
        high_severity = any(e.severity.value >= Severity.HIGH.value for e in events)
        if high_severity:
            return 'setup_change'
        
        return 'single_domain'
```

---

## CRITICAL ISSUE #8: Trigger Policy Undefined

### Problem
Roadmap doesn't define *when* to call Haiku. Without this, costs are unpredictable.

### FIX: Explicit Trigger Policy

```python
import time
from typing import Tuple

class TriggerPolicy:
    """
    Defines when to invoke Haiku for recommendations.
    
    Philosophy: Call AI only when Python layer detects actionable signal
    that requires reasoning beyond pattern matching.
    
    Cost Control: Hard limits prevent runaway API costs.
    """
    
    # ═══════════════════════════════════════════════════════════════
    # HARD LIMITS
    # ═══════════════════════════════════════════════════════════════
    MIN_CALL_INTERVAL = 30          # Seconds between calls
    MAX_CALLS_PER_LAP = 3           # Per lap limit
    MAX_CALLS_PER_SESSION = 50      # Per session limit
    
    def __init__(self):
        self.last_call_time = 0
        self.calls_this_lap = 0
        self.calls_this_session = 0
        self.current_lap = 0
    
    def should_call_haiku(
        self, 
        event: ClaudeTunesEvent,
        session_state: SessionState,
        recent_events: list[ClaudeTunesEvent]
    ) -> Tuple[bool, str]:
        """
        Determine if this event warrants a Haiku call.
        
        Returns: (should_call, reason)
        """
        
        # ─────────────────────────────────────────────────────────────
        # HARD LIMITS (always enforced)
        # ─────────────────────────────────────────────────────────────
        
        # State check
        if session_state != SessionState.ACTIVE_COACHING:
            return False, f"Session in {session_state.name} state"
        
        # Session limit
        if self.calls_this_session >= self.MAX_CALLS_PER_SESSION:
            return False, "Session call limit reached"
        
        # Lap limit
        if self.calls_this_lap >= self.MAX_CALLS_PER_LAP:
            return False, "Lap call limit reached"
        
        # Time limit
        time_since_last = time.time() - self.last_call_time
        if time_since_last < self.MIN_CALL_INTERVAL:
            return False, f"Too soon ({time_since_last:.0f}s since last)"
        
        # ─────────────────────────────────────────────────────────────
        # EVENT-BASED TRIGGERS
        # ─────────────────────────────────────────────────────────────
        
        # ALWAYS call for CRITICAL severity
        if event.severity == Severity.CRITICAL:
            return True, "Critical severity event"
        
        # ALWAYS call for HIGH severity with high confidence
        if event.severity == Severity.HIGH and event.confidence.value >= Confidence.HIGH.value:
            return True, "High severity + high confidence"
        
        # Call for cross-domain patterns
        if self._detect_cross_domain_pattern(event, recent_events):
            return True, "Cross-domain pattern detected"
        
        # Call for repeated anomalies (same issue 3+ times)
        if self._detect_repeated_anomaly(event, recent_events):
            return True, "Repeated anomaly pattern"
        
        # DON'T call for low-value events
        if event.severity.value <= Severity.LOW.value:
            return False, "Low severity - handle with Python rules"
        
        # MEDIUM severity - call if confidence is good
        if event.severity == Severity.MEDIUM and event.confidence.value >= Confidence.MEDIUM.value:
            return True, "Medium severity with reasonable confidence"
        
        return False, "No trigger criteria met"
    
    def record_call(self, lap: int):
        """Record that a Haiku call was made."""
        self.last_call_time = time.time()
        self.calls_this_session += 1
        
        if lap != self.current_lap:
            self.current_lap = lap
            self.calls_this_lap = 1
        else:
            self.calls_this_lap += 1
    
    def new_lap(self, lap: int):
        """Reset lap counter on new lap."""
        if lap != self.current_lap:
            self.current_lap = lap
            self.calls_this_lap = 0
    
    def _detect_cross_domain_pattern(
        self, 
        event: ClaudeTunesEvent, 
        recent: list[ClaudeTunesEvent]
    ) -> bool:
        """Check if multiple domains showing related issues."""
        
        # Look for events in last 60 seconds
        cutoff = time.time() * 1000 - 60000
        recent_domains = {
            e.domain for e in recent 
            if e.timestamp_ms > cutoff 
            and e.severity.value >= Severity.MEDIUM.value
        }
        
        # Current event adds another domain
        recent_domains.add(event.domain)
        
        # If 3+ domains have issues, likely systemic
        return len(recent_domains) >= 3
    
    def _detect_repeated_anomaly(
        self,
        event: ClaudeTunesEvent,
        recent: list[ClaudeTunesEvent]
    ) -> bool:
        """Check if same issue recurring."""
        
        # Count similar events in recent history
        similar_events = [
            e for e in recent
            if e.domain == event.domain 
            and e.title == event.title
            and e.event_type == event.event_type
        ]
        
        # 3rd occurrence of same issue triggers Haiku
        return len(similar_events) >= 2
    
    def get_stats(self) -> dict:
        """Get current trigger policy statistics."""
        return {
            'calls_this_session': self.calls_this_session,
            'calls_this_lap': self.calls_this_lap,
            'current_lap': self.current_lap,
            'time_since_last_call': time.time() - self.last_call_time,
            'session_limit': self.MAX_CALLS_PER_SESSION,
            'lap_limit': self.MAX_CALLS_PER_LAP,
            'min_interval': self.MIN_CALL_INTERVAL
        }
```

---

## CRITICAL ISSUE #9: Technique vs Setup Not Separated

### Problem
Mixing technique and setup recommendations causes:
- Driver changes technique → telemetry changes
- System interprets as "setup working" or "new problem"
- Feedback loop corruption

### FIX: Explicit Recommendation Tagging

```python
from dataclasses import dataclass
from typing import Optional

@dataclass
class RecommendationDisplay:
    """Visual differentiation for recommendation types."""
    
    COLORS = {
        EventType.TECHNIQUE: '#3498db',   # Blue - driver action
        EventType.SETUP: '#e74c3c',        # Red - car change
        EventType.VALIDATION: '#2ecc71',   # Green - checking
    }
    
    ICONS = {
        EventType.TECHNIQUE: '🎮',   # Controller/wheel
        EventType.SETUP: '🔧',       # Wrench
        EventType.VALIDATION: '✓',   # Checkmark
    }
    
    LABELS = {
        EventType.TECHNIQUE: 'DRIVER',
        EventType.SETUP: 'SETUP',
        EventType.VALIDATION: 'CHECK',
    }


class RecommendationManager:
    """
    Manages recommendations with proper technique/setup separation.
    
    Key Insight: Technique changes affect telemetry patterns.
    We must track this to avoid misattributing changes.
    """
    
    # Mapping of technique changes to affected metrics
    TECHNIQUE_EFFECTS = {
        'trail_brake': ['front_tire_temp', 'turn_in_understeer', 'brake_balance_effect'],
        'throttle_modulation': ['rear_tire_temp', 'exit_oversteer', 'traction'],
        'steering_smoothness': ['tire_wear', 'understeer_gradient'],
        'corner_entry_speed': ['front_tire_temp', 'understeer_gradient'],
        'late_apex': ['exit_speed', 'rear_tire_temp'],
        'early_throttle': ['rear_tire_temp', 'traction', 'exit_oversteer'],
    }
    
    # Mapping of setup changes to affected metrics
    SETUP_EFFECTS = {
        'frequency': ['compression_ratio', 'bottoming', 'pitch', 'roll'],
        'arb': ['roll_rate', 'turn_in', 'balance'],
        'damping': ['pitch', 'roll', 'bump_response'],
        'differential': ['traction', 'rotation', 'exit_oversteer'],
        'camber': ['tire_temp_spread', 'grip'],
        'toe': ['straight_line_stability', 'turn_in'],
    }
    
    def __init__(self):
        self.active_technique_recs: list[ClaudeTunesEvent] = []
        self.active_setup_recs: list[ClaudeTunesEvent] = []
        self.pending_validations: dict[str, ClaudeTunesEvent] = {}
    
    def process_recommendation(self, event: ClaudeTunesEvent) -> dict:
        """
        Process new recommendation with proper categorization.
        
        Returns display configuration for dashboard.
        """
        
        if event.event_type == EventType.TECHNIQUE:
            self.active_technique_recs.append(event)
            
            return {
                'display_category': 'DRIVER_TECHNIQUE',
                'color': RecommendationDisplay.COLORS[EventType.TECHNIQUE],
                'icon': RecommendationDisplay.ICONS[EventType.TECHNIQUE],
                'label': RecommendationDisplay.LABELS[EventType.TECHNIQUE],
                'message': f"[DRIVER] {event.action}",
                'validation_mode': 'OBSERVE',
                'affects_telemetry_interpretation': True,
                'note': 'Telemetry may change due to driver adjustment'
            }
        
        elif event.event_type == EventType.SETUP:
            self.active_setup_recs.append(event)
            
            if event.validation_required:
                self.pending_validations[event.event_id] = event
            
            return {
                'display_category': 'CAR_SETUP',
                'color': RecommendationDisplay.COLORS[EventType.SETUP],
                'icon': RecommendationDisplay.ICONS[EventType.SETUP],
                'label': RecommendationDisplay.LABELS[EventType.SETUP],
                'message': f"[SETUP] {event.action}",
                'validation_mode': 'EXPLICIT',
                'affects_telemetry_interpretation': False,
                'prompt_user': True,
                'note': 'Confirm when change is applied'
            }
        
        return {'error': f'Unknown event type: {event.event_type}'}
    
    def acknowledge_setup_change(
        self, 
        event_id: str, 
        applied: bool
    ) -> dict:
        """
        User confirms whether setup change was applied.
        
        Critical: Only enter validation if actually applied.
        """
        
        if event_id not in self.pending_validations:
            return {'error': 'Unknown recommendation'}
        
        event = self.pending_validations[event_id]
        
        if applied:
            return {
                'action': 'START_VALIDATION',
                'event_id': event_id,
                'message': f"Setup change applied. Monitoring next 2 laps for validation.",
                'expected_improvement': event.expected_impact
            }
        else:
            return {
                'action': 'KEEP_PENDING',
                'event_id': event_id,
                'message': "Recommendation still pending. Apply when ready."
            }
    
    def interpret_telemetry_change(
        self, 
        metric: str, 
        old_value: float, 
        new_value: float
    ) -> dict:
        """
        Interpret telemetry change considering active recommendations.
        
        Key insight: If we have active TECHNIQUE recommendations,
        telemetry changes might be from driver behavior, not setup.
        """
        
        change = new_value - old_value
        change_pct = abs(change / old_value) * 100 if old_value else 0
        
        # Check if technique recommendations might explain this
        technique_could_explain = self._technique_could_explain(metric)
        
        if technique_could_explain and self.active_technique_recs:
            return {
                'interpretation': 'POSSIBLE_TECHNIQUE_EFFECT',
                'confidence': 'LOW',
                'detail': f"{metric} changed {change_pct:.1f}% - may be due to driver technique adjustment",
                'recommendation': 'Continue monitoring before attributing to setup'
            }
        
        # Check if setup change was applied
        if self._setup_change_matches(metric):
            return {
                'interpretation': 'EXPECTED_SETUP_EFFECT',
                'confidence': 'HIGH',
                'detail': f"{metric} changed {change_pct:.1f}% - consistent with applied setup change"
            }
        
        # Unexplained change
        return {
            'interpretation': 'UNEXPLAINED_CHANGE',
            'confidence': 'MEDIUM',
            'detail': f"{metric} changed {change_pct:.1f}% - investigate cause"
        }
    
    def _technique_could_explain(self, metric: str) -> bool:
        """Check if active technique recommendations could cause this metric change."""
        
        for rec in self.active_technique_recs:
            if not rec.action:
                continue
            
            action_lower = rec.action.lower()
            for technique_key, affected_metrics in self.TECHNIQUE_EFFECTS.items():
                if technique_key.replace('_', ' ') in action_lower:
                    if metric in affected_metrics:
                        return True
        
        return False
    
    def _setup_change_matches(self, metric: str) -> bool:
        """Check if pending setup validation relates to this metric."""
        
        for event in self.pending_validations.values():
            domain_lower = event.domain.value.lower()
            
            for setup_area, affected_metrics in self.SETUP_EFFECTS.items():
                if setup_area in domain_lower or setup_area in (event.title or '').lower():
                    if metric in affected_metrics:
                        return True
        
        return False
    
    def clear_technique_recommendations(self):
        """Clear technique recommendations (e.g., at session end)."""
        self.active_technique_recs.clear()
    
    def clear_setup_recommendations(self):
        """Clear setup recommendations (e.g., at session end)."""
        self.active_setup_recs.clear()
        self.pending_validations.clear()
```

---

## CRITICAL ISSUE #10: Missing Single NEXT Action

### Problem
Multiple analyzers produce multiple recommendations. Driver needs ONE priority action.

### FIX: Priority Synthesis Engine

```python
class NextActionSynthesizer:
    """
    Synthesizes multiple recommendations into single priority action.
    
    Philosophy: Driver cognitive load is the enemy.
    One clear action > multiple good suggestions.
    """
    
    # Domain priority (higher = more important)
    DOMAIN_PRIORITY = {
        EventDomain.BRAKING: 10,      # Safety first
        EventDomain.SUSPENSION: 8,    # Foundation of handling
        EventDomain.TIRES: 7,         # Grip
        EventDomain.BALANCE: 6,       # Handling character
        EventDomain.DIFFERENTIAL: 4,  # Fine-tuning
        EventDomain.AERO: 2,          # Minor in GT7
    }
    
    def synthesize(
        self, 
        events: list[ClaudeTunesEvent],
        session_context: SessionContext
    ) -> dict:
        """
        Produce single NEXT action from multiple events.
        """
        
        if not events:
            return {
                'has_action': False,
                'message': "✓ No action needed - looking good!",
                'status': 'OK'
            }
        
        # Filter to actionable events
        actionable = [
            e for e in events 
            if e.event_type in (EventType.TECHNIQUE, EventType.SETUP)
            and e.action is not None
        ]
        
        if not actionable:
            return {
                'has_action': False,
                'message': "Monitoring - no action required yet",
                'status': 'MONITORING'
            }
        
        # Score and rank
        scored = [(self._score_event(e, session_context), e) for e in actionable]
        scored.sort(key=lambda x: x[0], reverse=True)
        
        top_score, top_event = scored[0]
        
        # Check if multiple high-priority items
        threshold = top_score * 0.8
        high_priority = [(s, e) for s, e in scored if s >= threshold]
        
        if len(high_priority) > 1:
            return self._synthesize_multiple(high_priority, session_context)
        
        return self._format_single_action(top_event)
    
    def _score_event(
        self, 
        event: ClaudeTunesEvent, 
        context: SessionContext
    ) -> float:
        """
        Score event for prioritization.
        
        Factors:
        - Severity (40% weight)
        - Confidence (25% weight)
        - Expected impact (20% weight)
        - Domain priority (15% weight)
        """
        
        score = 0.0
        
        # Severity: 1-5 scale, weight 40%
        score += event.severity.value * 8  # 8-40 points
        
        # Confidence: 0.5-0.95, weight 25%
        score += event.confidence.value * 25  # 12.5-23.75 points
        
        # Expected impact (parse seconds from string)
        if event.expected_impact:
            impact = self._parse_impact(event.expected_impact)
            if impact:
                score += min(impact * 10, 15)  # Up to 15 points
        
        # Domain priority: 2-10, weight 15%
        domain_score = self.DOMAIN_PRIORITY.get(event.domain, 5)
        score += domain_score * 1.5  # 3-15 points
        
        return score
    
    def _parse_impact(self, impact_str: str) -> Optional[float]:
        """Parse expected impact string like '0.3-0.6s'."""
        try:
            clean = impact_str.lower().replace('s', '').replace(' ', '').replace('seconds', '')
            if '-' in clean:
                low, high = clean.split('-')
                return (float(low) + float(high)) / 2
            return float(clean)
        except (ValueError, AttributeError):
            return None
    
    def _synthesize_multiple(
        self, 
        scored_events: list[tuple[float, ClaudeTunesEvent]],
        context: SessionContext
    ) -> dict:
        """Synthesize multiple important events."""
        
        events = [e for _, e in scored_events]
        
        # Group by type
        technique_events = [e for e in events if e.event_type == EventType.TECHNIQUE]
        setup_events = [e for e in events if e.event_type == EventType.SETUP]
        
        # Prefer setup over technique (more impactful)
        if setup_events:
            primary = setup_events[0]
            secondary = setup_events[1:] + technique_events
        else:
            primary = technique_events[0]
            secondary = technique_events[1:]
        
        # Build response
        result = {
            'has_action': True,
            'type': primary.event_type.value,
            'domain': primary.domain.value,
            'action': primary.action,
            'expected_impact': primary.expected_impact,
            'confidence': primary.confidence.value,
            'confidence_label': self._confidence_label(primary.confidence),
        }
        
        # Add context about secondary items
        if secondary:
            result['also_consider'] = [
                {
                    'action': e.action, 
                    'domain': e.domain.value,
                    'type': e.event_type.value
                }
                for e in secondary[:2]  # Max 2 secondary
            ]
            result['message'] = f"NEXT: {primary.action}"
            result['secondary_count'] = len(secondary)
        else:
            result['message'] = f"NEXT: {primary.action}"
        
        return result
    
    def _format_single_action(self, event: ClaudeTunesEvent) -> dict:
        """Format single event as NEXT action."""
        
        return {
            'has_action': True,
            'type': event.event_type.value,
            'domain': event.domain.value,
            'action': event.action,
            'expected_impact': event.expected_impact,
            'confidence': event.confidence.value,
            'confidence_label': self._confidence_label(event.confidence),
            'message': f"NEXT: {event.action}",
            'detail': event.detail
        }
    
    def _confidence_label(self, confidence: Confidence) -> str:
        """Human-readable confidence label."""
        labels = {
            Confidence.LOW: "uncertain",
            Confidence.MEDIUM: "moderate",
            Confidence.HIGH: "confident",
            Confidence.VERY_HIGH: "very confident"
        }
        return labels.get(confidence, "unknown")
```

---

## REVISED ROADMAP

Based on all fixes above, here's the corrected Phase 2 implementation plan.

### Week 1: Foundation (Non-Negotiable Infrastructure)

#### Day 1-2: Common Event Schema + Data Bus

**Deliverables:**
- [ ] `ClaudeTunesEvent` dataclass with all fields
- [ ] `validate_event()` function
- [ ] `SQLiteTelemetryBus` implementation
- [ ] Unit tests for event creation/serialization

**Acceptance Criteria:**
- Events round-trip through serialization without data loss
- Bus handles concurrent read/write (test with multiprocessing)
- Sequence numbers monotonically increasing

#### Day 3-4: Session State Machine

**Deliverables:**
- [ ] `SessionState` enum with all states
- [ ] `SessionContext` dataclass
- [ ] `SessionStateMachine` with all transitions
- [ ] Baseline qualification using CONDITIONS not lap count

**Acceptance Criteria:**
- State machine never enters invalid state
- Baseline requires tire temp stability + lap time consistency
- Validation mode correctly tracks recommendation outcomes

#### Day 5-7: Single Domain End-to-End (Tires)

**Deliverables:**
- [ ] `TireTemperatureAnalyzer` with proper physics
- [ ] Events generated match `ClaudeTunesEvent` schema
- [ ] Integration with `TriggerPolicy`
- [ ] Simple dashboard showing events

**Acceptance Criteria:**
- Hot front-outside correctly diagnosed as understeer indicator
- Events have appropriate severity and confidence
- Trigger policy limits Haiku calls appropriately

---

### Week 2: Balance Domain + Cross-Domain

#### Day 1-3: Balance/Understeer Analyzer

**Deliverables:**
- [ ] `calculate_slip_proxy()` function using steering vs yaw
- [ ] `BalanceAnalyzer` class with lap summary
- [ ] Understeer gradient classification
- [ ] Integration with session state

**Acceptance Criteria:**
- Slip proxy calculation matches physics (Ackermann baseline)
- Classifications correct: Oversteer < 0, Neutral 0-2, U/S 2-4, Severe > 4
- Minimum velocity and lateral G thresholds enforced

#### Day 4-5: Suspension Frequency Validation

**Deliverables:**
- [ ] `SuspensionFrequencyAnalyzer` class
- [ ] Travel pattern analysis (compression ratio proxy)
- [ ] Comparison against ClaudeTunes targets
- [ ] Frequency mismatch events

**Acceptance Criteria:**
- Compression ratio correctly identifies F/R bias
- Bottoming events detected at >90% travel
- Mismatch events include actionable recommendations

#### Day 6-7: Cross-Domain Pattern Detection

**Deliverables:**
- [ ] `HaikuContextBuilder` with tiered token budgets
- [ ] Cross-domain pattern detection in `TriggerPolicy`
- [ ] Token budget verification (50-250 range)

**Acceptance Criteria:**
- 3+ domains with issues triggers cross-domain analysis
- Context builder stays within token budget
- Repeated anomaly detection works (3rd occurrence triggers)

---

### Week 3: Synthesis + Validation Mode

#### Day 1-2: Technique vs Setup Separation

**Deliverables:**
- [ ] `RecommendationManager` class
- [ ] `RecommendationDisplay` visual differentiation
- [ ] Technique effect mapping (what metrics are affected)
- [ ] Telemetry interpretation with technique awareness

**Acceptance Criteria:**
- Technique and setup recommendations visually distinct
- System tracks that technique changes may affect telemetry
- `interpret_telemetry_change()` considers active technique recommendations

#### Day 3-4: NEXT Action Synthesizer

**Deliverables:**
- [ ] `NextActionSynthesizer` class
- [ ] Priority scoring algorithm
- [ ] Multi-event synthesis
- [ ] Single action output format

**Acceptance Criteria:**
- Always produces exactly ONE next action (or "no action needed")
- Scoring weights: Severity 40%, Confidence 25%, Impact 20%, Domain 15%
- Secondary recommendations accessible but not primary display

#### Day 5-7: Validation Mode

**Deliverables:**
- [ ] "Hold setup constant" flow implementation
- [ ] Lap time comparison with baseline
- [ ] Feedback loop (improved/regressed/neutral)
- [ ] Baseline update on improvement

**Acceptance Criteria:**
- Validation waits 2 laps after recommendation
- Improvement > 0.1s → IMPROVED, update baseline
- Regression > 0.2s → REGRESSED, suggest revert
- State machine correctly transitions through validation

---

## VERIFICATION CHECKLIST

Before considering Phase 2 complete, verify ALL items:

### Foundation
- [ ] Common event schema implemented and tested
- [ ] Data bus handles concurrent access (no race conditions)
- [ ] Session state machine covers all transitions
- [ ] Baseline uses CONDITIONS not lap count
- [ ] Minimum 2 qualified laps before coaching activates

### Analyzers
- [ ] Slip angle proxy uses proper physics (steering vs yaw)
- [ ] Ackermann steering angle calculation correct
- [ ] Frequency validation uses compression ratio proxy
- [ ] All events match `ClaudeTunesEvent` schema exactly
- [ ] Trigger policy limits Haiku calls (30s interval, 3/lap, 50/session)

### Coaching Flow
- [ ] Technique recommendations tagged with 🎮 DRIVER
- [ ] Setup recommendations tagged with 🔧 SETUP
- [ ] Technique changes flagged as affecting telemetry interpretation
- [ ] Single NEXT action synthesized from multiple events
- [ ] Validation mode confirms/rejects recommendations

### Integration
- [ ] Token budgets appropriate: single 80, cross 150, synthesis 200, setup 250
- [ ] State machine prevents recommendations during LEARNING state
- [ ] COOLDOWN state (2 laps) prevents recommendation spam
- [ ] Session limits on Haiku calls enforced
- [ ] All configuration values externalized (not hardcoded)

---

## APPENDIX A: Physics Reference

### Ackermann Steering Geometry

For a vehicle with wheelbase L traveling at velocity V with yaw rate ω:

```
Neutral steering angle = arctan(L × ω / V)

If actual_steering > neutral → UNDERSTEER (front slipping more)
If actual_steering < neutral → OVERSTEER (rear slipping more)
```

### Understeer Gradient

```
Understeer Gradient = (Front Slip - Rear Slip) / Lateral G

Classifications:
  < 0°/G     : OVERSTEER
  0-2°/G     : NEUTRAL
  2-4°/G     : MODERATE UNDERSTEER
  > 4°/G     : SEVERE UNDERSTEER
```

### Suspension Frequency Proxy

Since GT7 provides 60Hz telemetry (insufficient for FFT of 0.5-5Hz suspension):

```
Use compression ratio as frequency proxy:
  - Higher average compression = softer relative spring
  - F/R compression ratio inversely correlates to F/R frequency ratio
  
Target compression ratio = Rear_Freq / Front_Freq
  - If observed > target → Front too soft OR Rear too stiff
  - If observed < target → Front too stiff OR Rear too soft
```

---

## APPENDIX B: GT7 Telemetry Packet Reference

Key fields from GT7 UDP telemetry (60Hz):

| Field | Type | Description |
|-------|------|-------------|
| `suspension_fl` | float | Front left wheel displacement (mm) |
| `suspension_fr` | float | Front right wheel displacement (mm) |
| `suspension_rl` | float | Rear left wheel displacement (mm) |
| `suspension_rr` | float | Rear right wheel displacement (mm) |
| `tire_temp_fl` | float[3] | FL temps: inside, middle, outside |
| `tire_temp_fr` | float[3] | FR temps: inside, middle, outside |
| `tire_temp_rl` | float[3] | RL temps: inside, middle, outside |
| `tire_temp_rr` | float[3] | RR temps: inside, middle, outside |
| `world_velocity` | vec3 | Velocity in world coordinates |
| `rotation` | vec3 | Pitch, yaw, roll (radians) |
| `angular_velocity` | vec3 | Rotational velocity (rad/s) |
| `steering` | float | Steering angle (normalized -1 to 1) |
| `throttle` | float | Throttle position (0 to 1) |
| `brake` | float | Brake position (0 to 1) |
| `current_lap` | int | Current lap number |
| `last_lap_time` | int | Last lap time (ms) |
| `best_lap_time` | int | Best lap time (ms) |
| `flags` | int | Various status flags |

---

## APPENDIX C: Configuration Defaults

```python
# Session State Machine
MIN_BASELINE_LAPS = 2
COOLDOWN_LAPS = 2
VALIDATION_LAPS = 2

# Baseline Qualification
TIRE_TEMP_SPREAD_MAX = 30  # °C
TIRE_TEMP_MIN = 50  # °C
LAP_TIME_VARIATION_MAX = 0.015  # 1.5%

# Trigger Policy
MIN_CALL_INTERVAL = 30  # seconds
MAX_CALLS_PER_LAP = 3
MAX_CALLS_PER_SESSION = 50

# Token Budgets
TOKENS_SINGLE_DOMAIN = 80
TOKENS_CROSS_DOMAIN = 150
TOKENS_SYNTHESIS = 200
TOKENS_SETUP_CHANGE = 250

# Balance Detection
MIN_VELOCITY_MPS = 5  # m/s (~11 mph)
MIN_LATERAL_G = 0.3

# Suspension Analysis
BOTTOMING_THRESHOLD = 90  # % of travel
FREQUENCY_MISMATCH_THRESHOLD = 0.10  # 10%

# Validation
IMPROVEMENT_THRESHOLD = 0.1  # seconds
REGRESSION_THRESHOLD = 0.2  # seconds
```

---

## Document Metadata

| Field | Value |
|-------|-------|
| Version | 1.0 |
| Created | 2025-01-29 |
| Author | ClaudeTunes Development |
| Status | Ready for Implementation |
| Dependencies | ClaudeTunes v8.5.3a Protocol |

---

*"Mechanical grip optimization >> Aerodynamic tuning in GT7. Build the foundation right."*
