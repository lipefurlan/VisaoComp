import { useState } from "react";

import { ErroApi } from "@/api/client";
import { Alerta, Botao, Cartao, Pagina, Rotulo, Vazio } from "@/components/ui";
import { usarAuth } from "@/features/auth/estado";
import { usarCameras, usarTestarCamera } from "@/features/inspecao/api";
import { usarProjetos } from "@/features/imagens/api";

import { PainelConviteAcesso } from "./ConviteAcesso";
import { AbaProjeto } from "./Projeto";
import {
  type Perfil,
  usarAtualizarCamera,
  usarAtualizarLinha,
  usarAtualizarRegra,
  usarAtualizarUsuario,
  usarCriarCamera,
  usarCriarLinha,
  usarCriarUsuario,
  usarDesativarCamera,
  usarDesativarLinha,
  usarInstalarLicenca,
  usarLicenca,
  usarLinhas,
  usarRegras,
  usarTestarRegra,
  usarUsuarios,
} from "./api";

const ABAS = [
  "Projeto e classes",
  "Acesso da banca",
  "Câmeras",
  "Linhas",
  "Regras de saída",
  "Usuários",
  "Licença",
] as const;
type Aba = (typeof ABAS)[number];

export function Configuracoes() {
  // Projeto vem primeiro porque e o unico que precisa existir antes de tudo:
  // sem projeto nao ha imagem, classe, dataset nem modelo.
  const [aba, setAba] = useState<Aba>("Projeto e classes");
  const perfil = usarAuth((e) => e.usuario?.perfil);
  const visiveis = ABAS.filter((a) => a !== "Usuários" || perfil === "admin");

  return (
    <Pagina
      titulo="Configurações"
      descricao="Projeto, classes, câmeras, linhas, regras de saída, usuários e licença."
    >
      <div className="mt-6 flex flex-wrap gap-1 border-b border-filete">
        {visiveis.map((a) => (
          <button
            key={a}
            onClick={() => setAba(a)}
            className={`-mb-px border-b-2 px-3 py-2 text-sm ${
              aba === a
                ? "border-acento text-acento"
                : "border-transparent text-tinta-fraca hover:text-tinta"
            }`}
          >
            {a}
          </button>
        ))}
      </div>

      <div className="mt-6 max-w-3xl">
        {aba === "Projeto e classes" && <AbaProjeto />}
        {aba === "Acesso da banca" && <PainelConviteAcesso />}
        {aba === "Câmeras" && <AbaCameras />}
        {aba === "Linhas" && <AbaLinhas />}
        {aba === "Regras de saída" && <AbaRegras />}
        {aba === "Usuários" && perfil === "admin" && <AbaUsuarios />}
        {aba === "Licença" && <AbaLicenca />}
      </div>
    </Pagina>
  );
}

/** Mensagem de erro da API, sem engolir o motivo. */
function Erro({ de }: { de: unknown }) {
  if (!de) return null;
  return <Alerta>{de instanceof ErroApi ? de.message : "Não consegui salvar."}</Alerta>;
}

const CAMPO =
  "w-full rounded border border-filete-forte bg-superficie-2 px-2.5 py-1.5 text-sm";

function Campo({
  rotulo,
  ajuda,
  children,
}: {
  rotulo: string;
  ajuda?: string;
  children: React.ReactNode;
}) {
  return (
    <label className="block">
      <span className="text-xs text-tinta-tenue">{rotulo}</span>
      {children}
      {ajuda && <span className="mt-0.5 block text-[11px] leading-snug text-tinta-tenue">{ajuda}</span>}
    </label>
  );
}

// ---------------------------------------------------------------- câmeras

