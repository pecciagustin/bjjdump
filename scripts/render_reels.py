"""Genera reels animados (MP4 1080x1920, 30 fps) de las piezas aprobadas recientes.

Cada reel se arma con escenas animadas (plantillas/reel-animado.html): gancho con palabras que golpean,
duelo VS, datos que cuentan, frases tipo karaoke, pregunta y cierre con el logo. Lleva voz en off
(Piper, en español), una base musical y efectos generados aquí mismo (sin derechos de terceros).

Las escenas salen de pieza["reel"]["escenas"]. Si la pieza solo trae reel.guion, se arma un reel básico.

Uso:
    python scripts/render_reels.py [<id> ...]

Variables de entorno:
    PIPER_MODELO      modelo .onnx de Piper (por defecto modelos/es_ES-davefx-medium.onnx)
    MAX_DIAS          solo piezas de los últimos N días (por defecto 2)
    PERMITIR_SIN_VOZ  si es 1 y no hay modelo, genera el reel solo con música (para previsualizar)

Salida: salida/reels/<id>.mp4 y salida/reels/<id>.jpg
"""
import datetime as dt
import json
import os
import shutil
import subprocess
import sys
import tempfile
import re
import wave
from pathlib import Path

import numpy as np
from playwright.sync_api import sync_playwright

RAIZ = Path(__file__).resolve().parent.parent
APROBADAS = RAIZ / "aprobadas"
PLANTILLA = RAIZ / "plantillas" / "reel-animado.html"
SALIDA = RAIZ / "salida" / "reels"
MODELO = Path(os.environ.get("PIPER_MODELO", RAIZ / "modelos" / "es_ES-davefx-medium.onnx"))
MAX_DIAS = int(os.environ.get("MAX_DIAS", "2"))
SIN_VOZ = os.environ.get("PERMITIR_SIN_VOZ") == "1"
FPS = 30
SR = 44100
CIERRE_VOZ = "¡Síguenos en BJJ DUMP!"


# ---------- guion ----------

def escenas_de(p: dict) -> list[dict]:
    reel = p.get("reel") or {}
    if reel.get("escenas"):
        escenas = [dict(e) for e in reel["escenas"]]
    else:  # reel básico a partir del guion
        portada = next((s for s in p["carrusel"]["slides"] if s.get("tipo") == "portada"), {})
        escenas = [{"tipo": "gancho", "texto": portada.get("titulo") or p["titular"], "kicker": portada.get("kicker", ""), "voz": p["titular"]}]
        escenas += [{"tipo": "frase", "texto": g} for g in reel.get("guion", [])]
    if escenas[-1]["tipo"] != "cierre":
        escenas.append({"tipo": "cierre"})
    for e in escenas:
        if not e.get("voz"):
            if e["tipo"] == "vs":
                e["voz"] = f"{e['a']} contra {e['b']}."
            elif e["tipo"] == "cierre":
                e["voz"] = CIERRE_VOZ
            elif e["tipo"] == "dato":
                e["voz"] = e.get("texto", "")
            elif e["tipo"] == "podio":
                e["voz"] = ", ".join(f"{f['medalla']}: {f['nombre']}" for f in e.get("filas", []))
            else:
                e["voz"] = e.get("texto", "").replace("*", "")
    return escenas


def palabras(e: dict) -> int:
    return len(str(e.get("texto", "")).split())


def duracion_minima(e: dict) -> float:
    return {
        "gancho": 0.15 + 0.2 * palabras(e) + 0.75,
        "vs": 2.2,
        "dato": 1.9,
        "podio": 2.2,
        "pregunta": 0.1 + 0.16 * palabras(e) + 1.2,
        "cierre": 2.3,
    }.get(e["tipo"], 1.4)


INICIO_VOZ = {"gancho": 0.15, "cierre": 0.35}


# ---------- audio ----------

