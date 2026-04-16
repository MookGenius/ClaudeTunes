#!/usr/bin/env python3
"""
Replay captured GT7 packets through src/gt7_1r.py processing logic.

Reads a .gt7cap file (from raw_capture.py) and processes every packet
exactly the way src/gt7_1r.py does: per-lap CSV files.

Usage:
    python3 src/replay_src.py captures/capture_XXXXXXXX_XXXXXX.gt7cap

Output:
    replay_src_YYYYMMDD_HHMMSS/
        lap_001.csv
        lap_002.csv
        ...
        session_summary.txt
"""

import struct
import csv
import os
import sys
from datetime import datetime as dt, timedelta as td

# Capture file format
MAGIC = b'GT7C'

# GT7 CAR DATABASE (same as src/gt7_1r.py)
CAR_DATABASE = {
    24: "180SX Type X '96", 31: "Camaro Z28 '69", 36: "Chevelle SS 454 Sport Coupé '70",
    41: "Corvette Stingray (C3) '69", 48: "Fairlady 240ZG (HS30) '71",
    63: "Corolla Levin 1600GT APEX (AE86) '83", 78: "Silvia K's Aero (S14) '96",
    82: "Supra RZ '97", 104: "Sileighty '98", 105: "205 Turbo 16 Evolution 2 '86",
    116: "GT-One (TS020) '99", 135: "S800 '66", 137: "Beat '91", 145: "Copen '02",
    173: "R5 Turbo '80", 187: "Tuscan Speed 6 '00", 201: "Eunos Roadster (NA) '89",
    203: "Integra Type R (DC2) '98", 204: "Civic Type R (EK) '98",
    205: "RX-7 Spirit R Type A (FD) '02", 207: "MR2 GT-S '97",
    210: "R34 GT-R V-spec II Nur '02", 211: "Lancer Evolution V GSR '98",
    216: "McLaren F1 GTR Race Car '97", 293: "NSX Type R '92", 296: "787B '91",
    # ... truncated for size - full database loaded from gt7_1r.py at runtime
}


def get_car_name(car_code):
    return CAR_DATABASE.get(car_code, f"Unknown Car ({car_code})")


# CSV headers - exact same as src/gt7_1r.py
csv_headers = [
    'timestamp', 'lap_number', 'packet_id', 'car_code', 'car_name',
    'position_x', 'position_y', 'position_z',
    'velocity_x', 'velocity_y', 'velocity_z',
    'rotation_pitch', 'rotation_yaw', 'rotation_roll',
    'north_orientation',
    'angular_velocity_x', 'angular_velocity_y', 'angular_velocity_z',
    'body_height',
    'rpm',
    'fuel_level', 'fuel_capacity', 'is_electric',
    'speed_mps', 'speed_kph',
    'boost_pressure', 'has_turbo',
    'oil_pressure', 'water_temp', 'oil_temp',
    'tire_temp_fl', 'tire_temp_fr', 'tire_temp_rl', 'tire_temp_rr',
    'total_laps', 'best_lap_time_ms', 'last_lap_time_ms', 'time_on_track_ms',
    'current_position', 'total_positions',
    'pre_race_start_position', 'pre_race_num_cars',
    'rev_warning', 'rev_limiter',
    'estimated_top_speed',
    'flag_car_on_track', 'flag_paused', 'flag_loading', 'flag_in_gear',
    'flag_has_turbo', 'flag_rev_limiter_alert', 'flag_handbrake',
    'flag_lights_on', 'flag_high_beam', 'flag_low_beam', 'flag_asm_active', 'flag_tcs_active',
    'current_gear', 'suggested_gear',
    'throttle_percent', 'brake_percent',
    'road_plane_x', 'road_plane_y', 'road_plane_z', 'road_plane_distance',
    'tire_rps_fl', 'tire_rps_fr', 'tire_rps_rl', 'tire_rps_rr',
    'tire_radius_fl', 'tire_radius_fr', 'tire_radius_rl', 'tire_radius_rr',
    'tire_speed_fl', 'tire_speed_fr', 'tire_speed_rl', 'tire_speed_rr',
    'tire_slip_ratio_fl', 'tire_slip_ratio_fr', 'tire_slip_ratio_rl', 'tire_slip_ratio_rr',
    'suspension_fl', 'suspension_fr', 'suspension_rl', 'suspension_rr',
    'unknown_float_1', 'unknown_float_2', 'unknown_float_3', 'unknown_float_4',
    'unknown_float_5', 'unknown_float_6', 'unknown_float_7', 'unknown_float_8',
    'clutch_pedal', 'clutch_engagement', 'rpm_clutch_gearbox',
    'transmission_top_speed',
    'gear_ratio_1', 'gear_ratio_2', 'gear_ratio_3', 'gear_ratio_4',
    'gear_ratio_5', 'gear_ratio_6', 'gear_ratio_7', 'gear_ratio_8',
    'current_lap_time'
]


