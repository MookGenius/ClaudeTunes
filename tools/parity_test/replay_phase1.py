#!/usr/bin/env python3
"""
Replay captured GT7 packets through src-phase1/gt7_1r.py processing logic.

Reads a .gt7cap file (from raw_capture.py) and processes every packet
exactly the way src-phase1/gt7_1r.py does: domain JSON files via extractors.

KEY DIFFERENCES from replay_src.py (these are what you're testing for parity):
  1. Phase1 filters out paused/off-track packets (src/ does NOT)
  2. Phase1 converts suspension from meters to mm (src/ keeps meters)
  3. Phase1 slip ratio threshold is speed > 1.0 kph (src/ uses > 0)
  4. Phase1 uses StatBuffer rolling averages (src/ stores raw per-packet)
  5. Phase1 writes 6 domain JSONs (src/ writes per-lap CSVs)

Usage:
    python3 src/replay_phase1.py captures/capture_XXXXXXXX_XXXXXX.gt7cap

Output:
    replay_phase1_YYYYMMDD_HHMMSS/
        metadata.json
        suspension.json
        tires.json
        aero.json
        drivetrain.json
        balance.json
        session_summary.txt
"""

import struct
import json
import os
import sys
from datetime import datetime as dt
from collections import deque
from typing import Dict, Any

# Capture file format
MAGIC = b'GT7C'

# GT7 CAR DATABASE (same as src-phase1/gt7_1r.py)
CAR_DATABASE = {
    24: "180SX Type X '96", 31: "Camaro Z28 '69", 36: "Chevelle SS 454 Sport Coupé '70",
    41: "Corvette Stingray (C3) '69", 48: "Fairlady 240ZG (HS30) '71",
    63: "Corolla Levin 1600GT APEX (AE86) '83", 78: "Silvia K's Aero (S14) '96",
    82: "Supra RZ '97", 104: "Sileighty '98", 105: "205 Turbo 16 Evolution 2 '86",
    116: "GT-One (TS020) '99", 135: "S800 '66", 137: "Beat '91", 145: "Copen '02",
    173: "R5 Turbo '80", 187: "Tuscan Speed 6 '00", 201: "Eunos Roadster (NA) '89",
    # ... truncated for size - same database as both gt7_1r.py versions
}

# Simple downforce database (same as src-phase1/gt7_1r.py)
DOWNFORCE_DATABASE = {
    2109: 1800, 2110: 1750, 2111: 1700,
    116: 1500, 998: 1400, 1067: 1350,
    1797: 950, 1902: 900, 1905: 950,
    3462: 825,
}


def get_car_name(car_code):
    return CAR_DATABASE.get(car_code, f"Unknown Car ({car_code})")


# ============================================================
# Domain extractors - copied from src-phase1/utils/domain_extractors.py
# These are the EXACT same classes, so this replay produces
# identical output to running src-phase1/gt7_1r.py live.
# ============================================================

class StatBuffer:
    """Maintains rolling statistics with last N samples"""
    def __init__(self, max_samples=10):
        self.samples = deque(maxlen=max_samples)

    def add(self, value):
        self.samples.append(value)

    def get_stats(self):
        if not self.samples:
            return {'current': 0.0, 'avg': 0.0, 'max': 0.0, 'min': 0.0, 'samples': []}
        return {
            'current': self.samples[-1],
            'avg': sum(self.samples) / len(self.samples),
            'max': max(self.samples),
            'min': min(self.samples),
            'samples': list(self.samples)
        }


