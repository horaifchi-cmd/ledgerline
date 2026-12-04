import type { MetadataRoute } from "next";

export default function robots(): MetadataRoute.Robots {
  return {
    // Only the public tools are meant to be found.
    rules: { userAgent: "*", allow: "/tools/", disallow: "/" },
  };
}
