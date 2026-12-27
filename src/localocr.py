"""Offline OCR for the short horizontal text strips of the game and client."""
import numpy as np
from PIL import Image
from engine import ROOT


def intervals(mask, bridge):
    on=np.flatnonzero(mask)
    if not len(on):
        return
    for group in np.split(on,np.flatnonzero(np.diff(on)>bridge)+1):
        if group.size>=2:
            yield int(group[0]),int(group[-1])+1


class OfflineOCR:
    def __init__(self):
        import onnxruntime as ort
        ort.disable_telemetry_events()
        cfg=ort.SessionOptions()
        cfg.intra_op_num_threads=2
        cfg.inter_op_num_threads=1
        cfg.add_session_config_entry("session.intra_op.allow_spinning","0")
        cfg.log_severity_level=3
        def model(kind):
            path=ROOT/'assets'/f'ch_PP-OCRv4_{kind}_infer.onnx'
            return ort.InferenceSession(str(path),sess_options=cfg,providers=['CPUExecutionProvider'])
        self.locator=model('det')
        self.recognizer=model('rec')
        self.alphabet=['']+self.recognizer.get_modelmeta().custom_metadata_map['character'].splitlines()+[' ']

    def boxes(self,img):
        # Each input is one line, often with two to four widely spaced labels.
        scale=min(1,1408/img.width,112/img.height)
        w,h=[max(32,round(d*scale/32)*32) for d in img.size]
        gray=np.asarray(img.resize((w,h),Image.Resampling.BILINEAR),np.float32)/255
        tensor=(gray[None,:,:]-np.array([.485,.456,.406],np.float32)[:,None,None])
        tensor/=np.array([.229,.224,.225],np.float32)[:,None,None]
        heat=self.locator.run(None,{'x':tensor[None,:,:,:]})[0][0,0]
        mask=heat>.30
        boxes=[]
        for left,right in intervals(mask.sum(0)>=2,max(4,h//10)):
            ys=np.flatnonzero(mask[:,left:right].sum(1)>1)
            if ys.size<4 or right-left<6 or heat[:,left:right].max()<.59:
                continue
            y0,y1=int(ys[0]),int(ys[-1])+1
            pad=max(4,round((y1-y0)*.58))
            boxes.append((max(0,round((left-pad)*img.width/w)),max(0,round((y0-pad)*img.height/h)),
                          min(img.width,round((right+pad)*img.width/w)),min(img.height,round((y1+pad)*img.height/h))))
        return boxes

    def words(self,img):
        if img.getextrema()[1]-img.getextrema()[0]<30:
            return []
        boxes=self.boxes(img)
        if not boxes or len(boxes)>12:
            return []
        widths=[max(16,min(640,round(48*(r-l)/(b-t)))) for l,t,r,b in boxes]
        max_width=max(128,((max(widths)+15)//16)*16)
        batch=np.zeros((len(boxes),3,48,max_width),dtype=np.float32)
        for i,(box,width) in enumerate(zip(boxes,widths)):
            crop=img.crop(box).resize((width,48),Image.Resampling.BILINEAR)
            batch[i,:,:,:width]=np.asarray(crop,dtype=np.float32)/127.5-1
        preds=self.recognizer.run(None,{'x':batch})[0]
        result=[]
        for (left,top,right,bottom),p in zip(boxes,preds):
            idx=p.argmax(axis=1)
            keep=(idx!=0)&(idx!=np.roll(idx,1))
            keep[0]=idx[0]!=0
            ids=idx[keep]
            if not len(ids) or p.max(axis=1)[keep].mean()<.65:
                continue
            text=''.join(self.alphabet[i] for i in ids).strip()
            if text:
                result.append(((left+right)/2,(top+bottom)/2,text))
        return result