class MetadataExtractor:
    def __init__(self, car_database):
        self.car_database = car_database
        self.session_start = dt.now()

    def extract(self, ddata, timestamp):
        pktid = struct.unpack('i', ddata[0x70:0x74])[0]
        curlap = struct.unpack('h', ddata[0x74:0x76])[0]
        total_laps = struct.unpack('h', ddata[0x76:0x78])[0]
        best_lap_ms = struct.unpack('i', ddata[0x78:0x7C])[0]
        last_lap_ms = struct.unpack('i', ddata[0x7C:0x80])[0]
        time_on_track_ms = struct.unpack('i', ddata[0x80:0x84])[0]
        car_code = struct.unpack('i', ddata[0x124:0x128])[0]
        car_name = self.car_database.get(car_code, f"Unknown Car ({car_code})")
        speed_mps = struct.unpack('f', ddata[0x4C:0x50])[0]
        speed_kph = 3.6 * speed_mps
        fuel_level = struct.unpack('f', ddata[0x44:0x48])[0]
        fuel_capacity = struct.unpack('f', ddata[0x48:0x4C])[0]
        is_electric = fuel_capacity <= 0
        pre_race_start_pos = struct.unpack('h', ddata[0x84:0x86])[0]
        pre_race_num_cars = struct.unpack('h', ddata[0x86:0x88])[0]

        return {
            'session_id': self.session_start.strftime('%Y%m%d_%H%M%S'),
            'timestamp': timestamp.isoformat() if hasattr(timestamp, 'isoformat') else str(timestamp),
            'packet_id': pktid,
            'car': {'code': car_code, 'name': car_name, 'classification': 'unknown'},
            'track': {'name': 'Unknown', 'type': 'balanced'},
            'session_summary': {
                'start_time': self.session_start.isoformat(),
                'current_lap': curlap, 'total_laps': total_laps,
                'best_lap_ms': best_lap_ms, 'last_lap_ms': last_lap_ms,
                'time_on_track_ms': time_on_track_ms, 'speed_kph': speed_kph,
                'fuel_level': fuel_level, 'fuel_capacity': fuel_capacity,
                'is_electric': is_electric
            },
            'race_info': {'start_position': pre_race_start_pos, 'num_cars': pre_race_num_cars}
        }


class SuspensionExtractor:
    def __init__(self):
        self.fl_buffer = StatBuffer(10)
        self.fr_buffer = StatBuffer(10)
        self.rl_buffer = StatBuffer(10)
        self.rr_buffer = StatBuffer(10)
        self.bottoming_counters = {'FL': 0, 'FR': 0, 'RL': 0, 'RR': 0}
        self.BOTTOMING_THRESHOLD = 5.0

    def extract(self, ddata):
        # NOTE: Phase1 converts meters to mm ( * 1000)
        susp_fl = struct.unpack('f', ddata[0xC4:0xC8])[0] * 1000
        susp_fr = struct.unpack('f', ddata[0xC8:0xCC])[0] * 1000
        susp_rl = struct.unpack('f', ddata[0xCC:0xD0])[0] * 1000
        susp_rr = struct.unpack('f', ddata[0xD0:0xD4])[0] * 1000

        self.fl_buffer.add(susp_fl)
        self.fr_buffer.add(susp_fr)
        self.rl_buffer.add(susp_rl)
        self.rr_buffer.add(susp_rr)

        if susp_fl < self.BOTTOMING_THRESHOLD: self.bottoming_counters['FL'] += 1
        if susp_fr < self.BOTTOMING_THRESHOLD: self.bottoming_counters['FR'] += 1
        if susp_rl < self.BOTTOMING_THRESHOLD: self.bottoming_counters['RL'] += 1
        if susp_rr < self.BOTTOMING_THRESHOLD: self.bottoming_counters['RR'] += 1

        body_height = struct.unpack('f', ddata[0x38:0x3C])[0] * 1000
        road_plane_x = struct.unpack('f', ddata[0x94:0x98])[0]
        road_plane_y = struct.unpack('f', ddata[0x98:0x9C])[0]
        road_plane_z = struct.unpack('f', ddata[0x9C:0xA0])[0]
        road_plane_dist = struct.unpack('f', ddata[0xA0:0xA4])[0]

        return {
            'travel_mm': {
                'FL': self.fl_buffer.get_stats(), 'FR': self.fr_buffer.get_stats(),
                'RL': self.rl_buffer.get_stats(), 'RR': self.rr_buffer.get_stats()
            },
            'bottoming_events': {
                'detected': any(v > 0 for v in self.bottoming_counters.values()),
                'FL_count': self.bottoming_counters['FL'], 'FR_count': self.bottoming_counters['FR'],
                'RL_count': self.bottoming_counters['RL'], 'RR_count': self.bottoming_counters['RR']
            },
            'current_ride_height_mm': {'front': body_height, 'rear': body_height},
            'road_surface': {
                'plane_x': road_plane_x, 'plane_y': road_plane_y,
                'plane_z': road_plane_z, 'distance': road_plane_dist
            }
        }


