import struct
from typing import Optional, Tuple
import logging

logger = logging.getLogger(__name__)

class FrameHandler:
    """Gestionnaire de trames réseau"""
    
    HEADER_FORMAT = '!I'  # 4 bytes unsigned int
    HEADER_SIZE = struct.calcsize(HEADER_FORMAT)
    
    def __init__(self):
        self.buffer = b''
        self.messages_received = 0
        self.bytes_received = 0
    
    def add_data(self, data: bytes):
        """Ajoute des données au buffer"""
        self.buffer += data
        self.bytes_received += len(data)
    
    def get_next_message(self) -> Optional[bytes]:
        """Extrait le prochain message complet du buffer"""
        if len(self.buffer) < self.HEADER_SIZE:
            return None
        
        # Lire la longueur du message
        msg_len = struct.unpack(self.HEADER_FORMAT, 
                                self.buffer[:self.HEADER_SIZE])[0]
        
        total_len = self.HEADER_SIZE + msg_len
        if len(self.buffer) < total_len:
            return None  # Message incomplet
        
        # Extraire le message
        message = self.buffer[self.HEADER_SIZE:total_len]
        self.buffer = self.buffer[total_len:]
        self.messages_received += 1
        
        return message
    
    def reset(self):
        """Réinitialise le buffer"""
        self.buffer = b''
        self.messages_received = 0
        self.bytes_received = 0
    
    def get_stats(self) -> dict:
        """Retourne les statistiques"""
        return {
            'messages_received': self.messages_received,
            'bytes_received': self.bytes_received,
            'buffer_size': len(self.buffer)
        }