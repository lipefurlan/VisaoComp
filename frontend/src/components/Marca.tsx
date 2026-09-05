/**
 * Wordmark textual. O nome definitivo do produto e a pendencia §21.7; quando
 * fechar, so este arquivo muda. A cor sai do contexto, nunca do arquivo.
 */
export function Marca({ tamanho = "md" }: { tamanho?: "md" | "lg" }) {
  return (
    <span
      className={`font-semibold tracking-tight text-tinta ${
        tamanho === "lg" ? "text-2xl" : "text-base"
      }`}
    >
      Visão<span className="text-acento">Comp</span>
    </span>
  );
}