function AbaCameras() {
  const { data: projetos } = usarProjetos();
  const projetoId = projetos?.[0]?.id;
  const { data: cameras } = usarCameras();
  const { data: linhas } = usarLinhas();
  const criar = usarCriarCamera(projetoId);
  const atualizar = usarAtualizarCamera();
  const desativar = usarDesativarCamera();
  const testar = usarTestarCamera();

  const [nome, setNome] = useState("Rig da bancada");
  const [tipo, setTipo] = useState("usb");
  const [fonte, setFonte] = useState("1");

  return (
    <div className="space-y-4">
      <Cartao>
        <Rotulo>Nova câmera</Rotulo>
        <div className="mt-3 grid gap-3 sm:grid-cols-3">
          <Campo rotulo="Nome">
            <input value={nome} onChange={(e) => setNome(e.target.value)} className={CAMPO} />
          </Campo>
          <Campo rotulo="Tipo">
            <select value={tipo} onChange={(e) => setTipo(e.target.value)} className={CAMPO}>
              <option value="usb">webcam USB</option>
              <option value="arquivo">arquivo de vídeo</option>
              <option value="rtsp">RTSP</option>
            </select>
          </Campo>
          <Campo
            rotulo="Fonte"
            ajuda={
              tipo === "usb"
                ? "Índice da webcam. No notebook a embutida costuma ser 0 e a externa 1 — e isso muda entre boots."
                : tipo === "arquivo"
                  ? "Nome do arquivo dentro de storage/<empresa>/videos/. Nunca um caminho do disco."
                  : "URL rtsp://…"
            }
          >
            <input value={fonte} onChange={(e) => setFonte(e.target.value)} className={CAMPO} />
          </Campo>
        </div>
        <div className="mt-3 flex items-center gap-3">
          <Botao
            onClick={() => criar.mutate({ nome, tipo, fonte }, { onSuccess: () => setNome("") })}
            disabled={projetoId === undefined || criar.isPending || !nome.trim() || !fonte.trim()}
          >
            Cadastrar câmera
          </Botao>
          {projetoId === undefined && (
            <span className="text-xs text-tinta-tenue">Crie um projeto antes.</span>
          )}
        </div>
        <div className="mt-3">
          <Erro de={criar.error} />
        </div>
      </Cartao>

      {!cameras?.length ? (
        <Vazio>Nenhuma câmera cadastrada ainda.</Vazio>
      ) : (
        cameras.map((c) => (
          <Cartao key={c.id}>
            <div className="flex flex-wrap items-baseline justify-between gap-2">
              <p className="text-sm font-medium text-tinta">
                {c.nome}
                <span className="ml-2 font-mono text-xs font-normal text-tinta-tenue">
                  {c.tipo} · {c.fonte}
                </span>
              </p>
              {!c.ativo && <span className="text-xs text-tinta-tenue">inativa</span>}
            </div>

            <div className="mt-3 grid gap-3 sm:grid-cols-3">
              <Campo rotulo="Fonte">
                <input
                  defaultValue={c.fonte}
                  onBlur={(e) =>
                    e.target.value !== c.fonte &&
                    atualizar.mutate({ id: c.id, fonte: e.target.value })
                  }
                  className={CAMPO}
                />
              </Campo>
              <Campo rotulo="Linha">
                <select
                  value={c.linha_id ?? ""}
                  onChange={(e) =>
                    atualizar.mutate({
                      id: c.id,
                      linha_id: e.target.value ? Number(e.target.value) : null,
                    })
                  }
                  className={CAMPO}
                >
                  <option value="">sem linha</option>
                  {linhas?.map((l) => (
                    <option key={l.id} value={l.id}>
                      {l.nome}
                    </option>
                  ))}
                </select>
              </Campo>
              <Campo rotulo="FPS alvo">
                <input
                  type="number"
                  defaultValue={c.fps_alvo}
                  onBlur={(e) =>
                    Number(e.target.value) !== c.fps_alvo &&
                    atualizar.mutate({ id: c.id, fps_alvo: Number(e.target.value) })
                  }
                  className={CAMPO}
                />
              </Campo>
            </div>

            <div className="mt-3 flex flex-wrap items-center gap-3">
              <Botao variante="secundario" onClick={() => testar.mutate(c.id)}>
                Testar captura
              </Botao>
              {c.ativo && (
                <button
                  onClick={() => desativar.mutate(c.id)}
                  className="text-xs text-tinta-tenue underline"
                >
                  desativar
                </button>
              )}
              <span className="text-xs text-tinta-tenue">
                {c.testada_em ? (
                  <>
                    {c.ultimo_teste_ok ? "abriu e leu frame" : "falhou ao abrir"} ·{" "}
                    {new Date(c.testada_em).toLocaleString("pt-BR")}
                  </>
                ) : (
                  "nunca testada"
                )}
              </span>
            </div>
            {!c.testada_em && (
              <p className="mt-2 text-[11px] leading-snug text-tinta-tenue">
                Trocar a fonte apaga o teste anterior de propósito: ele valia para a fonte
                antiga. Teste de novo antes da apresentação.
              </p>
            )}
            <div className="mt-2">
              <Erro de={atualizar.error ?? desativar.error} />
            </div>
          </Cartao>
        ))
      )}
    </div>
  );
}

