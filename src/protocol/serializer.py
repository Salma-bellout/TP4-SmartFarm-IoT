import json
import struct
from datetime import datetime
from typing import Dict, Any, Tuple, Optional
import logging

logger = logging.getLogger(__name__)

class MessageSerializer:
    """Gère la sérialisation/désérialisation avec framing"""
    
    # Format: [longueur:4 octets][message JSON]
    HEADER_FORMAT = '!I'  # Unsigned int 4 bytes, network byte order
    HEADER_SIZE = struct.calcsize(HEADER_FORMAT)
    
    @staticmethod
    def encode(message: Dict[str, Any]) -> bytes:
        """Encode un message avec son en-tête de longueur"""
        json_str = json.dumps(message, default=str)
        data = json_str.encode('utf-8')
        header = struct.pack(MessageSerializer.HEADER_FORMAT, len(data))
        return header + data
    
    @staticmethod
    def decode(data: bytes) -> Tuple[Optional[Dict[str, Any]], bytes]:
        """Décode un message à partir d'un buffer"""
        if len(data) < MessageSerializer.HEADER_SIZE:
            return None, data  # Pas assez de données pour l'en-tête
        
        # Lire la longueur du message
        msg_len = struct.unpack(MessageSerializer.HEADER_FORMAT, 
                                data[:MessageSerializer.HEADER_SIZE])[0]
        
        total_len = MessageSerializer.HEADER_SIZE + msg_len
        if len(data) < total_len:
            return None, data  # Message incomplet
        
        # Extraire le message JSON
        msg_data = data[MessageSerializer.HEADER_SIZE:total_len]
        try:
            message = json.loads(msg_data.decode('utf-8'))
            return message, data[total_len:]  # Retourne le message et le reste
        except json.JSONDecodeError as e:
            logger.error(f"Erreur de décodage JSON: {e}")
            return None, data[total_len:]