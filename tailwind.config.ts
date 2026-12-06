import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: "#0E0D0B",
        ivory: "#F7F1E3",
        parchment: "#EDE3CC",
        gold: { DEFAULT: "#B8924A", light: "#D8B66E", dark: "#8A6A2B" },
      },
      fontFamily: {
        display: ["var(--font-playfair)", "var(--font-script)", "serif"],
        body: ["var(--font-inter)", "var(--font-script)", "system-ui", "sans-serif"],
      },
    },
  },
  plugins: [],
};
export default config;
