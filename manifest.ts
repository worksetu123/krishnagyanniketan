import type { MetadataRoute } from "next";

export default function manifest(): MetadataRoute.Manifest {
  return {
    name: "Sundari",
    short_name: "Sundari",
    description: "Where Style Meets Luxury",
    start_url: "/en",
    display: "standalone",
    background_color: "#F7F1E3",
    theme_color: "#0E0D0B",
    icons: [
      { src: "/icons/icon-192.png", sizes: "192x192", type: "image/png" },
      { src: "/icons/icon-512.png", sizes: "512x512", type: "image/png" },
    ],
  };
}
