import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        canvas: "#dcdcde",
        frame: "#f0f0f2",
        card: "#fafafb",
        ink: { DEFAULT: "#111214", soft: "#3d3e43" },
        muted: "#686a71",
        line: "#e6e6e9",
        fill: "#ececef",
        accent: "#ff6a1a",
        tab: { DEFAULT: "#231fd8", dark: "#1612ad" },
      },
      borderRadius: { card: "26px", frame: "36px" },
      fontFamily: {
        sans: ["var(--font-geist-sans)", "system-ui", "sans-serif"],
        mono: ["var(--font-geist-mono)", "ui-monospace", "monospace"],
      },
      boxShadow: {
        card: "0 1px 2px rgba(17,18,20,.04), 0 8px 24px -16px rgba(17,18,20,.12)",
        pill: "0 1px 2px rgba(17,18,20,.06), 0 4px 12px -6px rgba(17,18,20,.12)",
        overlay: "0 24px 80px -20px rgba(17,18,20,.35)",
      },
    },
  },
  plugins: [],
};

export default config;
