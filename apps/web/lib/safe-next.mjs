/** Internal paths only. Anything that could leave the site, or loop, becomes "/". */
export function safeNext(value) {
  const raw = Array.isArray(value) ? value[0] : value;
  if (typeof raw !== "string" || raw.length > 512) return "/";
  if (!raw.startsWith("/") || raw.startsWith("//") || /[\\\u0000- \u007f]/.test(raw)) return "/";
  const base = "http://internal.invalid";
  let url;
  try {
    url = new URL(raw, base);
  } catch {
    return "/";
  }
  if (url.origin !== base || url.pathname.startsWith("//")) return "/";
  if (["sign-in", "sign-up", "v1", "api"].includes(url.pathname.split("/")[1])) return "/";
  return url.pathname + url.search + url.hash;
}
