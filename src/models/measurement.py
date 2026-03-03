from dataclasses import dataclass
from datetime import datetime
from typing import Optional, Dict, Any
import uuid

@dataclass
class SensorMeasurement:
    """Modèle représentant une mesure de capteur"""
    request_id: str
    sensor_id: str
    site_id: str
    timestamp: datetime
    temperature: Optional[float] = None
    humidity: Optional[float] = None
    pm25: Optional[float] = None
    pm10: Optional[float] = None
    ozone: Optional[float] = None
    no2: Optional[float] = None
    irrigation_status: Optional[str] = None
    battery_level: Optional[float] = None
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any], request_id: str = None):
        """Crée une instance à partir d'un dictionnaire"""
        if request_id is None:
            request_id = str(uuid.uuid4())
            
        # Gestion robuste du timestamp
        timestamp = data.get('timestamp')
        if isinstance(timestamp, str):
            # Essayer différents formats de date
            for fmt in ['%Y-%m-%d %H:%M:%S', '%Y/%m/%d %H:%M:%S', 
                        '%d-%m-%Y %H:%M', '%Y-%m-%dT%H:%M:%S']:
                try:
                    timestamp = datetime.strptime(timestamp, fmt)
                    break
                except ValueError:
                    continue
            else:
                timestamp = datetime.now()  # Fallback
        elif isinstance(timestamp, (int, float)):
            timestamp = datetime.fromtimestamp(timestamp)
        else:
            timestamp = datetime.now()
        
        return cls(
            request_id=request_id,
            sensor_id=data.get('sensor_id'),
            site_id=data.get('site_id') or data.get('zone'),
            timestamp=timestamp,
            temperature=data.get('temperature'),
            humidity=data.get('humidity'),
            pm25=data.get('pm25'),
            pm10=data.get('pm10'),
            ozone=data.get('ozone'),
            no2=data.get('no2'),
            irrigation_status=data.get('irrigation_status') or data.get('irrigation'),
            battery_level=data.get('battery_level')
        )