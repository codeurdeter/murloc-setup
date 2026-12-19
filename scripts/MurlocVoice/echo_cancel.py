"""Local playback reference for per-microphone WebRTC AEC.

Times are monotonic estimates of the actual ADC/DAC positions. Only our own
TTS is referenced, not unrelated system audio. No reference is saved to disk.
"""
from collections import deque
import threading,time,os
import numpy as np

RATE=16000

def enabled():return os.environ.get('MURLOC_AEC','1')!='0'
class PlaybackReference:
    def __init__(self):
        self.frames=deque(maxlen=80);self.lock=threading.Lock();self.next_at=0
    def begin(self):
        with self.lock:self.frames.clear();self.next_at=0
    def put(self,pcm,rate,when):
        a=np.asarray(pcm,dtype=np.float32)
        if a.ndim==2:a=a.mean(axis=1)
        n=round(len(a)*RATE/rate)
        if not n:return
        samples=np.interp(np.arange(n)*rate/RATE,np.arange(len(a)),a)
        samples=np.clip(samples*32768,-32768,32767).astype(np.int16)
        with self.lock:
            start=max(when,self.next_at)
            self.frames.append((start,samples))
            self.next_at=start+n/RATE
    def get(self,start,n):
        end=start+n/RATE
        result=np.zeros(n,dtype=np.int16);found=False
        with self.lock:frames=list(self.frames)
        for t,a in frames:
            if t>=end or t+len(a)/RATE<=start:continue
            offset=round((t-start)*RATE)
            left=max(0,offset);right=min(n,offset+len(a))
            if right>left:
                result[left:right]=a[left-offset:right-offset];found=True
        return result if found else None
    def end(self,when=None):
        # Keep already-played history briefly for the last room echo, but
        # remove future samples if the stream has been aborted.
        if when is None:when=time.monotonic()
        with self.lock:
            self.frames=deque(((t,a[:max(0,round((when+.08-t)*RATE))]) for t,a in self.frames if t<when+.08),maxlen=80)
            self.next_at=0

class MicEcho:
    def __init__(self,reference,delay=.02):
        self.reference=reference;self.delay=delay;self.processor=None
    def process(self,raw,start):
        near=np.frombuffer(raw,dtype='<i2').copy()
        far=self.reference.get(start-self.delay,len(near))
        if far is None or not np.any(far):
            if self.processor is not None:self.processor.reset();self.processor=None
            return raw
        if self.processor is None:
            from pywebrtc_audio import EchoCanceller
            self.processor=EchoCanceller(sample_rate=RATE,num_channels=1,stream_delay_ms=0)
        out=near.copy()
        for i in range(0,len(near)-159,160):
            out[i:i+160]=self.processor.process(near[i:i+160],far[i:i+160])
        return out.tobytes()

REFERENCE=PlaybackReference()
