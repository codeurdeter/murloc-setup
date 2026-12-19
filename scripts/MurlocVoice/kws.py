from pathlib import Path
import numpy as np
import sherpa_onnx, sentencepiece
ROOT=Path(__file__).resolve().parent
DIR=ROOT/'models'/'kws-fr'
STEM='epoch-20-avg-2-chunk-16-left-64'
PHRASES=('hey murloc','hé murloc','et murloc','murloc','bonjour murloc','salut murloc','ordinateur','bonjour ordinateur')
class WakeSpotter:
    def __init__(self,phrases=PHRASES):
        sp=sentencepiece.SentencePieceProcessor(model_file=str(DIR/'bpe.model'))
        path=DIR/'murloc-keywords.txt'
        lines=[' '.join(sp.encode(p,out_type=str))+' :1.5 #0.22 @'+p.replace(' ','_') for p in phrases]
        path.write_text('\n'.join(lines)+'\n',encoding='utf-8')
        self.model=sherpa_onnx.KeywordSpotter(tokens=str(DIR/'tokens.txt'),encoder=str(DIR/f'encoder-{STEM}.int8.onnx'),decoder=str(DIR/f'decoder-{STEM}.onnx'),joiner=str(DIR/f'joiner-{STEM}.int8.onnx'),keywords_file=str(path),num_threads=1)
    def stream(self):return self.model.create_stream()
    def feed(self,stream,raw):
        stream.accept_waveform(16000,np.frombuffer(raw,dtype='<i2').astype(np.float32)/32768)
        while self.model.is_ready(stream):
            self.model.decode_stream(stream)
        result=self.model.get_result(stream)
        if result:self.model.reset_stream(stream)
        return result
