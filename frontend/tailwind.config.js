/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: {
          DEFAULT: "#15171A",
          800: "#22252A",
          700: "#343940",
          600: "#4A505A",
          500: "#646B76",
          400: "#858C97",
          300: "#AEB4BE",
          200: "#D5D9DF",
        },
        paper: "#FFFFFF",
        mist: "#F7F8FA",
        line: "#E3E6EA",
        "line-soft": "#EEF0F3",
        accent: {
          DEFAULT: "#1F4E79",
          soft: "#EEF3F8",
          line: "#C9D8E6",
        },
        success: {
          DEFAULT: "#176B4D",
          soft: "#EDF7F2",
          line: "#C6E3D5",
        },
        warning: {
          DEFAULT: "#9A5B13",
          soft: "#FCF6EA",
          line: "#F0DDB8",
        },
        danger: {
          DEFAULT: "#A32A2A",
          soft: "#FBF0EF",
          line: "#F0CBC8",
        },
        critical: {
          DEFAULT: "#7A1F1F",
          soft: "#F8ECEC",
          line: "#E8C4C4",
        },
      },
      fontFamily: {
        sans: ['"Inter Variable"', "Inter", "Aptos", "Segoe UI", "Arial", "sans-serif"],
        mono: ["ui-monospace", "SFMono-Regular", "Menlo", "Consolas", "monospace"],
      },
      fontSize: {
        "2xs": ["0.6875rem", { lineHeight: "1rem" }],
      },
      boxShadow: {
        card: "0 1px 2px rgba(16, 24, 40, 0.04)",
        pop: "0 8px 24px rgba(16, 24, 40, 0.10)",
      },
      letterSpacing: {
        label: "0.08em",
      },
    },
  },
  plugins: [],
};
