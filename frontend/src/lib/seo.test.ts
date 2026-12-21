import { describe, expect, it } from "vitest";

import { canonicalUrlFor, normalizeSiteUrl, robotsTxt, seoForPath, sitemapXml } from "./seo";

describe("seoForPath", () => {
  it("marks the welcome page indexable", () => {
    const seo = seoForPath("/welcome");
    expect(seo.indexable).toBe(true);
    expect(seo.robots).toBe("index,follow");
    expect(seo.title).toContain("Mess Mode");
  });

  it("keeps private app screens out of search indexes", () => {
    for (const path of ["/", "/profile", "/auth", "/rep", "/onboarding/dislikes"]) {
      const seo = seoForPath(path);
      expect(seo.indexable).toBe(false);
      expect(seo.robots).toBe("noindex,nofollow");
    }
  });

  it("handles trailing slashes and unknown routes", () => {
    expect(seoForPath("/welcome/").indexable).toBe(true);
    expect(seoForPath("/does-not-exist").indexable).toBe(false);
  });
});

describe("canonicalUrlFor", () => {
  it("builds an absolute URL on the configured site origin", () => {
    expect(canonicalUrlFor("/welcome")).toMatch(/^https?:\/\/.+\/welcome$/);
  });
});

describe("normalizeSiteUrl", () => {
  it("strips trailing slashes and keeps a base path", () => {
    expect(normalizeSiteUrl("https://messmode.app/")).toBe("https://messmode.app");
    expect(normalizeSiteUrl("https://messmode.app/app/")).toBe("https://messmode.app/app");
  });

  it("rejects unsupported or invalid values", () => {
    expect(normalizeSiteUrl("javascript:alert(1)", "https://fallback.test")).toBe("https://fallback.test");
    expect(normalizeSiteUrl("not a url", "https://fallback.test/")).toBe("https://fallback.test");
    expect(normalizeSiteUrl("", "https://fallback.test")).toBe("https://fallback.test");
  });
});

describe("robotsTxt", () => {
  it("allows the public landing assets and blocks private app routes", () => {
    const file = robotsTxt("https://messmode.app/");
    expect(file).toContain("Allow: /welcome");
    expect(file).toContain("Disallow: /");
    expect(file).toContain("Sitemap: https://messmode.app/sitemap.xml");
  });
});

describe("sitemapXml", () => {
  it("lists only the indexable welcome page with an absolute URL", () => {
    const file = sitemapXml("https://messmode.app/");
    expect(file).toContain("<loc>https://messmode.app/welcome</loc>");
    expect(file).not.toContain("/profile");
    expect(file.match(/<url>/g)).toHaveLength(1);
  });

  it("ignores query strings and hashes from the configured URL", () => {
    expect(sitemapXml("https://messmode.app/?utm=1#top")).toContain(
      "<loc>https://messmode.app/welcome</loc>",
    );
  });
});