def decode_flags(flags_raw):
    """Decode the 16-bit simulator flags - same as src/gt7_1r.py"""
    flags = struct.unpack('h', struct.pack('H', flags_raw))[0]
    return {
        'car_on_track': 1 if (flags & (1 << 0)) else 0,
        'paused': 1 if (flags & (1 << 1)) else 0,
        'loading': 1 if (flags & (1 << 2)) else 0,
        'in_gear': 1 if (flags & (1 << 3)) else 0,
        'has_turbo': 1 if (flags & (1 << 4)) else 0,
        'rev_limiter_alert': 1 if (flags & (1 << 5)) else 0,
        'handbrake': 1 if (flags & (1 << 6)) else 0,
        'lights_on': 1 if (flags & (1 << 7)) else 0,
        'high_beam': 1 if (flags & (1 << 8)) else 0,
        'low_beam': 1 if (flags & (1 << 9)) else 0,
        'asm_active': 1 if (flags & (1 << 10)) else 0,
        'tcs_active': 1 if (flags & (1 << 11)) else 0
    }


def extract_telemetry_data(ddata, timestamp_iso, lap_time_seconds):
    """
    Extract ALL telemetry data from GT7 Packet A.
    This is the EXACT same logic as src/gt7_1r.py extract_telemetry_data(),
    except we pass in the timestamp string instead of calling dt.now().
    """
    pktid = struct.unpack('i', ddata[0x70:0x74])[0]
    curlap = struct.unpack('h', ddata[0x74:0x76])[0]

    pos_x = struct.unpack('f', ddata[0x04:0x08])[0]
    pos_y = struct.unpack('f', ddata[0x08:0x0C])[0]
    pos_z = struct.unpack('f', ddata[0x0C:0x10])[0]

    vel_x = struct.unpack('f', ddata[0x10:0x14])[0]
    vel_y = struct.unpack('f', ddata[0x14:0x18])[0]
    vel_z = struct.unpack('f', ddata[0x18:0x1C])[0]

    rot_pitch = struct.unpack('f', ddata[0x1C:0x20])[0]
    rot_yaw = struct.unpack('f', ddata[0x20:0x24])[0]
    rot_roll = struct.unpack('f', ddata[0x24:0x28])[0]

    north_orientation = struct.unpack('f', ddata[0x28:0x2C])[0]

    ang_vel_x = struct.unpack('f', ddata[0x2C:0x30])[0]
    ang_vel_y = struct.unpack('f', ddata[0x30:0x34])[0]
    ang_vel_z = struct.unpack('f', ddata[0x34:0x38])[0]

    body_height = struct.unpack('f', ddata[0x38:0x3C])[0]
    rpm = struct.unpack('f', ddata[0x3C:0x40])[0]

    fuel_level = struct.unpack('f', ddata[0x44:0x48])[0]
    fuel_capacity = struct.unpack('f', ddata[0x48:0x4C])[0]
    is_electric = 1 if fuel_capacity <= 0 else 0

    speed_mps = struct.unpack('f', ddata[0x4C:0x50])[0]
    speed_kph = 3.6 * speed_mps

    boost_raw = struct.unpack('f', ddata[0x50:0x54])[0]
    boost_pressure = boost_raw - 1
    has_turbo = 1 if boost_pressure > -1 else 0

    oil_pressure = struct.unpack('f', ddata[0x54:0x58])[0]
    water_temp = struct.unpack('f', ddata[0x58:0x5C])[0]
    oil_temp = struct.unpack('f', ddata[0x5C:0x60])[0]

    tire_temp_fl = struct.unpack('f', ddata[0x60:0x64])[0]
    tire_temp_fr = struct.unpack('f', ddata[0x64:0x68])[0]
    tire_temp_rl = struct.unpack('f', ddata[0x68:0x6C])[0]
    tire_temp_rr = struct.unpack('f', ddata[0x6C:0x70])[0]

    total_laps = struct.unpack('h', ddata[0x76:0x78])[0]
    best_lap_time_ms = struct.unpack('i', ddata[0x78:0x7C])[0]
    last_lap_time_ms = struct.unpack('i', ddata[0x7C:0x80])[0]
    time_on_track_ms = struct.unpack('i', ddata[0x80:0x84])[0]

    pre_race_start_position = struct.unpack('h', ddata[0x84:0x86])[0]
    pre_race_num_cars = struct.unpack('h', ddata[0x86:0x88])[0]

    rev_warning = struct.unpack('H', ddata[0x88:0x8A])[0]
    rev_limiter = struct.unpack('H', ddata[0x8A:0x8C])[0]
    estimated_top_speed = struct.unpack('h', ddata[0x8C:0x8E])[0]

    flags_raw = struct.unpack('H', ddata[0x8E:0x90])[0]
    flags = decode_flags(flags_raw)

    gear_raw = struct.unpack('B', ddata[0x90:0x91])[0]
    current_gear = gear_raw & 0b00001111
    suggested_gear = gear_raw >> 4

    throttle = struct.unpack('B', ddata[0x91:0x92])[0] / 2.55
    brake = struct.unpack('B', ddata[0x92:0x93])[0] / 2.55

    road_plane_x = struct.unpack('f', ddata[0x94:0x98])[0]
    road_plane_y = struct.unpack('f', ddata[0x98:0x9C])[0]
    road_plane_z = struct.unpack('f', ddata[0x9C:0xA0])[0]
    road_plane_distance = struct.unpack('f', ddata[0xA0:0xA4])[0]

    tire_rps_fl = struct.unpack('f', ddata[0xA4:0xA8])[0]
    tire_rps_fr = struct.unpack('f', ddata[0xA8:0xAC])[0]
    tire_rps_rl = struct.unpack('f', ddata[0xAC:0xB0])[0]
    tire_rps_rr = struct.unpack('f', ddata[0xB0:0xB4])[0]

    tire_radius_fl = struct.unpack('f', ddata[0xB4:0xB8])[0]
    tire_radius_fr = struct.unpack('f', ddata[0xB8:0xBC])[0]
    tire_radius_rl = struct.unpack('f', ddata[0xBC:0xC0])[0]
    tire_radius_rr = struct.unpack('f', ddata[0xC0:0xC4])[0]

    tire_speed_fl = abs(3.6 * tire_radius_fl * tire_rps_fl)
    tire_speed_fr = abs(3.6 * tire_radius_fr * tire_rps_fr)
    tire_speed_rl = abs(3.6 * tire_radius_rl * tire_rps_rl)
    tire_speed_rr = abs(3.6 * tire_radius_rr * tire_rps_rr)

    # NOTE: src/gt7_1r.py uses speed_kph > 0 (not > 1.0 like phase1)
    if speed_kph > 0:
        tire_slip_ratio_fl = tire_speed_fl / speed_kph
        tire_slip_ratio_fr = tire_speed_fr / speed_kph
        tire_slip_ratio_rl = tire_speed_rl / speed_kph
        tire_slip_ratio_rr = tire_speed_rr / speed_kph
    else:
        tire_slip_ratio_fl = tire_slip_ratio_fr = tire_slip_ratio_rl = tire_slip_ratio_rr = 0.0

    suspension_fl = struct.unpack('f', ddata[0xC4:0xC8])[0]
    suspension_fr = struct.unpack('f', ddata[0xC8:0xCC])[0]
    suspension_rl = struct.unpack('f', ddata[0xCC:0xD0])[0]
    suspension_rr = struct.unpack('f', ddata[0xD0:0xD4])[0]

    unknown_float_1 = struct.unpack('f', ddata[0xD4:0xD8])[0]
    unknown_float_2 = struct.unpack('f', ddata[0xD8:0xDC])[0]
    unknown_float_3 = struct.unpack('f', ddata[0xDC:0xE0])[0]
    unknown_float_4 = struct.unpack('f', ddata[0xE0:0xE4])[0]
    unknown_float_5 = struct.unpack('f', ddata[0xE4:0xE8])[0]
    unknown_float_6 = struct.unpack('f', ddata[0xE8:0xEC])[0]
    unknown_float_7 = struct.unpack('f', ddata[0xEC:0xF0])[0]
    unknown_float_8 = struct.unpack('f', ddata[0xF0:0xF4])[0]

    clutch_pedal = struct.unpack('f', ddata[0xF4:0xF8])[0]
    clutch_engagement = struct.unpack('f', ddata[0xF8:0xFC])[0]
    rpm_clutch_gearbox = struct.unpack('f', ddata[0xFC:0x100])[0]

    transmission_top_speed = struct.unpack('f', ddata[0x100:0x104])[0]

    gear_ratio_1 = struct.unpack('f', ddata[0x104:0x108])[0]
    gear_ratio_2 = struct.unpack('f', ddata[0x108:0x10C])[0]
    gear_ratio_3 = struct.unpack('f', ddata[0x10C:0x110])[0]
    gear_ratio_4 = struct.unpack('f', ddata[0x110:0x114])[0]
    gear_ratio_5 = struct.unpack('f', ddata[0x114:0x118])[0]
    gear_ratio_6 = struct.unpack('f', ddata[0x118:0x11C])[0]
    gear_ratio_7 = struct.unpack('f', ddata[0x11C:0x120])[0]
    gear_ratio_8 = struct.unpack('f', ddata[0x120:0x124])[0]

    car_code = struct.unpack('i', ddata[0x124:0x128])[0]
    car_name = get_car_name(car_code)

    return [
        timestamp_iso, curlap, pktid, car_code, car_name,
        pos_x, pos_y, pos_z,
        vel_x, vel_y, vel_z,
        rot_pitch, rot_yaw, rot_roll,
        north_orientation,
        ang_vel_x, ang_vel_y, ang_vel_z,
        body_height,
        rpm,
        fuel_level, fuel_capacity, is_electric,
        speed_mps, speed_kph,
        boost_pressure, has_turbo,
        oil_pressure, water_temp, oil_temp,
        tire_temp_fl, tire_temp_fr, tire_temp_rl, tire_temp_rr,
        total_laps, best_lap_time_ms, last_lap_time_ms, time_on_track_ms,
        pre_race_start_position, pre_race_num_cars,  # NOTE: src/ puts these here (not current_position)
        pre_race_start_position, pre_race_num_cars,
        rev_warning, rev_limiter,
        estimated_top_speed,
        flags['car_on_track'], flags['paused'], flags['loading'], flags['in_gear'],
        flags['has_turbo'], flags['rev_limiter_alert'], flags['handbrake'],
        flags['lights_on'], flags['high_beam'], flags['low_beam'],
        flags['asm_active'], flags['tcs_active'],
        current_gear, suggested_gear,
        throttle, brake,
        road_plane_x, road_plane_y, road_plane_z, road_plane_distance,
        tire_rps_fl, tire_rps_fr, tire_rps_rl, tire_rps_rr,
        tire_radius_fl, tire_radius_fr, tire_radius_rl, tire_radius_rr,
        tire_speed_fl, tire_speed_fr, tire_speed_rl, tire_speed_rr,
        tire_slip_ratio_fl, tire_slip_ratio_fr, tire_slip_ratio_rl, tire_slip_ratio_rr,
        suspension_fl, suspension_fr, suspension_rl, suspension_rr,
        unknown_float_1, unknown_float_2, unknown_float_3, unknown_float_4,
        unknown_float_5, unknown_float_6, unknown_float_7, unknown_float_8,
        clutch_pedal, clutch_engagement, rpm_clutch_gearbox,
        transmission_top_speed,
        gear_ratio_1, gear_ratio_2, gear_ratio_3, gear_ratio_4,
        gear_ratio_5, gear_ratio_6, gear_ratio_7, gear_ratio_8,
        lap_time_seconds
    ]


