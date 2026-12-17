# Prompts para Claude Code — BJJ DUMP

> Fase 2 (web, workflows, filtro) **ya está hecha** (17/12/2026). Sigue con la fase 3, más abajo.

## Fase 2 (hecha, se deja como referencia)

```
Este repo es BJJ DUMP, un medio de BJJ en español 100% automatizado y con costo 0 €. Lee primero README.md, config/ y prompts/.

Regla principal: nada de servicios de pago ni de la API de Claude. El contenido lo escriben tareas programadas de Claude que hacen commit a este repo; todo lo demás corre en GitHub Actions y GitHub Pages (repo público).

Ya existe y funciona: config/, prompts/redaccion.md, prompts/edicion.md, plantillas/carrusel.html y scripts/render_carrusel.py, con 5 piezas reales en aprobadas/. No cambies el formato de las piezas (config/pieza.schema.json) sin preguntarme.

Tareas de esta sesión, en orden; para y muéstrame el resultado después de cada una:

1. Web con Astro en /web, sitio estático en español:
   - Portada con las últimas piezas de aprobadas/ (titular, bajada, sección, fecha, portada del carrusel).
   - Una página por pieza (/<id>) con el cuerpo en Markdown, las slides del carrusel y la lista de fuentes con enlaces.
   - Una página por sección (/results, /news, /gym...).
   - Feed RSS.
   - Estética coherente con plantillas/carrusel.html (fondo oscuro, Inter Display, color por sección).
   - Funciona en https://pecciagustin.github.io/bjjdump (base path configurable para un dominio futuro).

2. Workflow .github/workflows/publicar.yml, que corre con cada push que toque aprobadas/:
   - Si existe PAUSA, termina.
   - Instala fonts-inter y Playwright, ejecuta scripts/render_carrusel.py, construye la web con los PNG y despliega en GitHub Pages.
   - Valida cada pieza contra config/pieza.schema.json y falla si alguna no cumple.

3. Filtro de lista negra (scripts/filtro.py) que corre antes de publicar: bloquea piezas con términos de morbo o con datos que parezcan de menores (nombres completos + edad < 18, "niño", "niña", "juvenil" junto a un nombre). Tests en tests/ con casos de muertes, menores y acusaciones.

4. Workflow de validación en pull requests y pushes a pendientes/: valida el JSON contra el esquema.

Todavía NO hagas la publicación en Instagram ni los reels: van en la siguiente sesión. Antes de usar cualquier servicio externo, confirma que sea gratis y pregúntame.
```

## Siguiente sesión (fase 3)

```
Sigue con BJJ DUMP. Ahora:
1. Workflow de Instagram: con cada pieza nueva en aprobadas/, sube el carrusel con la Instagram Content Publishing API usando las URLs públicas de GitHub Pages, con is_ai_generated=true. Token en GitHub Secrets (IG_TOKEN, IG_USER_ID). Workflow semanal que renueva el token de larga duración.
2. Bot de Telegram (gratis): resumen diario de lo publicado y lo descartado, y comando /pausa que crea el archivo PAUSA en el repo.
3. Reels con Remotion: plantilla "titular" que lee reel.guion de la pieza, voz con Piper (español), subtítulos quemados, 1080x1920. Render en Actions.
Explícame paso a paso cómo crear la app de Meta en modo desarrollo antes de escribir el workflow.
```
