# Voice mock tools (v0.39)
Test the microphone WITHOUT a microphone: real speech audio is made with espeak-ng, played into the page as the "microphone",
and a word-list recogniser stands in for Whisper. The real ShortsForge server answers the chat.

    pip install playwright espeakng-loader pocketsphinx && playwright install chromium
    python -m shortsforge            # prints the address with ?t=TOKEN
    SF_URL="http://127.0.0.1:PORT/?t=TOKEN" python tools/voice_mock/voice_mock.py

`voice_mock.py` checks: mic turns LISTENING, silence sends nothing, command 1, Forge's own voice is ignored, commands 2 and 3 in a
row, speaking over Forge stops it and sends the new words, a noise burst runs nothing (11 checks).
`split_probe.py` drags the editor divider and prints the sizes. `tts.py` makes speech, `jsgf.py` is the stand-in recogniser.
HONEST LIMIT: the stand-in only knows a small list of phrases, so this tests the audio pipeline, not Whisper's accuracy.
