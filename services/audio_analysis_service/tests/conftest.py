from pathlib import Path
import sys


AUDIO_SERVICE_DIR = Path(__file__).resolve().parents[1]
if str(AUDIO_SERVICE_DIR) not in sys.path:
    sys.path.insert(0, str(AUDIO_SERVICE_DIR))
