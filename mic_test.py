import sounddevice as sd
import numpy as np
import time
import torch

print("=== INPUT DEVICES ===")
for i, d in enumerate(sd.query_devices()):
    if d['max_input_channels'] > 0:
        print(f"[{i}] {d['name']} | ch={d['max_input_channels']} | sr={int(d['default_samplerate'])}")

print()
print("Default input device index:", sd.default.device)
print()

# Load VAD
from silero_vad import load_silero_vad
vad = load_silero_vad()

SAMPLE_RATE = 16000
CHUNK_MS = 64
chunk_samples = int(SAMPLE_RATE * CHUNK_MS / 1000)  # 1024

print(f"Chunk size: {chunk_samples} samples ({CHUNK_MS}ms)")
print()
print("=== LIVE MIC TEST — Speak now (10 seconds) ===")
print("Watch the VAD score. Silence=~0.0, Speech should be > 0.3")
print()

results = []

def callback(indata, frames, time_info, status):
    chunk = indata[:, 0].copy()
    tensor = torch.from_numpy(chunk).float()
    try:
        with torch.no_grad():
            score = vad(tensor, SAMPLE_RATE)
        val = float(score.item())
        results.append(val)
        bar = "█" * int(val * 20)
        label = "SPEECH!" if val > 0.5 else ("maybe" if val > 0.2 else "silent")
        print(f"  VAD: {val:.3f}  [{bar:<20}]  {label}")
    except Exception as e:
        print(f"  VAD error: {e}")

with sd.InputStream(samplerate=SAMPLE_RATE, channels=1, dtype="float32",
                    blocksize=chunk_samples, callback=callback):
    time.sleep(10)

print()
print(f"Max score seen: {max(results):.3f}")
print(f"Mean score: {sum(results)/len(results):.3f}")
print()
if max(results) > 0.5:
    print("✅ Microphone working correctly. VAD can hear your voice.")
elif max(results) > 0.1:
    print("⚠️  Microphone captures sound but VAD score is low.")
    print("    Fix: Lower VAD_THRESHOLD in config.py to 0.3")
else:
    print("❌ No audio signal detected at all.")
    print("    Fix: Wrong microphone device selected.")
