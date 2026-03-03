#!/usr/bin/env python3
"""
Script principal pour exécuter le pipeline complet SmartFarm IoT
Version finale avec logs fonctionnels
"""

import argparse
import logging
import sys
import time
from pathlib import Path
import threading
import os

# Ajouter le chemin src au PYTHONPATH
sys.path.insert(0, str(Path(__file__).parent))

from src.server.tcp_server import TCPServer
from src.client.iot_client import IoTClient
from src.etl.pipeline import ETLPipeline

# Configuration du logging - Version corrigée avec support UTF-8 pour Windows
log_file = Path('logs') / 'smartfarm.log'
log_file.parent.mkdir(exist_ok=True)

# Supprimer tous les handlers existants
for handler in logging.root.handlers[:]:
    logging.root.removeHandler(handler)

# Configuration avec encoding UTF-8 pour Windows
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(log_file, mode='a', encoding='utf-8'),
        logging.StreamHandler(sys.stdout)
    ],
    force=True
)

logger = logging.getLogger(__name__)

def setup_directories():
    """Crée les répertoires nécessaires"""
    for dir_name in ['data', 'logs', 'outputs']:
        Path(dir_name).mkdir(exist_ok=True)
    logger.info("✅ Répertoires créés")

def run_server(host='localhost', port=9999):
    """Démarre le serveur TCP"""
    try:
        server = TCPServer(host=host, port=port, data_dir='data')
        logger.info(f"🚀 Serveur démarré sur {host}:{port}")
        server.start()
    except KeyboardInterrupt:
        logger.info("🛑 Arrêt du serveur demandé")
        if 'server' in locals():
            server.shutdown()
    except Exception as e:
        logger.error(f"❌ Erreur serveur: {e}")
        raise

def run_client(num_messages=50, host='localhost', port=9999):
    """Simule l'envoi de messages par des capteurs"""
    client = IoTClient(host=host, port=port)
    
    if not client.connect():
        logger.error("❌ Impossible de se connecter au serveur")
        return
    
    logger.info(f"📡 Client connecté, envoi de {num_messages} messages...")
    
    try:
        accepted = 0
        rejected = 0
        rejection_reasons = {}
        
        for i in range(num_messages):
            # Générer des données simulées
            data = client.simulate_sensor_data()
            
            # Ajouter des variations pour tester (tous les 7 messages)
            if i % 7 == 0:
                data = client.generate_invalid_data()
                logger.debug(f"🔄 Message invalide généré (test)")
            
            # Envoyer la mesure
            response = client.send_measurement(data)
            
            if response:
                if response.get('status') == 'accepted':
                    accepted += 1
                    if i % 10 == 0:  # Log tous les 10 messages
                        logger.info(f"✅ Message {i+1}/{num_messages} accepté")
                else:
                    rejected += 1
                    errors = response.get('errors', [])
                    for error in errors:
                        rejection_reasons[error] = rejection_reasons.get(error, 0) + 1
                    logger.warning(f"⚠️ Message {i+1}/{num_messages} rejeté: {errors}")
            
            # Pause entre les envois
            time.sleep(0.1)
        
        # Résumé final
        logger.info("="*50)
        logger.info(f"📊 RÉSUMÉ DU CLIENT")
        logger.info("="*50)
        logger.info(f"📨 Total messages: {num_messages}")
        logger.info(f"✅ Acceptés: {accepted}")
        logger.info(f"❌ Rejetés: {rejected}")
        logger.info(f"📈 Taux d'acceptation: {accepted/num_messages*100:.1f}%")
        
        if rejection_reasons:
            logger.info("📋 Raisons de rejet:")
            for reason, count in rejection_reasons.items():
                logger.info(f"   • {reason}: {count}")
        logger.info("="*50)
        
    finally:
        client.disconnect()
        logger.info("🔌 Client déconnecté")

