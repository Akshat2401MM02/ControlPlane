/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        base: {
          950: "#080A10",
          900: "#0E121B",
          800: "#141A26",
          700: "#1C2434",
          600: "#2A3345",
          500: "#3D4A61",
        },
        ink: {
          100: "#EEF1F7",
          300: "#B7C0D1",
          500: "#8B93A7",
        },
        brand: {
          400: "#9B87F5",
          500: "#7C5CFC",
          600: "#6544E0",
        },
        risk: {
          safe: "#34D399",
          warn: "#FBBF24",
          high: "#FB923C",
          critical: "#F87171",
        },
      },
      fontFamily: {
        display: ["'Space Grotesk'", "sans-serif"],
        body: ["'Inter'", "sans-serif"],
        mono: ["'IBM Plex Mono'", "monospace"],
      },
      boxShadow: {
        glow: "0 0 0 1px rgba(124,92,252,0.25), 0 0 24px rgba(124,92,252,0.15)",
      },
    },
  },
  plugins: [],
};
