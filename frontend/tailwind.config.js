/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    // `colors` SUBSTITUI a paleta padrao do Tailwind, nao estende. E de proposito:
    // a regra do DS ("toda cor sai de token, nunca de hex literal") passa a ser
    // imposta pela ferramenta - `bg-green-500` simplesmente nao existe aqui.
    colors: {
      transparent: "transparent",
      current: "currentColor",
      canvas: "var(--canvas)",
      superficie: { DEFAULT: "var(--superficie)", 2: "var(--superficie-2)" },
      tinta: {
        DEFAULT: "var(--tinta)",
        fraca: "var(--tinta-fraca)",
        tenue: "var(--tinta-tenue)",
      },
      filete: { DEFAULT: "var(--filete)", forte: "var(--filete-forte)" },
      acento: {
        DEFAULT: "var(--acento)",
        leve: "var(--acento-leve)",
        borda: "var(--acento-borda)",
      },
      alerta: {
        DEFAULT: "var(--alerta)",
        leve: "var(--alerta-leve)",
        borda: "var(--alerta-borda)",
      },
      falta: "var(--falta)",
      dinheiro: {
        DEFAULT: "var(--dinheiro)",
        leve: "var(--dinheiro-leve)",
        borda: "var(--dinheiro-borda)",
      },
      // So o componente Lampada pode usar estes. Ver ADR-005.
      lampada: {
        ok: "var(--lampada-ok)",
        nc: "var(--lampada-nc)",
        apagada: "var(--lampada-apagada)",
      },
    },
    extend: {
      fontFamily: {
        // Sem Google Fonts: o ensaio da banca roda com o Wi-Fi desligado (§14),
        // e uma fonte remota viraria texto invisivel na hora da demo.
        sans: ["Inter", "Segoe UI Variable", "Segoe UI", "system-ui", "sans-serif"],
        mono: ["Cascadia Mono", "Consolas", "ui-monospace", "monospace"],
      },
      borderRadius: { DEFAULT: "10px", lg: "12px" },
      boxShadow: {
        // Sombra so para o que flutua de verdade. Separacao e filete de 1px.
        flutuante: "0 8px 24px -12px rgba(20, 18, 15, 0.28)",
      },
    },
  },
  plugins: [],
};
