/** Placeholder honesto: diz em que fase do PLANO.md a tela chega. */
export function EmBreve({ titulo, fase, descricao }: { titulo: string; fase: string; descricao: string }) {
  return (
    <div className="px-8 py-10">
      <h1 className="text-xl font-semibold text-tinta">{titulo}</h1>
      <div className="mt-6 max-w-lg rounded border border-filete bg-superficie p-5">
        <p className="text-sm text-tinta-fraca">{descricao}</p>
        <p className="mt-3 text-xs text-tinta-tenue">Prevista para a fase {fase} do plano.</p>
      </div>
    </div>
  );
}
