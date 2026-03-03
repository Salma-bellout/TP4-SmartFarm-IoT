import socket
import threading
import logging
import json
from datetime import datetime
from pathlib import Path
import time

from ..protocol.serializer import MessageSerializer
from ..validation.contract import MessageContract, ValidationResponse
from ..models.measurement import SensorMeasurement
from .metrics import ServerMetrics

# Configuration du logging simplifiée
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class TCPServer:
    def __init__(self, host='localhost', port=9999, data_dir='data'):
        self.host = host
        self.port = port
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(exist_ok=True)
        self.metrics = ServerMetrics()
        self.running = False
        self.socket = None
        
        # Fichier pour stocker les données acceptées
        self.accepted_file = self.data_dir / 'accepted_measurements.jsonl'
        
    def start(self):
        """Démarre le serveur"""
        self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.socket.bind((self.host, self.port))
        self.socket.listen(5)
        self.socket.settimeout(1.0)  # Timeout pour permettre l'arrêt propre
        
        self.running = True
        logger.info(f"Serveur démarré sur {self.host}:{self.port}")
        
        try:
            while self.running:
                try:
                    client_socket, address = self.socket.accept()
                    logger.info(f"Connexion acceptée de {address}")
                    
                    # Gérer le client dans un thread séparé
                    thread = threading.Thread(
                        target=self.handle_client,
                        args=(client_socket, address)
                    )
                    thread.daemon = True
                    thread.start()
                    
                except socket.timeout:
                    continue
                except Exception as e:
                    if self.running:
                        logger.error(f"Erreur lors de l'acceptation: {e}")
                        
        finally:
            self.shutdown()
    
    def handle_client(self, client_socket: socket.socket, address: tuple):
        """Gère une connexion client"""
        client_socket.settimeout(10.0)  # Timeout de 10 secondes
        buffer = b''
        
        try:
            while self.running:
                try:
                    data = client_socket.recv(4096)
                    if not data:
                        break  # Client déconnecté
                    
                    buffer += data
                    
                    # Traiter tous les messages complets dans le buffer
                    while True:
                        message, buffer = MessageSerializer.decode(buffer)
                        if message is None:
                            break  # Pas de message complet
                        
                        # Traiter le message
                        self.process_message(message, client_socket, address)
                        
                except socket.timeout:
                    continue
                except Exception as e:
                    logger.error(f"Erreur lors de la réception: {e}")
                    break
                    
        finally:
            client_socket.close()
            logger.info(f"Connexion fermée avec {address}")
    
    def process_message(self, message: dict, client_socket: socket.socket, address: tuple):
        """Traite un message reçu"""
        start_time = time.time()
        self.metrics.total_messages += 1
        
        # Extraire ou générer request_id
        request_id = message.get('request_id', f"gen-{datetime.now().timestamp()}")
        
        # Log avec request_id dans le message
        logger.info(f"Message reçu de {address} avec request_id={request_id}")
        
        # Valider le message
        validation = MessageContract.validate(message, request_id)
        
        response = {
            'request_id': request_id,
            'timestamp': datetime.now().isoformat()
        }
        
        if validation.accepted:
            # Normaliser et sauvegarder
            normalized = MessageContract.normalize(message)
            measurement = SensorMeasurement.from_dict(normalized, request_id)
            
            # Sauvegarder
            self.save_measurement(measurement)
            
            self.metrics.accepted_messages += 1
            response['status'] = 'accepted'
            response['warnings'] = validation.warnings
            
            logger.info(f"Message accepté - request_id={request_id}")
            
        else:
            self.metrics.rejected_messages += 1
            for error in validation.errors:
                self.metrics.add_rejection(error)
            
            response['status'] = 'rejected'
            response['errors'] = validation.errors
            
            logger.warning(f"Message rejeté: {validation.errors} - request_id={request_id}")
        
        # Mesurer le temps de traitement
        processing_time = time.time() - start_time
        self.metrics.add_processing_time(processing_time)
        
        # Envoyer la réponse
        try:
            response_data = MessageSerializer.encode(response)
            client_socket.send(response_data)
        except Exception as e:
            logger.error(f"Erreur lors de l'envoi de la réponse: {e}")
    
    def save_measurement(self, measurement: SensorMeasurement):
        """Sauvegarde une mesure acceptée"""
        with open(self.accepted_file, 'a') as f:
            # Convertir en dictionnaire JSON-serializable
            data = {
                'request_id': measurement.request_id,
                'sensor_id': measurement.sensor_id,
                'site_id': measurement.site_id,
                'timestamp': measurement.timestamp.isoformat(),
                'temperature': measurement.temperature,
                'humidity': measurement.humidity,
                'pm25': measurement.pm25,
                'pm10': measurement.pm10,
                'ozone': measurement.ozone,
                'no2': measurement.no2,
                'irrigation_status': measurement.irrigation_status,
                'battery_level': measurement.battery_level
            }
            f.write(json.dumps(data) + '\n')
    
    def shutdown(self):
        """Arrête proprement le serveur"""
        self.running = False
        if self.socket:
            self.socket.close()
        
        # Sauvegarder les métriques
        metrics_file = Path('logs') / f'server_metrics_{datetime.now().strftime("%Y%m%d_%H%M%S")}.json'
        metrics_file.parent.mkdir(exist_ok=True)
        self.metrics.save(metrics_file)
        
        logger.info("Serveur arrêté")
        print(f"\nMétriques sauvegardées dans {metrics_file}")