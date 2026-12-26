/** @type {import('tailwindcss').Config} */
export default {
  darkMode: "class",
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        navy: {
          DEFAULT: "#101B32",
          light: "#19294B",
          dark: "#0B1324",
        },
        royal: "#2563EB",
        cyanaccent: "#06B6D4",
        surface: "#F5F7FB",
        danger: "#EF4444",
        warning: "#F59E0B",
        success: "#16A34A",
      },
      fontFamily: {
        sans: ["Inter", "system-ui", "-apple-system", "sans-serif"],
      },
    },
  },
  plugins: [],
};
