import rss from "@astrojs/rss";
import { piezas } from "../lib/piezas.js";

export function GET(context) {
  const base = import.meta.env.BASE_URL.replace(/\/$/, "");
  return rss({
    title: "BJJ DUMP",
    description: "Noticias, resultados, polémicas y humor del BJJ internacional, en español.",
    site: context.site + base.replace(/^\//, ""),
    items: piezas().map((p) => ({
      title: p.titular,
      description: p.bajada,
      pubDate: new Date(`${p.fecha}T08:00:00Z`),
      link: `${base}/${p.id}/`,
      categories: [p.sec.nombre],
    })),
    customData: "<language>es</language>",
  });
}