// ---------------------------------------------------------------- linhas

function AbaLinhas() {
  const { data: linhas } = usarLinhas();
  const criar = usarCriarLinha();
  const atualizar = usarAtualizarLinha();
  const desativar = usarDesativarLinha();
  const [nome, setNome] = useState("");
  const [meta, setMeta] = useState(500);

  return (
    <div className="space-y-4">
      <Cartao>
        <Rotulo>Nova linha</Rotulo>
        <div className="mt-3 grid gap-3 sm:grid-cols-2">
          <Campo rotulo="Nome">
            <input
              value={nome}
              onChange={(e) => setNome(e.target.value)}
              placeholder="Extrusora 1"
              className={CAMPO}
            />
          </Campo>
          <Campo
            rotulo="Meta de tempo de resposta (ms)"
            ajuda="O dashboard compara o tempo medido contra este número."
          >
            <input
              type="number"
              value={meta}
              onChange={(e) => setMeta(Number(e.target.value))}
              className={CAMPO}
            />
          </Campo>
        </div>
        <div className="mt-3">
          <Botao
            onClick={() =>
              // Limpa o formulario ao gravar: deixar o nome ali convida a um
              // segundo clique, e o segundo clique cria uma linha duplicada.
              criar.mutate({ nome, meta_latencia_ms: meta }, { onSuccess: () => setNome("") })
            }
            disabled={!nome.trim() || criar.isPending}
          >
            Cadastrar linha
          </Botao>
        </div>
        <div className="mt-3">
          <Erro de={criar.error} />
        </div>
      </Cartao>

      {!linhas?.length ? (
        <Vazio>Nenhuma linha cadastrada.</Vazio>
      ) : (
        linhas.map((l) => (
          <Cartao key={l.id}>
            <div className="grid gap-3 sm:grid-cols-3">
              <Campo rotulo="Nome">
                <input
                  defaultValue={l.nome}
                  onBlur={(e) =>
                    e.target.value !== l.nome &&
                    atualizar.mutate({ id: l.id, nome: e.target.value })
                  }
                  className={CAMPO}
                />
              </Campo>
              <Campo rotulo="Meta (ms)">
                <input
                  type="number"
                  defaultValue={l.meta_latencia_ms}
                  onBlur={(e) =>
                    Number(e.target.value) !== l.meta_latencia_ms &&
                    atualizar.mutate({ id: l.id, meta_latencia_ms: Number(e.target.value) })
                  }
                  className={CAMPO}
                />
              </Campo>
              <div className="flex items-end">
                <button
                  onClick={() => desativar.mutate(l.id)}
                  className="text-xs text-tinta-tenue underline"
                >
                  desativar
                </button>
              </div>
            </div>
          </Cartao>
        ))
      )}
      <p className="text-[11px] leading-snug text-tinta-tenue">
        Linhas são desativadas, nunca apagadas: sessões de inspeção antigas apontam para
        elas, e apagar reescreveria o histórico.
      </p>
    </div>
  );
}

// ---------------------------------------------------------------- regras

