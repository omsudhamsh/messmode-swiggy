import { useEffect } from "react";
import { useLocation } from "react-router-dom";

import { canonicalUrlFor, seoForPath, siteBaseUrl } from "@/lib/seo";

function upsertMeta(attribute: "name" | "property", key: string, content: string) {
  let element = document.head.querySelector<HTMLMetaElement>(`meta[${attribute}="${key}"]`);
  if (!element) {
    element = document.createElement("meta");
    element.setAttribute(attribute, key);
    document.head.appendChild(element);
  }
  element.setAttribute("content", content);
}

function upsertCanonical(href: string) {
  let element = document.head.querySelector<HTMLLinkElement>('link[rel="canonical"]');
  if (!element) {
    element = document.createElement("link");
    element.setAttribute("rel", "canonical");
    document.head.appendChild(element);
  }
  element.setAttribute("href", href);
}

/** Keep client-side route title, description and social metadata in sync. */
export function SeoManager() {
  const location = useLocation();

  useEffect(() => {
    const seo = seoForPath(location.pathname);
    const canonical = canonicalUrlFor(location.pathname);
    const image = `${siteBaseUrl()}/og-image.png`;

    document.title = seo.title;
    upsertMeta("name", "description", seo.description);
    upsertMeta("name", "robots", seo.robots);
    upsertMeta("property", "og:title", seo.title);
    upsertMeta("property", "og:description", seo.description);
    upsertMeta("property", "og:url", canonical);
    upsertMeta("property", "og:image", image);
    upsertMeta("name", "twitter:title", seo.title);
    upsertMeta("name", "twitter:description", seo.description);
    upsertMeta("name", "twitter:image", image);
    upsertCanonical(canonical);
  }, [location.pathname]);

  return null;
}
