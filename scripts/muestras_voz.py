"""Genera la misma locución con cada voz de modelos/ para compararlas (salida/muestras/*.mp3)."""
import json, os, subprocess, sys, wave
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import render_reels as r  # noqa: E402
from piper import PiperVoice  # noqa: E402

TEXTO = [
    "Gabi McComb pasó de la jaula al oro mundial en seis días.",
    "El seis de diciembre ganó una pelea de MMA por armbar en el primer round.",
    "Seis días después, ganó el Mundial no-gi de la IBJJF en Las Vegas.",
    "Pelea de MMA y Mundial en la misma semana. ¿Quién se anima?",
    "¡Síguenos en BJJ DUMP!",
]
salida = Path("salida/muestras"); salida.mkdir(parents=True, exist_ok=True)
for onnx in sorted(Path("modelos").glob("*.onnx")):
    voz = PiperVoice.load(str(onnx))
    n = json.loads(Path(str(onnx) + ".json").read_text()).get("num_speakers", 1)
    for hablante in range(min(n, 2)):
        os.environ["VOZ_HABLANTE"] = str(hablante) if n > 1 else ""
        r.VOZ_HABLANTE = os.environ["VOZ_HABLANTE"] or None
        partes = []
        for t in TEXTO:
            partes += [r.sintetizar(t, voz), np.zeros(int(0.45 * r.SR), dtype=np.float32)]
        audio = (np.concatenate(partes) * 32767).astype(np.int16)
        nombre = onnx.stem + (f"-voz{hablante + 1}" if n > 1 else "")
        wav = salida / f"{nombre}.wav"
        with wave.open(str(wav), "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(r.SR); w.writeframes(audio.tobytes())
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(wav), "-b:a", "128k", str(wav.with_suffix(".mp3"))], check=True)
        wav.unlink()
        print("✓", nombre)
