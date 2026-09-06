import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useRef, useState } from "react";

import { ErroApi } from "@/api/client";
import { Alerta, Botao, Cartao, Rotulo } from "@/components/ui";
import { usarAuth } from "@/features/auth/estado";
import { usarSessoes } from "@/features/imagens/api";

interface Relatorio {
  importadas: number;
  duplicadas: number;
  sem_rotulo: number;
  sessoes_criadas: string[];
  ilegiveis: string[];
}

/**
 * Envio de fotos pelo navegador (§6.2).
 *
 * O caminho que existia antes era "importar pasta", que recebe um caminho de
 * pasta NO SERVIDOR. Isso serve para quem está sentado na máquina; não serve
 * para a equipe de captura, que chega com o cartão da câmera na mão.
 */
export function PainelEnvio({ projetoId }: { projetoId: number | undefined }) {
  const { data: sessoes } = usarSessoes(projetoId);
  const token = usarAuth((e) => e.token);
  const cliente = useQueryClient();
  const entrada = useRef<HTMLInputElement>(null);

  const [destino, setDestino] = useState<string>("nova");
  const [nomeNovo, setNomeNovo] = useState("");
  const [escolhidos, setEscolhidos] = useState<File[]>([]);

  const enviar = useMutation({
    mutationFn: async (arquivos: File[]) => {
      const corpo = new FormData();
      for (const a of arquivos) corpo.append("arquivos", a);
      if (destino === "nova") corpo.append("nova_sessao", nomeNovo);
      else corpo.append("sessao_id", destino);

      const resposta = await fetch(`/api/projetos/${projetoId}/imagens`, {
        method: "POST",
        body: corpo,
        headers: token ? { Authorization: `Bearer ${token}` } : {},
      });
      if (!resposta.ok) {
        const erro = await resposta.json().catch(() => ({}));
        throw new ErroApi(resposta.status, erro.detail ?? "Falha ao enviar.");
      }
      return (await resposta.json()) as Relatorio;
    },
    onSuccess: () => {
      setEscolhidos([]);
      setNomeNovo("");
      if (entrada.current) entrada.current.value = "";
      for (const chave of ["imagens", "sessoes", "resumo", "projeto"]) {
        cliente.invalidateQueries({ queryKey: [chave] });
      }
    },
  });

  const podeEnviar =
    projetoId !== undefined &&
    escolhidos.length > 0 &&
    !enviar.isPending &&
    (destino !== "nova" || nomeNovo.trim().length > 0);

  const megabytes = escolhidos.reduce((s, a) => s + a.size, 0) / 1024 / 1024;

  return (
    <Cartao className="mt-6">
      <Rotulo>Enviar fotos</Rotulo>
      <p className="mt-2 max-w-2xl text-xs leading-snug text-tinta-fraca">
        Selecione as fotos do cartão ou do celular, ou um ZIP com elas. Foto repetida é
        reconhecida pelo conteúdo e ignorada, então pode reenviar sem medo.
      </p>

      <div className="mt-3 grid max-w-2xl gap-3 sm:grid-cols-2">
        <label className="block">
          <span className="text-xs text-tinta-tenue">Sessão de captura</span>
          <select
            value={destino}
            onChange={(e) => setDestino(e.target.value)}
            className="mt-1 w-full rounded border border-filete-forte bg-superficie-2 px-2.5 py-1.5 text-sm"
          >
            <option value="nova">criar uma nova sessão</option>
            {sessoes?.map((s) => (
              <option key={s.id} value={s.id}>
                continuar em “{s.nome}” ({s.total_imagens} fotos)
              </option>
            ))}
          </select>
        </label>

        {destino === "nova" && (
          <label className="block">
            <span className="text-xs text-tinta-tenue">Nome da nova sessão</span>
            <input
              value={nomeNovo}
              onChange={(e) => setNomeNovo(e.target.value)}
              placeholder="rig-A"
              className="mt-1 w-full rounded border border-filete-forte bg-superficie-2 px-2.5 py-1.5 text-sm"
            />
          </label>
        )}
      </div>

      <p className="mt-2 max-w-2xl text-[11px] leading-snug text-tinta-tenue">
        Uma sessão é um conjunto de fotos da mesma situação: mesmo dia, mesma câmera, mesmo
        lugar. É a variação ENTRE elas que permite medir o modelo sem vazamento — por isso
        vale escolher a sessão certa aqui, e não juntar tudo numa só.
      </p>

      <div className="mt-3 flex flex-wrap items-center gap-3">
        <input
          ref={entrada}
          type="file"
          multiple
          accept=".jpg,.jpeg,.png,.bmp,.webp,.zip"
          onChange={(e) => setEscolhidos(Array.from(e.target.files ?? []))}
          className="hidden"
        />
        <Botao variante="secundario" onClick={() => entrada.current?.click()}>
          Escolher arquivos
        </Botao>
        <Botao onClick={() => enviar.mutate(escolhidos)} disabled={!podeEnviar}>
          {enviar.isPending ? "Enviando…" : "Enviar"}
        </Botao>
        {escolhidos.length > 0 && (
          <span className="text-xs text-tinta-fraca">
            {escolhidos.length} arquivo{escolhidos.length > 1 ? "s" : ""} ·{" "}
            {megabytes.toFixed(1)} MB
          </span>
        )}
      </div>

      {enviar.isPending && escolhidos.length > 20 && (
        <p className="mt-3 text-xs text-tinta-tenue">
          Cada foto é redimensionada e conferida no servidor. Com {escolhidos.length} fotos
          isso leva alguns minutos — não feche esta página.
        </p>
      )}

      {enviar.error && (
        <div className="mt-3 max-w-2xl">
          <Alerta>
            {enviar.error instanceof ErroApi ? enviar.error.message : "Falha ao enviar."}
          </Alerta>
        </div>
      )}

      {enviar.data && (
        <dl className="mt-3 max-w-2xl space-y-1 rounded border border-filete bg-canvas px-3 py-2 text-xs">
          <Item rotulo="Fotos enviadas" valor={String(enviar.data.importadas)} />
          <Item rotulo="Repetidas (ignoradas)" valor={String(enviar.data.duplicadas)} />
          {enviar.data.sessoes_criadas.length > 0 && (
            <Item rotulo="Sessão criada" valor={enviar.data.sessoes_criadas.join(", ")} />
          )}
          {enviar.data.ilegiveis.length > 0 && (
            <p className="pt-1 leading-snug text-alerta">
              {enviar.data.ilegiveis.length} arquivo(s) não puderam ser lidos:{" "}
              {enviar.data.ilegiveis.slice(0, 3).join("; ")}
            </p>
          )}
        </dl>
      )}
    </Cartao>
  );
}

function Item({ rotulo, valor }: { rotulo: string; valor: string }) {
  return (
    <div className="flex justify-between gap-4">
      <dt className="text-tinta-fraca">{rotulo}</dt>
      <dd className="font-mono text-tinta">{valor}</dd>
    </div>
  );
}
