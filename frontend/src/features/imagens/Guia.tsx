import { useQuery } from "@tanstack/react-query";

import { api } from "@/api/client";
import { Cartao, Pagina, Rotulo, Vazio } from "@/components/ui";
import { usarProjetos } from "@/features/imagens/api";
import { usarProjetoAtivo } from "@/features/imagens/selecao";

interface Meta {
  chave: string;
  rotulo: string;
  porque: string;
  alvo: number;
  atual: number;
  atingida: boolean;
}

interface Resumo {
  total_imagens: number;
  total_sessoes: number;
  cenas_distintas: number;
  imagens_por_sessao: Record<string, number>;
  caixas_por_classe: Record<string, number>;
  sem_rotulo: number;
  metas: Meta[];
  alertas: string[];
}

/** O guia existe porque quem fotografa geralmente não é quem conhece o plano. */
const COMO_FOTOGRAFAR = [
  {
    titulo: "Uma peça bem visível, às vezes duas",
    detalhe:
      "A maioria das fotos com uma peça só. Reserve umas 20% com duas peças juntas, e algumas com uma peça parcialmente encoberta — é isso que ensina o modelo a não se perder quando as peças se encostam na esteira.",
  },
  {
    titulo: "Enquadre como a câmera da linha vai ver",
    detalhe:
      "Mesma altura, mesmo ângulo, mesma distância aproximada da câmera que vai ficar instalada. Foto bonita de perto não ajuda: o modelo aprende o que vê no treino e vai encontrar outra coisa na linha.",
  },
  {
    titulo: "Fundo liso e fosco",
    detalhe:
      "Papel-cartão cinza ou uma superfície sem estampa. Fundo com textura, madeira veiada ou reflexo faz o modelo aprender o fundo junto com a peça.",
  },
  {
    titulo: "Foco na peça, sem tremer",
    detalhe:
      "Foto desfocada ensina errado e é pior que foto nenhuma. Se estiver escuro, acenda mais luz em vez de deixar a câmera arrastar o obturador.",
  },
  {
    titulo: "Mesma quantidade de cada condição",
    detalhe:
      "Se metade das peças é boa e metade tem defeito, fotografe metade e metade. Uma classe com menos de 15% das caixas vira um mAP que não significa nada.",
  },
  {
    titulo: "Varie o defeito, não só a peça",
    detalhe:
      "Amassados de tamanhos diferentes, em posições diferentes, mais e menos evidentes. Se todo defeito da base for do mesmo tipo, o modelo só reconhece aquele.",
  },
];

const O_QUE_VARIAR = [
  ["Dia", "Sessões em dias diferentes, não todas na mesma tarde."],
  ["Luz", "Uma com a luminária, outra com a luz do ambiente. Sem alternar, o modelo aprende a iluminação."],
  ["Câmera", "Se der, uma sessão no celular e outra na webcam da linha."],
  ["Posição da peça", "Gire a peça entre as fotos. Não fotografe 40 vezes o mesmo lado."],
];

const O_QUE_EVITAR = [
  "Tirar as 270 fotos de uma vez só, num dia só, no mesmo lugar — dá o mesmo trabalho e vale por uma sessão.",
  "Fotos quase idênticas em rajada. Vinte fotos do mesmo ângulo contam como uma.",
  "Recortar ou editar as fotos depois. A câmera da linha não vai recortar nada.",
  "Misturar peças de outro produto no meio — a base fica ambígua.",
];

