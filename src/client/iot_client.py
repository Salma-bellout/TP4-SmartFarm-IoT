import socket
import json
import time
import logging
import random
from datetime import datetime
from typing import Dict, Any, Optional
import uuid

from ..protocol.serializer import MessageSerializer

logger = logging.getLogger(__name__)

class IoTClient:
    def __init__(self, host='localhost', port=9999, client_id=None):
        self.host = host
        self.port = port
        self.client_id = client_id or f"client-{uuid.uuid4().hex[:8]}"
        self.socket = None
        self.max_retries = 3
        self.retry_delay = 1  # seconde
        
    def connect(self) -> bool:
        """Établit la connexion au serveur"""
        try:
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.socket.settimeout(5)  # Timeout de connexion
            self.socket.connect((self.host, self.port))
            logger.info(f"Client {self.client_id} connecté à {self.host}:{self.port}")
            return True
        except Exception as e:
            logger.error(f"Erreur de connexion: {e}")
            return False
    
    def disconnect(self):
        """Ferme la connexion"""
        if self.socket:
            self.socket.close()
            self.socket = None
    
    def send_measurement(self, measurement: Dict[str, Any], request_id: str = None) -> Optional[Dict]:
        """
        Envoie une mesure avec retries et idempotence
        Retourne la réponse du serveur ou None si échec
        """
        if not request_id:
            request_id = str(uuid.uuid4())
        
        # Ajouter les métadonnées
        measurement['request_id'] = request_id
        measurement['client_id'] = self.client_id
        if 'timestamp' not in measurement:
            measurement['timestamp'] = datetime.now().isoformat()
        
        # Encoder le message
        data = MessageSerializer.encode(measurement)
        
        for attempt in range(self.max_retries):
            try:
                if not self.socket:
                    if not self.connect():
                        time.sleep(self.retry_delay)
                        continue
                
                # Envoyer
                self.socket.send(data)
                
                # Recevoir la réponse
                response_data = self.socket.recv(4096)
                
                # Décoder la réponse
                response, _ = MessageSerializer.decode(response_data)
                
                if response:
                    logger.info(f"Mesure {request_id} envoyée avec succès (tentative {attempt+1})")
                    return response
                
            except socket.timeout:
                logger.warning(f"Timeout (tentative {attempt+1}/{self.max_retries})")
            except Exception as e:
                logger.error(f"Erreur (tentative {attempt+1}/{self.max_retries}): {e}")
                self.disconnect()  # Forcer reconnexion
            
            if attempt < self.max_retries - 1:
                time.sleep(self.retry_delay * (attempt + 1))  # Backoff exponentiel
        
        logger.error(f"Échec après {self.max_retries} tentatives pour {request_id}")
        return None
    
    def simulate_sensor_data(self) -> Dict[str, Any]:
        """Génère des données de capteur simulées (incluant des erreurs pour tester)"""
        # 10% de chance de générer des données invalides
        if random.random() < 0.1:
            return self.generate_invalid_data()
        
        return {
            'sensor_id': f"sensor-{random.randint(1,5)}",
            'site_id': f"zone-{random.choice(['A', 'B', 'C'])}",
            'timestamp': datetime.now().isoformat(),
            'temperature': round(random.uniform(10, 35), 1),
            'humidity': round(random.uniform(30, 90), 1),
            'pm25': round(random.uniform(0, 50), 1),
            'pm10': round(random.uniform(0, 100), 1),
            'ozone': round(random.uniform(0, 0.1), 3),
            'no2': round(random.uniform(0, 0.05), 3),
            'irrigation_status': random.choice(['ON', 'OFF']),
            'battery_level': round(random.uniform(20, 100), 1)
        }
    
    def generate_invalid_data(self) -> Dict[str, Any]:
        """Génère des données invalides pour tester la validation"""
        error_type = random.choice(['missing_field', 'out_of_range', 'invalid_format'])
        
        data = self.simulate_sensor_data()
        
        if error_type == 'missing_field':
            del data[random.choice(['sensor_id', 'timestamp'])]
        elif error_type == 'out_of_range':
            data['humidity'] = random.choice([-10, 150])
        elif error_type == 'invalid_format':
            data['timestamp'] = "date-invalide"
        
        return data