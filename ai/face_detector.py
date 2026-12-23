import cv2
CASCADE=cv2.CascadeClassifier(cv2.data.haarcascades+'haarcascade_frontalface_default.xml')
def detect_faces(gray):
    return CASCADE.detectMultiScale(gray,scaleFactor=1.2,minNeighbors=5,minSize=(80,80))
