"""Unit tests for equipment ledger generator."""

import csv
import tempfile
from pathlib import Path

import pytest

from src.adapters.equipment_ledger_generator import EquipmentLedgerGenerator


class TestEquipmentLedgerGenerator:
    """Test cases for EquipmentLedgerGenerator."""

    @pytest.fixture
    def generator(self):
        """Create a generator instance with fixed seed."""
        return EquipmentLedgerGenerator(seed=42)

    def test_generate_returns_correct_count(self, generator):
        """Test that generated devices count matches expected."""
        devices = generator.generate()
        assert len(devices) == 20

    def test_device_ids_are_unique(self, generator):
        """Test that all device IDs are unique."""
        devices = generator.generate()
        device_ids = [d["device_id"] for d in devices]
        assert len(device_ids) == len(set(device_ids))

    def test_device_type_distribution(self, generator):
        """Test that device type counts match configuration."""
        devices = generator.generate()
        type_counts = {}
        for device in devices:
            dtype = device["device_type"]
            type_counts[dtype] = type_counts.get(dtype, 0) + 1

        expected = {
            "CT": 3,
            "MRI": 2,
            "超声": 4,
            "DR": 3,
            "腔镜": 3,
            "麻醉机": 2,
            "监护仪": 3,
        }
        assert type_counts == expected

    def test_device_id_format(self, generator):
        """Test that device IDs follow correct format."""
        devices = generator.generate()
        for device in devices:
            dtype = device["device_type"]
            expected_prefix = f"{dtype}-"
            assert device["device_id"].startswith(expected_prefix)
            # Should be format like CT-001, MRI-002, etc.
            assert len(device["device_id"].split("-")) == 2

    def test_required_fields_present(self, generator):
        """Test that all required fields are present."""
        devices = generator.generate()
        required_fields = [
            "device_id",
            "device_type",
            "model",
            "department",
            "purchase_date",
            "design_life_years",
            "maintenance_cycle_days",
            "status",
        ]
        for device in devices:
            for field in required_fields:
                assert field in device

    def test_status_values_valid(self, generator):
        """Test that status values are valid."""
        devices = generator.generate()
        valid_statuses = {"running", "maintenance", "idle"}
        for device in devices:
            assert device["status"] in valid_statuses

    def test_design_life_in_range(self, generator):
        """Test that design life years is in reasonable range."""
        devices = generator.generate()
        for device in devices:
            assert 5 <= device["design_life_years"] <= 20

    def test_maintenance_cycle_valid(self, generator):
        """Test that maintenance cycle days is valid."""
        devices = generator.generate()
        valid_cycles = {90, 180, 365}
        for device in devices:
            assert device["maintenance_cycle_days"] in valid_cycles

    def test_purchase_date_in_range(self, generator):
        """Test that purchase dates are between 2018-2023."""
        devices = generator.generate()
        for device in devices:
            purchase_date = device["purchase_date"]
            year = int(purchase_date.split("-")[0])
            assert 2018 <= year <= 2023

    def test_generate_writes_csv(self, generator):
        """Test that CSV file is written correctly."""
        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "test_ledger.csv"
            devices = generator.generate(str(output_path))

            assert output_path.exists()

            with open(output_path, "r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                rows = list(reader)

            assert len(rows) == len(devices)
            assert rows[0]["device_id"] == devices[0]["device_id"]

    def test_validate_valid_data(self, generator):
        """Test validation passes for generated data."""
        devices = generator.generate()
        is_valid, errors = generator.validate(devices)
        assert is_valid, f"Validation errors: {errors}"

    def test_validate_detects_duplicate_ids(self, generator):
        """Test validation detects duplicate device IDs."""
        devices = generator.generate()
        # Create a duplicate
        devices.append(devices[0].copy())
        is_valid, errors = generator.validate(devices)
        assert not is_valid
        assert any("Duplicate" in e for e in errors)

    def test_reproducibility_with_same_seed(self):
        """Test that same seed produces same results."""
        gen1 = EquipmentLedgerGenerator(seed=123)
        gen2 = EquipmentLedgerGenerator(seed=123)

        devices1 = gen1.generate()
        devices2 = gen2.generate()

        assert len(devices1) == len(devices2)
        for d1, d2 in zip(devices1, devices2):
            assert d1["device_id"] == d2["device_id"]

    def test_different_seeds_different_results(self):
        """Test that different seeds produce different results."""
        gen1 = EquipmentLedgerGenerator(seed=100)
        gen2 = EquipmentLedgerGenerator(seed=200)

        devices1 = gen1.generate()
        devices2 = gen2.generate()

        ids1 = {d["device_id"] for d in devices1}
        ids2 = {d["device_id"] for d in devices2}
        # At least some devices should differ
        assert ids1 != ids2 or devices1 != devices2


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
