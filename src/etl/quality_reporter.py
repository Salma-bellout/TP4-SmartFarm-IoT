from datetime import datetime
from typing import Dict, List, Any
from pathlib import Path
import pandas as pd
import logging

logger = logging.getLogger(__name__)

class QualityReporter:
    """Génère des rapports de qualité des données"""
    
    def __init__(self):
        self.start_time = None
        self.issues = {}
        self.missing_values = {}
        self.outliers = {}
        self.notes = []
        self.raw_stats = {}
        
    def start(self):
        """Démarre le suivi"""
        self.start_time = datetime.now()
        logger.info("Quality Reporter démarré")
    
    def add_issue(self, issue_type: str, count: int):
        """Ajoute un problème de qualité"""
        self.issues[issue_type] = self.issues.get(issue_type, 0) + count
        logger.debug(f"Issue ajoutée: {issue_type} = {count}")
    
    def add_missing_values(self, column: str, count: int):
        """Ajoute des stats de valeurs manquantes"""
        self.missing_values[column] = count
        logger.debug(f"Valeurs manquantes dans {column}: {count}")
    
    def add_outliers(self, outliers: Dict[str, int]):
        """Ajoute des stats d'outliers"""
        self.outliers.update(outliers)
        logger.debug(f"Outliers détectés: {outliers}")
    
    def add_note(self, note: str):
        """Ajoute une note"""
        self.notes.append(note)
        logger.debug(f"Note ajoutée: {note}")
    
    def save_raw_stats(self, df: pd.DataFrame):
        """Sauvegarde les stats des données brutes"""
        self.raw_stats = {
            'shape': df.shape,
            'columns': list(df.columns),
            'dtypes': {col: str(dtype) for col, dtype in df.dtypes.items()},
            'missing_values': df.isnull().sum().to_dict(),
            'descriptive_stats': df.describe(include='all').to_dict()
        }
        
        self.add_note(f"Colonnes: {list(df.columns)}")
        self.add_note(f"Types: {self.raw_stats['dtypes']}")
        
        # Ajouter quelques stats clés
        for col in df.select_dtypes(include=['number']).columns[:5]:  # Limiter pour lisibilité
            if col in df.columns:
                self.add_note(f"{col} - min: {df[col].min():.2f}, max: {df[col].max():.2f}, mean: {df[col].mean():.2f}")
    
    def generate_report(self, filepath: Path):
        """Génère le rapport qualité"""
        end_time = datetime.now()
        duration = (end_time - self.start_time).total_seconds() if self.start_time else 0
        
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write("=" * 70 + "\n")
            f.write("RAPPORT DE QUALITÉ DES DONNÉES - SMARTFARM\n")
            f.write("=" * 70 + "\n\n")
            
            # En-tête
            f.write(f"Généré le: {end_time.strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write(f"Durée du pipeline: {duration:.2f} secondes\n\n")
            
            # Résumé des données
            f.write("1. RÉSUMÉ DES DONNÉES\n")
            f.write("-" * 40 + "\n")
            if self.raw_stats:
                f.write(f"Nombre de lignes: {self.raw_stats['shape'][0]}\n")
                f.write(f"Nombre de colonnes: {self.raw_stats['shape'][1]}\n")
                f.write(f"Colonnes: {', '.join(self.raw_stats['columns'][:10])}")
                if len(self.raw_stats['columns']) > 10:
                    f.write(f" et {len(self.raw_stats['columns'])-10} autres\n")
                else:
                    f.write("\n")
            f.write("\n")
            
            # Problèmes détectés
            f.write("2. PROBLÈMES DÉTECTÉS\n")
            f.write("-" * 40 + "\n")
            if self.issues:
                for issue, count in self.issues.items():
                    f.write(f"• {issue}: {count}\n")
            else:
                f.write("Aucun problème majeur détecté\n")
            f.write("\n")
            
            # Valeurs manquantes
            f.write("3. VALEURS MANQUANTES\n")
            f.write("-" * 40 + "\n")
            if self.missing_values:
                total_missing = sum(self.missing_values.values())
                f.write(f"Total valeurs manquantes: {total_missing}\n")
                f.write("Détail par colonne:\n")
                for col, count in self.missing_values.items():
                    if count > 0:
                        f.write(f"  • {col}: {count}\n")
            else:
                f.write("Aucune valeur manquante détectée\n")
            f.write("\n")
            
            # Outliers
            f.write("4. OUTLIERS DÉTECTÉS\n")
            f.write("-" * 40 + "\n")
            if self.outliers:
                for col, count in self.outliers.items():
                    f.write(f"• {col}: {count} outliers\n")
            else:
                f.write("Aucun outlier détecté\n")
            f.write("\n")
            
            # Notes et observations
            f.write("5. NOTES ET OBSERVATIONS\n")
            f.write("-" * 40 + "\n")
            if self.notes:
                for i, note in enumerate(self.notes, 1):
                    f.write(f"{i}. {note}\n")
            else:
                f.write("Aucune note\n")
            f.write("\n")
            
            # Recommandations
            f.write("6. RECOMMANDATIONS\n")
            f.write("-" * 40 + "\n")
            
            if self.missing_values:
                f.write("• Envisager de vérifier les capteurs avec des valeurs manquantes\n")
            
            if self.outliers:
                f.write("• Vérifier les capteurs qui produisent des valeurs aberrantes\n")
            
            if 'duplicates' in self.issues and self.issues['duplicates'] > 0:
                f.write("• Revoir le mécanisme d'idempotence pour éviter les doublons\n")
            
            f.write("• Surveiller régulièrement la qualité des données\n")
            f.write("• Mettre à jour les seuils de validation si nécessaire\n")
            
            f.write("\n" + "=" * 70 + "\n")
            f.write("FIN DU RAPPORT\n")
            f.write("=" * 70 + "\n")
        
        logger.info(f"Rapport qualité généré: {filepath}")