function AbaRegras() {
  const { data: projetos } = usarProjetos();
  const projetoId = projetos?.[0]?.id;
  const { data: regras } = usarRegras(projetoId);
  const atualizar = usarAtualizarRegra();
  const testar = usarTestarRegra();

  if (!regras?.length) {
    return (
      <Vazio>
        Nenhuma regra de saída. Elas são criadas pelo seed com a lâmpada e o webhook; se
        precisar de outra, fale com quem instalou.
      </Vazio>
    );
  }

  return (
    <div className="space-y-4">
      {regras.map((r) => (
        <Cartao key={r.id}>
          <div className="flex flex-wrap items-baseline justify-between gap-2">
            <p className="text-sm font-medium text-tinta">
              {r.nome}
              <span className="ml-2 font-mono text-xs font-normal text-tinta-tenue">{r.tipo}</span>
            </p>
            {!r.ativo && <span className="text-xs text-tinta-tenue">inativa</span>}
          </div>

          <div className="mt-3 grid gap-3 sm:grid-cols-3">
            <Campo rotulo="Confiança mínima" ajuda="Abaixo disso a regra não dispara.">
              <input
                type="number"
                step="0.05"
                min="0"
                max="1"
                defaultValue={r.conf_min}
                onBlur={(e) =>
                  Number(e.target.value) !== r.conf_min &&
                  atualizar.mutate({ id: r.id, conf_min: Number(e.target.value) })
                }
                className={CAMPO}
              />
            </Campo>
            <Campo rotulo="Espera entre disparos (ms)">
              <input
                type="number"
                defaultValue={r.cooldown_ms}
                onBlur={(e) =>
                  Number(e.target.value) !== r.cooldown_ms &&
                  atualizar.mutate({ id: r.id, cooldown_ms: Number(e.target.value) })
                }
                className={CAMPO}
              />
            </Campo>
            <Campo rotulo="Duração do pulso (ms)">
              <input
                type="number"
                defaultValue={r.pulso_ms}
                onBlur={(e) =>
                  Number(e.target.value) !== r.pulso_ms &&
                  atualizar.mutate({ id: r.id, pulso_ms: Number(e.target.value) })
                }
                className={CAMPO}
              />
            </Campo>
          </div>

          <div className="mt-3 flex flex-wrap items-center gap-3">
            <Botao variante="secundario" onClick={() => testar.mutate(r.id)}>
              Disparar teste
            </Botao>
            <button
              onClick={() => atualizar.mutate({ id: r.id, ativo: !r.ativo })}
              className="text-xs text-tinta-tenue underline"
            >
              {r.ativo ? "desativar" : "reativar"}
            </button>
            {testar.data && (
              <span className="text-xs text-tinta-fraca">
                {testar.data.enviados} enviado(s), {testar.data.falhas} falha(s)
              </span>
            )}
          </div>
          <div className="mt-2">
            <Erro de={atualizar.error ?? testar.error} />
          </div>
        </Cartao>
      ))}
      <p className="text-[11px] leading-snug text-tinta-tenue">
        O segredo do webhook fica no <code className="font-mono">.env</code>, nunca aqui — por
        isso ele não aparece nesta tela nem em exportação nenhuma.
      </p>
    </div>
  );
}

// ---------------------------------------------------------------- usuários

function AbaUsuarios() {
  // Esta aba só é renderizada para admin (a lista de abas já filtra), então a
  // consulta pode ir direto — para os outros perfis ela seria um 403 certo.
  const { data: usuarios, error } = usarUsuarios(true);
  const criar = usarCriarUsuario();
  const atualizar = usarAtualizarUsuario();
  const eu = usarAuth((e) => e.usuario?.id);

  const [nome, setNome] = useState("");
  const [email, setEmail] = useState("");
  const [senha, setSenha] = useState("");
  const [perfil, setPerfil] = useState<Perfil>("operador");

  return (
    <div className="space-y-4">
      <Cartao>
        <Rotulo>Novo usuário</Rotulo>
        <div className="mt-3 grid gap-3 sm:grid-cols-2">
          <Campo rotulo="Nome">
            <input value={nome} onChange={(e) => setNome(e.target.value)} className={CAMPO} />
          </Campo>
          <Campo rotulo="E-mail">
            <input value={email} onChange={(e) => setEmail(e.target.value)} className={CAMPO} />
          </Campo>
          <Campo rotulo="Senha" ajuda="Pelo menos 8 caracteres.">
            <input
              type="password"
              value={senha}
              onChange={(e) => setSenha(e.target.value)}
              className={CAMPO}
            />
          </Campo>
          <Campo rotulo="Perfil">
            <select
              value={perfil}
              onChange={(e) => setPerfil(e.target.value as Perfil)}
              className={CAMPO}
            >
              <option value="operador">operador — só inspeciona e vê as próprias sessões</option>
              <option value="supervisor">supervisor — treina, avalia e configura</option>
              <option value="admin">admin — tudo, incluindo usuários e licença</option>
            </select>
          </Campo>
        </div>
        <div className="mt-3">
          <Botao
            onClick={() => {
              criar.mutate(
                { nome, email, senha, perfil },
                { onSuccess: () => { setNome(""); setEmail(""); setSenha(""); } },
              );
            }}
            disabled={criar.isPending || !nome.trim() || !email.trim() || senha.length < 8}
          >
            Criar usuário
          </Botao>
        </div>
        <div className="mt-3">
          <Erro de={criar.error} />
        </div>
      </Cartao>

      <Erro de={error} />

      {usuarios?.map((u) => (
        <Cartao key={u.id}>
          <div className="flex flex-wrap items-baseline justify-between gap-2">
            <p className="text-sm text-tinta">
              {u.nome}
              <span className="ml-2 text-xs text-tinta-tenue">{u.email}</span>
            </p>
            <span className="text-xs text-tinta-tenue">
              {u.ultimo_login
                ? `entrou em ${new Date(u.ultimo_login).toLocaleDateString("pt-BR")}`
                : "nunca entrou"}
            </span>
          </div>
          <div className="mt-3 flex flex-wrap items-center gap-3">
            <select
              value={u.perfil}
              onChange={(e) => atualizar.mutate({ id: u.id, perfil: e.target.value })}
              className="rounded border border-filete-forte bg-superficie-2 px-2 py-1 text-xs"
            >
              <option value="operador">operador</option>
              <option value="supervisor">supervisor</option>
              <option value="admin">admin</option>
            </select>
            <button
              onClick={() => atualizar.mutate({ id: u.id, ativo: !u.ativo })}
              className="text-xs text-tinta-tenue underline"
            >
              {u.ativo ? "desativar" : "reativar"}
            </button>
            {u.id === eu && <span className="text-xs text-tinta-tenue">(é você)</span>}
          </div>
        </Cartao>
      ))}
      <div>
        <Erro de={atualizar.error} />
      </div>
    </div>
  );
}

