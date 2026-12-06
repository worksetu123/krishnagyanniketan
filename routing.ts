import { defineRouting } from "next-intl/routing";

export const locales = [
  "en", "hi", "mai", "bho", "bn", "ur", "pa", "gu", "mr", "ta", "te",
] as const;
export type Locale = (typeof locales)[number];

export const rtlLocales: Locale[] = ["ur"];

export const localeMeta: Record<Locale, { native: string; bcp47: string; script: string }> = {
  en:  { native: "English",   bcp47: "en-IN", script: "latin" },
  hi:  { native: "हिन्दी",      bcp47: "hi-IN", script: "devanagari" },
  mai: { native: "मैथिली",      bcp47: "mai-IN", script: "devanagari" },
  bho: { native: "भोजपुरी",     bcp47: "hi-IN", script: "devanagari" },
  bn:  { native: "বাংলা",      bcp47: "bn-IN", script: "bengali" },
  ur:  { native: "اردو",       bcp47: "ur-IN", script: "arabic" },
  pa:  { native: "ਪੰਜਾਬੀ",     bcp47: "pa-IN", script: "gurmukhi" },
  gu:  { native: "ગુજરાતી",    bcp47: "gu-IN", script: "gujarati" },
  mr:  { native: "मराठी",       bcp47: "mr-IN", script: "devanagari" },
  ta:  { native: "தமிழ்",      bcp47: "ta-IN", script: "tamil" },
  te:  { native: "తెలుగు",     bcp47: "te-IN", script: "telugu" },
};

export const routing = defineRouting({
  locales,
  defaultLocale: "en",
  localePrefix: "always",
  localeCookie: { name: "NEXT_LOCALE", maxAge: 60 * 60 * 24 * 365 },
});
