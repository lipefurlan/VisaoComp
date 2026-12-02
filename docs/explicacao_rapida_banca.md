# Explicação rápida para a banca: treino e hospedagem

Resposta curta para quando perguntarem "como o modelo foi treinado?" e "onde isso está
hospedado?". Os números saem do banco da plataforma (projeto Lego, treino v1) e da
configuração do código, não de memória.

---

## Como o modelo foi treinado

**Em uma frase:** é um YOLO11 (Ultralytics) ajustado com fotos nossas, rotuladas na própria
plataforma, treinado na GPU do notebook.

**O caminho, na ordem das telas:**

1. **Imagens.** As fotos entram na plataforma. Foto repetida é descartada pelo `sha256`
   (conteúdo do arquivo, não nome).
2. **Rotular.** Desenhamos as caixas em cada peça e escolhemos a classe. No Lego são duas:
   `OK - 2x2 Amarelo` e `NOK`.
3. **Datasets.** A plataforma separa as fotos em treino e validação e congela essa divisão
   com um hash. Assim dá para provar depois com quais fotos o modelo foi medido.
4. **Treinos.** Escolhemos um preset e a plataforma roda o treino em segundo plano, com as
   métricas aparecendo época a época.
5. **Modelos.** O melhor peso (`best.pt`) vira uma versão do modelo, com `sha256`, e é essa
   versão que a inspeção usa.

**Números do modelo do Lego (v1):**

| Item | Valor |
|---|---|
| Modelo base | YOLO11m (pré-treinado, ajustado com as nossas fotos) |
| Fotos | 98 (78 treino / 20 validação) |
| Caixas rotuladas | 137 `NOK` + 58 `OK - 2x2 Amarelo` |
| Treino | 80 épocas, imagem 640 px, batch 4, melhor época: 72 |
| Tempo | ~8 min numa RTX 3060 Laptop (6 GB) |
| Precisão / Recall | 0,96 / 0,96 |
| mAP50 / mAP50-95 | 0,985 / 0,915 |
| Versões | Ultralytics 8.3.168, PyTorch 2.7.1 (CUDA 12.6) |

O comando equivalente, para quem quiser reproduzir fora da plataforma:

```
yolo detect train data=demo/lego/datasets/v1/data.yaml model=yolo11m.pt epochs=80 imgsz=640 batch=4 device=0 seed=0
```

**Os três presets da plataforma** (a diferença é só tamanho do modelo e tempo):

| Preset | Modelo | Épocas | Tempo aprox. |
|---|---|---|---|
| Rápido | YOLO11n | 8 | 2–3 min (é o que dá para rodar ao vivo) |
| Padrão | YOLO11s | 60 | 12–18 min |
| Preciso | YOLO11m | 80 | ~8 min no Lego (cabe apertado nos 6 GB) |

**A ressalva honesta, e é melhor a gente falar antes que perguntem:** as 98 fotos são de uma
cena só e a divisão foi aleatória. As fotos de validação ficam muito parecidas com as de
treino, então esses números **superestimam** o desempenho real. A própria plataforma marca
isso no dataset ("split aleatório sobre uma única cena"). Para medir de verdade, falta
fotografar cenas diferentes (fundo, luz, ângulo, peça na mão) e separar por sessão. É
justamente o que a tela de Datasets cobra.

---

## Onde a plataforma está hospedada

**Em uma frase:** a plataforma roda no notebook. Na internet fica só a página de
apresentação, e o acesso pelo celular passa por um túnel HTTPS temporário.

**Por que não está na nuvem:** ela depende de três coisas que estão fisicamente na máquina:

- a **GPU** (o treino e a detecção rodam nela; nuvem com GPU custa caro e não estava no
  escopo);
- a **câmera USB** da inspeção;
- o **banco SQLite**, que é um arquivo em disco.

**Como é montado:**

| Parte | Onde roda |
|---|---|
| API (FastAPI) + telas (React) | um processo só no notebook, porta 8000 |
| Treino e avaliação | subprocessos no mesmo notebook, usando a GPU |
| Página de apresentação | estática, na Netlify (não tem o app nem os dados) |
| Tela do celular na banca | túnel HTTPS do Cloudflare (`cloudflared`), aberto só durante a apresentação |

**Por que o túnel:** o navegador do celular só libera a câmera em HTTPS. Pelo IP da rede local
ele recusa. O túnel dá um endereço HTTPS público que aponta para o notebook, e a gente fecha
assim que termina.

**Segurança, se perguntarem:** o professor não recebe senha. A plataforma gera um QR code com
um convite assinado que vale só para a tela do celular e expira sozinho (15, 30 ou 60 min).

**Se perguntarem "e se virasse produto?":** a parte de gestão (cadastros, histórico, painel)
poderia ir para a nuvem. A parte que treina e inspeciona continuaria perto da câmera, numa
máquina com GPU na fábrica. O estudo das opções está em `docs/hospedagem.md`.
