// Gera material_lego_banca.docx: o material do Lego para montar os slides da banca.
// Uso: NODE_PATH=<pasta com node_modules/docx> node gerar_material_lego.js
// Números tirados do banco da plataforma (projeto Lego, treino v1) em 01/12/2026.

const fs = require("fs");
const path = require("path");
const {
  AlignmentType, BorderStyle, Document, Footer, HeadingLevel, ImageRun, LevelFormat,
  PageNumber, PageOrientation, Packer, Paragraph, ShadingType, Table, TableCell,
  TableRow, TextRun, VerticalAlign, WidthType,
} = require("docx");

const IMG = path.join(__dirname, "img");
const AZUL = "13324A";
const VERDE = "2DB872";
const CINZA = "5F6B76";
const FONTE = "Arial";

// A4 deitado: cada página vira um slide.
const LARGURA_UTIL = 16838 - 2 * 1080; // DXA

const img = (nome, largura, altura) =>
  new ImageRun({
    type: nome.endsWith(".png") ? "png" : "jpg",
    data: fs.readFileSync(path.join(IMG, nome)),
    transformation: { width: largura, height: altura },
  });

const p = (texto, opts = {}) =>
  new Paragraph({
    spacing: { after: 120 },
    ...opts,
    children: [new TextRun({ text: texto, font: FONTE, size: 24, color: "222222", ...opts.run })],
  });

const ponto = (texto, negrito) =>
  new Paragraph({
    numbering: { reference: "pontos", level: 0 },
    spacing: { after: 80 },
    children: negrito
      ? [
          new TextRun({ text: negrito, bold: true, font: FONTE, size: 24 }),
          new TextRun({ text: texto, font: FONTE, size: 24 }),
        ]
      : [new TextRun({ text: texto, font: FONTE, size: 24 })],
  });

const titulo = (texto, quebra = true) =>
  new Paragraph({
    heading: HeadingLevel.HEADING_1,
    pageBreakBefore: quebra,
    children: [new TextRun(texto)],
  });

const legenda = (texto) =>
  new Paragraph({
    alignment: AlignmentType.CENTER,
    spacing: { before: 60, after: 0 },
    children: [new TextRun({ text: texto, font: FONTE, size: 18, color: CINZA, italics: true })],
  });

const SEM_BORDA = { style: BorderStyle.NONE, size: 0, color: "FFFFFF" };
const BORDAS_NENHUMA = { top: SEM_BORDA, bottom: SEM_BORDA, left: SEM_BORDA, right: SEM_BORDA };
const BORDA_FINA = { style: BorderStyle.SINGLE, size: 4, color: "D5DCE2" };
const BORDAS_FINAS = { top: BORDA_FINA, bottom: BORDA_FINA, left: BORDA_FINA, right: BORDA_FINA };

// Grade de imagens sem borda: [{ nome, w, h, legenda }]
function grade(itens, total = LARGURA_UTIL) {
  const larg = Math.floor(total / itens.length);
  return new Table({
    width: { size: larg * itens.length, type: WidthType.DXA },
    columnWidths: itens.map(() => larg),
    borders: { ...BORDAS_NENHUMA, insideHorizontal: SEM_BORDA, insideVertical: SEM_BORDA },
    rows: [
      new TableRow({
        children: itens.map(
          (it) =>
            new TableCell({
              width: { size: larg, type: WidthType.DXA },
              borders: BORDAS_NENHUMA,
              verticalAlign: VerticalAlign.TOP,
              children: [
                new Paragraph({ alignment: AlignmentType.CENTER, children: [img(it.nome, it.w, it.h)] }),
                legenda(it.legenda),
              ],
            }),
        ),
      }),
    ],
  });
}

// Tabela de dados: primeira linha é cabeçalho.
function tabela(linhas, larguras) {
  const total = larguras.reduce((a, b) => a + b, 0);
  return new Table({
    width: { size: total, type: WidthType.DXA },
    columnWidths: larguras,
    rows: linhas.map(
      (linha, i) =>
        new TableRow({
          tableHeader: i === 0,
          children: linha.map(
            (celula, j) =>
              new TableCell({
                width: { size: larguras[j], type: WidthType.DXA },
                borders: BORDAS_FINAS,
                shading: i === 0 ? { type: ShadingType.CLEAR, color: "auto", fill: AZUL } : undefined,
                margins: { top: 80, bottom: 80, left: 120, right: 120 },
                children: [
                  new Paragraph({
                    children: [
                      new TextRun({
                        text: celula,
                        font: FONTE,
                        size: 22,
                        bold: i === 0 || j === 0,
                        color: i === 0 ? "FFFFFF" : "222222",
                      }),
                    ],
                  }),
                ],
              }),
          ),
        }),
    ),
  });
}

