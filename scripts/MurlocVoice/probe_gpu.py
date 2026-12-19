"""Isolated test of the official Large V3 OpenVINO encoder on CPU/GPU.
Does not change the live Whisper backend. Run with the probe venv.
"""
from pathlib import Path
import time, numpy as np, openvino as ov
root=Path(__file__).resolve().parent
model_path=root/'downloads'/'openvino-large-v3'/'openvino_encoder_model.xml'
core=ov.Core()
print('Devices:',core.available_devices,flush=True)
model=core.read_model(str(model_path))
port=model.input(0)
print('Input:',port.partial_shape,flush=True)
# Whisper Large V3 takes 128 mel bins. Use full standard context for a
# hardware feasibility test, not a claim about end-to-end transcription.
shape=[int(d.get_length()) if d.is_static else v for d,v in zip(port.partial_shape,[1,128,3000])]
data=np.random.default_rng(42).normal(-.5,.4,shape).astype(np.float32)
for device in ('GPU','CPU'):
    try:
        t=time.monotonic();compiled=core.compile_model(model,device)
        print(device,'compile seconds',round(time.monotonic()-t,2),flush=True)
        for i in range(2):
            t=time.monotonic();result=compiled([data])
            print(device,'encoder',i+1,round(time.monotonic()-t,3),'seconds',flush=True)
        del compiled
    except Exception as e:print(device,'failed',str(e),flush=True)
