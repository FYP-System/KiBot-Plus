"""Train FER-2013 CNN on a separate PC, export TFLite for Raspberry Pi.
Usage: python train_emotion.py /path/to/fer2013.csv
FER-2013 CSV must have emotion,pixels,Usage columns. Labels 0..6 are
Angry, Disgust, Fear, Happy, Sad, Surprise, Neutral.
Requires: pip install tensorflow pandas scikit-learn
"""
import sys
from pathlib import Path
import numpy as np

def main(csv_path):
    import pandas as pd
    import tensorflow as tf
    from sklearn.metrics import classification_report, confusion_matrix
    df = pd.read_csv(csv_path)
    required = {'emotion','pixels','Usage'}
    if not required.issubset(df.columns):
        raise ValueError(f'Missing FER-2013 columns: {required-set(df.columns)}')
    def subset(name):
        rows = df[df['Usage']==name]
        x = np.stack([np.fromstring(s,sep=' ',dtype=np.float32).reshape(48,48,1)
                      for s in rows['pixels']])/255.0
        y = rows['emotion'].to_numpy(dtype=np.int32)
        return x,y
    x_train,y_train = subset('Training')
    x_val,y_val = subset('PublicTest')
    x_test,y_test = subset('PrivateTest')
    if not len(x_train) or not len(x_val) or not len(x_test):
        raise ValueError('Expected Training, PublicTest, PrivateTest partitions')
    tf.keras.utils.set_random_seed(42)
    model = tf.keras.Sequential([
        tf.keras.layers.Input((48,48,1)),
        tf.keras.layers.Conv2D(32,3,activation='relu',padding='same'),
        tf.keras.layers.BatchNormalization(),tf.keras.layers.MaxPooling2D(),
        tf.keras.layers.Conv2D(64,3,activation='relu',padding='same'),
        tf.keras.layers.BatchNormalization(),tf.keras.layers.MaxPooling2D(),
        tf.keras.layers.Conv2D(128,3,activation='relu',padding='same'),
        tf.keras.layers.MaxPooling2D(),tf.keras.layers.Flatten(),
        tf.keras.layers.Dense(128,activation='relu'),
        tf.keras.layers.Dropout(.4),tf.keras.layers.Dense(7,activation='softmax')])
    model.compile(optimizer='adam',loss='sparse_categorical_crossentropy',metrics=['accuracy'])
    model.fit(x_train,y_train,validation_data=(x_val,y_val),batch_size=64,epochs=30,
              callbacks=[tf.keras.callbacks.EarlyStopping(monitor='val_loss',patience=5,restore_best_weights=True)])
    pred=np.argmax(model.predict(x_test),axis=1)
    print(classification_report(y_test,pred,zero_division=0))
    print('Confusion matrix:\n',confusion_matrix(y_test,pred))
    models=Path(__file__).parent/'models'; models.mkdir(exist_ok=True)
    model.save(models/'fer2013.keras')
    converter=tf.lite.TFLiteConverter.from_keras_model(model)
    (models/'fer2013.tflite').write_bytes(converter.convert())
    print('Exported:',models/'fer2013.tflite')

if __name__=='__main__':
    if len(sys.argv)!=2:
        raise SystemExit('Usage: python train_emotion.py /path/to/fer2013.csv')
    main(sys.argv[1])
