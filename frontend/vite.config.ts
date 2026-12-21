import { fileURLToPath, URL } from "node:url";

import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { loadEnv, type Plugin } from "vite";
import { VitePWA } from "vite-plugin-pwa";
import { defineConfig } from "vitest/config";

import { normalizeSiteUrl, robotsTxt, sitemapXml } from "./src/lib/seo";

function seoFiles(siteUrl: string): Plugin {
  const files: Record<string, { body: string; contentType: string }> = {
    "/robots.txt": { body: robotsTxt(siteUrl), contentType: "text/plain; charset=utf-8" },
    "/sitemap.xml": { body: sitemapXml(siteUrl), contentType: "application/xml; charset=utf-8" },
  };

  return {
    name: "messmode-seo-files",
    transformIndexHtml(html) {
      return html.replaceAll("%SITE_URL%", siteUrl);
    },
    configureServer(server) {
      server.middlewares.use((req, res, next) => {
        if (req.method !== "GET" && req.method !== "HEAD") return next();
        const pathname = req.url?.split("?")[0] ?? "";
        const file = files[pathname];
        if (!file) return next();
        res.statusCode = 200;
        res.setHeader("Content-Type", file.contentType);
        res.setHeader("Cache-Control", "no-cache");
        res.end(req.method === "HEAD" ? undefined : file.body);
      });
    },
    generateBundle() {
      for (const [pathname, file] of Object.entries(files)) {
        this.emitFile({ type: "asset", fileName: pathname.replace(/^\//, ""), source: file.body });
      }
    },
  };
}

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), "");
  const vercelHost = env.VERCEL_PROJECT_PRODUCTION_URL?.trim();
  const rawSiteUrl =
    env.VITE_SITE_URL?.trim() || (vercelHost ? `https://${vercelHost}` : "");
  if (!rawSiteUrl && mode === "production") {
    console.warn(
      "[seo] VITE_SITE_URL is not set; robots.txt and sitemap.xml will use http://localhost:5173.",
    );
  }
  const siteUrl = normalizeSiteUrl(rawSiteUrl);

  return {
    plugins: [
      react(),
      tailwindcss(),
      seoFiles(siteUrl),
      VitePWA({
        strategies: "injectManifest",
        srcDir: "src",
        filename: "sw.ts",
        registerType: "autoUpdate",
        injectRegister: false,
        manifest: {
          id: "/",
          name: "Mess Mode",
          short_name: "Mess Mode",
          description: "Skip the mess, not the meal. A 6 PM nudge when tonight's mess has a dish you skip.",
          lang: "en-IN",
          dir: "ltr",
          theme_color: "#FAF4EA",
          background_color: "#FAF4EA",
          display: "standalone",
          orientation: "portrait",
          start_url: "/",
          scope: "/",
          categories: ["food", "lifestyle"],
          icons: [
            { src: "/icons/icon-192.png", sizes: "192x192", type: "image/png" },
            { src: "/icons/icon-512.png", sizes: "512x512", type: "image/png" },
            {
              src: "/icons/icon-maskable-512.png",
              sizes: "512x512",
              type: "image/png",
              purpose: "maskable",
            },
          ],
        },
        injectManifest: {
          globPatterns: ["**/*.{js,css,html,svg,png,ico,woff2}"],
          maximumFileSizeToCacheInBytes: 4 * 1024 * 1024,
        },
        devOptions: { enabled: false },
      }),
    ],
    resolve: {
      alias: {
        "@": fileURLToPath(new URL("./src", import.meta.url)),
      },
    },
    server: { port: 5173, strictPort: true },
    preview: { port: 4173 },
    test: {
      environment: "jsdom",
      globals: true,
      setupFiles: ["./src/test/setup.ts"],
      css: false,
      include: ["src/**/*.test.{ts,tsx}"],
    },
  };
});
