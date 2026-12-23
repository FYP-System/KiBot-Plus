from pathlib import Path
BASE_DIR = Path(__file__).resolve().parent
DATABASE_PATH = BASE_DIR / 'data' / 'kibot.db'
FACES_DIR = BASE_DIR / 'student_faces'
TRAINER_PATH = BASE_DIR / 'models' / 'lbph_trainer.yml'
CAMERA_INDEX = 0
FRAME_WIDTH = 1280
FRAME_HEIGHT = 720
FACE_SIZE = (200, 200)
RECOGNITION_CONFIDENCE_MAX = 70.0
