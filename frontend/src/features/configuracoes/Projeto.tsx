import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { ErroApi } from "@/api/client";
import { api } from "@/api/client";
import { Alerta, Botao, Cartao, Rotulo, Vazio } from "@/components/ui";
import { type Classe, type Projeto, usarProjeto, usarProjetos } from "@/features/imagens/api";
import { usarProjetoAtivo } from "@/features/imagens/selecao";

const CAMPO = "w-full rounded border border-filete-forte bg-superficie-2 px-2.5 py-1.5 text-sm";

function usarInvalidar() {
  const cliente = useQueryClient();
  return () => {
    for (const chave of ["projetos", "projeto", "resumo", "imagens"]) {
      cliente.invalidateQueries({ queryKey: [chave] });
    }
  };
}

function usarCriarProjeto() {
  const invalidar = usarInvalidar();
  return useMutation({
    mutationFn: (corpo: { nome: string; descricao?: string }) =>
      api<Projeto>("/projetos", { method: "POST", body: corpo }),
    onSuccess: invalidar,
  });
}

function usarCriarClasse(projetoId: number | undefined) {
  const invalidar = usarInvalidar();
  return useMutation({
    mutationFn: (corpo: { nome: string; eh_defeito: boolean; cor?: string }) =>
      api<Classe>(`/projetos/${projetoId}/classes`, { method: "POST", body: corpo }),
    onSuccess: invalidar,
  });
}

function usarAtualizarClasse(projetoId: number | undefined) {
  const invalidar = usarInvalidar();
  return useMutation({
    mutationFn: ({ id, ...corpo }: { id: number } & Record<string, unknown>) =>
      api<Classe>(`/projetos/${projetoId}/classes/${id}`, { method: "PATCH", body: corpo }),
    onSuccess: invalidar,
  });
}

function usarApagarClasse(projetoId: number | undefined) {
  const invalidar = usarInvalidar();
  return useMutation({
    mutationFn: (id: number) =>
      api<void>(`/projetos/${projetoId}/classes/${id}`, { method: "DELETE" }),
    onSuccess: invalidar,
  });
}

interface Resumo {
  total_imagens: number;
  caixas_por_classe: Record<string, number>;
}

/**
 * Projeto e classes (§6.1).
 *
 * Estas duas coisas existiam só na API. O efeito prático era que, depois do
 * `reset_demo.ps1` — que apaga o banco e reaplica o seed, e o seed não cria
 * projeto —, a plataforma ficava vazia e sem nenhuma forma de sair do zero
 * pela tela.
 */
