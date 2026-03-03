import pandas as pd
import numpy as np
from pathlib import Path
from datetime import datetime
import logging
from typing import Dict, List, Tuple
import json

from .quality_reporter import QualityReporter

logger = logging.getLogger(__name__)

class ETLPipeline:
    def __init__(self, input_file: Path, output_dir: Path):
        self.input_file = input_file
        self.output_dir = output_dir
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.reporter = QualityReporter()
        
        # Seuils pour la détection d'outliers
        self.temp_bounds = (-20, 50)  # °C
        self.humidity_bounds = (0, 100)  # %
        self.pm25_bounds = (0, 500)  # μg/m³
        self.battery_bounds = (0, 100)  # %
        
    def load_data(self) -> pd.DataFrame:
        """Charge les données depuis le fichier JSONL"""
        logger.info(f"Chargement des données depuis {self.input_file}")
        
        data = []
        with open(self.input_file, 'r') as f:
            for line in f:
                try:
                    data.append(json.loads(line))
                except json.JSONDecodeError as e:
                    logger.warning(f"Ligne invalide ignorée: {e}")
                    self.reporter.add_issue('corrupted_lines', 1)
        
        df = pd.DataFrame(data)
        logger.info(f"Données chargées: {len(df)} lignes")
        self.reporter.add_note(f"Lignes chargées: {len(df)}")
        
        return df
    
    def clean_data(self, df: pd.DataFrame) -> pd.DataFrame:
        """Nettoie les données"""
        logger.info("Début du nettoyage")
        original_count = len(df)
        
        # 1. Supprimer les doublons exacts
        before = len(df)
        df = df.drop_duplicates()
        duplicates = before - len(df)
        if duplicates > 0:
            logger.info(f"Doublons supprimés: {duplicates}")
            self.reporter.add_issue('duplicates', duplicates)
        
        # 2. Traiter les valeurs manquantes
        missing_counts = df.isnull().sum()
        for col, count in missing_counts[missing_counts > 0].items():
            logger.info(f"Valeurs manquantes dans {col}: {count}")
            self.reporter.add_missing_values(col, count)
        
        # Stratégies de traitement des valeurs manquantes
        # Pour les colonnes numériques, remplacer par la moyenne du site
        numeric_cols = ['temperature', 'humidity', 'pm25', 'pm10', 'ozone', 'no2', 'battery_level']
        for col in numeric_cols:
            if col in df.columns:
                # Remplacer par la moyenne du site
                df[col] = df.groupby('site_id')[col].transform(
                    lambda x: x.fillna(x.mean())
                )
                # Si encore manquant, remplacer par la moyenne globale
                df[col] = df[col].fillna(df[col].mean())
        
        # Pour irrigation_status, remplacer par 'UNKNOWN'
        if 'irrigation_status' in df.columns:
            df['irrigation_status'] = df['irrigation_status'].fillna('UNKNOWN')
        
        logger.info(f"Nettoyage terminé. Lignes: {original_count} -> {len(df)}")
        return df
    
    def detect_outliers(self, df: pd.DataFrame) -> pd.DataFrame:
        """Détecte et traite les outliers"""
        logger.info("Détection des outliers")
        
        outlier_stats = {}
        
        # Méthode IQR pour les outliers
        numeric_cols = ['temperature', 'humidity', 'pm25', 'pm10', 'battery_level']
        
        for col in numeric_cols:
            if col not in df.columns:
                continue
                
            Q1 = df[col].quantile(0.25)
            Q3 = df[col].quantile(0.75)
            IQR = Q3 - Q1
            
            lower_bound = Q1 - 1.5 * IQR
            upper_bound = Q3 + 1.5 * IQR
            
            outliers = df[(df[col] < lower_bound) | (df[col] > upper_bound)]
            outlier_count = len(outliers)
            
            if outlier_count > 0:
                logger.info(f"Outliers détectés dans {col}: {outlier_count}")
                outlier_stats[col] = outlier_count
                
                # Remplacer les outliers par la médiane
                median_val = df[col].median()
                df.loc[(df[col] < lower_bound) | (df[col] > upper_bound), col] = median_val
        
        self.reporter.add_outliers(outlier_stats)
        return df
    
    def create_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """Crée des features dérivées"""
        logger.info("Création des features dérivées")
        df = df.copy()
        
        # 1. Temperature en Fahrenheit (pour variété)
        if 'temperature' in df.columns:
            df['temperature_f'] = df['temperature'] * 9/5 + 32
        
        # 2. Humidex (indice de confort)
        if 'temperature' in df.columns and 'humidity' in df.columns:
            # Formule simplifiée du humidex
            df['humidex'] = df['temperature'] + 0.5555 * (6.11 * np.exp(5417.7530 * (1/273.16 - 1/(273.15 + df['temperature']))) - 10)
        
        # 3. Qualité de l'air composite
        air_quality_cols = ['pm25', 'pm10', 'ozone', 'no2']
        present_cols = [col for col in air_quality_cols if col in df.columns]
        if present_cols:
            # Normaliser chaque indicateur (0-1) et faire la moyenne
            df['air_quality_index'] = 0
            for col in present_cols:
                max_val = df[col].max()
                if max_val > 0:
                    df[f'{col}_normalized'] = df[col] / max_val
                    df['air_quality_index'] += df[f'{col}_normalized']
            
            df['air_quality_index'] /= len(present_cols)
            df['air_quality_index'] = 1 - df['air_quality_index']  # Inverser pour que plus haut = meilleur
        
        # 4. Période de la journée
        if 'timestamp' in df.columns:
            df['timestamp'] = pd.to_datetime(df['timestamp'])
            df['hour'] = df['timestamp'].dt.hour
            df['day_period'] = pd.cut(
                df['hour'],
                bins=[-1, 6, 12, 18, 23],
                labels=['nuit', 'matin', 'après-midi', 'soir']
            )
        
        # 5. Statut batterie
        if 'battery_level' in df.columns:
            df['battery_status'] = pd.cut(
                df['battery_level'],
                bins=[-1, 20, 50, 100],
                labels=['critique', 'faible', 'normal']
            )
        
        logger.info(f"Features créées: {set(df.columns) - set(df.columns[:10])}")
        return df
    
    def run(self) -> Tuple[pd.DataFrame, pd.DataFrame]:
        """Exécute le pipeline ETL complet"""
        logger.info("Démarrage du pipeline ETL")
        
        # Chargement
        df_raw = self.load_data()
        self.reporter.start()
        
        # Sauvegarde des données brutes (stats)
        self.reporter.save_raw_stats(df_raw)
        
        # Nettoyage
        df_cleaned = self.clean_data(df_raw)
        
        # Détection des outliers
        df_cleaned = self.detect_outliers(df_cleaned)
        
        # Sauvegarde des données nettoyées
        cleaned_file = self.output_dir / 'data_cleaned.csv'
        df_cleaned.to_csv(cleaned_file, index=False)
        logger.info(f"Données nettoyées sauvegardées: {cleaned_file}")
        
        # Création des features
        df_with_features = self.create_features(df_cleaned)
        
        # Sauvegarde des données avec features
        features_file = self.output_dir / 'data_with_features.csv'
        df_with_features.to_csv(features_file, index=False)
        logger.info(f"Données avec features sauvegardées: {features_file}")
        
        # Génération du rapport qualité
        report_file = self.output_dir / 'quality_report.txt'
        self.reporter.generate_report(report_file)
        
        return df_cleaned, df_with_features