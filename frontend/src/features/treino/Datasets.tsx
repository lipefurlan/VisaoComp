import { useState } from "react";

import { ErroApi } from "@/api/client";
import { Alerta, Botao, Cartao, Pagina, Ressalvas, Rotulo, Vazio } from "@/components/ui";
import { usarProjetos } from "@/features/imagens/api";
import {
  type SplitEntrada,
  usarCriarDataset,
  usarDatasets,
  usarPrevia,
} from "@/features/treino/api";
import { usarProjetoAtivo } from "@/features/imagens/selecao";

const PADRAO: SplitEntrada = {
  modo: "por_sessao",
  proporcao_treino: 0.8,
  seed: 0,
  incluir_sem_rotulo: false,
};

export function Datasets() {
  const { data: projetos } = usarProjetos();
  const projetoId = usarProjetoAtivo();
  const { data: datasets, isPending } = usarDatasets(projetoId);
  const [config, setConfig] = useState<SplitEntrada>(PADRAO);
  const previa = usarPrevia(projetoId);
  const criar = usarCriarDataset(projetoId);

  if (!projetos?.length) {
    return (
      <Pagina titulo="Datasets">
        <Vazio>Crie um projeto e importe imagens antes de versionar um dataset.</Vazio>
      </Pagina>
    );
  }

  const erro = previa.error ?? criar.error;

  return (
    <Pagina
      titulo="Datasets"
      descricao="Cada versão congela quais imagens entram em treino, validação e teste."
    >
      <div className="mt-6 grid max-w-5xl gap-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
        <Cartao>
          <Rotulo>Nova versão</Rotulo>

          <fieldset className="mt-3">
            <legend className="sr-only">Modo de divisão</legend>
            <div className="space-y-2">
              <Opcao
                marcada={config.modo === "por_sessao"}
                aoMarcar={() => setConfig({ ...config, modo: "por_sessao" })}
                titulo="Por sessão (recomendado)"
                descricao="Cada sessão de captura fica inteira de um lado só. É o único modo que produz um número honesto — e ele recusa se houver só uma cena."
              />
              <Opcao
                marcada={config.modo === "aleatorio"}
                aoMarcar={() => setConfig({ ...config, modo: "aleatorio" })}
                titulo="Aleatório"
                descricao="Embaralha por imagem. Fotos da mesma sessão caem nos dois lados e as métricas sobem sem o modelo ter aprendido a generalizar."
              />
            </div>
          </fieldset>

          <div className="mt-4 flex flex-wrap gap-4">
            <Campo
              rotulo="Fração de treino"
              valor={config.proporcao_treino}
              passo={0.05}
              min={0.5}
              max={0.95}
              aoMudar={(v) => setConfig({ ...config, proporcao_treino: v })}
            />
            <Campo
              rotulo="Seed"
              valor={config.seed}
              passo={1}
              min={0}
              max={999}
              aoMudar={(v) => setConfig({ ...config, seed: Math.round(v) })}
            />
          </div>

          <label className="mt-4 flex items-start gap-2 text-xs text-tinta-fraca">
            <input
              type="checkbox"
              checked={config.incluir_sem_rotulo}
              onChange={(e) => setConfig({ ...config, incluir_sem_rotulo: e.target.checked })}
              className="mt-0.5"
            />
            <span>
              Incluir imagens sem rótulo.{" "}
              <span className="text-tinta-tenue">
                Fora por padrão: tratar “não rotulei ainda” como “não tem objeto” ensina o
                modelo a não detectar.
              </span>
            </span>
          </label>

          <div className="mt-5 flex gap-2">
            <Botao variante="secundario" onClick={() => previa.mutate(config)}>
              {previa.isPending ? "Calculando…" : "Prévia"}
            </Botao>
            <Botao
              onClick={() => criar.mutate(config)}
              disabled={criar.isPending || !previa.data}
            >
              {criar.isPending ? "Criando…" : "Criar versão"}
            </Botao>
          </div>

          {erro && (
            <div className="mt-4">
              <Alerta>{erro instanceof ErroApi ? erro.message : "Falha na operação."}</Alerta>
            </div>
          )}
        </Cartao>

        <Cartao>
          <Rotulo>Prévia</Rotulo>
          {!previa.data && (
            <p className="mt-3 text-sm text-tinta-tenue">
              Rode a prévia para ver a divisão antes de gravar. Nada é escrito em disco.
            </p>
          )}
          {previa.data && (
            <div className="mt-3 space-y-4">
              <div className="flex gap-6">
                {(["train", "val", "test"] as const).map((p) => (
                  <div key={p}>
                    <p className="text-xs text-tinta-tenue">
                      {{ train: "treino", val: "validação", test: "teste" }[p]}
                    </p>
                    <p className="font-mono text-xl text-tinta">{previa.data.contagem[p] ?? 0}</p>
                  </div>
                ))}
                <div>
                  <p className="text-xs text-tinta-tenue">cenas distintas</p>
                  <p className="font-mono text-xl text-tinta">{previa.data.sessoes_distintas}</p>
                </div>
              </div>

              {Object.entries(previa.data.sessoes_por_particao).map(([particao, sessoes]) => (
                <div key={particao} className="text-xs">
                  <span className="text-tinta-tenue">{particao}: </span>
                  <span className="text-tinta-fraca">{sessoes.join(", ")}</span>
                </div>
              ))}

              <Ressalvas itens={previa.data.limitacoes} />
            </div>
          )}
        </Cartao>
      </div>

      <h2 className="mt-10 text-sm font-medium text-tinta">Versões</h2>
      {isPending && <p className="mt-3 text-sm text-tinta-tenue">Carregando…</p>}
      {datasets && datasets.length === 0 && (
        <Vazio>Nenhuma versão ainda. Crie a primeira acima.</Vazio>
      )}
      {datasets && datasets.length > 0 && (
        <ul className="mt-3 max-w-5xl space-y-3">
          {datasets.map((d) => (
            <li key={d.id}>
              <Cartao>
                <div className="flex flex-wrap items-baseline justify-between gap-3">
                  <p className="font-medium text-tinta">{d.nome}</p>
                  <p className="font-mono text-xs text-tinta-tenue">
                    {d.hash_conteudo.slice(0, 12)}…
                  </p>
                </div>
                <p className="mt-1 text-xs text-tinta-fraca">
                  {d.n_treino} treino · {d.n_val} validação
                  {d.n_teste > 0 && ` · ${d.n_teste} teste (congelado)`} · modo {d.modo}
                  {d.seed !== null && ` · seed ${d.seed}`}
                </p>
                <p className="mt-1 text-xs text-tinta-tenue">
                  {Object.entries(d.caixas_por_classe_json)
                    .map(([nome, n]) => `${nome}: ${n}`)
                    .join(" · ")}
                </p>
                {d.limitacoes_json.length > 0 && (
                  <div className="mt-3">
                    <Ressalvas itens={d.limitacoes_json} />
                  </div>
                )}
              </Cartao>
            </li>
          ))}
        </ul>
      )}
    </Pagina>
  );
}