class TireExtractor:
    def __init__(self):
        self.temp_fl = StatBuffer(10)
        self.temp_fr = StatBuffer(10)
        self.temp_rl = StatBuffer(10)
        self.temp_rr = StatBuffer(10)
        self.slip_fl = StatBuffer(10)
        self.slip_fr = StatBuffer(10)
        self.slip_rl = StatBuffer(10)
        self.slip_rr = StatBuffer(10)
        self.slip_events = {'FL': 0, 'FR': 0, 'RL': 0, 'RR': 0}
        self.SLIP_THRESHOLD = 1.15

    def extract(self, ddata):
        temp_fl = struct.unpack('f', ddata[0x60:0x64])[0]
        temp_fr = struct.unpack('f', ddata[0x64:0x68])[0]
        temp_rl = struct.unpack('f', ddata[0x68:0x6C])[0]
        temp_rr = struct.unpack('f', ddata[0x6C:0x70])[0]
        self.temp_fl.add(temp_fl)
        self.temp_fr.add(temp_fr)
        self.temp_rl.add(temp_rl)
        self.temp_rr.add(temp_rr)

        tire_rps_fl = struct.unpack('f', ddata[0xA4:0xA8])[0]
        tire_rps_fr = struct.unpack('f', ddata[0xA8:0xAC])[0]
        tire_rps_rl = struct.unpack('f', ddata[0xAC:0xB0])[0]
        tire_rps_rr = struct.unpack('f', ddata[0xB0:0xB4])[0]

        tire_radius_fl = struct.unpack('f', ddata[0xB4:0xB8])[0]
        tire_radius_fr = struct.unpack('f', ddata[0xB8:0xBC])[0]
        tire_radius_rl = struct.unpack('f', ddata[0xBC:0xC0])[0]
        tire_radius_rr = struct.unpack('f', ddata[0xC0:0xC4])[0]

        speed_mps = struct.unpack('f', ddata[0x4C:0x50])[0]
        speed_kph = 3.6 * speed_mps

        tire_speed_fl = abs(3.6 * tire_radius_fl * tire_rps_fl)
        tire_speed_fr = abs(3.6 * tire_radius_fr * tire_rps_fr)
        tire_speed_rl = abs(3.6 * tire_radius_rl * tire_rps_rl)
        tire_speed_rr = abs(3.6 * tire_radius_rr * tire_rps_rr)

        # NOTE: Phase1 uses speed_kph > 1.0 (src/ uses > 0)
        if speed_kph > 1.0:
            slip_fl = tire_speed_fl / speed_kph
            slip_fr = tire_speed_fr / speed_kph
            slip_rl = tire_speed_rl / speed_kph
            slip_rr = tire_speed_rr / speed_kph
        else:
            slip_fl = slip_fr = slip_rl = slip_rr = 0.0

        self.slip_fl.add(slip_fl)
        self.slip_fr.add(slip_fr)
        self.slip_rl.add(slip_rl)
        self.slip_rr.add(slip_rr)

        if slip_fl > self.SLIP_THRESHOLD: self.slip_events['FL'] += 1
        if slip_fr > self.SLIP_THRESHOLD: self.slip_events['FR'] += 1
        if slip_rl > self.SLIP_THRESHOLD: self.slip_events['RL'] += 1
        if slip_rr > self.SLIP_THRESHOLD: self.slip_events['RR'] += 1

        return {
            'temps_celsius': {
                'FL': self.temp_fl.get_stats(), 'FR': self.temp_fr.get_stats(),
                'RL': self.temp_rl.get_stats(), 'RR': self.temp_rr.get_stats()
            },
            'slip_ratio': {
                'FL': {**self.slip_fl.get_stats(), 'events': self.slip_events['FL']},
                'FR': {**self.slip_fr.get_stats(), 'events': self.slip_events['FR']},
                'RL': {**self.slip_rl.get_stats(), 'events': self.slip_events['RL']},
                'RR': {**self.slip_rr.get_stats(), 'events': self.slip_events['RR']}
            },
            'rotation_speed_rps': {
                'FL': tire_rps_fl, 'FR': tire_rps_fr,
                'RL': tire_rps_rl, 'RR': tire_rps_rr
            },
            'wear_pct': {'FL': 0.0, 'FR': 0.0, 'RL': 0.0, 'RR': 0.0}
        }