PRONUNCIACION = {k: v for k, v in json.loads((RAIZ / "config" / "pronunciacion.json").read_text(encoding="utf-8")).items() if not k.startswith("_")}
# ajustes de la voz (se pueden cambiar sin tocar código)
VOZ_RITMO = float(os.environ.get("VOZ_RITMO", "0.95"))       # >1 más lento, <1 más rápido
VOZ_EXPRESION = float(os.environ.get("VOZ_EXPRESION", "0.8"))  # variación de entonación (Piper: 0.667)
VOZ_CADENCIA = float(os.environ.get("VOZ_CADENCIA", "0.95"))  # variación de duración de sílabas (Piper: 0.8)
VOZ_HABLANTE = os.environ.get("VOZ_HABLANTE")                  # para modelos con varias voces
PAUSA_FRASE = 0.16


def pronunciar(texto: str) -> str:
    """Reescribe siglas y palabras en inglés tal como deben sonar en español."""
    t = texto.replace("*", "")
    for k in sorted(PRONUNCIACION, key=len, reverse=True):
        t = re.sub(rf"(?<![\w@]){re.escape(k)}(?!\w)", PRONUNCIACION[k], t, flags=re.IGNORECASE)
    t = re.sub(r"(\d+)\s*-\s*(\d+)", r"\1 a \2", t)  # marcadores: 5-3 -> 5 a 3
    return t


def frases(texto: str) -> list[str]:
    # una frase por síntesis: Piper entona mejor el final de cada oración (sube en las preguntas)
    partes = re.findall(r"[¿¡]?[^.!?]+[.!?]*", texto)
    return [p.strip() for p in partes if p.strip()]


def recortar(x: np.ndarray, umbral=0.01) -> np.ndarray:
    idx = np.where(np.abs(x) > umbral)[0]
    if len(idx) == 0:
        return x
    a, b = max(0, idx[0] - 400), min(len(x), idx[-1] + 2000)
    return x[a:b]


def sintetizar(texto: str, voice) -> np.ndarray:
    texto = pronunciar(texto)
    if voice is None:
        n = max(1.2, len(texto.split()) / 2.7)
        return np.zeros(int(n * SR), dtype=np.float32)
    from piper import SynthesisConfig

    cfg = SynthesisConfig(length_scale=VOZ_RITMO, noise_scale=VOZ_EXPRESION, noise_w_scale=VOZ_CADENCIA,
                          speaker_id=int(VOZ_HABLANTE) if VOZ_HABLANTE else None)
    trozos = []
    for fr in frases(texto):
        with tempfile.NamedTemporaryFile(suffix=".wav") as f:
            with wave.open(f.name, "wb") as wf:
                voice.synthesize_wav(fr, wf, syn_config=cfg)
            with wave.open(f.name, "rb") as wf:
                sr = wf.getframerate()
                datos = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32) / 32768
        x_nuevo = np.linspace(0, len(datos) - 1, int(len(datos) * SR / sr))  # remuestreo a 44,1 kHz
        trozos.append(recortar(np.interp(x_nuevo, np.arange(len(datos)), datos).astype(np.float32)))
        trozos.append(np.zeros(int(PAUSA_FRASE * SR), dtype=np.float32))
    voz = np.concatenate(trozos[:-1]) if trozos else np.zeros(1, dtype=np.float32)
    # un poco de presencia: realce suave de medios-agudos y normalizado
    realce = np.concatenate([[0], np.diff(voz)]) * 0.35
    voz = voz + realce
    pico = np.max(np.abs(voz)) or 1
    return (voz / pico * 0.9).astype(np.float32)


RNG = np.random.default_rng(7)


def env(n, ataque, caida):
    t = np.arange(n) / SR
    return np.minimum(1, t / max(ataque, 1e-4)) * np.exp(-t * caida)


def bombo(n=int(0.35 * SR)):
    t = np.arange(n) / SR
    f = 45 + 75 * np.exp(-t * 28)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * env(n, 0.002, 14)


def palmada(n=int(0.18 * SR)):
    r = RNG.standard_normal(n)
    r = np.diff(r, prepend=0)
    return r * env(n, 0.001, 24) * 0.35


def charles(n=int(0.05 * SR)):
    r = np.diff(np.diff(RNG.standard_normal(n), prepend=0), prepend=0)
    return r * env(n, 0.0005, 70) * 0.08


