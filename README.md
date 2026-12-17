# BJJ DUMP

Medio de BJJ internacional en español, 100% automatizado y con costo 0 €.

- **Claude** (tareas programadas de la suscripción Pro) busca, verifica, redacta y edita.
- **GitHub Actions + GitHub Pages** renderizan, publican y alojan. Gratis con repo público.

## Cómo fluye una pieza

```
Redacción (Claude, 8:40)  →  pendientes/
Edición   (Claude, 9:10)  →  aprobadas/  o  descartadas/   + registro/
GitHub Actions            →  web (sin carrusel) + Instagram: carruseles (~10, ~14, ~19 h) y reels (~11:35, ~20:05 h)
```

## Estructura

| Carpeta | Qué hay |
|---|---|
| `config/` | `voz.md`, `reglas.md`, `fuentes.md`, `pieza.schema.json` |
| `prompts/` | Textos de las dos tareas programadas y el prompt para Claude Code |
| `pendientes/` | Piezas redactadas, sin revisar |
| `aprobadas/` | Piezas aprobadas por la Edición (listas para publicar) |
| `descartadas/` | Piezas rechazadas, con el motivo en el campo `editor` |
| `registro/` | Una línea por pieza procesada, por mes |
| `plantillas/` | Plantillas HTML: carrusel (1080×1350), portada web (1200×750) y reel (1080×1920), con fuentes y logo (`marca/`) |
| `scripts/` | `render_carrusel.py`: aprobadas → PNG |
| `salida/` | PNG generados (no se versiona) |
| `web/` | Web en Astro; lee `aprobadas/` y los carruseles |
| `tests/` | Tests del filtro de lista negra |

## Probar en local

```bash
pip install playwright && playwright install chromium
# fuente Inter: en Linux `sudo apt install fonts-inter`; en Mac, instalar Inter desde rsms.me/inter
python scripts/render_carrusel.py
```

## Pausa

Si existe un archivo `PAUSA` en la raíz, ninguna tarea redacta ni publica.

## Estado

- [x] Configuración editorial (voz, reglas, fuentes, esquema)
- [x] Prompts de Redacción y Edición
- [x] Plantillas de carrusel + render
- [x] Primera tanda real (17/12/2026): 5 piezas aprobadas
- [x] Web (Astro + GitHub Pages): https://pecciagustin.github.io/bjjdump
- [x] Workflows de GitHub Actions (publicar web, validar piezas)
- [x] Filtro de lista negra + tests
- [x] Publicación en Instagram (workflow listo; se activa con los secrets IG_TOKEN —token de usuario del sistema, no caduca— e IG_USER_ID)
- [x] Reels automáticos (escenas HTML + voz Piper + ffmpeg), publicados ~11:35 y ~20:05
- [x] Tareas programadas: Redacción 8:40 y Edición 9:10 (Madrid)
