/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: "#12324A", body: "#35505F", quiet: "#566F7E", line: "#D5E3EC", wash: "#F3F8FB",
        blue: { DEFAULT: "#2467A8", soft: "#E6F1FA", deep: "#1B5288" },
        teal: { DEFAULT: "#0A7A7B", soft: "#E0F4F1", deep: "#07605F" },
        amber: { DEFAULT: "#8F5600", soft: "#FCF1DC" }, danger: { DEFAULT: "#AD2A22", soft: "#FCEBE9" },
      },
      fontFamily: {
        display: ['"Bai Jamjuree"', "system-ui", "sans-serif"],
        sans: ["Sarabun", "system-ui", "sans-serif"],
      },
      boxShadow: { card: "0 1px 2px rgba(18,50,74,.05), 0 6px 18px rgba(18,50,74,.06)" },
      borderRadius: { card: "14px" },
    },
  },
  plugins: [],
};
