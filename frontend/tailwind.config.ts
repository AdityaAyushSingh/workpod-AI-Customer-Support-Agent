import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        bg: "#fbfbfd", // page background (Apple off-white)
        panel: "#ffffff", // card surface
        panel2: "#f5f5f7", // subtle fill
        border: "#d2d2d7", // hairline
        ink: "#1d1d1f", // near-black text
        muted: "#86868b", // secondary text
        brand: "#0071e3", // Apple blue
        good: "#1a8a4f",
        bad: "#e0322a",
        warn: "#b25c00",
      },
      fontFamily: {
        sans: [
          "-apple-system", "BlinkMacSystemFont", '"SF Pro Display"', '"SF Pro Text"',
          "Inter", '"Helvetica Neue"', "Helvetica", "Arial", "sans-serif",
        ],
        mono: ["ui-monospace", '"SF Mono"', "Menlo", "monospace"],
      },
      boxShadow: {
        card: "0 1px 2px rgba(0,0,0,0.04), 0 10px 30px -16px rgba(0,0,0,0.16)",
        lift: "0 12px 40px -12px rgba(0,0,0,0.22)",
      },
      keyframes: {
        fadeUp: {
          "0%": { opacity: "0", transform: "translateY(18px)" },
          "100%": { opacity: "1", transform: "translateY(0)" },
        },
        float: {
          "0%,100%": { transform: "translateY(0)" },
          "50%": { transform: "translateY(-10px)" },
        },
        shimmer: {
          "0%": { backgroundPosition: "-200% 0" },
          "100%": { backgroundPosition: "200% 0" },
        },
        blob: {
          "0%,100%": { transform: "translate(0,0) scale(1)" },
          "33%": { transform: "translate(30px,-40px) scale(1.1)" },
          "66%": { transform: "translate(-20px,25px) scale(0.93)" },
        },
        dot: {
          "0%,80%,100%": { opacity: "0.25", transform: "scale(0.8)" },
          "40%": { opacity: "1", transform: "scale(1)" },
        },
      },
      animation: {
        "fade-up": "fadeUp 0.7s cubic-bezier(0.16,1,0.3,1) both",
        float: "float 7s ease-in-out infinite",
        shimmer: "shimmer 2.4s linear infinite",
        blob: "blob 20s ease-in-out infinite",
        dot: "dot 1.4s ease-in-out infinite",
      },
    },
  },
  plugins: [],
};

export default config;
