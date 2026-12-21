export interface PageSeo {
  title: string;
  description: string;
  robots: string;
  indexable: boolean;
}

export const DEFAULT_SITE_URL = "http://localhost:5173";

export const DEFAULT_SITE_DESCRIPTION =
  "Mess Mode knows what's for dinner before you decide to skip it. A 6 PM nudge when the hostel mess serves a dish you'd rather skip — with three affordable Swiggy meals that arrive before it closes.";

const PUBLIC_PAGES: Record<string, Omit<PageSeo, "robots" | "indexable">> = {
  "/welcome": {
    title: "Mess Mode — Skip the mess, not the meal.",
    description: DEFAULT_SITE_DESCRIPTION,
  },
};

const PRIVATE_PAGES: Record<string, { title: string; description: string }> = {
  "/": {
    title: "Tonight's picks · Mess Mode",
    description: "Your dinner verdict and ranked Swiggy picks for tonight.",
  },
  "/auth": {
    title: "Sign in · Mess Mode",
    description: "Sign in with your campus .ac.in or .edu.in account to see tonight's Mess Mode picks.",
  },
  "/menu": {
    title: "Weekly mess menu · Mess Mode",
    description: "This week's hostel mess menu and the dishes you'd rather skip.",
  },
  "/activity": {
    title: "Your activity · Mess Mode",
    description: "Your saved orders, feedback history and dinner decisions.",
  },
  "/profile": {
    title: "Your profile · Mess Mode",
    description: "Manage your campus, meal preferences and Swiggy connection.",
  },
  "/rep": {
    title: "Mess rep console · Mess Mode",
    description: "Upload, review and publish your hostel's weekly mess menu.",
  },
};

const PRIVATE_ROBOTS = "noindex,nofollow";
const PUBLIC_ROBOTS = "index,follow";

/** Normalize a configured site URL to an origin (plus optional base path), or use a safe fallback. */
export function normalizeSiteUrl(value?: string, fallback = DEFAULT_SITE_URL): string {
  const candidate = value?.trim();
  if (!candidate) return fallback.replace(/\/+$/, "");
  try {
    const url = new URL(candidate);
    if (url.protocol !== "http:" && url.protocol !== "https:") {
      return fallback.replace(/\/+$/, "");
    }
    return `${url.origin}${url.pathname}`.replace(/\/+$/, "");
  } catch {
    return fallback.replace(/\/+$/, "");
  }
}

export function seoForPath(pathname: string): PageSeo {
  const normalized = pathname.replace(/\/+$/, "") || "/";

  if (normalized === "/onboarding" || normalized.startsWith("/onboarding/")) {
    return {
      title: "Set up your profile · Mess Mode",
      description: "Choose your college, hostel and dishes to personalize your Mess Mode picks.",
      robots: PRIVATE_ROBOTS,
      indexable: false,
    };
  }

  const publicPage = PUBLIC_PAGES[normalized];
  if (publicPage) {
    return { ...publicPage, robots: PUBLIC_ROBOTS, indexable: true };
  }

  const privatePage = PRIVATE_PAGES[normalized];
  if (privatePage) {
    return { ...privatePage, robots: PRIVATE_ROBOTS, indexable: false };
  }

  return {
    title: "Mess Mode — Skip the mess, not the meal.",
    description: DEFAULT_SITE_DESCRIPTION,
    robots: PRIVATE_ROBOTS,
    indexable: false,
  };
}

export function siteBaseUrl(): string {
  const configured = import.meta.env.VITE_SITE_URL?.trim();
  const fallback = typeof window !== "undefined" ? window.location.origin : DEFAULT_SITE_URL;
  return normalizeSiteUrl(configured || fallback, fallback);
}

export function canonicalUrlFor(pathname: string): string {
  const normalized = pathname.startsWith("/") ? pathname : `/${pathname}`;
  return `${siteBaseUrl()}${normalized === "/" ? "/" : normalized}`;
}

function escapeXml(value: string): string {
  return value
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&apos;");
}

/** Only the public welcome screen is crawlable; the signed-in app stays out of search indexes. */
export function robotsTxt(siteUrl: string): string {
  const base = normalizeSiteUrl(siteUrl);
  return [
    "User-agent: *",
    "Allow: /welcome",
    "Allow: /assets/",
    "Allow: /icons/",
    "Allow: /favicon.svg",
    "Allow: /favicon-32.png",
    "Allow: /apple-touch-icon.png",
    "Allow: /og-image.png",
    "Disallow: /",
    "",
    `Sitemap: ${base}/sitemap.xml`,
    "",
  ].join("\n");
}

export function sitemapXml(siteUrl: string): string {
  const base = normalizeSiteUrl(siteUrl);
  const urls = Object.keys(PUBLIC_PAGES)
    .map(
      (path) => `  <url>
    <loc>${escapeXml(`${base}${path}`)}</loc>
    <changefreq>weekly</changefreq>
    <priority>1.0</priority>
  </url>`,
    )
    .join("\n");
  return `<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
${urls}
</urlset>
`;
}
