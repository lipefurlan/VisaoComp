import {
  Activity,
  BookOpen,
  BarChart3,
  Boxes,
  Camera,
  Cpu,
  FlaskConical,
  History,
  Images,
  LogOut,
  Settings,
  Smartphone,
  SquareDashedMousePointer,
} from "lucide-react";
import { NavLink, Outlet } from "react-router-dom";

import { Marca } from "@/components/Marca";
import { usarAuth } from "@/features/auth/estado";
import { usarProjetos } from "@/features/imagens/api";
import { usarProjetoAtivo, usarSelecao } from "@/features/imagens/selecao";

interface Secao {
  para: string;
  rotulo: string;
  Icone: typeof Cpu;
  /** Presente enquanto a tela nao existe: o menu diz em que fase ela chega. */
  fase?: string;
}

const SECOES: Secao[] = [
  { para: "/inspecao", rotulo: "Inspeção", Icone: Activity },
  { para: "/dashboard", rotulo: "Dashboard", Icone: BarChart3 },
  { para: "/historico", rotulo: "Histórico", Icone: History },
  { para: "/guia", rotulo: "Guia de captura", Icone: BookOpen },
  { para: "/imagens", rotulo: "Imagens", Icone: Images },
  { para: "/rotular", rotulo: "Rotular", Icone: SquareDashedMousePointer },
  { para: "/datasets", rotulo: "Datasets", Icone: Boxes },
  { para: "/treinos", rotulo: "Treinos", Icone: Cpu },
  { para: "/modelos", rotulo: "Modelos", Icone: Camera },
  { para: "/playground", rotulo: "Playground", Icone: FlaskConical },
  { para: "/celular", rotulo: "Celular", Icone: Smartphone },
  { para: "/configuracoes", rotulo: "Configurações", Icone: Settings },
];

export function Layout() {
  const usuario = usarAuth((e) => e.usuario);
  const licenca = usarAuth((e) => e.licenca);
  const sair = usarAuth((e) => e.sair);
  const { data: projetos } = usarProjetos();
  const projetoAtivo = usarProjetoAtivo();
  const escolher = usarSelecao((e) => e.escolher);

  return (
    <div className="flex min-h-dvh">
      <aside className="flex w-56 shrink-0 flex-col border-r border-filete bg-superficie">
        <div className="border-b border-filete px-4 py-4">
          <Marca />
        </div>

        {/* Seletor de projeto. Fica no menu, e nao em cada tela, porque a
            escolha vale para o app inteiro: trocar aqui muda o que Inspecao,
            Playground, Modelos e Rotular mostram. Some com um projeto so. */}
        {projetos && projetos.length > 1 && (
          <div className="border-b border-filete px-3 py-3">
            <label className="block">
              <span className="text-[11px] uppercase tracking-wide text-tinta-tenue">
                Projeto
              </span>
              <select
                value={projetoAtivo ?? ""}
                onChange={(e) => escolher(Number(e.target.value))}
                className="mt-1 w-full rounded border border-filete-forte bg-superficie-2 px-2 py-1.5 text-sm"
              >
                {projetos.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.nome}
                  </option>
                ))}
              </select>
            </label>
          </div>
        )}

        <nav className="flex-1 space-y-0.5 p-2">
          <ItemNav para="/" rotulo="Ambiente" Icone={Cpu} fim />
          <p className="px-3 pb-1 pt-4 text-[11px] font-medium uppercase tracking-wide text-tinta-tenue">
            Operação
          </p>
          {SECOES.map(({ para, rotulo, Icone, fase }) => (
            <ItemNav key={para} para={para} rotulo={rotulo} Icone={Icone} fase={fase} />
          ))}
        </nav>

        <div className="border-t border-filete p-3">
          {licenca?.em_carencia && (
            <p className="mb-2 rounded border border-alerta-borda bg-alerta-leve px-2 py-1.5 text-[11px] leading-snug text-alerta">
              Licença vencida. Em carência — renove com o fornecedor.
            </p>
          )}
          <p className="truncate text-xs font-medium text-tinta">{usuario?.nome}</p>
          <p className="truncate text-[11px] capitalize text-tinta-tenue">{usuario?.perfil}</p>
          <button
            onClick={sair}
            className="mt-2 flex items-center gap-1.5 text-xs text-tinta-fraca hover:text-tinta"
          >
            <LogOut size={13} aria-hidden />
            Sair
          </button>
        </div>
      </aside>

      <main className="min-w-0 flex-1">
        <Outlet />
      </main>
    </div>
  );
}

interface ItemNavProps {
  para: string;
  rotulo: string;
  Icone: typeof Cpu;
  fase?: string;
  fim?: boolean;
}

function ItemNav({ para, rotulo, Icone, fase, fim }: ItemNavProps) {
  return (
    <NavLink
      to={para}
      end={fim}
      className={({ isActive }) =>
        [
          "flex items-center gap-2.5 rounded px-3 py-1.5 text-sm",
          // O acento marca o item ativo: identidade, nunca estado do dado.
          isActive ? "bg-acento-leve font-medium text-acento" : "text-tinta-fraca hover:text-tinta",
        ].join(" ")
      }
    >
      <Icone size={15} aria-hidden />
      <span className="flex-1">{rotulo}</span>
      {fase && <span className="text-[10px] font-medium text-tinta-tenue">{fase}</span>}
    </NavLink>
  );
}
