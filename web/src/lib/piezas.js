// Lee las piezas aprobadas del repo (../aprobadas) y las imágenes de carrusel (public/carruseles)
import fs from "node:fs";
import path from "node:path";
import { marked } from "marked";

const RAIZ = path.resolve(process.cwd(), "..");
const APROBADAS = path.join(RAIZ, "aprobadas");
const CARRUSELES = path.join(process.cwd(), "public", "carruseles");
const PORTADAS = path.join(process.cwd(), "public", "portadas");

export const SECCIONES = {
  results: { nombre: "Resultados", desc: "Podios y resultados de los torneos que importan." },
  news: { nombre: "Noticias", desc: "Lo que pasa en el BJJ y el grappling internacional." },
  beef: { nombre: "Polémicas", desc: "Las polémicas del ambiente, con las citas y las fuentes." },
  subs: { nombre: "Sumisiones", desc: "Las finalizaciones más raras y espectaculares." },
  ref: { nombre: "Arbitraje", desc: "Decisiones discutidas y reglas que nadie entiende." },
  gym: { nombre: "Humor", desc: "Lo que pasa en todas las academias del mundo." },
  mattalk: { nombre: "Historias", desc: "Perfiles, historias y datos curiosos del BJJ." },
};

export const url = (p = "") => `${import.meta.env.BASE_URL.replace(/\/$/, "")}/${p.replace(/^\//, "")}`;

function slides(id) {
  const dir = path.join(CARRUSELES, id);
  if (!fs.existsSync(dir)) return [];
  return fs.readdirSync(dir).filter((f) => f.endsWith(".png")).sort().map((f) => url(`carruseles/${id}/${f}`));
}

function portada(id) {
  return fs.existsSync(path.join(PORTADAS, `${id}.jpg`)) ? url(`portadas/${id}.jpg`) : null;
}

export function fechaCorta(iso) {
  const [a, m, d] = iso.split("-").map(Number);
  return `${d} ${["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"][m - 1]} ${a}`;
}

export function fechaLarga(iso) {
  const [a, m, d] = iso.split("-").map(Number);
  const meses = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"];
  return `${d} de ${meses[m - 1]} de ${a}`;
}

let cache;
export function piezas() {
  if (cache) return cache;
  const archivos = fs.existsSync(APROBADAS) ? fs.readdirSync(APROBADAS).filter((f) => f.endsWith(".json")) : [];
  cache = archivos
    .map((f) => JSON.parse(fs.readFileSync(path.join(APROBADAS, f), "utf-8")))
    .map((p) => ({ ...p, html: marked.parse(p.cuerpo), slides: slides(p.id), portada: portada(p.id), sec: SECCIONES[p.seccion] }))
    .sort((a, b) => (a.fecha === b.fecha ? a.id.localeCompare(b.id) : b.fecha.localeCompare(a.fecha)));
  return cache;
}
