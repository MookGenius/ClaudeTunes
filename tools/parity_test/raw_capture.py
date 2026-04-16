#!/usr/bin/env python3
"""
GT7 Raw Telemetry Capture
Standalone script - records every UDP packet from GT7 with NO processing.

Saves decrypted packet bytes + timestamps to a binary file.
This file can then be replayed through different processing pipelines
(replay_src.py, replay_phase1.py) to compare their outputs.

Usage:
    python3 src/raw_capture.py <playstation-ip>

Output:
    captures/capture_YYYYMMDD_HHMMSS.gt7cap

Binary format:
    Header:  "GT7C" (4 bytes) + version uint32 (4 bytes) + session_start float64 (8 bytes)
    Per packet: timestamp float64 (8 bytes) + lap_number int16 (2 bytes) + data_length uint32 (4 bytes) + decrypted_data (N bytes)
"""

import socket
import sys
import struct
import os
import signal
from datetime import datetime as dt
from Crypto.Cipher import Salsa20

# GT7 network ports
SendPort = 33739
ReceivePort = 33740

# Capture file format
MAGIC = b'GT7C'
VERSION = 1


def salsa20_dec(dat):
    """Decrypt GT7 Packet A using Salsa20 cipher"""
    KEY = b'Simulator Interface Packet GT7 ver 0.0'

    oiv = dat[0x40:0x44]
    iv1 = int.from_bytes(oiv, byteorder='little')
    iv2 = iv1 ^ 0xDEADBEAF

    IV = bytearray()
    IV.extend(iv2.to_bytes(4, 'little'))
    IV.extend(iv1.to_bytes(4, 'little'))

    cipher = Salsa20.new(key=KEY[0:32], nonce=bytes(IV[:8]))
    ddata = cipher.decrypt(dat)

    magic = int.from_bytes(ddata[0:4], byteorder='little')
    if magic != 0x47375330:
        return bytearray(b'')
    return ddata


def send_hb(s, ip):
    """Send heartbeat to GT7 requesting Packet A data"""
    s.sendto('A'.encode('utf-8'), (ip, SendPort))


def main():
    if len(sys.argv) != 2:
        print("GT7 Raw Telemetry Capture")
        print("Records every packet from GT7 with NO processing.")
        print("")
        print("Usage: python3 src/raw_capture.py <playstation-ip>")
        print("")
        print("Example: python3 src/raw_capture.py 192.168.1.100")
        print("")
        print("Press Ctrl+C to stop recording.")
        sys.exit(1)

    ip = sys.argv[1]

    # Create captures directory
    os.makedirs("captures", exist_ok=True)

    # Session info
    session_start = dt.now()
    session_start_ts = session_start.timestamp()
    capture_file = f"captures/capture_{session_start.strftime('%Y%m%d_%H%M%S')}.gt7cap"

    # Open capture file and write header
    cap_fd = open(capture_file, 'wb')
    cap_fd.write(MAGIC)                                          # 4 bytes: magic
    cap_fd.write(struct.pack('<I', VERSION))                     # 4 bytes: version
    cap_fd.write(struct.pack('<d', session_start_ts))            # 8 bytes: session start timestamp

    # Stats
    packet_count = 0
    lap_count = 0
    prev_lap = -1

    # Ctrl+C handler
    def shutdown(signum, frame):
        nonlocal packet_count, lap_count
        cap_fd.flush()
        cap_fd.close()

        file_size = os.path.getsize(capture_file)
        print(f"\n")
        print(f"=== Capture Complete ===")
        print(f"File:     {capture_file}")
        print(f"Size:     {file_size / 1024:.1f} KB")
        print(f"Packets:  {packet_count}")
        print(f"Laps:     {lap_count}")
        print(f"Duration: {dt.now() - session_start}")
        print(f"")
        print(f"To replay through src/ version:")
        print(f"  python3 src/replay_src.py {capture_file}")
        print(f"")
        print(f"To replay through src-phase1/ version:")
        print(f"  python3 src/replay_phase1.py {capture_file}")
        sys.exit(0)

    signal.signal(signal.SIGINT, shutdown)

    # UDP socket
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.bind(('0.0.0.0', ReceivePort))
    s.settimeout(10)

    print(f"GT7 Raw Telemetry Capture")
    print(f"Connecting to GT7 at {ip}...")
    print(f"Saving to: {capture_file}")
    print(f"Press Ctrl+C to stop.\n")

    send_hb(s, ip)
    pktid = 0
    pknt = 0

    while True:
        try:
            data, address = s.recvfrom(4096)
            pknt += 1
            ddata = salsa20_dec(data)

            if len(ddata) > 0 and struct.unpack('i', ddata[0x70:0x74])[0] > pktid:
                pktid = struct.unpack('i', ddata[0x70:0x74])[0]
                curlap = struct.unpack('h', ddata[0x74:0x76])[0]

                # Track lap changes
                if curlap > 0 and curlap != prev_lap and prev_lap != -1:
                    lap_count += 1
                if curlap > 0:
                    prev_lap = curlap

                # Write packet to capture file
                now_ts = dt.now().timestamp()
                packet_bytes = bytes(ddata)
                cap_fd.write(struct.pack('<d', now_ts))              # 8 bytes: timestamp
                cap_fd.write(struct.pack('<h', curlap))              # 2 bytes: lap number
                cap_fd.write(struct.pack('<I', len(packet_bytes)))   # 4 bytes: data length
                cap_fd.write(packet_bytes)                           # N bytes: decrypted data

                packet_count += 1

                # Show progress (overwrite same line)
                speed_mps = struct.unpack('f', ddata[0x4C:0x50])[0]
                speed_kph = 3.6 * speed_mps
                car_code = struct.unpack('i', ddata[0x124:0x128])[0]
                print(f"\rPackets: {packet_count:6d} | Lap: {curlap:3d} | Speed: {speed_kph:6.1f} kph | Car: {car_code}", end='', flush=True)

            if pknt > 100:
                send_hb(s, ip)
                pknt = 0

        except socket.timeout:
            send_hb(s, ip)
            pknt = 0

        except Exception as e:
            print(f"\nError: {e}")
            send_hb(s, ip)
            pknt = 0


if __name__ == '__main__':
    main()
