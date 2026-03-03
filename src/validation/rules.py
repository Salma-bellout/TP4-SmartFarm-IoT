from typing import Dict, Any, List, Tuple
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

class ValidationRules:
    """Règles de validation supplémentaires"""
    
    @staticmethod
    def check_sensor_id(sensor_id: str) -> Tuple[bool, str]:
        """Vérifie le format du sensor_id"""
        if not sensor_id or not isinstance(sensor_id, str):
            return False, "sensor_id invalide"
        if len(sensor_id) < 3:
            return False, "sensor_id trop court"
        return True, ""
    
    @staticmethod
    def check_site_id(site_id: str) -> Tuple[bool, str]:
        """Vérifie le format du site_id"""
        valid_sites = ['zone-A', 'zone-B', 'zone-C', 'serre-1', 'serre-2']
        if site_id not in valid_sites:
            return False, f"site_id doit être parmi {valid_sites}"
        return True, ""
    
    @staticmethod
    def check_timestamp_consistency(timestamp: datetime, max_drift_hours: int = 24) -> Tuple[bool, str]:
        """Vérifie que le timestamp n'est pas trop loin dans le passé/futur"""
        now = datetime.now()
        diff = abs((now - timestamp).total_seconds() / 3600)
        if diff > max_drift_hours:
            return False, f"timestamp trop éloigné ({diff:.1f} heures)"
        return True, ""