// Duas colunas: texto à esquerda, conteúdo à direita. `direita` pode ser uma
// função que recebe a largura da coluna (para tabelas aninhadas caberem nela).
function duasColunas(esquerda, direita, proporcao = 0.45) {
  const a = Math.floor(LARGURA_UTIL * proporcao);
  const b = LARGURA_UTIL - a;
  if (typeof direita === "function") direita = direita(b - 200);
  return new Table({
    width: { size: LARGURA_UTIL, type: WidthType.DXA },
    columnWidths: [a, b],
    borders: { ...BORDAS_NENHUMA, insideHorizontal: SEM_BORDA, insideVertical: SEM_BORDA },
    rows: [
      new TableRow({
        children: [
          new TableCell({ width: { size: a, type: WidthType.DXA }, borders: BORDAS_NENHUMA, children: esquerda }),
          new TableCell({ width: { size: b, type: WidthType.DXA }, borders: BORDAS_NENHUMA, children: direita }),
        ],
      }),
    ],
  });
}

const RETRATO = (nome, legendaTexto, w = 210) => ({ nome, w, h: Math.round(w * 4 / 3), legenda: legendaTexto });

const paginas = [
  // 1. Capa
  new Paragraph({ spacing: { before: 1400, after: 480 }, alignment: AlignmentType.CENTER, children: [img("logo.png", 520, 131)] }),
  new Paragraph({
    alignment: AlignmentType.CENTER,
    spacing: { after: 200 },
    children: [new TextRun({ text: "Inspeção de peças Lego com visão computacional", font: FONTE, size: 44, bold: true, color: AZUL })],
  }),
  new Paragraph({
    alignment: AlignmentType.CENTER,
    spacing: { after: 120 },
    children: [new TextRun({ text: "Material de apoio para os slides da banca: treino, resultados e onde a plataforma roda", font: FONTE, size: 26, color: CINZA })],
  }),
  new Paragraph({
    alignment: AlignmentType.CENTER,
    children: [new TextRun({ text: "Números do treino v1 do projeto Lego na plataforma · dezembro de 2026", font: FONTE, size: 20, color: CINZA })],
  }),

  // 2. O problema
  titulo("O que o modelo decide"),
  duasColunas(
    [
      p("Cada peça que aparece na câmera recebe uma de duas classes:"),
      ponto(": a peça certa, 2x2 amarela, sem defeito.", "OK"),
      ponto(": qualquer outra, seja cor errada (vermelha), tamanho errado (2x4, 1x4) ou peça marcada com risco.", "NOK"),
      p(" "),
      p("Os riscos de caneta simulam defeito de superfície: a peça tem o formato certo, mas não pode passar.", { run: { color: CINZA, size: 22 } }),
    ],
    (larg) => [grade([
      RETRATO("foto_ok_mao.jpg", "OK: 2x2 amarela", 190),
      RETRATO("foto_vermelha_mao.jpg", "NOK: cor errada", 190),
      RETRATO("foto_riscadas.jpg", "NOK: riscadas (a sem risco é OK)", 190),
    ], larg)],
    0.36,
  ),

  // 3. Como foi treinado
  titulo("Como o modelo foi treinado"),
  p("Tudo feito pelas telas da plataforma, sem script: é o mesmo caminho que um cliente faria."),
  tabela(
    [
      ["Etapa", "O que acontece"],
      ["1. Imagens", "98 fotos entram na plataforma. Foto repetida é descartada pelo sha256 (conteúdo, não nome)."],
      ["2. Rotular", "Uma caixa em volta de cada peça, com a classe: 137 caixas NOK e 58 OK."],
      ["3. Dataset", "Separação em 78 fotos de treino e 20 de validação, congelada com um hash."],
      ["4. Treino", "YOLO11m (pré-treinado) ajustado com as nossas fotos: 80 épocas, 640 px, ~8 min na RTX 3060."],
      ["5. Modelo", "O melhor peso (época 72) vira a versão v1, com sha256, e é ela que a inspeção usa."],
    ],
    [2600, LARGURA_UTIL - 2600],
  ),
  new Paragraph({ spacing: { before: 200 }, alignment: AlignmentType.CENTER, children: [img("labels.jpg", 300, 300)] }),
  legenda("Quantas caixas de cada classe e onde as peças aparecem nas fotos (gerado no treino)"),

  // 4. Resultados
  titulo("Resultados do treino"),
  duasColunas(
    [
      tabela(
        [
          ["Métrica", "Valor"],
          ["Precisão", "0,96"],
          ["Recall", "0,96"],
          ["mAP50", "0,985"],
          ["mAP50-95", "0,915"],
          ["Tempo de treino", "8 min (RTX 3060, 6 GB)"],
        ],
        [2700, 3200],
      ),
      p(" "),
      p("Precisão: quando o modelo diz que é NOK, quase sempre é.", { run: { size: 22 } }),
      p("Recall: das peças NOK que existiam, quase todas foram achadas.", { run: { size: 22 } }),
      p("mAP: nota geral de acerto da classe e da posição da caixa.", { run: { size: 22 } }),
    ],
    [
      new Paragraph({ alignment: AlignmentType.CENTER, children: [img("results.png", 560, 280)] }),
      legenda("Perda caindo e métricas subindo ao longo das 80 épocas"),
      new Paragraph({ spacing: { before: 160 }, alignment: AlignmentType.CENTER, children: [img("BoxPR_curve.png", 390, 260)] }),
      legenda("Curva precisão × recall por classe"),
    ],
    0.4,
  ),

  // 5. Funcionando
  titulo("O modelo funcionando"),
  p("Fotos de validação, que o modelo não viu no treino. O número ao lado da classe é a confiança."),
  grade([
    RETRATO("pred_17.jpg", "OK na mão, girada", 200),
    RETRATO("pred_15.jpg", "NOK: vermelha", 200),
    RETRATO("pred_04.jpg", "NOK: riscada", 200),
    RETRATO("pred_19.jpg", "Várias peças de uma vez", 200),
  ]),

  // 6. Ressalva
  titulo("Onde ainda erra, e por quê"),
  duasColunas(
    [
      p("Vale falar antes que a banca pergunte:"),
      ponto(" as 98 fotos são da mesma cena (mesmo fundo e luz) e a divisão treino/validação foi aleatória. A validação fica parecida demais com o treino, então os números acima superestimam o desempenho real.", "Os números são otimistas."),
      ponto(" a própria plataforma marca esse dataset com o aviso de split aleatório sobre uma cena única.", "A plataforma avisa."),
      ponto(" peça amarela com risco pequeno às vezes recebe as duas caixas (OK e NOK), como na foto ao lado.", "Caso difícil:"),
    ],
    (larg) => [grade([
      RETRATO("pred_13.jpg", "Dúvida: OK 0,60 × NOK 0,65", 210),
      { nome: "confusion_matrix.png", w: 260, h: 195, legenda: "Matriz de confusão na validação" },
    ], larg)],
    0.42,
  ),

  // 7. Hospedagem
  titulo("Onde a plataforma roda"),
  p("A plataforma roda no notebook. Na internet fica só a página de apresentação."),
  tabela(
    [
      ["Parte", "Onde roda", "Por quê"],
      ["API + telas", "Notebook (FastAPI + React, porta 8000)", "Um processo só serve tudo"],
      ["Treino e detecção", "GPU do notebook (RTX 3060)", "Nuvem com GPU é cara e não estava no escopo"],
      ["Câmera da inspeção", "USB no notebook", "Não existe USB na nuvem"],
      ["Banco de dados", "SQLite, arquivo no notebook", "Simples e sem servidor"],
      ["Página de apresentação", "Netlify (estática)", "Sempre no ar, sem os dados"],
      ["Celular da banca", "Túnel HTTPS (Cloudflare), só durante a apresentação", "O celular só libera a câmera em HTTPS"],
    ],
    [3200, 5600, LARGURA_UTIL - 8800],
  ),
  p(" "),
  p("Se virasse produto: a gestão (cadastros, histórico, painel) iria para a nuvem e a parte que treina e inspeciona ficaria numa máquina com GPU na fábrica, perto da câmera.", { run: { size: 22, color: CINZA } }),

  // 8. Próximos passos
  titulo("Próximos passos para o modelo"),
  ponto(" peça na mão girando, outros ângulos, outros fundos e outra luz.", "Fotografar cenas novas:"),
  ponto(" validar com fotos de uma cena que o modelo nunca viu. Aí o número pode ser citado sem ressalva.", "Separar por sessão:"),
  ponto(" a partição de teste é congelada e usada uma vez só, na avaliação final.", "Guardar um teste:"),
  ponto(" com o fluxo pronto, retreinar leva minutos. O gargalo é foto boa, não código.", "Retreinar:"),
];

