"""Publica en Instagram los carruseles de las piezas aprobadas que todavía no se publicaron.

Usa la API de Instagram con inicio de sesión unificado (Graph API de Facebook) y un token de usuario
del sistema del portfolio comercial, que no caduca. Las imágenes tienen que estar en una URL pública:
GitHub Pages las sirve en <BASE_URL>/ig/<id>/NN.jpg.

Variables de entorno:
  IG_TOKEN      token de usuario del sistema con instagram_basic e instagram_content_publish (GitHub Secret)
  IG_USER_ID    id de la cuenta de Instagram (opcional: si falta, se busca solo con IG_USERNAME)
  IG_USERNAME   por defecto bjjdump
  BUSINESS_ID   portfolio comercial dueño de la cuenta (por defecto 622224042113376, Franind)
  IG_API        por defecto https://graph.facebook.com/v26.0
  BASE_URL      por defecto https://pecciagustin.github.io/bjjdump
  MAX_POSTS     máximo de publicaciones por ejecución (por defecto 3)
  MAX_DIAS      no publica piezas con más de estos días (por defecto 2)
  TIPO          carrusel (por defecto) o reel
  DRY_RUN=1     muestra lo que haría, sin llamar a la API

Lleva la cuenta de lo publicado en registro/instagram.json.
"""
import datetime as dt
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
REGISTRO = RAIZ / "registro" / "instagram.json"
API = os.environ.get("IG_API", "https://graph.facebook.com/v26.0").rstrip("/")

TOKEN = os.environ.get("IG_TOKEN", "")
USUARIO = os.environ.get("IG_USER_ID", "")
NOMBRE_IG = os.environ.get("IG_USERNAME", "bjjdump").lstrip("@").lower()
NEGOCIO = os.environ.get("BUSINESS_ID", "622224042113376")
BASE = os.environ.get("BASE_URL", "https://pecciagustin.github.io/bjjdump").rstrip("/")
MAX_POSTS = int(os.environ.get("MAX_POSTS", "3"))
MAX_DIAS = int(os.environ.get("MAX_DIAS", "2"))
PRUEBA = os.environ.get("DRY_RUN") == "1"
TIPO = os.environ.get("TIPO", "carrusel")


def llamar(metodo: str, ruta: str, datos: dict | None = None) -> dict:
    datos = dict(datos or {}, access_token=TOKEN)
    cuerpo = urllib.parse.urlencode(datos).encode()
    url = f"{API}/{ruta}"
    if metodo == "GET":
        req = urllib.request.Request(f"{url}?{cuerpo.decode()}")
    else:
        req = urllib.request.Request(url, data=cuerpo, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        detalle = e.read().decode(errors="replace")
        raise RuntimeError(f"{metodo} {ruta} → HTTP {e.code}: {detalle}") from None


def url_publica(url: str) -> bool:
    try:
        with urllib.request.urlopen(urllib.request.Request(url, method="HEAD"), timeout=30) as r:
            return r.status == 200
    except Exception:
        return False


def esperar_contenedor(id_contenedor: str, intentos: int = 30) -> None:
    for _ in range(intentos):
        estado = llamar("GET", id_contenedor, {"fields": "status_code"}).get("status_code")
        if estado == "FINISHED":
            return
        if estado in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"El contenedor {id_contenedor} quedó en estado {estado}")
        time.sleep(4)
    raise RuntimeError(f"El contenedor {id_contenedor} no terminó a tiempo")


def buscar_id_cuenta() -> str:
    """Encuentra el id de la cuenta de Instagram por su nombre de usuario, probando varias rutas de la API."""
    rutas = [
        (f"{NEGOCIO}/instagram_accounts", {"fields": "id,username"}),
        (f"{NEGOCIO}/owned_instagram_accounts", {"fields": "id,username"}),
        ("me/accounts", {"fields": "instagram_business_account{id,username}"}),
    ]
    vistos = []
    for ruta, campos in rutas:
        try:
            datos = llamar("GET", ruta, campos).get("data", [])
        except RuntimeError as e:
            print(f"  (sin acceso a {ruta}: {str(e)[:120]})")
            continue
        for d in datos:
            cuenta = d.get("instagram_business_account", d)
            if cuenta.get("username"):
                vistos.append(cuenta["username"])
            if cuenta.get("username", "").lower() == NOMBRE_IG:
                print(f"  cuenta @{NOMBRE_IG} encontrada: id {cuenta['id']}")
                return cuenta["id"]
    raise RuntimeError(f"no encontré @{NOMBRE_IG} (cuentas visibles: {vistos or 'ninguna'}). Carga IG_USER_ID a mano.")


def caption_de(p: dict) -> str:
    return f"{p['caption'].strip()}\n\n{' '.join(p['hashtags'])}"[:2200]


