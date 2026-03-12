import sys
import os
import subprocess

# Try to import langdetect, if not found, try to install it
try:
    from langdetect import detect, DetectorFactory
    DetectorFactory.seed = 0
except ImportError:
    print("langdetect not found. Attempting to install...")
    subprocess.check_call([sys.executable, "-m", "pip", "install", "langdetect"])
    from langdetect import detect, DetectorFactory
    DetectorFactory.seed = 0

# Add backend to path for imports
sys.path.append(os.path.join(os.getcwd(), 'backend'))

from database import connection, models
from sqlalchemy.orm import Session

def check_languages():
    db: Session = connection.SessionLocal()
    try:
        publications = db.query(models.Publication).all()
        non_pt_ids = []
        
        print(f"Checking {len(publications)} publications...")
        
        for pub in publications:
            if not pub.resumo:
                continue
            
            try:
                # Basic cleaning for better detection
                resumo_clean = pub.resumo.strip()
                if not resumo_clean:
                    continue
                    
                lang = detect(resumo_clean)
                
                # langdetect returns 'pt' for Portuguese
                if lang != 'pt':
                    # Sometimes short resumos are misdetected as 'en' or other
                    # We can add a second check or threshold if we want to be more careful
                    # But for now, let's collect everything that isn't 'pt'
                    non_pt_ids.append({
                        "id": pub.id,
                        "resumo": pub.resumo,
                        "lang": lang
                    })
            except Exception as e:
                # Detection might fail on very short or numeric strings
                pass
        
        print(f"\nFound {len(non_pt_ids)} resumos not detected as Portuguese.\n")
        
        # Format output for the user
        if non_pt_ids:
            print("ID | Lang | Resumo")
            print("-" * 50)
            for item in non_pt_ids:
                # Truncate resumo for display
                short_resumo = item['resumo'][:70] + "..." if len(item['resumo']) > 70 else item['resumo']
                print(f"{item['id']:4} | {item['lang']:4} | {short_resumo}")
        
    finally:
        db.close()

if __name__ == "__main__":
    check_languages()
