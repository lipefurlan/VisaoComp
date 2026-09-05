import type { ReactNode } from "react";

/** Componentes compartilhados. Toda cor sai de token (ADR-005). */

export function Pagina({
  titulo,
  descricao,
  acao,
  children,
}: {
  titulo: string;
  descricao?: string;
  acao?: ReactNode;
  children: ReactNode;
}) {
  return (
    <div className="px-8 py-10">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold text-tinta">{titulo}</h1>
          {descricao && <p className="mt-1 text-sm text-tinta-fraca">{descricao}</p>}
        </div>
        {acao}
      </div>
      {children}
    </div>
  );
}

export function Cartao({ children, className = "" }: { children: ReactNode; className?: string }) {
  return (
    <section className={`rounded border border-filete bg-superficie p-5 ${className}`}>
      {children}
    </section>
  );
}

export function Rotulo({ children }: { children: ReactNode }) {
  return (
    <h2 className="text-xs font-medium uppercase tracking-wide text-tinta-tenue">{children}</h2>
  );
}

export function Botao({
  children,
  onClick,
  disabled,
  variante = "principal",
  type = "button",
}: {
  children: ReactNode;
  onClick?: () => void;
  disabled?: boolean;
  variante?: "principal" | "secundario";
  type?: "button" | "submit";
}) {
  const base = "rounded px-4 py-2 text-sm font-medium disabled:opacity-40";
  const estilo =
    variante === "principal"
      ? "bg-acento text-canvas hover:opacity-90"
      : "border border-filete-forte text-tinta-fraca hover:text-tinta";
  return (
    <button type={type} onClick={onClick} disabled={disabled} className={`${base} ${estilo}`}>
      {children}
    </button>
  );
}

export function Alerta({ children }: { children: ReactNode }) {
  return (
    <p
      role="alert"
      className="rounded border border-alerta-borda bg-alerta-leve px-3 py-2 text-sm text-alerta"
    >
      {children}
    </p>
  );
}

/**
 * Ressalva metodologica. Usa o tom de "falta"/ausencia, nao o de urgencia: nao e
 * um erro do sistema, e um limite do dado - e a monografia precisa admitir.
 */
export function Ressalvas({ itens, titulo }: { itens: string[]; titulo?: string }) {
  if (!itens.length) return null;
  return (
    <div className="rounded border border-filete bg-canvas px-3 py-2">
      <p className="text-[11px] font-medium uppercase tracking-wide text-tinta-tenue">
        {titulo ?? "Limitações a declarar"}
      </p>
      <ul className="mt-1.5 space-y-1">
        {itens.map((t) => (
          <li key={t} className="text-xs leading-snug text-tinta-fraca">
            {t}
          </li>
        ))}
      </ul>
    </div>
  );
}

export function Vazio({ children }: { children: ReactNode }) {
  return <p className="mt-6 max-w-lg text-sm text-tinta-fraca">{children}</p>;
}

export function Metrica({
  rotulo,
  valor,
  apoio,
}: {
  rotulo: string;
  valor: string;
  apoio?: string;
}) {
  return (
    <div>
      <p className="text-xs text-tinta-tenue">{rotulo}</p>
      <p className="font-mono text-xl text-tinta">{valor}</p>
      {apoio && <p className="text-xs text-tinta-tenue">{apoio}</p>}
    </div>
  );
}

export function pct(valor: number | null | undefined): string {
  return valor === null || valor === undefined ? "—" : `${(valor * 100).toFixed(1)}%`;
}

export function duracao(segundos: number | null | undefined): string {
  if (!segundos) return "—";
  if (segundos < 60) return `${segundos.toFixed(0)} s`;
  const min = Math.floor(segundos / 60);
  return `${min} min ${Math.round(segundos - min * 60)} s`;
}
