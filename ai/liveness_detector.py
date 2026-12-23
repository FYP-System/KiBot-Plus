"""Passive MiniFASNet inference. Scores are model outputs, not calibrated probabilities."""
from pathlib import Path
import sys, time
import cv2
import numpy as np

class PassiveLiveness:
    def __init__(self, threshold=.85):
        self.threshold=threshold
        self.model=None
        self.error=None
        self.states={}
        self.root=Path(__file__).resolve().parents[1]/'vendor'/'Silent-Face-Anti-Spoofing'

    def reset(self):
        self.states.clear()
        if self.model is None: self.error=None

    def load(self):
        if self.model is not None: return True
        if self.error is not None: return False
        try:
            path=self.root/'resources/anti_spoof_models/2.7_80x80_MiniFASNetV2.pth'
            if not path.is_file():
                raise FileNotFoundError(f'MiniFASNetV2 weights missing at {path}. Run python setup_liveness.py on this machine.')
            if not (self.root/'src/model_lib/MiniFASNet.py').is_file():
                raise FileNotFoundError('MiniFASNetV2 source missing. Run python setup_liveness.py.')
            if str(self.root) not in sys.path: sys.path.insert(0,str(self.root))
            import torch
            from src.model_lib.MiniFASNet import MiniFASNetV2
            from src.data_io import transform as T
            model=MiniFASNetV2(conv6_kernel=(5,5))
            weights=torch.load(str(path),map_location='cpu',weights_only=False)
            model.load_state_dict({k.removeprefix('module.'):v for k,v in weights.items()})
            model.eval()
            self.torch=torch
            self.transform=T.Compose([T.ToTensor()])
            self.model=model
            return True
        except Exception as exc:
            self.error=str(exc)
            print('Liveness unavailable:',self.error,flush=True)
            return False

    def check(self, frame, box, identity):
        if not self.load(): return False,'Unavailable (model setup required)'
        x,y,w,h=map(int,box)
        H,W=frame.shape[:2]
        if min(w,h)<40: return False,'Move closer'
        scale=min(2.7,(W-1)/w,(H-1)/h)
        cw,ch=int(w*scale),int(h*scale)
        left=max(0,min(int(x+w/2-cw/2),W-cw)); top=max(0,min(int(y+h/2-ch/2),H-ch))
        crop=cv2.resize(frame[top:top+ch,left:left+cw],(80,80))
        try:
            with self.torch.inference_mode():
                scores=self.torch.softmax(self.model(self.transform(crop).unsqueeze(0)),dim=1)
                score=float(scores[0,1]) # upstream class 1 = live
            if not np.isfinite(score): raise ValueError('Invalid model score')
        except Exception as exc:
            print('Liveness inference error:',exc,flush=True)
            self.states.pop(identity,None)
            return False,'Unavailable (inference error)'
        now=time.monotonic()
        if identity is None: return False,f'{score*100:.1f}% - identity required'
        previous=self.states.get(identity)
        count=0
        if previous and now-previous[0]<1.0:
            count=previous[1]
        count=count+1 if score>=self.threshold else 0
        self.states[identity]=(now,count)
        passed=count>=3
        return passed,f'{score*100:.1f}% - '+('Verified' if passed else 'Verifying' if score>=self.threshold else 'Below threshold')
