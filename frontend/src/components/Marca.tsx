/**
 * Logo do produto: Accuratus. Os arquivos ficam em public/marca; trocar a
 * marca de novo e mexer so aqui e no index.html (titulo e favicon).
 */
export function Marca({ tamanho = "md" }: { tamanho?: "md" | "lg" }) {
  return (
    <img
      src="/marca/accuratus-logo.png"
      alt="Accuratus"
      className={`inline-block w-auto ${tamanho === "lg" ? "h-12" : "h-8"}`}
    />
  );
}
