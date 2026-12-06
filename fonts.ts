import {
  Playfair_Display, Inter, Noto_Sans_Devanagari, Noto_Sans_Bengali,
  Noto_Sans_Gujarati, Noto_Sans_Gurmukhi, Noto_Sans_Tamil, Noto_Sans_Telugu,
  Noto_Naskh_Arabic,
} from "next/font/google";

export const playfair = Playfair_Display({ subsets: ["latin"], variable: "--font-playfair", display: "swap" });
export const inter = Inter({ subsets: ["latin"], variable: "--font-inter", display: "swap" });

// Script fonts are only downloaded when a page actually uses those glyphs.
const opts = { variable: "--font-script", display: "swap", preload: false } as const;
const devanagari = Noto_Sans_Devanagari({ subsets: ["devanagari"], ...opts });
const bengali = Noto_Sans_Bengali({ subsets: ["bengali"], ...opts });
const gujarati = Noto_Sans_Gujarati({ subsets: ["gujarati"], ...opts });
const gurmukhi = Noto_Sans_Gurmukhi({ subsets: ["gurmukhi"], ...opts });
const tamil = Noto_Sans_Tamil({ subsets: ["tamil"], ...opts });
const telugu = Noto_Sans_Telugu({ subsets: ["telugu"], ...opts });
const arabic = Noto_Naskh_Arabic({ subsets: ["arabic"], ...opts });

const byScript = { devanagari, bengali, gujarati, gurmukhi, tamil, telugu, arabic } as const;

export function scriptFontClass(script: string): string {
  return script in byScript ? byScript[script as keyof typeof byScript].variable : "";
}
