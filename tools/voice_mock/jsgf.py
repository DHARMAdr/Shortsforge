# Constrained recogniser for tests: which of the known command phrases is in this 16 kHz audio?
import pocketsphinx, os, subprocess
import os
S=os.path.dirname(os.path.abspath(__file__))     # work files live next to this script
PHRASES=["open the editor","go to clips","go to create","open settings","zoom in","zoom out","play the video","pause","show my clips","make a short","close the gaps","undo that","hey forge"]
open(S+'/cmd.gram','w').write("#JSGF V1.0;\ngrammar cmd;\npublic <cmd> = "+" | ".join(PHRASES)+" ;\n")
def hear(wav_bytes_16k):
    d=pocketsphinx.Decoder(samprate=16000, jsgf=S+'/cmd.gram')
    d.start_utt(); d.process_raw(wav_bytes_16k,False,True); d.end_utt()
    return d.hyp().hypstr if d.hyp() else ''
def hear_any(data):
    p=subprocess.run(['ffmpeg','-loglevel','error','-i','pipe:0','-ar','16000','-ac','1','-f','s16le','pipe:1'],input=data,capture_output=True)
    return hear(p.stdout)