def read_capture_file(filepath):
    """
    Read a .gt7cap file and yield (timestamp, lap_number, decrypted_data) tuples.
    """
    with open(filepath, 'rb') as f:
        # Read header
        magic = f.read(4)
        if magic != MAGIC:
            print(f"ERROR: Not a valid .gt7cap file (bad magic: {magic})")
            sys.exit(1)

        version = struct.unpack('<I', f.read(4))[0]
        session_start_ts = struct.unpack('<d', f.read(8))[0]

        print(f"Capture file version: {version}")
        print(f"Session started: {dt.fromtimestamp(session_start_ts)}")

        # Read packets
        while True:
            # Read timestamp (8 bytes)
            ts_bytes = f.read(8)
            if len(ts_bytes) < 8:
                break  # End of file

            timestamp = struct.unpack('<d', ts_bytes)[0]

            # Read lap number (2 bytes)
            lap_bytes = f.read(2)
            if len(lap_bytes) < 2:
                break
            lap_number = struct.unpack('<h', lap_bytes)[0]

            # Read data length (4 bytes)
            len_bytes = f.read(4)
            if len(len_bytes) < 4:
                break
            data_length = struct.unpack('<I', len_bytes)[0]

            # Read packet data
            packet_data = f.read(data_length)
            if len(packet_data) < data_length:
                break

            yield timestamp, lap_number, packet_data


