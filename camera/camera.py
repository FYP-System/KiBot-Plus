import cv2
from threading import Lock
from config import CAMERA_INDEX,FRAME_WIDTH,FRAME_HEIGHT
class Camera:
    def __init__(self): self.cap=None; self.lock=Lock()
    def open(self):
        with self.lock:
            if self.cap is None or not self.cap.isOpened():
                self.cap=cv2.VideoCapture(CAMERA_INDEX)
                self.cap.set(cv2.CAP_PROP_FRAME_WIDTH,FRAME_WIDTH); self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT,FRAME_HEIGHT)
            return self.cap is not None and self.cap.isOpened()
    def read(self):
        if not self.open(): return False,None
        return self.cap.read()
    def release(self):
        with self.lock:
            if self.cap is not None: self.cap.release(); self.cap=None