export function Guia() {
  const { data: projetos } = usarProjetos();
  const projetoId = usarProjetoAtivo();
  const { data: resumo } = useQuery({
    queryKey: ["resumo", projetoId],
    queryFn: () => api<Resumo>(`/projetos/${projetoId}/resumo`),
    enabled: projetoId !== undefined,
  });

  return (
    <Pagina
      titulo="Guia de captura"
      descricao="As fotos decidem o teto do modelo. Nenhum ajuste de treino conserta uma base ruim."
    >
      {!projetos?.length && <Vazio>Crie um projeto para acompanhar as metas.</Vazio>}

      {resumo && (
        <div className="mt-6 max-w-3xl space-y-4">
          <Cartao>
            <Rotulo>Onde o projeto está</Rotulo>
            <ul className="mt-3 space-y-3">
              {resumo.metas.map((m) => (
                <li key={m.chave}>
                  <div className="flex items-baseline justify-between gap-3">
                    <span className="text-sm text-tinta">{m.rotulo}</span>
                    <span
                      className={`font-mono text-sm ${
                        // Falta é ausência, não urgência (ADR-005).
                        m.atingida ? "text-tinta-fraca" : "text-falta"
                      }`}
                    >
                      {m.atual} / {m.alvo}
                    </span>
                  </div>
                  <div className="mt-1 h-1 overflow-hidden rounded bg-filete">
                    <div
                      className={m.atingida ? "h-full bg-filete-forte" : "h-full bg-acento"}
                      style={{ width: `${Math.min(100, (m.atual / m.alvo) * 100)}%` }}
                    />
                  </div>
                  <p className="mt-1.5 text-xs leading-snug text-tinta-fraca">{m.porque}</p>
                </li>
              ))}
            </ul>

            {resumo.alertas.length > 0 && (
              <ul className="mt-4 space-y-1.5 border-t border-filete pt-3">
                {resumo.alertas.map((a) => (
                  <li key={a} className="text-xs leading-snug text-alerta">
                    {a}
                  </li>
                ))}
              </ul>
            )}

            {Object.keys(resumo.imagens_por_sessao).length > 0 && (
              <div className="mt-4 border-t border-filete pt-3">
                <p className="text-[11px] uppercase tracking-wide text-tinta-tenue">
                  Fotos por sessão
                </p>
                <ul className="mt-1.5 space-y-0.5">
                  {Object.entries(resumo.imagens_por_sessao).map(([nome, n]) => (
                    <li key={nome} className="flex justify-between gap-4 text-xs">
                      <span className="truncate text-tinta-fraca">{nome}</span>
                      <span className="font-mono text-tinta-tenue">{n}</span>
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </Cartao>
        </div>
      )}

      <div className="mt-4 grid max-w-3xl gap-4">
        <Cartao>
          <Rotulo>Como tirar cada foto</Rotulo>
          <ul className="mt-3 space-y-3">
            {COMO_FOTOGRAFAR.map((d) => (
              <li key={d.titulo}>
                <p className="text-sm text-tinta">{d.titulo}</p>
                <p className="mt-0.5 text-xs leading-snug text-tinta-fraca">{d.detalhe}</p>
              </li>
            ))}
          </ul>
        </Cartao>

        <Cartao>
          <Rotulo>O que mudar entre uma sessão e outra</Rotulo>
          <p className="mt-2 text-xs leading-snug text-tinta-fraca">
            Isto é o mais importante da página. Uma sessão é um conjunto de fotos tiradas na
            mesma situação. O modelo é medido em fotos de uma sessão que ele nunca viu — se
            todas as sessões forem iguais, a medição não prova nada.
          </p>
          <dl className="mt-3 space-y-2">
            {O_QUE_VARIAR.map(([o_que, como]) => (
              <div key={o_que}>
                <dt className="text-sm text-tinta">{o_que}</dt>
                <dd className="text-xs leading-snug text-tinta-fraca">{como}</dd>
              </div>
            ))}
          </dl>
        </Cartao>

        <Cartao>
          <Rotulo>O que evita retrabalho</Rotulo>
          <ul className="mt-3 space-y-2">
            {O_QUE_EVITAR.map((t) => (
              <li key={t} className="text-xs leading-snug text-tinta-fraca">
                {t}
              </li>
            ))}
          </ul>
        </Cartao>

        <Cartao>
          <Rotulo>Depois de fotografar</Rotulo>
          <ol className="mt-3 list-decimal space-y-1.5 pl-4 text-xs leading-snug text-tinta-fraca">
            <li>
              Passe as fotos para o computador numa pasta por sessão, sem renomear — o horário
              no nome do arquivo é o que separa as sessões automaticamente.
            </li>
            <li>
              Importe em <span className="text-tinta">Imagens</span>. Fotos repetidas são
              ignoradas sozinhas, então não tem problema importar duas vezes.
            </li>
            <li>
              Desenhe as caixas em <span className="text-tinta">Rotular</span>: uma caixa por
              peça, justa na peça, sem sobrar fundo.
            </li>
            <li>Volte aqui e veja se as metas fecharam antes de criar o dataset.</li>
          </ol>
        </Cartao>
      </div>
    </Pagina>
  );
}
