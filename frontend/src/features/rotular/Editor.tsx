import { useEffect, useRef, useState } from "react";
import { Image as KonvaImage, Layer, Rect, Stage, Transformer } from "react-konva";
import type Konva from "konva";

interface Caixa {
  chave: string;
  classe_id: number;
  x1: number;
  y1: number;
  x2: number;
  y2: number;
}

interface Classe {
  id: number;
  nome: string;
  cor: string;
}

interface Props {
  src: string;
  largura: number;
  altura: number;
  classes: Classe[];
  caixas: Caixa[];
  classeAtiva: number;
  selecionada: string | null;
  aoSelecionar: (chave: string | null) => void;
  aoMudarCaixas: (caixas: Caixa[]) => void;
  larguraDisponivel: number;
}

const MIN_LADO_PX = 4;

/**
 * Editor de caixas sobre a imagem.
 *
 * As coordenadas do estado sao SEMPRE em pixels da imagem original, nunca da
 * tela: o zoom vira apenas `escala` no Stage. Guardar coordenada de tela levaria
 * a caixa a se mover sozinha quando a janela muda de tamanho.
 */
export function Editor({
  src,
  largura,
  altura,
  classes,
  caixas,
  classeAtiva,
  selecionada,
  aoSelecionar,
  aoMudarCaixas,
  larguraDisponivel,
}: Props) {
  const [imagem, setImagem] = useState<HTMLImageElement | null>(null);
  const [desenhando, setDesenhando] = useState<Caixa | null>(null);
  const refTransformer = useRef<Konva.Transformer>(null);
  const refCamada = useRef<Konva.Layer>(null);

  useEffect(() => {
    const img = new window.Image();
    img.src = src;
    img.onload = () => setImagem(img);
    return () => {
      img.onload = null;
    };
  }, [src]);

  const escala = Math.min(1, larguraDisponivel / (largura || 1));
  const cor = (id: number) => classes.find((c) => c.id === id)?.cor ?? "#888888";

  useEffect(() => {
    const transformer = refTransformer.current;
    const camada = refCamada.current;
    if (!transformer || !camada) return;
    const alvo = selecionada ? camada.findOne(`#${selecionada}`) : null;
    transformer.nodes(alvo ? [alvo] : []);
    transformer.getLayer()?.batchDraw();
  }, [selecionada, caixas]);

  function posicaoNaImagem(evento: Konva.KonvaEventObject<MouseEvent>) {
    const ponto = evento.target.getStage()?.getPointerPosition();
    if (!ponto) return null;
    return { x: ponto.x / escala, y: ponto.y / escala };
  }

  function comecarDesenho(evento: Konva.KonvaEventObject<MouseEvent>) {
    // Clique numa caixa existente seleciona; clique no fundo comeca uma nova.
    if (evento.target !== evento.target.getStage() && evento.target.attrs.name !== "fundo") return;
    const p = posicaoNaImagem(evento);
    if (!p) return;
    aoSelecionar(null);
    setDesenhando({
      chave: `nova-${caixas.length}-${p.x.toFixed(0)}-${p.y.toFixed(0)}`,
      classe_id: classeAtiva,
      x1: p.x,
      y1: p.y,
      x2: p.x,
      y2: p.y,
    });
  }

  function moverDesenho(evento: Konva.KonvaEventObject<MouseEvent>) {
    if (!desenhando) return;
    const p = posicaoNaImagem(evento);
    if (!p) return;
    setDesenhando({ ...desenhando, x2: p.x, y2: p.y });
  }

  function terminarDesenho() {
    if (!desenhando) return;
    const nova = normalizar(desenhando, largura, altura);
    setDesenhando(null);
    // Caixa minuscula e clique acidental, nao rotulo.
    if (nova.x2 - nova.x1 < MIN_LADO_PX || nova.y2 - nova.y1 < MIN_LADO_PX) return;
    aoMudarCaixas([...caixas, nova]);
    aoSelecionar(nova.chave);
  }

  function aplicarTransformacao(chave: string, no: Konva.Rect) {
    // O Konva escala o no em vez de mudar largura/altura; convertemos de volta
    // para que o estado continue em pixels da imagem.
    const escalaX = no.scaleX();
    const escalaY = no.scaleY();
    no.scaleX(1);
    no.scaleY(1);
    const x1 = no.x() / escala;
    const y1 = no.y() / escala;
    const x2 = x1 + (no.width() * escalaX) / escala;
    const y2 = y1 + (no.height() * escalaY) / escala;

    aoMudarCaixas(
      caixas.map((c) =>
        c.chave === chave ? normalizar({ ...c, x1, y1, x2, y2 }, largura, altura) : c,
      ),
    );
  }

  const visiveis = desenhando ? [...caixas, desenhando] : caixas;

  return (
    <div className="overflow-auto rounded border border-filete bg-superficie">
      <Stage
        width={largura * escala}
        height={altura * escala}
        onMouseDown={comecarDesenho}
        onMouseMove={moverDesenho}
        onMouseUp={terminarDesenho}
        onMouseLeave={terminarDesenho}
        style={{ cursor: "crosshair" }}
      >
        <Layer ref={refCamada}>
          {imagem && (
            <KonvaImage
              image={imagem}
              width={largura * escala}
              height={altura * escala}
              name="fundo"
            />
          )}

          {visiveis.map((c) => {
            const norm = normalizar(c, largura, altura);
            return (
              <Rect
                key={c.chave}
                id={c.chave}
                x={norm.x1 * escala}
                y={norm.y1 * escala}
                width={(norm.x2 - norm.x1) * escala}
                height={(norm.y2 - norm.y1) * escala}
                stroke={cor(c.classe_id)}
                strokeWidth={selecionada === c.chave ? 3 : 2}
                fill={`${cor(c.classe_id)}22`}
                draggable={c.chave !== desenhando?.chave}
                onClick={() => aoSelecionar(c.chave)}
                onTap={() => aoSelecionar(c.chave)}
                onDragEnd={(e) => aplicarTransformacao(c.chave, e.target as Konva.Rect)}
                onTransformEnd={(e) => aplicarTransformacao(c.chave, e.target as Konva.Rect)}
              />
            );
          })}

          <Transformer
            ref={refTransformer}
            rotateEnabled={false}
            keepRatio={false}
            boundBoxFunc={(antiga, nova) =>
              nova.width < MIN_LADO_PX || nova.height < MIN_LADO_PX ? antiga : nova
            }
          />
        </Layer>
      </Stage>
    </div>
  );
}

/** Ordena os cantos e recorta na moldura da imagem. */
function normalizar(c: Caixa, largura: number, altura: number): Caixa {
  const x1 = Math.max(0, Math.min(c.x1, c.x2));
  const x2 = Math.min(largura, Math.max(c.x1, c.x2));
  const y1 = Math.max(0, Math.min(c.y1, c.y2));
  const y2 = Math.min(altura, Math.max(c.y1, c.y2));
  return { ...c, x1, y1, x2, y2 };
}

export type { Caixa, Classe };
