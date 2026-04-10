"""Clinical impact scoring for equipment.

Calculates the clinical impact score of equipment failure based on
device type and associated department workload (surgery volume and bed count).
"""

from typing import Optional


# Default device impact factors by equipment type
DEFAULT_DEVICE_IMPACT_FACTORS = {
    "麻醉机": 1.0,
    "MRI": 0.9,
    "CT": 0.8,
    "腔镜": 0.7,
    "超声": 0.5,
    "DR": 0.4,
    "监护仪": 0.3,
    # Aliases for common variations
    "磁共振": 0.9,
    "超声诊断仪": 0.5,
    "数字X光机": 0.4,
    "内镜": 0.7,
    "呼吸机": 0.9,  # similar criticality to anesthesia
}


class ClinicalImpactScorer:
    """Calculate clinical impact score for equipment.

    The clinical impact score reflects how critical a device is to hospital
    operations based on:
    - Device impact factor: inherent criticality of the device type
    - Department monthly surgery volume: how many surgeries depend on this device
    - Department bed count: scale of the department

    Score range: 0-1 (higher = more critical)
    """

    def __init__(
        self,
        device_impact_factors: Optional[dict[str, float]] = None,
        surgery_weight: float = 100.0,
        beds_weight: float = 50.0,
    ):
        """Initialize the ClinicalImpactScorer.

        Args:
            device_impact_factors: Override default device impact factors.
                                  Keys are device types, values are impact coefficients (0-1).
                                  If None, uses DEFAULT_DEVICE_IMPACT_FACTORS.
            surgery_weight: Normalization denominator for monthly surgery count. Default 100.
            beds_weight: Normalization denominator for bed count. Default 50.
        """
        base = DEFAULT_DEVICE_IMPACT_FACTORS.copy()
        if device_impact_factors is not None:
            base.update(device_impact_factors)
        self.device_impact_factors = base
        self.surgery_weight = surgery_weight
        self.beds_weight = beds_weight

    def get_default_factor(self, device_type: str) -> float:
        """Get the default impact factor for a device type.

        Args:
            device_type: The type of medical equipment.

        Returns:
            Impact factor (0-1). Returns 0.5 if device type is unknown.
        """
        return self.device_impact_factors.get(device_type, 0.5)

    def score(
        self,
        device_id: str,
        device_type: str,
        dept_monthly_surgery: int,
        dept_beds: int,
    ) -> float:
        """Calculate clinical impact score for a device.

        Args:
            device_id: Equipment identifier.
            device_type: Type of equipment (e.g., 'CT', 'MRI', '麻醉机').
            dept_monthly_surgery: Department's average monthly surgery volume.
            dept_beds: Number of beds in the department.

        Returns:
            Clinical impact score between 0 and 1.
        """
        device_factor = self.get_default_factor(device_type)

        # Normalize surgery and beds to 0-1 range
        surgery_ratio = min(dept_monthly_surgery / self.surgery_weight, 1.0)
        beds_ratio = min(dept_beds / self.beds_weight, 1.0)

        # Impact = device_factor * surgery_ratio * beds_ratio
        impact = device_factor * surgery_ratio * beds_ratio

        return round(impact, 4)

    def get_impact_breakdown(
        self,
        device_id: str,
        device_type: str,
        dept_monthly_surgery: int,
        dept_beds: int,
    ) -> dict:
        """Calculate detailed impact breakdown for transparency.

        Args:
            device_id: Equipment identifier.
            device_type: Type of equipment.
            dept_monthly_surgery: Department's average monthly surgery volume.
            dept_beds: Number of beds in the department.

        Returns:
            Dictionary with impact score and its components.
        """
        device_factor = self.get_default_factor(device_type)
        surgery_ratio = min(dept_monthly_surgery / self.surgery_weight, 1.0)
        beds_ratio = min(dept_beds / self.beds_weight, 1.0)
        impact = device_factor * surgery_ratio * beds_ratio

        return {
            "device_id": device_id,
            "device_type": device_type,
            "device_factor": device_factor,
            "dept_monthly_surgery": dept_monthly_surgery,
            "dept_beds": dept_beds,
            "surgery_ratio": round(surgery_ratio, 4),
            "beds_ratio": round(beds_ratio, 4),
            "impact_score": round(impact, 4),
        }

    def score_from_dict(self, device_info: dict) -> float:
        """Convenience method to compute score from a device info dict.

        Args:
            device_info: Dictionary containing device_id, device_type,
                        dept_monthly_surgery, dept_beds.

        Returns:
            Clinical impact score between 0 and 1.
        """
        return self.score(
            device_info["device_id"],
            device_info["device_type"],
            device_info["dept_monthly_surgery"],
            device_info["dept_beds"],
        )