const doc = new Document({
  creator: "Accuratus",
  title: "Lego: material para a banca",
  styles: {
    default: { document: { run: { font: FONTE, size: 24 } } },
    paragraphStyles: [
      {
        id: "Heading1",
        name: "Heading 1",
        basedOn: "Normal",
        next: "Normal",
        quickFormat: true,
        run: { font: FONTE, size: 40, bold: true, color: AZUL },
        paragraph: {
          spacing: { before: 0, after: 240 },
          keepNext: true,
          border: { bottom: { style: BorderStyle.SINGLE, size: 12, color: VERDE, space: 6 } },
        },
      },
    ],
  },
  numbering: {
    config: [
      {
        reference: "pontos",
        levels: [{ level: 0, format: LevelFormat.BULLET, text: "•", alignment: AlignmentType.LEFT,
          style: { paragraph: { indent: { left: 400, hanging: 260 } } } }],
      },
    ],
  },
  sections: [
    {
      properties: {
        page: {
          size: { width: 11906, height: 16838, orientation: PageOrientation.LANDSCAPE },
          margin: { top: 1080, bottom: 1080, left: 1080, right: 1080 },
        },
      },
      footers: {
        default: new Footer({
          children: [
            new Paragraph({
              alignment: AlignmentType.RIGHT,
              children: [
                new TextRun({ text: "Accuratus · Lego · ", font: FONTE, size: 16, color: CINZA }),
                new TextRun({ children: [PageNumber.CURRENT], font: FONTE, size: 16, color: CINZA }),
              ],
            }),
          ],
        }),
      },
      children: paginas,
    },
  ],
});

Packer.toBuffer(doc).then((buf) => {
  const saida = path.join(__dirname, "material_lego_banca.docx");
  fs.writeFileSync(saida, buf);
  console.log("ok", saida, buf.length);
});