export function AbaProjeto() {
  const { data: projetos } = usarProjetos();
  const projetoId = usarProjetoAtivo();
  const { data: projeto } = usarProjeto(projetoId);
  const { data: resumo } = useQuery({
    queryKey: ["resumo", projetoId],
    queryFn: () => api<Resumo>(`/projetos/${projetoId}/resumo`),
    enabled: projetoId !== undefined,
  });

  const criarProjeto = usarCriarProjeto();
  const criarClasse = usarCriarClasse(projetoId);
  const atualizar = usarAtualizarClasse(projetoId);
  const apagar = usarApagarClasse(projetoId);

  const [nomeProjeto, setNomeProjeto] = useState("");
  const [nomeClasse, setNomeClasse] = useState("");
  const [ehDefeito, setEhDefeito] = useState(false);

  return (
    <div className="space-y-4">
      <Cartao>
        <Rotulo>Projetos</Rotulo>
        {projetos?.length ? (
          <ul className="mt-3 space-y-1.5">
            {projetos.map((p) => (
              <li key={p.id} className="flex justify-between gap-4 text-sm">
                <span className="text-tinta">{p.nome}</span>
                <span className="font-mono text-xs text-tinta-tenue">{p.slug}</span>
              </li>
            ))}
          </ul>
        ) : (
          <Vazio>
            Nenhum projeto. Crie um antes de enviar fotos — é ele que agrupa imagens,
            classes, datasets e modelos.
          </Vazio>
        )}

        <div className="mt-4 flex flex-wrap items-end gap-3 border-t border-filete pt-4">
          <label className="block flex-1 min-w-[12rem]">
            <span className="text-xs text-tinta-tenue">Nome do novo projeto</span>
            <input
              value={nomeProjeto}
              onChange={(e) => setNomeProjeto(e.target.value)}
              placeholder="Tubos"
              className={`mt-1 ${CAMPO}`}
            />
          </label>
          <Botao
            onClick={() =>
              criarProjeto.mutate(
                { nome: nomeProjeto },
                { onSuccess: () => setNomeProjeto("") },
              )
            }
            disabled={!nomeProjeto.trim() || criarProjeto.isPending}
          >
            Criar projeto
          </Botao>
        </div>
        {criarProjeto.error && (
          <div className="mt-3">
            <Alerta>
              {criarProjeto.error instanceof ErroApi
                ? criarProjeto.error.message
                : "Falha ao criar."}
            </Alerta>
          </div>
        )}
      </Cartao>

      {projeto && (
        <Cartao>
          <Rotulo>Classes de “{projeto.nome}”</Rotulo>
          <p className="mt-2 max-w-2xl text-xs leading-snug text-tinta-fraca">
            São elas que aparecem no editor, nas teclas 1 a 9. A marca “defeito” é o que
            decide se uma peça é não conforme na inspeção — ela vem daqui, nunca do nome que
            o modelo usa.
          </p>

          {!projeto.classes.length ? (
            <Vazio>
              Nenhuma classe ainda. Crie pelo menos duas: uma para a peça boa e uma para o
              defeito.
            </Vazio>
          ) : (
            <ul className="mt-3 space-y-2">
              {projeto.classes.map((c) => {
                const caixas = resumo?.caixas_por_classe?.[c.nome] ?? 0;
                return (
                  <li key={c.id} className="flex flex-wrap items-center gap-3">
                    <span className="font-mono text-xs text-tinta-tenue">{c.class_id + 1}</span>
                    <input
                      type="color"
                      value={c.cor}
                      onChange={(e) => atualizar.mutate({ id: c.id, cor: e.target.value })}
                      className="h-6 w-8 cursor-pointer rounded border border-filete"
                      aria-label={`Cor de ${c.nome}`}
                    />
                    <input
                      defaultValue={c.nome}
                      onBlur={(e) =>
                        e.target.value !== c.nome &&
                        atualizar.mutate({ id: c.id, nome: e.target.value })
                      }
                      className="flex-1 min-w-[8rem] rounded border border-filete-forte bg-superficie-2 px-2 py-1 text-sm"
                    />
                    <label className="flex items-center gap-1.5 text-xs text-tinta-fraca">
                      <input
                        type="checkbox"
                        checked={c.eh_defeito}
                        onChange={(e) =>
                          atualizar.mutate({ id: c.id, eh_defeito: e.target.checked })
                        }
                      />
                      é defeito
                    </label>
                    <span className="font-mono text-xs text-tinta-tenue">{caixas} caixas</span>
                    <button
                      onClick={() => {
                        if (
                          caixas === 0 ||
                          window.confirm(
                            `Apagar “${c.nome}” também apaga as ${caixas} caixas já ` +
                              `desenhadas com ela. Isso não volta. Continuar?`,
                          )
                        ) {
                          apagar.mutate(c.id);
                        }
                      }}
                      className="text-xs text-tinta-tenue underline"
                    >
                      apagar
                    </button>
                  </li>
                );
              })}
            </ul>
          )}

          <div className="mt-4 flex flex-wrap items-end gap-3 border-t border-filete pt-4">
            <label className="block flex-1 min-w-[10rem]">
              <span className="text-xs text-tinta-tenue">Nome da nova classe</span>
              <input
                value={nomeClasse}
                onChange={(e) => setNomeClasse(e.target.value)}
                placeholder="Tubo Com Defeito"
                className={`mt-1 ${CAMPO}`}
              />
            </label>
            <label className="flex items-center gap-1.5 pb-2 text-xs text-tinta-fraca">
              <input
                type="checkbox"
                checked={ehDefeito}
                onChange={(e) => setEhDefeito(e.target.checked)}
              />
              é defeito
            </label>
            <Botao
              onClick={() =>
                criarClasse.mutate(
                  { nome: nomeClasse, eh_defeito: ehDefeito },
                  { onSuccess: () => setNomeClasse("") },
                )
              }
              disabled={!nomeClasse.trim() || criarClasse.isPending}
            >
              Criar classe
            </Botao>
          </div>

          {(criarClasse.error || atualizar.error || apagar.error) && (
            <div className="mt-3">
              <Alerta>
                {(criarClasse.error ?? atualizar.error ?? apagar.error) instanceof ErroApi
                  ? ((criarClasse.error ?? atualizar.error ?? apagar.error) as ErroApi).message
                  : "Falha ao salvar."}
              </Alerta>
            </div>
          )}

          <p className="mt-3 text-[11px] leading-snug text-tinta-tenue">
            Renomear uma classe não perde as caixas: elas apontam para o registro, não para o
            texto. Apagar, sim — e por isso a confirmação diz quantas caixas vão junto.
          </p>
        </Cartao>
      )}
    </div>
  );
}
