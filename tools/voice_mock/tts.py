# Offline text-to-speech with espeak-ng (from the pip package espeakng-loader). Makes real speech audio for mic tests.
import ctypes, wave, sys, espeakng_loader, array
lib = ctypes.CDLL(espeakng_loader.get_library_path())
CB = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.POINTER(ctypes.c_short), ctypes.c_int, ctypes.c_void_p)
buf = array.array('h')
def cb(wav, n, ev):
    if wav and n > 0: buf.extend(wav[i] for i in range(n))
    return 0
_cb = CB(cb)
lib.espeak_Initialize.restype = ctypes.c_int
rate = lib.espeak_Initialize(1, 0, espeakng_loader.get_data_path().encode(), 0)
lib.espeak_SetSynthCallback(_cb)
lib.espeak_SetVoiceByName(b"en-us")
lib.espeak_SetParameter(1, 150, 0)      # rate (words per minute)
def synth(text):
    buf.__init__('h') if False else None
    del buf[:]
    t = text.encode()
    lib.espeak_Synth(t, len(t) + 1, 0, 1, 0, 0x1, None, None)   # espeakCHARS_UTF8
    lib.espeak_Synchronize()
    return array.array('h', buf), rate
def save(path, text, gap=0.0):
    data, sr = synth(text)
    with wave.open(path, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(data.tobytes())
    return len(data) / sr
if __name__ == '__main__':
    print(save(sys.argv[1], sys.argv[2]))
