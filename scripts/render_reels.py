"""Genera los reels (MP4 1080x1920, voz en off) de las piezas aprobadas recientes que tienen guion.

Por cada pieza: escena de gancho (titular corto) + una escena por frase del guion + cierre.
La voz es Piper (voz en español); cada escena dura lo que dura su frase.

Uso:
    python scripts/render_reels.py [<id> ...]

Variables de entorno:
    PIPER_MODELO      ruta del modelo .onnx de Piper (por defecto modelos/es_ES-davefx-medium.onnx)
    MAX_DIAS          solo piezas de los últimos N días (por defecto 2)
    PERMITIR_SIN_VOZ  si es 1 y no hay modelo, genera el video mudo (solo para previsualizar)

Salida: salida/reels/<id>.mp4 y salida/reels/<id>.jpg (portada del reel)
"""
import datetime as dt
import json
import os
import shutil
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

from playwright.sync_api import sync_playwright

RAIZ = Path(__file__).resolve().parent.parent
APROBADAS = RAIZ / "aprobadas"
PLANTILLA = RAIZ / "plantillas" / "reel.html"
SALIDA = RAIZ / "salida" / "reels"
MODELO = Path(os.environ.get("PIPER_MODELO", RAIZ / "modelos" / "es_ES-davefx-medium.onnx"))
MAX_DIAS = int(os.environ.get("MAX_DIAS", "2"))
SIN_VOZ = os.environ.get("PERMITIR_SIN_VOZ") == "1"
FPS = 30
PAUSA = 0.45  # silencio al final de cada frase, en segundos
CIERRE_VOZ = "Síguenos en BJJ DUMP para más noticias de jiu-jitsu."


def escenas_de(p: dict) -> list[dict]:
    portada = next((s for s in p["carrusel"]["slides"] if s.get("tipo") == "portada"), {})
    guion = [g.strip() for g in (p.get("reel") or {}).get("guion", []) if g.strip()]
    fuente = next((s.get("fuente") for s in p["carrusel"]["slides"] if s.get("tipo") == "cierre" and s.get("fuente")), "")
    escenas = [{"tipo": "hook", "texto": portada.get("titulo") or p["titular"], "kicker": portada.get("kicker", ""), "voz": p["titular"]}]
    escenas += [{"tipo": "linea", "texto": g, "voz": g} for g in guion]
    escenas.append({"tipo": "cta", "texto": "Más en BJJ DUMP", "fuente": fuente, "voz": CIERRE_VOZ})
    return escenas


def voz(texto: str, destino: Path, voice) -> float:
    """Sintetiza la frase y devuelve su duración en segundos."""
    if voice is None:
        palabras = len(texto.split())
        return max(1.6, palabras / 2.6)
    from piper import SynthesisConfig

    with wave.open(str(destino), "wb") as wf:
        voice.synthesize_wav(texto, wf, syn_config=SynthesisConfig(length_scale=0.92))
    with wave.open(str(destino), "rb") as wf:
        return wf.getnframes() / wf.getframerate()


def segmento(imagen: Path, audio: Path | None, dur: float, destino: Path) -> None:
    frames = int(round(dur * FPS))
    zoom = f"zoompan=z='min(1+0.05*on/{frames},1.05)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s=1080x1920:fps={FPS}"
    vf = f"{zoom},fade=t=in:st=0:d=0.12,fade=t=out:st={dur - 0.12:.3f}:d=0.12,format=yuv420p"
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-framerate", str(FPS), "-t", f"{dur:.3f}", "-i", str(imagen)]
    if audio:
        cmd += ["-i", str(audio), "-filter_complex", f"[0:v]{vf}[v];[1:a]aresample=44100,apad,atrim=0:{dur:.3f}[a]", "-map", "[v]", "-map", "[a]"]
    else:
        cmd += ["-f", "lavfi", "-t", f"{dur:.3f}", "-i", "anullsrc=r=44100:cl=mono", "-filter_complex", f"[0:v]{vf}[v]", "-map", "[v]", "-map", "1:a"]
    cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-r", str(FPS), "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-ac", "1", "-t", f"{dur:.3f}", str(destino)]
    subprocess.run(cmd, check=True)


def main(ids: list[str]) -> int:
    hoy = dt.date.today()
    piezas = []
    for archivo in sorted(APROBADAS.glob("*.json")):
        p = json.loads(archivo.read_text(encoding="utf-8"))
        if ids and p["id"] not in ids:
            continue
        if not (p.get("reel") or {}).get("guion"):
            continue
        if not ids and (hoy - dt.date.fromisoformat(p["fecha"])).days > MAX_DIAS:
            continue
        piezas.append(p)
    if not piezas:
        print("No hay piezas recientes con guion de reel.")
        return 0

    voice = None
    if MODELO.exists():
        from piper import PiperVoice

        voice = PiperVoice.load(str(MODELO))
    elif not SIN_VOZ:
        print(f"✗ No está el modelo de voz {MODELO}. No se generan reels mudos (usa PERMITIR_SIN_VOZ=1 para probar).")
        return 1
    else:
        print("⚠ Sin modelo de voz: se generan reels MUDOS solo para previsualizar.")

    SALIDA.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        nav = pw.chromium.launch()
        pagina = nav.new_page(viewport={"width": 1080, "height": 1920})
        pagina.goto(PLANTILLA.as_uri())
        for p in piezas:
            escenas = escenas_de(p)
            with tempfile.TemporaryDirectory() as tmp:
                tmp = Path(tmp)
                pagina.evaluate("([s, e]) => window.dibujar(s, e)", [p["seccion"], escenas])
                pagina.evaluate("document.fonts.ready")
                secciones = pagina.locator("section.e")
                partes = []
                for i, e in enumerate(escenas):
                    img = tmp / f"{i:02d}.png"
                    secciones.nth(i).screenshot(path=str(img))
                    wav = tmp / f"{i:02d}.wav"
                    dur = voz(e["voz"], wav, voice) + PAUSA
                    seg = tmp / f"{i:02d}.mp4"
                    segmento(img, wav if voice else None, dur, seg)
                    partes.append(seg)
                    if i == 0:
                        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(img), "-q:v", "3", str(SALIDA / f"{p['id']}.jpg")], check=True)
                lista = tmp / "lista.txt"
                lista.write_text("".join(f"file '{x}'\n" for x in partes))
                destino = SALIDA / f"{p['id']}.mp4"
                subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lista),
                                "-c", "copy", "-movflags", "+faststart", str(destino)], check=True)
                dur_total = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(destino)],
                                                 capture_output=True, text=True, check=True).stdout)
                print(f"{p['id']}: {len(escenas)} escenas, {dur_total:.1f} s")
        nav.close()
    return 0


if __name__ == "__main__":
    if not shutil.which("ffmpeg"):
        sys.exit("✗ Falta ffmpeg")
    sys.exit(main(sys.argv[1:]))
