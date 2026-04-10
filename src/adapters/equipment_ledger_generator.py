"""Equipment ledger simulator data generator.

Generates simulated equipment ledger data for CT, MRI, Ultrasound, DR,
Laparoscopy, Anesthesia Machine, and Patient Monitor devices.
"""

import csv
import random
from datetime import date, timedelta
from pathlib import Path
from typing import Optional


class EquipmentLedgerGenerator:
    """Generator for equipment ledger simulation data."""

    DEVICE_CONFIGS = {
        "CT": {"count": 3, "models": ["GE Revolution Apex", "Siemens Somatom Force", "Philips Incisive"]},
        "MRI": {"count": 2, "models": ["Siemens MAGNETOM Vida", "GE SIGNA Premier"]},
        "超声": {"count": 4, "models": ["迈瑞 Resona 7", "GE Voluson E10", "Philips EPIQ 7", "西门子 ACUSON"]},
        "DR": {"count": 3, "models": ["迈瑞 DigiEye 780", "GE Definium 6560", "岛津 SONIALVISION"]},
        "腔镜": {"count": 3, "models": ["史托斯 STORZ 4K", "强生 ETHICON Harmonic", "奥林巴斯 OTV-S400"]},
        "麻醉机": {"count": 2, "models": ["迈瑞 Wato EX-65", "GE Carestation 750"]},
        "监护仪": {"count": 3, "models": ["迈瑞 BeneVision N17", "GE CARESCAPE B650", "飞利浦 IntelliVue X3"]},
    }

    DEPARTMENTS = ["放射科", "超声科", "手术室", "ICU", "急诊科", "心内科", "神经内科", "骨科"]
    STATUSES = ["running", "maintenance", "idle"]
    STATUS_WEIGHTS = [0.75, 0.15, 0.10]  # 75% running, 15% maintenance, 10% idle

    MAINTENANCE_CYCLE_OPTIONS = [90, 180, 365]
    DESIGN_LIFE_OPTIONS = list(range(8, 16))  # 8-15 years

    def __init__(self, seed: Optional[int] = None):
        """Initialize the generator with optional random seed for reproducibility."""
        if seed is not None:
            random.seed(seed)
        self._device_counter = {}

    def generate(self, output_path: Optional[str] = None) -> list[dict]:
        """Generate equipment ledger data.

        Args:
            output_path: Optional path to write CSV file. If None, returns data only.

        Returns:
            List of device records as dictionaries.
        """
        devices = []
        device_id_counters = {dtype: 0 for dtype in self.DEVICE_CONFIGS}

        for device_type, config in self.DEVICE_CONFIGS.items():
            for _ in range(config["count"]):
                device_id_counters[device_type] += 1
                device_id = f"{device_type}-{device_id_counters[device_type]:03d}"

                model = random.choice(config["models"])
                department = random.choice(self.DEPARTMENTS)
                status = random.choices(self.STATUSES, weights=self.STATUS_WEIGHTS)[0]

                # Random purchase date between 2018-2023
                days_offset = random.randint(0, 365 * 5 + 365)  # ~6 years range
                purchase_date = date(2018, 1, 1) + timedelta(days=days_offset)

                design_life_years = random.choice(self.DESIGN_LIFE_OPTIONS)
                maintenance_cycle_days = random.choice(self.MAINTENANCE_CYCLE_OPTIONS)

                device = {
                    "device_id": device_id,
                    "device_type": device_type,
                    "model": model,
                    "department": department,
                    "purchase_date": purchase_date.isoformat(),
                    "design_life_years": design_life_years,
                    "maintenance_cycle_days": maintenance_cycle_days,
                    "status": status,
                }
                devices.append(device)

        if output_path:
            self._write_csv(devices, output_path)

        return devices

    def _write_csv(self, devices: list[dict], output_path: str) -> None:
        """Write devices to CSV file."""
        output_file = Path(output_path)
        output_file.parent.mkdir(parents=True, exist_ok=True)

        fieldnames = [
            "device_id",
            "device_type",
            "model",
            "department",
            "purchase_date",
            "design_life_years",
            "maintenance_cycle_days",
            "status",
        ]

        with open(output_file, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(devices)

    def validate(self, devices: list[dict]) -> tuple[bool, list[str]]:
        """Validate generated device data.

        Returns:
            Tuple of (is_valid, list of error messages)
        """
        errors = []
        device_ids = set()

        for device in devices:
            # Check unique device ID
            if device["device_id"] in device_ids:
                errors.append(f"Duplicate device_id: {device['device_id']}")
            device_ids.add(device["device_id"])

            # Check device type is valid
            if device["device_type"] not in self.DEVICE_CONFIGS:
                errors.append(f"Invalid device_type: {device['device_type']}")

            # Check status is valid
            if device["status"] not in self.STATUSES:
                errors.append(f"Invalid status: {device['status']}")

            # Check design life is reasonable
            if not (5 <= device["design_life_years"] <= 20):
                errors.append(f"Unreasonable design_life_years: {device['design_life_years']}")

            # Check maintenance cycle is reasonable
            if device["maintenance_cycle_days"] not in self.MAINTENANCE_CYCLE_OPTIONS:
                errors.append(f"Invalid maintenance_cycle_days: {device['maintenance_cycle_days']}")

        # Check device type distribution
        type_counts = {}
        for device in devices:
            dtype = device["device_type"]
            type_counts[dtype] = type_counts.get(dtype, 0) + 1

        for dtype, expected in self.DEVICE_CONFIGS.items():
            if type_counts.get(dtype, 0) != expected["count"]:
                errors.append(
                    f"Device type {dtype} count mismatch: expected {expected['count']}, "
                    f"got {type_counts.get(dtype, 0)}"
                )

        return len(errors) == 0, errors


def main():
    """Generate equipment ledger CSV file."""
    import os

    project_root = Path(__file__).parent.parent.parent
    output_dir = project_root / "data" / "equipment_sample"
    output_path = output_dir / "equipment_ledger.csv"

    generator = EquipmentLedgerGenerator(seed=42)
    devices = generator.generate(str(output_path))

    is_valid, errors = generator.validate(devices)
    if not is_valid:
        print(f"Validation errors: {errors}")
        return

    print(f"Generated {len(devices)} devices")
    print(f"Output: {output_path}")

    # Print summary
    type_counts = {}
    for device in devices:
        dtype = device["device_type"]
        type_counts[dtype] = type_counts.get(dtype, 0) + 1

    print("\nDevice type distribution:")
    for dtype, count in sorted(type_counts.items()):
        print(f"  {dtype}: {count}")


if __name__ == "__main__":
    main()