// ---------------------------------------------------------------- licença

function AbaLicenca() {
  const { data: licenca } = usarLicenca();
  const instalar = usarInstalarLicenca();
  const perfil = usarAuth((e) => e.usuario?.perfil);
  const [chave, setChave] = useState("");

  return (
    <div className="space-y-4">
      <Cartao>
        <Rotulo>Licença instalada</Rotulo>
        {!licenca ? (
          <p className="mt-3 text-sm text-tinta-tenue">Carregando…</p>
        ) : licenca.problema ? (
          <div className="mt-3">
            <Alerta>{licenca.problema}</Alerta>
          </div>
        ) : (
          <dl className="mt-3 space-y-1.5 text-sm">
            <Linha2 rotulo="Empresa" valor={licenca.empresa ?? "—"} />
            <Linha2 rotulo="Plano" valor={licenca.plano ?? "—"} />
            <Linha2
              rotulo="Vence em"
              valor={
                licenca.expira_em
                  ? new Date(licenca.expira_em).toLocaleDateString("pt-BR")
                  : "—"
              }
            />
            <Linha2
              rotulo="Dias restantes"
              valor={String(licenca.dias_restantes ?? "—")}
              alerta={(licenca.dias_restantes ?? 99) < 15}
            />
            <Linha2 rotulo="Câmeras no plano" valor={String(licenca.max_cameras ?? "sem limite")} />
          </dl>
        )}
        {licenca?.em_carencia && (
          <div className="mt-3">
            <Alerta>
              A licença venceu e está no período de carência. O sistema continua funcionando,
              mas isso acaba — peça uma chave nova ao fornecedor.
            </Alerta>
          </div>
        )}
      </Cartao>

      {perfil === "admin" && (
        <Cartao>
          <Rotulo>Instalar outra chave</Rotulo>
          <p className="mt-2 text-xs leading-snug text-tinta-fraca">
            Cole a chave que o fornecedor enviou. Ela é conferida antes de ser gravada: uma
            chave inválida seria recusada aqui, e não depois — trocar uma licença boa por uma
            ruim derrubaria o login de todo mundo, inclusive o seu.
          </p>
          <textarea
            value={chave}
            onChange={(e) => setChave(e.target.value)}
            rows={4}
            placeholder="eyJhbGciOiJFZERTQSIs…"
            className="mt-3 w-full rounded border border-filete-forte bg-superficie-2 px-2.5 py-1.5 font-mono text-xs"
          />
          <div className="mt-3">
            <Botao
              onClick={() =>
                instalar.mutate(chave.trim(), { onSuccess: () => setChave("") })
              }
              disabled={chave.trim().length < 20 || instalar.isPending}
            >
              Instalar
            </Botao>
          </div>
          <div className="mt-3">
            <Erro de={instalar.error} />
          </div>
        </Cartao>
      )}
    </div>
  );
}

function Linha2({
  rotulo,
  valor,
  alerta,
}: {
  rotulo: string;
  valor: string;
  alerta?: boolean;
}) {
  return (
    <div className="flex justify-between gap-4">
      <dt className="text-tinta-tenue">{rotulo}</dt>
      <dd className={`font-mono ${alerta ? "text-alerta" : "text-tinta"}`}>{valor}</dd>
    </div>
  );
}
