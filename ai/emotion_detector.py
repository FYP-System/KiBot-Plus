"""FER-2013 facial-expression classifier, optional TensorFlow Lite model.
No model file -> no prediction; never generate placeholder predictions.
The outputs are facial-expression categories, not emotional states.
"""
from pathlib import Path
import cv2
import numpy as np

MODEL_PATH = Path(__file__).resolve().parents[1] / 'models' / 'fer2013.tflite'
LABELS = ('Angry','Disgust','Fear','Happy','Sad','Surprise','Neutral')
_interpreter = None
_failed = False

def _get_interpreter():
    global _interpreter, _failed
    if _interpreter is not None or _failed:
        return _interpreter
    if not MODEL_PATH.exists():
        return None
    try:
        try:
            from tflite_runtime.interpreter import Interpreter
        except ImportError:
            from ai_edge_litert.interpreter import Interpreter
        _interpreter = Interpreter(model_path=str(MODEL_PATH), num_threads=2)
        _interpreter.allocate_tensors()
    except Exception as exc:
        print(f"Emotion model unavailable: {exc}", flush=True)
        _interpreter = None
        _failed = True
        return None
    return _interpreter

def predict_emotion(frame, box):
    model = _get_interpreter()
    if model is None:
        return None
    x,y,w,h = [int(v) for v in box]
    face = frame[max(0,y):max(0,y)+h, max(0,x):max(0,x)+w]
    if face.size == 0:
        return None
    gray = cv2.cvtColor(face,cv2.COLOR_BGR2GRAY)
    sample = cv2.resize(gray,(48,48)).astype('float32') / 255.0
    inp = model.get_input_details()[0]
    if inp['shape'].tolist() != [1,48,48,1]:
        return None
    arr = sample.reshape((1,48,48,1))
    if inp['dtype'] == np.uint8:
        scale, zero = inp['quantization']
        if not scale:
            return None
        arr = np.clip(np.rint(arr/scale+zero),0,255).astype(np.uint8)
    else:
        arr = arr.astype(inp['dtype'])
    try:
        model.set_tensor(inp['index'],arr)
        model.invoke()
        out = model.get_output_details()[0]
        pred = model.get_tensor(out['index'])[0]
        if out['dtype'] == np.uint8:
            scale, zero = out['quantization']
            pred = (pred.astype('float32')-zero)*scale
        if pred.size != len(LABELS):
            return None
        return LABELS[int(np.argmax(pred))]
    except Exception:
        return None
