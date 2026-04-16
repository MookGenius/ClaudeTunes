#!/usr/bin/env python3
"""
JSON Writers for Domain Data
Phase 1: Domain JSON Architecture

Provides atomic, crash-safe JSON writing for domain files.
Supports both full writes and incremental updates.
"""

import json
import os
import tempfile
from typing import Dict, Any
from pathlib import Path


class DomainJSONWriter:
    """Atomic JSON file writer with crash safety"""

    def __init__(self, session_folder: str):
        """
        Initialize writer for a session folder

        Args:
            session_folder: Path to session directory (e.g., /sessions/20251230_173045/)
        """
        self.session_folder = Path(session_folder)
        self.session_folder.mkdir(parents=True, exist_ok=True)

    def write_atomic(self, data: Dict[str, Any], filename: str) -> None:
        """
        Write JSON file atomically (crash-safe)

        Strategy:
        1. Write to temp file in same directory
        2. Rename temp → final (atomic operation on most filesystems)

        Args:
            data: Dictionary to write as JSON
            filename: JSON filename (e.g., 'metadata.json')
        """
        filepath = self.session_folder / filename

        # Write to temp file in same directory (for atomic rename)
        fd, temp_path = tempfile.mkstemp(
            dir=self.session_folder,
            prefix=f'.{filename}.',
            suffix='.tmp'
        )

        try:
            # Write JSON to temp file
            with os.fdopen(fd, 'w') as f:
                json.dump(data, f, indent=2)

            # Atomic rename (replaces existing file if present)
            os.replace(temp_path, filepath)

        except Exception as e:
            # Clean up temp file on error
            try:
                os.unlink(temp_path)
            except:
                pass
            raise e

    def read_or_init(self, filename: str, default: Dict[str, Any]) -> Dict[str, Any]:
        """
        Read existing JSON file or return default if doesn't exist

        Args:
            filename: JSON filename
            default: Default data structure if file doesn't exist

        Returns:
            Existing data or default
        """
        filepath = self.session_folder / filename

        if filepath.exists():
            try:
                with open(filepath, 'r') as f:
                    return json.load(f)
            except (json.JSONDecodeError, IOError):
                # File corrupted or unreadable, return default
                return default
        else:
            return default

    def update_incremental(self, new_data: Dict[str, Any], filename: str) -> None:
        """
        Update JSON file incrementally (merge new data with existing)

        Use this for buffered updates where you want to:
        - Append to arrays
        - Update statistics
        - Preserve existing fields

        Args:
            new_data: New data to merge
            filename: JSON filename
        """
        # Read existing data
        existing = self.read_or_init(filename, {})

        # Merge new data (new_data takes precedence)
        merged = self._deep_merge(existing, new_data)

        # Write atomically
        self.write_atomic(merged, filename)

    def _deep_merge(self, base: Dict, updates: Dict) -> Dict:
        """
        Deep merge two dictionaries

        Strategy:
        - If both values are dicts, recurse
        - Otherwise, update value takes precedence

        Args:
            base: Base dictionary
            updates: Updates to apply

        Returns:
            Merged dictionary
        """
        result = base.copy()

        for key, value in updates.items():
            if key in result and isinstance(result[key], dict) and isinstance(value, dict):
                # Both are dicts, merge recursively
                result[key] = self._deep_merge(result[key], value)
            else:
                # Overwrite with new value
                result[key] = value

        return result

    def write_all_domains(self, domain_data: Dict[str, Dict[str, Any]]) -> None:
        """
        Write all 6 domain JSONs atomically

        Args:
            domain_data: Dictionary mapping filename → data
                {
                    'metadata.json': {...},
                    'suspension.json': {...},
                    'tires.json': {...},
                    'aero.json': {...},
                    'drivetrain.json': {...},
                    'balance.json': {...}
                }
        """
        for filename, data in domain_data.items():
            self.write_atomic(data, filename)

    def get_session_path(self) -> Path:
        """Get full path to session folder"""
        return self.session_folder


class BufferedDomainWriter:
    """
    Buffered writer that accumulates packets and writes every N packets

    Counts whole packets (not individual domain updates) so that
    buffer_size=10 means 10 packets at 60Hz = write at ~6Hz.
    Each domain's extractor maintains its own StatBuffer history —
    we just write the latest extractor output on flush.
    """

    def __init__(self, session_folder: str, buffer_size: int = 10):
        """
        Initialize buffered writer

        Args:
            session_folder: Path to session directory
            buffer_size: Number of packets to buffer before writing (default: 10)
                         At 60Hz receive, buffer_size=10 gives ~6Hz disk writes
        """
        self.writer = DomainJSONWriter(session_folder)
        self.buffer_size = buffer_size
        self.packet_count = 0

        # Latest domain data from extractors (written on flush)
        self.domain_data = {
            'metadata': None,
            'suspension': None,
            'tires': None,
            'aero': None,
            'drivetrain': None,
            'balance': None
        }

    def update_packet(self, metadata, suspension, tires, aero, drivetrain, balance) -> None:
        """
        Store all 6 domain outputs from a single packet

        Called once per packet (not once per domain). This ensures the
        packet counter increments correctly — one tick per UDP packet.

        Args:
            metadata: Output from MetadataExtractor.extract()
            suspension: Output from SuspensionExtractor.extract()
            tires: Output from TireExtractor.extract()
            aero: Output from AeroExtractor.extract()
            drivetrain: Output from DrivetrainExtractor.extract()
            balance: Output from BalanceExtractor.extract()
        """
        self.domain_data['metadata'] = metadata
        self.domain_data['suspension'] = suspension
        self.domain_data['tires'] = tires
        self.domain_data['aero'] = aero
        self.domain_data['drivetrain'] = drivetrain
        self.domain_data['balance'] = balance
        self.packet_count += 1

    def should_flush(self) -> bool:
        """Check if enough packets have accumulated to write to disk"""
        return self.packet_count >= self.buffer_size

    def flush(self) -> None:
        """
        Write all domain data to JSON files and reset packet counter

        Each extractor's StatBuffer retains its rolling history across
        flushes — we only reset the packet counter here, not the data.
        """
        if all(v is not None for v in self.domain_data.values()):
            domain_files = {
                'metadata.json': self.domain_data['metadata'],
                'suspension.json': self.domain_data['suspension'],
                'tires.json': self.domain_data['tires'],
                'aero.json': self.domain_data['aero'],
                'drivetrain.json': self.domain_data['drivetrain'],
                'balance.json': self.domain_data['balance']
            }

            self.writer.write_all_domains(domain_files)

        # Reset packet counter (extractors keep their StatBuffer history)
        self.packet_count = 0

    def force_write(self) -> None:
        """
        Force write current state (e.g., on session end)
        """
        self.flush()