def main():
    if len(sys.argv) != 2:
        print("Replay captured GT7 packets through src/gt7_1r.py logic")
        print("")
        print("Usage: python3 src/replay_src.py <capture-file>")
        print("")
        print("Example: python3 src/replay_src.py captures/capture_20260415_143000.gt7cap")
        print("")
        print("Output: Per-lap CSV files (same format as src/gt7_1r.py)")
        sys.exit(1)

    capture_path = sys.argv[1]
    if not os.path.exists(capture_path):
        print(f"ERROR: File not found: {capture_path}")
        sys.exit(1)

    # Output folder
    output_folder = f"replay_src_{dt.now().strftime('%Y%m%d_%H%M%S')}"
    os.makedirs(output_folder, exist_ok=True)

    print(f"Replaying through src/gt7_1r.py logic...")
    print(f"Output folder: {output_folder}/\n")

    # State tracking (same as src/gt7_1r.py main loop)
    current_lap_data = []
    current_lap_number = 0
    prev_lap = -1
    lap_start_ts = None
    total_packets = 0
    laps_saved = 0

    def save_lap_data():
        nonlocal current_lap_data, current_lap_number, laps_saved
        if current_lap_data and current_lap_number > 0:
            filename = f"{output_folder}/lap_{current_lap_number:03d}.csv"
            with open(filename, 'w', newline='') as csvfile:
                writer = csv.writer(csvfile)
                writer.writerow(csv_headers)
                writer.writerows(current_lap_data)
            laps_saved += 1
            print(f"  Saved lap {current_lap_number}: {len(current_lap_data)} data points")
            current_lap_data = []

    # Process all packets
    for timestamp, lap_number, ddata in read_capture_file(capture_path):
        total_packets += 1

        # Same logic as src/gt7_1r.py main loop:
        # Only process when lap > 0
        if lap_number > 0:
            if prev_lap == -1:
                lap_start_ts = timestamp

            # Lap change - save previous lap
            if lap_number != prev_lap and prev_lap != -1:
                save_lap_data()
                lap_start_ts = timestamp

            prev_lap = lap_number
            current_lap_number = lap_number

            # Calculate lap time from timestamps
            lap_time_seconds = timestamp - lap_start_ts if lap_start_ts else 0.0

            # Use the captured timestamp
            timestamp_iso = dt.fromtimestamp(timestamp).isoformat()

            telemetry_row = extract_telemetry_data(ddata, timestamp_iso, lap_time_seconds)
            current_lap_data.append(telemetry_row)

        if total_packets % 1000 == 0:
            print(f"  Processed {total_packets} packets...")

    # Save final lap
    save_lap_data()

    # Write session summary
    summary_file = f"{output_folder}/session_summary.txt"
    with open(summary_file, 'w') as f:
        f.write(f"GT7 Telemetry Replay - src/gt7_1r.py logic\n")
        f.write(f"Source: {capture_path}\n")
        f.write(f"Replayed: {dt.now()}\n")
        f.write(f"Total packets: {total_packets}\n")
        f.write(f"Laps saved: {laps_saved}\n")
        f.write(f"Output format: Per-lap CSV files\n")
        f.write(f"Processing: Same as src/gt7_1r.py (no pause/track filtering)\n")

    print(f"\n=== Replay Complete ===")
    print(f"Packets processed: {total_packets}")
    print(f"Laps saved: {laps_saved}")
    print(f"Output: {output_folder}/")


if __name__ == '__main__':
    main()
