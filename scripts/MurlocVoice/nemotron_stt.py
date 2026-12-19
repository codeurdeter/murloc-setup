"""Nemotron streaming recognizer; only imported/loaded in Nemotron mode."""
import threading,time,logging
from pathlib import Path

MODEL_NAME='sherpa-onnx-nemotron-3.5-asr-streaming-0.6b-560ms-int8-2026-06-11'
MODEL_FILES=('tokens.txt','encoder.int8.onnx','decoder.int8.onnx','joiner.int8.onnx')
MODEL_SIZES=(131440,657601403,14978075,9504438)

def model_available(root):
    d=Path(root)/MODEL_NAME
    return all((d/f).is_file() and (d/f).stat().st_size==size for f,size in zip(MODEL_FILES,MODEL_SIZES))

class Nemotron:
    def __init__(self,root,threads=4):
        self.root=Path(root)/MODEL_NAME;self.threads=threads
        self.rec=None;self.lock=threading.RLock();self.processing=False
        self.reset()
    def start(self):
        with self.lock:
            if self.rec is not None:return
            if not model_available(self.root.parent):raise FileNotFoundError('Modèle Nemotron incomplet')
            import sherpa_onnx
            t=time.monotonic()
            self.rec=sherpa_onnx.OnlineRecognizer.from_transducer(
                tokens=str(self.root/'tokens.txt'),encoder=str(self.root/'encoder.int8.onnx'),
                decoder=str(self.root/'decoder.int8.onnx'),joiner=str(self.root/'joiner.int8.onnx'),
                num_threads=self.threads,feature_dim=128,provider='cpu',decoding_method='greedy_search')
            logging.info('Nemotron prêt %.2fs (%s threads)',time.monotonic()-t,self.threads)
    def reset(self):
        self.stream=None;self.raw=b'';self.gen=None;self.compute=0.0
    def close(self):
        with self.lock:self.reset();self.rec=None
    def decode(self,gen,raw,final):
        """One persistent stream per segment; snapshots only feed new PCM."""
        import numpy as np
        self.start()
        with self.lock:
            t=time.monotonic()
            if self.gen!=gen or self.stream is None or not raw.startswith(self.raw):
                self.reset();self.gen=gen;self.stream=self.rec.create_stream()
                self.stream.set_option('language','auto')
            extra=raw[len(self.raw):]
            pcm=np.frombuffer(extra,dtype='<i2').astype(np.float32)/32768.
            for i in range(0,len(pcm),1600):
                self.stream.accept_waveform(16000,pcm[i:i+1600])
                while self.rec.is_ready(self.stream):self.rec.decode_stream(self.stream)
            self.raw=raw
            if not final:
                self.compute+=time.monotonic()-t
                return None
            self.stream.accept_waveform(16000,np.zeros(16000,dtype=np.float32))
            self.stream.input_finished()
            while self.rec.is_ready(self.stream):self.rec.decode_stream(self.stream)
            result=self.rec.get_result(self.stream)
            elapsed=time.monotonic()-t
            logging.info('STT Nemotron audio %.2fs calcul total %.2fs fin %.2fs',len(raw)/32000,self.compute+elapsed,elapsed)
            self.reset()
            return result.strip()