function Opcao({
  marcada,
  aoMarcar,
  titulo,
  descricao,
}: {
  marcada: boolean;
  aoMarcar: () => void;
  titulo: string;
  descricao: string;
}) {
  return (
    <label
      className={`flex cursor-pointer gap-2.5 rounded border p-3 ${
        // O acento marca a escolha ativa: identidade da interface, não estado do dado.
        marcada ? "border-acento-borda bg-acento-leve" : "border-filete"
      }`}
    >
      <input type="radio" checked={marcada} onChange={aoMarcar} className="mt-0.5" />
      <span>
        <span className={`block text-sm ${marcada ? "font-medium text-acento" : "text-tinta"}`}>
          {titulo}
        </span>
        <span className="mt-0.5 block text-xs leading-snug text-tinta-fraca">{descricao}</span>
      </span>
    </label>
  );
}

function Campo({
  rotulo,
  valor,
  passo,
  min,
  max,
  aoMudar,
}: {
  rotulo: string;
  valor: number;
  passo: number;
  min: number;
  max: number;
  aoMudar: (v: number) => void;
}) {
  return (
    <label className="text-xs text-tinta-tenue">
      {rotulo}
      <input
        type="number"
        value={valor}
        step={passo}
        min={min}
        max={max}
        onChange={(e) => aoMudar(Number(e.target.value))}
        className="mt-1 block w-28 rounded border border-filete-forte bg-superficie-2 px-2.5 py-1.5 font-mono text-sm text-tinta"
      />
    </label>
  );
}
