// Lee las piezas aprobadas del repo (../aprobadas) y las imágenes de carrusel (public/carruseles)
import fs from "node:fs";
import path from "node:path";
import { marked } from "marked";

const RAIZ = path.resolve(process.cwd(), "..");
const APROBADAS = path.join(RAIZ, "aprobadas");
const CARRUSELES = path.join(process.cwd(), "public", "carruseles");

export const SECCIONES = {
  results: { nombre: "Results", color: "#f5c518", desc: "Podios y resultados de los torneos que importan." },
  news: { nombre: "News", color: "#ff5a36", desc: "Lo que pasa en el BJJ y el grappling internacional." },
  beef: { nombre: "Beef Watch", color: "#ff2e63", desc: "Polémicas, con las citas y las fuentes." },
  subs: { nombre: "Sick Subs", color: "#d7ff3a", desc: "Las finalizaciones más raras de la semana." },
  ref: { nombre: "Ref Fails", color: "#b388ff", desc: "Arbitrajes discutidos y reglas absurdas." },
  gym: { nombre: "Gym Culture", color: "#3ddc97", desc: "Lo que pasa en todas las academias." },
  mattalk: { nombre: "Mat Talk", color: "#4fc3f7", desc: "Historias, perfiles y datos curiosos." },
};

export const url = (p = "") => `${import.meta.env.BASE_URL.replace(/\/$/, "")}/${p.replace(/^\//, "")}`;

function slides(id) {
  const dir = path.join(CARRUSELES, id);
  if (!fs.existsSync(dir)) return [];
  return fs.readdirSync(dir).filter((f) => f.endsWith(".png")).sort().map((f) => url(`carruseles/${id}/${f}`));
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
    .map((p) => ({ ...p, html: marked.parse(p.cuerpo), slides: slides(p.id), sec: SECCIONES[p.seccion] }))
    .sort((a, b) => (a.fecha === b.fecha ? a.id.localeCompare(b.id) : b.fecha.localeCompare(a.fecha)));
  return cache;
}