def bajo(freq, n=int(0.45 * SR)):
    t = np.arange(n) / SR
    s = np.sin(2 * np.pi * freq * t) + 0.3 * np.sin(2 * np.pi * freq * 2 * t)
    return s * env(n, 0.01, 5) * 0.45


def whoosh(n=int(0.55 * SR)):
    r = RNG.standard_normal(n)
    out = np.zeros(n)
    for i in range(0, n, 512):  # filtro que se abre: ventana de promedio cada vez más corta
        w = int(40 - 36 * (i / n)) or 1
        seg = r[i:i + 512]
        out[i:i + len(seg)] = np.convolve(seg, np.ones(w) / w, mode="same")
    t = np.arange(n) / n
    return out * np.sin(np.pi * t) ** 2 * 0.9


def impacto(n=int(0.9 * SR)):
    t = np.arange(n) / SR
    s = np.sin(2 * np.pi * (38 + 40 * np.exp(-t * 10)) * t) * env(n, 0.001, 5)
    s[: int(0.06 * SR)] += RNG.standard_normal(int(0.06 * SR)) * env(int(0.06 * SR), 0.0005, 50) * 0.6
    return s * 0.9


def sumar(dest, señal, en_seg, vol=1.0):
    i = int(en_seg * SR)
    if i >= len(dest):
        return
    fin = min(len(dest), i + len(señal))
    dest[i:fin] += señal[: fin - i] * vol


