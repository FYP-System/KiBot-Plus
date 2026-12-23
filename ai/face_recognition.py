import cv2, numpy as np
from config import FACES_DIR,TRAINER_PATH,FACE_SIZE,RECOGNITION_CONFIDENCE_MAX

def train_model():
    faces=[]; labels=[]
    FACES_DIR.mkdir(exist_ok=True); TRAINER_PATH.parent.mkdir(exist_ok=True)
    for folder in FACES_DIR.iterdir():
        if not folder.is_dir() or not folder.name.isdigit(): continue
        sid=int(folder.name)
        for p in folder.glob('*.jpg'):
            im=cv2.imread(str(p),cv2.IMREAD_GRAYSCALE)
            if im is not None: faces.append(cv2.resize(im,FACE_SIZE)); labels.append(sid)
    if not faces:
        TRAINER_PATH.unlink(missing_ok=True)
        return False,'No registered face images found.'
    rec=cv2.face.LBPHFaceRecognizer_create(); rec.train(faces,np.array(labels)); rec.write(str(TRAINER_PATH))
    return True,f'Trained with {len(faces)} face images.'

def load_recognizer():
    if not TRAINER_PATH.exists(): return None
    r=cv2.face.LBPHFaceRecognizer_create(); r.read(str(TRAINER_PATH)); return r

def recognize(recognizer,gray,box):
    if recognizer is None: return None,None
    x,y,w,h=box; roi=cv2.resize(gray[y:y+h,x:x+w],FACE_SIZE)
    label,distance=recognizer.predict(roi)
    return (int(label) if distance<=RECOGNITION_CONFIDENCE_MAX else None),float(distance)
