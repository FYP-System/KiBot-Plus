from pathlib import Path
import os
BASE_DIR = Path(__file__).resolve().parent
STATE_DIR = Path(os.environ.get('KIBOT_DATA_DIR', str(BASE_DIR / 'data'))).resolve()
STATE_DIR.mkdir(parents=True, exist_ok=True)
DATABASE_PATH = STATE_DIR / 'kibot.db'
FACES_DIR = STATE_DIR / 'student_faces'
TRAINER_PATH = STATE_DIR / 'models' / 'lbph_trainer.yml'
CAMERA_INDEX = 0
FRAME_WIDTH = 1280
FRAME_HEIGHT = 720
FACE_SIZE = (200, 200)
RECOGNITION_CONFIDENCE_MAX = 70.0