def run_etl():
    """Exécute le pipeline ETL"""
    logger.info("🔄 Démarrage du pipeline ETL")
    
    input_file = Path('data') / 'accepted_measurements.jsonl'
    if not input_file.exists():
        logger.error(f"❌ Fichier d'entrée non trouvé: {input_file}")
        logger.info("💡 Astuce: Lancez d'abord le client pour générer des données")
        return
    
    # Taille du fichier
    file_size = input_file.stat().st_size
    logger.info(f"📁 Fichier d'entrée: {input_file} ({file_size} octets)")
    
    pipeline = ETLPipeline(
        input_file=input_file,
        output_dir=Path('outputs')
    )
    
    try:
        start_time = time.time()
        df_cleaned, df_features = pipeline.run()
        duration = time.time() - start_time
        
        logger.info(f"✅ Pipeline ETL terminé en {duration:.2f} secondes")
        logger.info(f"📊 Lignes nettoyées: {len(df_cleaned)}")
        logger.info(f"📊 Colonnes finales: {len(df_features.columns)}")
        
        # Afficher le résumé
        print("\n" + "="*60)
        print("📊 RÉSUMÉ DU PIPELINE ETL")
        print("="*60)
        print(f"📁 Données brutes: data/accepted_measurements.jsonl ({file_size} octets)")
        print(f"📁 Données nettoyées: outputs/data_cleaned.csv")
        print(f"📁 Données avec features: outputs/data_with_features.csv")
        print(f"📁 Rapport qualité: outputs/quality_report.txt")
        print(f"📊 Lignes traitées: {len(df_cleaned)}")
        print(f"📊 Features créées: {len(df_features.columns) - 12} nouvelles")
        print("="*60 + "\n")
        
        # Logger les nouvelles features
        nouvelles_features = set(df_features.columns) - set(df_cleaned.columns)
        if nouvelles_features:
            logger.info(f"✨ Nouvelles features: {', '.join(nouvelles_features)}")
        
    except Exception as e:
        logger.error(f"❌ Erreur dans le pipeline ETL: {e}")
        raise

def main():
    parser = argparse.ArgumentParser(description='SmartFarm IoT Platform - TP complet')
    parser.add_argument('mode', choices=['server', 'client', 'etl', 'full'],
                       help='Mode d\'exécution (server, client, etl, full)')
    parser.add_argument('--host', default='localhost',
                       help='Hôte du serveur (défaut: localhost)')
    parser.add_argument('--port', type=int, default=9999,
                       help='Port du serveur (défaut: 9999)')
    parser.add_argument('--messages', type=int, default=20,
                       help='Nombre de messages à envoyer (défaut: 20)')
    
    args = parser.parse_args()
    
    # Créer les répertoires
    setup_directories()
    
    # Logger le démarrage
    logger.info("="*60)
    logger.info("🌾 SMARTFARM IoT - PLATEFORME D'INGESTION")
    logger.info("="*60)
    logger.info(f"📌 Mode: {args.mode}")
    logger.info(f"🌐 Hôte: {args.host}, Port: {args.port}")
    if args.mode in ['client', 'full']:
        logger.info(f"📨 Messages: {args.messages}")
    logger.info("="*60)
    
    if args.mode == 'server':
        run_server(args.host, args.port)
        
    elif args.mode == 'client':
        run_client(args.messages, args.host, args.port)
        
    elif args.mode == 'etl':
        run_etl()
        
    elif args.mode == 'full':
        logger.info("🎬 Démarrage en mode COMPLET (serveur + client + ETL)")
        
        # Démarrer le serveur dans un thread
        server_thread = threading.Thread(
            target=run_server,
            args=(args.host, args.port),
            daemon=True
        )
        server_thread.start()
        
        # Attendre que le serveur démarre
        logger.info("⏳ Attente du démarrage du serveur...")
        time.sleep(2)
        
        # Exécuter le client
        run_client(args.messages, args.host, args.port)
        
        # Attendre que tous les messages soient traités
        logger.info("⏳ Attente de la fin du traitement...")
        time.sleep(2)
        
        # Exécuter l'ETL
        run_etl()
        
        logger.info("🎉 Mode COMPLET terminé avec succès!")
        
        # Afficher l'emplacement des logs
        log_path = Path('logs') / 'smartfarm.log'
        if log_path.exists():
            logger.info(f"📋 Logs disponibles: {log_path}")

if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        logger.info("\n🛑 Arrêt demandé par l'utilisateur")
        sys.exit(0)
    except Exception as e:
        logger.error(f"❌ Erreur fatale: {e}")
        sys.exit(1)
        