"""
Transport & Logistics Cost Calculation Service.
SSOT Reference: 03_DECISION_ENGINE_SSOT.md
"""
from typing import Tuple, Optional
from app.config.constants import TRANSPORT_RATE_PER_QUINTAL_PER_KM


class TransportService:
    @staticmethod
    def resolve_transport_rate(custom_rate: Optional[float] = None) -> Tuple[float, str]:
        """Return effective rate in INR/quintal/km and provenance ('USER_ENTERED' vs 'DEFAULT_ASSUMPTION')."""
        if custom_rate is not None and custom_rate > 0:
            return (round(float(custom_rate), 2), "USER_ENTERED")
        return (TRANSPORT_RATE_PER_QUINTAL_PER_KM, "DEFAULT_ASSUMPTION")

    @staticmethod
    def calculate_transport(
        distance_km: float,
        quantity_quintals: float,
        custom_rate: Optional[float] = None,
    ) -> Tuple[float, float]:
        """
        Calculate transport cost per quintal and total transport cost for the farmer's batch.
        Formula:
          transportCostPerQuintal = distanceKm * ratePerQuintalPerKm
          totalTransportCost = transportCostPerQuintal * quantityQuintals
        Returns: (transport_cost_per_quintal, total_transport_cost)
        """
        rate, _ = TransportService.resolve_transport_rate(custom_rate)
        transport_cost_per_quintal = round(distance_km * rate, 2)
        total_transport_cost = round(transport_cost_per_quintal * quantity_quintals, 2)
        return (transport_cost_per_quintal, total_transport_cost)

    @staticmethod
    def calculate_explicit_costs(
        distance_km: float,
        quantity_quintals: float,
        custom_rate: Optional[float] = None,
        other_cost_per_quintal: Optional[float] = None,
    ) -> Tuple[float, float, float, float]:
        """
        Compute transport + explicit handling/mandi costs.
        Returns: (transport_per_q, total_transport, total_other_cost, total_cost)
        """
        transport_per_q, total_transport = TransportService.calculate_transport(
            distance_km=distance_km,
            quantity_quintals=quantity_quintals,
            custom_rate=custom_rate,
        )
        other_q = round(float(other_cost_per_quintal), 2) if (other_cost_per_quintal is not None and other_cost_per_quintal >= 0) else 0.0
        total_other = round(other_q * quantity_quintals, 2)
        total_cost = round(total_transport + total_other, 2)
        return (transport_per_q, total_transport, total_other, total_cost)