def publicar(p: dict) -> str:
    total = min(len(p["carrusel"]["slides"]), 10)  # Instagram admite hasta 10 imágenes por carrusel
    urls = [f"{BASE}/ig/{p['id']}/{n:02d}.jpg" for n in range(1, total + 1)]
    if not urls:
        raise RuntimeError("la pieza no tiene slides")
    faltan = [u for u in urls if not url_publica(u)]
    if faltan:
        raise RuntimeError(f"las imágenes todavía no están online: {faltan[0]}")
    if PRUEBA:
        print(f"  [prueba] publicaría {len(urls)} imágenes con caption de {len(caption_de(p))} caracteres")
        return "prueba"

    if len(urls) == 1:
        c = llamar("POST", f"{USUARIO}/media", {"image_url": urls[0], "caption": caption_de(p), "is_ai_generated": "true"})["id"]
    else:
        hijos = [llamar("POST", f"{USUARIO}/media", {"image_url": u, "is_carousel_item": "true"})["id"] for u in urls]
        for h in hijos:
            esperar_contenedor(h)
        c = llamar("POST", f"{USUARIO}/media", {
            "media_type": "CAROUSEL", "children": ",".join(hijos), "caption": caption_de(p), "is_ai_generated": "true",
        })["id"]
    esperar_contenedor(c)
    return llamar("POST", f"{USUARIO}/media_publish", {"creation_id": c})["id"]


def publicar_reel(p: dict) -> str:
    video = f"{BASE}/reels/{p['id']}.mp4"
    portada = f"{BASE}/reels/{p['id']}.jpg"
    if not url_publica(video):
        raise RuntimeError(f"el video todavía no está online: {video}")
    if PRUEBA:
        print(f"  [prueba] publicaría el reel {video}")
        return "prueba"
    datos = {"media_type": "REELS", "video_url": video, "caption": caption_de(p), "share_to_feed": "true", "is_ai_generated": "true"}
    if url_publica(portada):
        datos["cover_url"] = portada
    c = llamar("POST", f"{USUARIO}/media", datos)["id"]
    esperar_contenedor(c, intentos=75)  # el video tarda en procesarse: hasta ~5 minutos
    return llamar("POST", f"{USUARIO}/media_publish", {"creation_id": c})["id"]


def main() -> int:
    if (RAIZ / "PAUSA").exists():
        print("Existe PAUSA: no se publica nada.")
        return 0
    global USUARIO
    if not PRUEBA and not TOKEN:
        print("Instagram no está configurado (falta IG_TOKEN). No se publica nada.")
        return 0
    if TOKEN and not USUARIO:
        try:
            USUARIO = buscar_id_cuenta()
        except RuntimeError as e:
            print(f"✗ {e}")
            return 1

    if TOKEN:
        # comprobación del token y de la cuenta (también en modo prueba)
        try:
            cuenta = llamar("GET", USUARIO, {"fields": "username"})
            print(f"Token válido. Cuenta: @{cuenta.get('username')}")
        except RuntimeError as e:
            print(f"✗ El token no funciona con la cuenta {USUARIO}: {e}")
            return 1

    registro = json.loads(REGISTRO.read_text(encoding="utf-8")) if REGISTRO.exists() else {}
    hoy = dt.date.today()
    pendientes = []
    for archivo in sorted((RAIZ / "aprobadas").glob("*.json")):
        p = json.loads(archivo.read_text(encoding="utf-8"))
        clave = p["id"] if TIPO == "carrusel" else f"{p['id']}#reel"
        if clave in registro:
            continue
        if TIPO == "reel" and not (p.get("reel") or {}).get("guion"):
            continue
        if (hoy - dt.date.fromisoformat(p["fecha"])).days > MAX_DIAS:
            print(f"- {p['id']}: más de {MAX_DIAS} días, no se publica")
            continue
        pendientes.append(p)

    # primero lo serio (noticias y resultados), después el humor
    orden = {"news": 0, "results": 1, "beef": 2, "mattalk": 3, "subs": 4, "ref": 5, "gym": 6}
    pendientes.sort(key=lambda p: (p["fecha"], orden.get(p["seccion"], 9)))

    fallos = 0
    for p in pendientes[:MAX_POSTS]:
        clave = p["id"] if TIPO == "carrusel" else f"{p['id']}#reel"
        print(f"→ {clave}")
        try:
            media = publicar(p) if TIPO == "carrusel" else publicar_reel(p)
        except Exception as e:  # una pieza que falla no frena a las demás
            fallos += 1
            print(f"  ✗ {e}")
            continue
        if not PRUEBA:
            registro[clave] = {"media_id": media, "publicado": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")}
            REGISTRO.write_text(json.dumps(registro, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"  ✓ publicado ({media})")
    if len(pendientes) > MAX_POSTS:
        print(f"Quedan {len(pendientes) - MAX_POSTS} piezas para la próxima ejecución.")
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
