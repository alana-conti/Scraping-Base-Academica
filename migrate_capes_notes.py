import sqlite3
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def migrate():
    conn = sqlite3.connect('academic_data.db')
    cursor = conn.cursor()
    
    try:
        logger.info("Adding nota_2021_2024 column to ppgs...")
        cursor.execute("ALTER TABLE ppgs ADD COLUMN nota_2021_2024 VARCHAR")
    except sqlite3.OperationalError as e:
        logger.warning(f"Could not add nota_2021_2024: {e}")
        
    try:
        logger.info("Adding nota_2025_2028 column to ppgs...")
        cursor.execute("ALTER TABLE ppgs ADD COLUMN nota_2025_2028 VARCHAR")
    except sqlite3.OperationalError as e:
        logger.warning(f"Could not add nota_2025_2028: {e}")
        
    conn.commit()
    conn.close()
    logger.info("Migration finished.")

if __name__ == "__main__":
    migrate()