def musica(total: float) -> np.ndarray:
    n = int(total * SR) + SR
    m = np.zeros(n, dtype=np.float64)
    beat = 60 / 112
    notas = [55.0, 55.0, 43.65, 49.0]  # La, La, Fa, Sol
    t = 0.0
    k = 0
    while t < total:
        sumar(m, bombo(), t, 0.9 if k % 2 == 0 else 0.6)
        if k % 2 == 1:
            sumar(m, palmada(), t, 1.0)
        sumar(m, charles(), t + beat / 2, 1.0)
        if k % 4 == 0:
            sumar(m, bajo(notas[(k // 4) % 4]), t, 1.0)
        t += beat
        k += 1
    # colchón grave suave
    tt = np.arange(n) / SR
    pad = sum(np.sin(2 * np.pi * f * tt) for f in (110, 130.81, 164.81)) * 0.025 * (0.6 + 0.4 * np.sin(2 * np.pi * 0.25 * tt))
    m += pad
    # fundido de entrada y salida
    fade = int(0.4 * SR)
    m[:fade] *= np.linspace(0, 1, fade)
    fin = int(total * SR)
    m[fin - int(0.8 * SR):fin] *= np.linspace(1, 0, int(0.8 * SR))
    m[fin:] = 0
    return m


def mezcla(total: float, escenas: list[dict], voces: list[np.ndarray]) -> np.ndarray:
    n = int(total * SR) + SR
    voz = np.zeros(n)
    sfx = np.zeros(n)
    for e, v in zip(escenas, voces):
        sumar(voz, v, e["inicio"] + INICIO_VOZ.get(e["tipo"], 0.1))
        if e["inicio"] > 0:
            sumar(sfx, whoosh(), e["inicio"] - 0.3, 0.5)
        if e["tipo"] == "vs":
            sumar(sfx, impacto(), e["inicio"] + 0.93, 0.9)
        if e["tipo"] == "dato":
            sumar(sfx, impacto(), e["inicio"] + 0.84, 0.6)
        if e["tipo"] == "gancho":
            sumar(sfx, impacto(), e["inicio"] + 0.15 + 0.2 * palabras(e), 0.7)
    m = musica(total)[:n]
    # la música baja cuando habla la voz (sidechain)
    nivel = np.convolve(np.abs(voz), np.ones(4410) / 4410, mode="same")
    duck = 1 - 0.55 * np.clip(nivel / (nivel.max() + 1e-9) * 3, 0, 1)
    final = voz * 1.0 + m * 0.32 * duck + sfx * 0.45
    final = final[: int(total * SR)]
    pico = np.max(np.abs(final)) or 1
    return (final / pico * 0.89).astype(np.float32)


def escribir_wav(ruta: Path, datos: np.ndarray) -> None:
    with wave.open(str(ruta), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes((datos * 32767).astype(np.int16).tobytes())


# ---------- video ----------

def renderizar(p: dict, pagina, voice) -> Path:
    escenas = escenas_de(p)
    voces = [sintetizar(e["voz"], voice) for e in escenas]
    t = 0.0
    for e, v in zip(escenas, voces):
        e["voz_dur"] = len(v) / SR
        e["dur"] = round(max(duracion_minima(e), INICIO_VOZ.get(e["tipo"], 0.1) + e["voz_dur"] + 0.3), 3)
        e["inicio"] = round(t, 3)
        t += e["dur"]
    total = round(t, 3)

    eco = (p.get("reel") or {}).get("eco") or next((s.get("titulo") for s in p["carrusel"]["slides"] if s.get("tipo") == "portada"), "BJJ DUMP")
    pagina.evaluate("d => window.preparar(d)", {"seccion": p["seccion"], "escenas": escenas, "total": total, "eco": eco})
    pagina.evaluate("document.fonts.ready")

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        audio = tmp / "audio.wav"
        escribir_wav(audio, mezcla(total, escenas, voces))
        destino = SALIDA / f"{p['id']}.mp4"
        ff = subprocess.Popen(
            ["ffmpeg", "-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", str(FPS), "-c:v", "mjpeg", "-i", "-",
             "-i", str(audio), "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
             "-pix_fmt", "yuv420p", "-r", str(FPS), "-c:a", "aac", "-b:a", "160k", "-ar", str(SR), "-shortest",
             "-movflags", "+faststart", str(destino)],
            stdin=subprocess.PIPE,
        )
        cuadros = int(total * FPS)
        portada_t = escenas[0]["inicio"] + min(escenas[0]["dur"] - 0.1, 0.15 + 0.2 * palabras(escenas[0]) + 0.4)
        for i in range(cuadros):
            ts = i / FPS
            pagina.evaluate("t => window.frame(t)", ts)
            ff.stdin.write(pagina.screenshot(type="jpeg", quality=90))
        ff.stdin.close()
        if ff.wait() != 0:
            raise RuntimeError("ffmpeg falló")
        pagina.evaluate("t => window.frame(t)", portada_t)
        pagina.screenshot(path=str(SALIDA / f"{p['id']}.jpg"), type="jpeg", quality=88)
    print(f"{p['id']}: {len(escenas)} escenas, {total:.1f} s, {cuadros} cuadros")
    return destino


def main(ids: list[str]) -> int:
    hoy = dt.date.today()
    piezas = []
    for archivo in sorted(APROBADAS.glob("*.json")):
        p = json.loads(archivo.read_text(encoding="utf-8"))
        reel = p.get("reel") or {}
        if ids and p["id"] not in ids:
            continue
        if not (reel.get("escenas") or reel.get("guion")):
            continue
        if not ids and (hoy - dt.date.fromisoformat(p["fecha"])).days > MAX_DIAS:
            continue
        piezas.append(p)
    if not piezas:
        print("No hay piezas recientes con reel.")
        return 0

    voice = None
    if MODELO.exists():
        from piper import PiperVoice

        voice = PiperVoice.load(str(MODELO))
    elif not SIN_VOZ:
        print(f"✗ No está el modelo de voz {MODELO}. No se generan reels sin voz (usa PERMITIR_SIN_VOZ=1 para probar).")
        return 1
    else:
        print("⚠ Sin modelo de voz: reels solo con música, para previsualizar.")

    SALIDA.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        nav = pw.chromium.launch()
        pagina = nav.new_page(viewport={"width": 1080, "height": 1920})
        pagina.goto(PLANTILLA.as_uri())
        for p in piezas:
            renderizar(p, pagina, voice)
        nav.close()
    return 0


if __name__ == "__main__":
    if not shutil.which("ffmpeg"):
        sys.exit("✗ Falta ffmpeg")
    sys.exit(main(sys.argv[1:]))
