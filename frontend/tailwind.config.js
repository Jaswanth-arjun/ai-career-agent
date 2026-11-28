/** @type {import('tailwindcss').Config} */
export default {
  darkMode: "class",
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: {
          950: "#070b14",
          900: "#0b1220",
          850: "#0f172a",
          800: "#111c33",
          700: "#1a2942",
          600: "#243754",
        },
        brand: {
          50: "#eef7ff",
          100: "#d9edff",
          200: "#b7ddff",
          300: "#82c7ff",
          400: "#46a6ff",
          500: "#1d84f5",
          600: "#0b66d6",
          700: "#0a52ad",
          800: "#0e468f",
          900: "#123d76",
        },
      },
      fontFamily: {
        sans: ["Inter", "ui-sans-serif", "system-ui", "Segoe UI", "sans-serif"],
      },
      boxShadow: {
        glow: "0 0 0 1px rgba(70,166,255,0.18), 0 12px 40px -12px rgba(29,132,245,0.45)",
      },
      keyframes: {
        shimmer: {
          "0%": { backgroundPosition: "-400px 0" },
          "100%": { backgroundPosition: "400px 0" },
        },
        "fade-in": {
          "0%": { opacity: "0", transform: "translateY(6px)" },
          "100%": { opacity: "1", transform: "translateY(0)" },
        },
      },
      animation: {
        shimmer: "shimmer 1.4s infinite linear",
        "fade-in": "fade-in 0.25s ease-out both",
      },
    },
  },
  plugins: [],
};