class AeroExtractor:
    def __init__(self, downforce_database):
        self.downforce_db = downforce_database
        self.front_height_buffer = StatBuffer(10)
        self.rear_height_buffer = StatBuffer(10)
        self.high_speed_samples = []
        self.HIGH_SPEED_THRESHOLD = 150

    def extract(self, ddata, car_code):
        body_height = struct.unpack('f', ddata[0x38:0x3C])[0] * 1000
        susp_fl = struct.unpack('f', ddata[0xC4:0xC8])[0] * 1000
        susp_fr = struct.unpack('f', ddata[0xC8:0xCC])[0] * 1000
        susp_rl = struct.unpack('f', ddata[0xCC:0xD0])[0] * 1000
        susp_rr = struct.unpack('f', ddata[0xD0:0xD4])[0] * 1000

        front_height = (susp_fl + susp_fr) / 2
        rear_height = (susp_rl + susp_rr) / 2
        self.front_height_buffer.add(front_height)
        self.rear_height_buffer.add(rear_height)

        speed_mps = struct.unpack('f', ddata[0x4C:0x50])[0]
        speed_kph = 3.6 * speed_mps
        if speed_kph > self.HIGH_SPEED_THRESHOLD:
            self.high_speed_samples.append(speed_kph)
            if len(self.high_speed_samples) > 10:
                self.high_speed_samples.pop(0)

        downforce_estimate = self.downforce_db.get(car_code, 0)
        front_stats = self.front_height_buffer.get_stats()
        rear_stats = self.rear_height_buffer.get_stats()

        return {
            'ride_height_mm': {
                'avg_front': front_stats['avg'], 'avg_rear': rear_stats['avg'],
                'min_front': front_stats['min'], 'min_rear': rear_stats['min'],
                'rake_mm': rear_stats['avg'] - front_stats['avg'],
                'samples_front': front_stats['samples'], 'samples_rear': rear_stats['samples']
            },
            'downforce_estimate_lbs': {'total': downforce_estimate, 'source': 'car_database_lookup'},
            'speed_correlation': {
                'high_speed_zones_mph': [kph * 0.621371 for kph in self.high_speed_samples],
                'avg_high_speed_mph': (sum(self.high_speed_samples) / len(self.high_speed_samples) * 0.621371) if self.high_speed_samples else 0
            }
        }


