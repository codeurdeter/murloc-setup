from pathlib import Path
import numpy as np
import sherpa_onnx, sentencepiece
ROOT=Path(__file__).resolve().parent
DIR=ROOT/'models'/'kws-fr'
STEM='epoch-20-avg-2-chunk-16-left-64'
PHRASES=('bonjour ordinateur','bonjour l ordinateur','bonjour ordinnateur','stop ordinateur','stop l ordinateur')
class WakeSpotter:
    def __init__(self,phrases=PHRASES):
        sp=sentencepiece.SentencePieceProcessor(model_file=str(DIR/'bpe.model'))
        path=DIR/'murloc-keywords.txt'
        lines=[' '.join(sp.encode(p,out_type=str))+' :2.0 #0.14 @'+p.replace(' ','_') for p in phrases]
        path.write_text('\n'.join(lines)+'\n',encoding='utf-8')
        self.model=sherpa_onnx.KeywordSpotter(tokens=str(DIR/'tokens.txt'),encoder=str(DIR/f'encoder-{STEM}.int8.onnx'),decoder=str(DIR/f'decoder-{STEM}.onnx'),joiner=str(DIR/f'joiner-{STEM}.int8.onnx'),keywords_file=str(path),num_threads=1)
    def stream(self):return self.model.create_stream()
    def feed(self,stream,raw):
        samples=np.frombuffer(raw,dtype='<i2').astype(np.float32)/32768
        stream.accept_waveform(16000,samples)
        while self.model.is_ready(stream):
            self.model.decode_stream(stream)
            result=self.model.keyword_spotter.get_result(stream)
            if result.keyword:return (result.keyword,list(result.timestamps))
        return None
