import { defineConfig } from "astro/config";

// Con dominio propio: SITE=https://bjjdump.com y BASE=/
export default defineConfig({
  site: process.env.SITE ?? "https://pecciagustin.github.io",
  base: process.env.BASE ?? "/bjjdump",
  trailingSlash: "ignore",
  build: { format: "directory" },
});
