from dataclasses import dataclass
from typing import List, Optional, Dict, Any
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

@dataclass
class ValidationResponse:
    """Réponse de validation"""
    accepted: bool
    request_id: str
    errors: List[str] = None
    warnings: List[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'accepted': self.accepted,
            'request_id': self.request_id,
            'errors': self.errors or [],
            'warnings': self.warnings or [],
            'timestamp': datetime.now().isoformat()
        }

class MessageContract:
    """Définit le contrat de validation des messages"""
    
    REQUIRED_FIELDS = ['sensor_id', 'timestamp']
    
    # Valeurs normalisées pour l'irrigation
    IRRIGATION_MAPPING = {
        'ON': 'ON', 'on': 'ON', 'TRUE': 'ON', 'true': 'ON', '1': 'ON', 'OUI': 'ON',
        'OFF': 'OFF', 'off': 'OFF', 'FALSE': 'OFF', 'false': 'OFF', '0': 'OFF', 'NON': 'OFF'
    }
    
    @classmethod
    def validate(cls, message: Dict[str, Any], request_id: str) -> ValidationResponse:
        """Valide un message selon le contrat"""
        errors = []
        warnings = []
        
        # 1. Vérification des champs obligatoires
        for field in cls.REQUIRED_FIELDS:
            if field not in message or message[field] is None or message[field] == '':
                errors.append(f"Champ obligatoire manquant: {field}")
        
        if errors:
            return ValidationResponse(accepted=False, request_id=request_id, errors=errors)
        
        # 2. Validation des types et valeurs
        # Température
        if 'temperature' in message and message['temperature'] is not None:
            try:
                temp = float(message['temperature'])
                if temp < -50 or temp > 100:
                    errors.append(f"Température hors bornes: {temp}")
            except (ValueError, TypeError):
                errors.append("Température non convertible en nombre")
        
        # Humidité
        if 'humidity' in message and message['humidity'] is not None:
            try:
                hum = float(message['humidity'])
                if hum < 0 or hum > 100:
                    errors.append(f"Humidité hors bornes: {hum}")
            except (ValueError, TypeError):
                errors.append("Humidité non convertible en nombre")
        
        # Timestamp
        if 'timestamp' in message:
            try:
                # Test si c'est une date valide
                if isinstance(message['timestamp'], str):
                    datetime.fromisoformat(message['timestamp'].replace('Z', '+00:00'))
                elif isinstance(message['timestamp'], (int, float)):
                    datetime.fromtimestamp(message['timestamp'])
            except (ValueError, TypeError, OSError):
                errors.append("Format de timestamp invalide")
        
        # Irrigation
        if 'irrigation_status' in message and message['irrigation_status'] is not None:
            val = str(message['irrigation_status']).strip().upper()
            if val not in cls.IRRIGATION_MAPPING.values():
                if val in cls.IRRIGATION_MAPPING:
                    # Valeur normalisable
                    warnings.append(f"Valeur irrigation normalisée: {val} -> {cls.IRRIGATION_MAPPING[val]}")
                else:
                    errors.append(f"Valeur irrigation invalide: {message['irrigation_status']}")
        
        # Batterie
        if 'battery_level' in message and message['battery_level'] is not None:
            try:
                batt = float(message['battery_level'])
                if batt < 0 or batt > 100:
                    warnings.append(f"Niveau batterie inhabituel: {batt}%")
            except (ValueError, TypeError):
                errors.append("Niveau batterie non convertible en nombre")
        
        return ValidationResponse(
            accepted=len(errors) == 0,
            request_id=request_id,
            errors=errors,
            warnings=warnings
        )
    
    @classmethod
    def normalize(cls, message: Dict[str, Any]) -> Dict[str, Any]:
        """Normalise les valeurs du message"""
        normalized = message.copy()
        
        # Normaliser irrigation
        if 'irrigation_status' in normalized and normalized['irrigation_status'] is not None:
            val = str(normalized['irrigation_status']).strip()
            if val in cls.IRRIGATION_MAPPING:
                normalized['irrigation_status'] = cls.IRRIGATION_MAPPING[val]
        
        return normalized