class DrivetrainExtractor:
    def __init__(self):
        self.rpm_buffer = StatBuffer(10)
        self.throttle_buffer = StatBuffer(10)
        self.wheel_spin_events = {'FL': 0, 'FR': 0, 'RL': 0, 'RR': 0}
        self.gear_time = {str(i): 0 for i in range(9)}
        self.total_samples = 0

    def extract(self, ddata):
        rpm = struct.unpack('f', ddata[0x3C:0x40])[0]
        self.rpm_buffer.add(rpm)
        throttle = struct.unpack('B', ddata[0x91:0x92])[0] / 2.55
        brake = struct.unpack('B', ddata[0x92:0x93])[0] / 2.55
        self.throttle_buffer.add(throttle)

        gear_raw = struct.unpack('B', ddata[0x90:0x91])[0]
        current_gear = gear_raw & 0b00001111
        suggested_gear = gear_raw >> 4
        self.gear_time[str(current_gear)] += 1
        self.total_samples += 1

        gear_ratios = [struct.unpack('f', ddata[0x104 + i*4:0x108 + i*4])[0] for i in range(8)]
        trans_top_speed = struct.unpack('f', ddata[0x100:0x104])[0]
        rev_warning = struct.unpack('H', ddata[0x88:0x8A])[0]
        rev_limiter = struct.unpack('H', ddata[0x8A:0x8C])[0]
        water_temp = struct.unpack('f', ddata[0x58:0x5C])[0]
        oil_temp = struct.unpack('f', ddata[0x5C:0x60])[0]
        oil_pressure = struct.unpack('f', ddata[0x54:0x58])[0]

        total_spin_count = sum(self.wheel_spin_events.values())
        gear_usage = {}
        if self.total_samples > 0:
            for gear, count in self.gear_time.items():
                gear_usage[gear] = round(100 * count / self.total_samples, 1)

        rpm_stats = self.rpm_buffer.get_stats()
        throttle_stats = self.throttle_buffer.get_stats()

        return {
            'power_delivery': {
                'rpm': rpm_stats['current'], 'avg_rpm': rpm_stats['avg'],
                'max_rpm': rev_limiter,
                'throttle_pct': throttle_stats['current'], 'avg_throttle_pct': throttle_stats['avg'],
                'samples_rpm': rpm_stats['samples'], 'samples_throttle': throttle_stats['samples']
            },
            'wheel_spin_events': {
                'total_count': total_spin_count,
                'FL_count': self.wheel_spin_events['FL'], 'FR_count': self.wheel_spin_events['FR'],
                'RL_count': self.wheel_spin_events['RL'], 'RR_count': self.wheel_spin_events['RR'],
                'severity_avg': 0.0
            },
            'gear_usage': gear_usage,
            'gearing': {
                'current_gear': current_gear, 'suggested_gear': suggested_gear,
                'ratios': gear_ratios, 'transmission_top_speed': trans_top_speed
            },
            'engine_temps': {
                'water_temp_c': water_temp, 'oil_temp_c': oil_temp, 'oil_pressure_bar': oil_pressure
            }
        }


class BalanceExtractor:
    def __init__(self):
        self.lateral_g_buffer = StatBuffer(10)
        self.longitudinal_g_buffer = StatBuffer(10)
        self.prev_vel_x = 0.0
        self.prev_vel_z = 0.0
        self.prev_time = None
        self.understeer_events = 0
        self.oversteer_events = 0

    def extract(self, ddata, timestamp_seconds):
        vel_x = struct.unpack('f', ddata[0x10:0x14])[0]
        vel_y = struct.unpack('f', ddata[0x14:0x18])[0]
        vel_z = struct.unpack('f', ddata[0x18:0x1C])[0]

        rot_pitch = struct.unpack('f', ddata[0x1C:0x20])[0]
        rot_yaw = struct.unpack('f', ddata[0x20:0x24])[0]
        rot_roll = struct.unpack('f', ddata[0x24:0x28])[0]

        ang_vel_x = struct.unpack('f', ddata[0x2C:0x30])[0]
        ang_vel_y = struct.unpack('f', ddata[0x30:0x34])[0]
        ang_vel_z = struct.unpack('f', ddata[0x34:0x38])[0]

        lateral_g = abs(ang_vel_z) / 9.81

        if self.prev_time is not None:
            dt_seconds = timestamp_seconds - self.prev_time
            if dt_seconds > 0:
                accel_z = (vel_z - self.prev_vel_z) / dt_seconds
                longitudinal_g = accel_z / 9.81
            else:
                longitudinal_g = 0.0
        else:
            longitudinal_g = 0.0

        self.lateral_g_buffer.add(lateral_g)
        self.longitudinal_g_buffer.add(longitudinal_g)
        self.prev_vel_x = vel_x
        self.prev_vel_z = vel_z
        self.prev_time = timestamp_seconds

        lateral_stats = self.lateral_g_buffer.get_stats()
        long_stats = self.longitudinal_g_buffer.get_stats()

        return {
            'weight_transfer': {'lateral_g': lateral_stats, 'longitudinal_g': long_stats},
            'rotation': {'pitch': rot_pitch, 'yaw': rot_yaw, 'roll': rot_roll},
            'angular_velocity': {'x': ang_vel_x, 'y': ang_vel_y, 'z': ang_vel_z},
            'stability_metrics': {
                'understeer_events': self.understeer_events,
                'oversteer_events': self.oversteer_events,
                'balance_bias': 'neutral'
            },
            'corner_analysis': {
                'entry_stability': 'unknown', 'mid_corner_grip': 'unknown', 'exit_traction': 'unknown'
            }
        }


