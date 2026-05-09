from pathlib import Path
import sys


RECOMMENDATION_SERVICE_DIR = Path(__file__).resolve().parents[1]
if str(RECOMMENDATION_SERVICE_DIR) not in sys.path:
    sys.path.insert(0, str(RECOMMENDATION_SERVICE_DIR))
