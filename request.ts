import { getRequestConfig } from "next-intl/server";
import { hasLocale } from "next-intl";
import { routing } from "./routing";

// Missing keys in a language fall back to English, so a half-translated
// language never shows blank text.
function merge(base: any, over: any): any {
  const out = { ...base };
  for (const k of Object.keys(over ?? {})) {
    out[k] =
      typeof over[k] === "object" && over[k] !== null
        ? merge(base?.[k] ?? {}, over[k])
        : over[k];
  }
  return out;
}

export default getRequestConfig(async ({ requestLocale }) => {
  const requested = await requestLocale;
  const locale = hasLocale(routing.locales, requested) ? requested : routing.defaultLocale;
  const en = (await import("../messages/en.json")).default;
  const msgs = locale === "en" ? en : merge(en, (await import(`../messages/${locale}.json`)).default);
  return { locale, messages: msgs, timeZone: "Asia/Kolkata" };
});
