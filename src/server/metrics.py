from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List
import json
from pathlib import Path

@dataclass
class ServerMetrics:
    """Métriques du serveur"""
    start_time: datetime = field(default_factory=datetime.now)
    total_messages: int = 0
    accepted_messages: int = 0
    rejected_messages: int = 0
    rejection_reasons: Dict[str, int] = field(default_factory=dict)
    processing_times: List[float] = field(default_factory=list)
    
    def add_rejection(self, reason: str):
        """Ajoute une raison de rejet"""
        self.rejection_reasons[reason] = self.rejection_reasons.get(reason, 0) + 1
    
    def add_processing_time(self, seconds: float):
        """Ajoute un temps de traitement"""
        self.processing_times.append(seconds)
    
    @property
    def avg_processing_time(self) -> float:
        """Calcule le temps moyen de traitement"""
        if not self.processing_times:
            return 0.0
        return sum(self.processing_times) / len(self.processing_times)
    
    def to_dict(self) -> Dict:
        """Convertit en dictionnaire pour export"""
        return {
            'period': {
                'start': self.start_time.isoformat(),
                'end': datetime.now().isoformat(),
                'duration_seconds': (datetime.now() - self.start_time).total_seconds()
            },
            'totals': {
                'messages': self.total_messages,
                'accepted': self.accepted_messages,
                'rejected': self.rejected_messages,
                'acceptance_rate': (self.accepted_messages / self.total_messages * 100 
                                   if self.total_messages > 0 else 0)
            },
            'rejection_reasons': self.rejection_reasons,
            'performance': {
                'avg_processing_time_ms': self.avg_processing_time * 1000,
                'total_processing_time_ms': sum(self.processing_times) * 1000
            }
        }
    
    def save(self, filepath: Path):
        """Sauvegarde les métriques dans un fichier"""
        with open(filepath, 'w') as f:
            json.dump(self.to_dict(), f, indent=2)