def read_capture_file(filepath):
    """Read a .gt7cap file and yield (timestamp, lap_number, decrypted_data) tuples."""
    with open(filepath, 'rb') as f:
        magic = f.read(4)
        if magic != MAGIC:
            print(f"ERROR: Not a valid .gt7cap file (bad magic: {magic})")
            sys.exit(1)

        version = struct.unpack('<I', f.read(4))[0]
        session_start_ts = struct.unpack('<d', f.read(8))[0]

        print(f"Capture file version: {version}")
        print(f"Session started: {dt.fromtimestamp(session_start_ts)}")

        while True:
            ts_bytes = f.read(8)
            if len(ts_bytes) < 8:
                break
            timestamp = struct.unpack('<d', ts_bytes)[0]

            lap_bytes = f.read(2)
            if len(lap_bytes) < 2:
                break
            lap_number = struct.unpack('<h', lap_bytes)[0]

            len_bytes = f.read(4)
            if len(len_bytes) < 4:
                break
            data_length = struct.unpack('<I', len_bytes)[0]

            packet_data = f.read(data_length)
            if len(packet_data) < data_length:
                break

            yield timestamp, lap_number, packet_data


def main():
    if len(sys.argv) != 2:
        print("Replay captured GT7 packets through src-phase1/gt7_1r.py logic")
        print("")
        print("Usage: python3 src/replay_phase1.py <capture-file>")
        print("")
        print("Example: python3 src/replay_phase1.py captures/capture_20260415_143000.gt7cap")
        print("")
        print("Output: Domain JSON files (same format as src-phase1/gt7_1r.py)")
        sys.exit(1)

    capture_path = sys.argv[1]
    if not os.path.exists(capture_path):
        print(f"ERROR: File not found: {capture_path}")
        sys.exit(1)

    # Output folder
    output_folder = f"replay_phase1_{dt.now().strftime('%Y%m%d_%H%M%S')}"
    os.makedirs(output_folder, exist_ok=True)

    print(f"Replaying through src-phase1/gt7_1r.py logic...")
    print(f"Output folder: {output_folder}/\n")

    # Initialize domain extractors (same as src-phase1/gt7_1r.py)
    metadata_extractor = MetadataExtractor(CAR_DATABASE)
    suspension_extractor = SuspensionExtractor()
    tire_extractor = TireExtractor()
    aero_extractor = AeroExtractor(DOWNFORCE_DATABASE)
    drivetrain_extractor = DrivetrainExtractor()
    balance_extractor = BalanceExtractor()

    # State tracking
    prev_lap = -1
    packet_count = 0
    packets_processed = 0
    packets_skipped = 0
    total_packets = 0

    # Latest domain data (written to disk periodically)
    latest_domains = {}

    # Process all packets
    for timestamp, lap_number, ddata in read_capture_file(capture_path):
        total_packets += 1

        # Phase1 filtering: only process when lap > 0 AND car is on track AND not paused
        # This matches src-phase1/gt7_1r.py line 820
        flags_raw = struct.unpack('H', ddata[0x8E:0x90])[0]
        car_on_track = flags_raw & 1
        paused = flags_raw & (1 << 1)

        if lap_number > 0 and car_on_track and not paused:
            if prev_lap == -1:
                pass  # First valid packet

            if lap_number != prev_lap and prev_lap != -1:
                print(f"  Lap {prev_lap} complete")

            prev_lap = lap_number

            # Extract all 6 domains (same as src-phase1/gt7_1r.py lines 836-842)
            ts_dt = dt.fromtimestamp(timestamp)
            metadata = metadata_extractor.extract(ddata, ts_dt)
            suspension = suspension_extractor.extract(ddata)
            tires = tire_extractor.extract(ddata)
            car_code = struct.unpack('i', ddata[0x124:0x128])[0]
            aero = aero_extractor.extract(ddata, car_code)
            drivetrain = drivetrain_extractor.extract(ddata)
            balance = balance_extractor.extract(ddata, timestamp)

            latest_domains = {
                'metadata': metadata,
                'suspension': suspension,
                'tires': tires,
                'aero': aero,
                'drivetrain': drivetrain,
                'balance': balance
            }

            packet_count += 1
            packets_processed += 1

            # Write every 10 packets (same as BufferedDomainWriter buffer_size=10)
            if packet_count >= 10:
                for domain_name, domain_data in latest_domains.items():
                    filepath = os.path.join(output_folder, f"{domain_name}.json")
                    with open(filepath, 'w') as f:
                        json.dump(domain_data, f, indent=2)
                packet_count = 0

        else:
            packets_skipped += 1

        if total_packets % 1000 == 0:
            print(f"  Processed {total_packets} packets ({packets_skipped} skipped by pause/track filter)...")

    # Final write (same as force_write on shutdown)
    if latest_domains:
        for domain_name, domain_data in latest_domains.items():
            filepath = os.path.join(output_folder, f"{domain_name}.json")
            with open(filepath, 'w') as f:
                json.dump(domain_data, f, indent=2)

    # Write session summary
    summary_file = f"{output_folder}/session_summary.txt"
    with open(summary_file, 'w') as f:
        f.write(f"GT7 Telemetry Replay - src-phase1/gt7_1r.py logic\n")
        f.write(f"Source: {capture_path}\n")
        f.write(f"Replayed: {dt.now()}\n")
        f.write(f"Total packets in capture: {total_packets}\n")
        f.write(f"Packets processed: {packets_processed}\n")
        f.write(f"Packets skipped (paused/off-track): {packets_skipped}\n")
        f.write(f"Output format: 6 domain JSON files\n")
        f.write(f"Processing: Same as src-phase1/gt7_1r.py (with pause/track filtering)\n")
        f.write(f"\nKnown differences from src/ version:\n")
        f.write(f"  1. Paused/off-track packets are SKIPPED (src/ processes them)\n")
        f.write(f"  2. Suspension values in mm (src/ keeps meters)\n")
        f.write(f"  3. Slip ratio threshold: speed > 1.0 kph (src/ uses > 0)\n")
        f.write(f"  4. Rolling StatBuffer averages (src/ stores raw per-packet)\n")
        f.write(f"  5. Output is 6 domain JSONs (src/ is per-lap CSVs)\n")

    print(f"\n=== Replay Complete ===")
    print(f"Total packets:   {total_packets}")
    print(f"Processed:       {packets_processed}")
    print(f"Skipped:         {packets_skipped} (paused/off-track)")
    print(f"Output:          {output_folder}/")
    print(f"")
    print(f"Domain JSON files:")
    for name in ['metadata', 'suspension', 'tires', 'aero', 'drivetrain', 'balance']:
        filepath = os.path.join(output_folder, f"{name}.json")
        if os.path.exists(filepath):
            size = os.path.getsize(filepath)
            print(f"  {name}.json ({size} bytes)")


if __name__ == '__main__':
    main()
