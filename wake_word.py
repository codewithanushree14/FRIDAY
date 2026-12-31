import json
import queue
import subprocess
import time
from pathlib import Path

import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from backend.voice import match_wake_phrase, metrics  # noqa: E402

try:
    import sounddevice as sd
    from vosk import Model, KaldiRecognizer
except ImportError as exc:
    raise SystemExit(
        "Voice dependencies missing. Install with: "
        "pip install -r backend/requirements-voice.txt"
    ) from exc

ROOT = Path(__file__).resolve().parent

MODEL_PATH = ROOT / "models" / "vosk-model-small-en-in-0.4"

if not MODEL_PATH.is_dir():
    raise SystemExit(
        "Voice recognition model not found at "
        f"{MODEL_PATH}. Download the Vosk small English (IN) model "
        "and extract it there (see README)."
    )

audio_queue = queue.Queue(maxsize=20)

model = Model(str(MODEL_PATH))
recognizer = KaldiRecognizer(model, 16000)

last_activation = 0


def audio_callback(indata, frames, time_info, status):
    try:
        audio_queue.put_nowait(bytes(indata))
    except queue.Full:
        pass


def launch_friday():
    subprocess.Popen(
        [
            "powershell.exe",
            "-NoProfile",
            "-WindowStyle",
            "Minimized",
            "-ExecutionPolicy",
            "RemoteSigned",
            "-File",
            str(ROOT / "Start_FRIDAY.ps1")
        ],
        cwd=str(ROOT)
    )


print("FRIDAY wake-word listener activated.")
print("Microphone is ON.")
print("Say: Hey FRIDAY")
print("Press Ctrl+C to stop listening.")

try:
    with sd.RawInputStream(
        samplerate=16000,
        blocksize=4000,
        dtype="int16",
        channels=1,
        callback=audio_callback
    ):
        while True:
            data = audio_queue.get()

            if recognizer.AcceptWaveform(data):
                result = json.loads(recognizer.Result())
                text = result.get("text", "")

                if match_wake_phrase(text):
                    metrics.record_wake()
                    now = time.monotonic()

                    if now - last_activation > 10:
                        last_activation = now
                        print("Wake word detected!")
                        launch_friday()

except KeyboardInterrupt:
    print("\nFRIDAY listener stopped.")
    print("Microphone is OFF.")