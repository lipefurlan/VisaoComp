"""Conteudo do PDF do servidor central: a plataforma atendendo varios clientes.

Os tamanhos de arquivo NAO sao estimativa - foram medidos em
`storage/demo` deste repositorio em 29/09/2026, com o acervo real de tubos,
geis e pessoas. O dimensionamento sai desses numeros.

Precos de peca sao faixa de varejo brasileiro, nao cotacao firme de
fornecedor - mesma convencao do `conteudo_custos.py`.
"""

from __future__ import annotations

import json
import sys

# ------------------------------------------------------------------ capitulo 1

MEDIDO = {
    "titulo": "O que ocupa espaço",
    "subtitulo": "Medido no acervo real, não estimado.",
    "blocos": [
        {
            "tipo": "paragrafo",
            "texto": "Antes de dimensionar qualquer servidor é preciso saber quanto cada "
            "coisa pesa. Os valores abaixo saíram da medição do acervo do próprio projeto — "
            "266 fotos de três domínios diferentes — e não de estimativa.",
        },
        {
            "tipo": "tabela",
            "titulo": "Tamanho de cada item",
            "colunas": ["O que", "Tamanho", "Para que serve"],
            "linhas": [
                ["Foto original", "3,1 MB", "o acervo insubstituível: é o que permite retreinar"],
                ["Cópia de trabalho", "333 KB", "a que a plataforma usa nas telas e no treino"],
                ["Miniatura", "10 KB", "a grade de imagens"],
                ["Recorte da peça num evento", "5,4 KB", "a prova visual do refugo"],
                ["Linha do evento no banco", "~0,5 KB", "contagem, veredito, tempos, confiança"],
                ["Modelo treinado (.pt)", "~5 MB", "o resultado de cada treino"],
            ],
        },
        {
            "tipo": "aviso",
            "titulo": "a conta de dimensionamento",
            "texto": "Somando original, cópia de trabalho, miniatura e as versões de "
            "dataset, cada foto ocupa 4,5 MB. Cada empresa gera mais cerca de 1 GB por mês "
            "de eventos de inspeção. A fórmula é: Y fotos × 4,5 MB + 12 GB por ano.",
        },
        {
            "tipo": "nota",
            "titulo": "retenção é decisão do cliente, não técnica",
            "texto": "Guardar o recorte de toda peça inspecionada dá 6,8 GB por mês numa "
            "linha a 1 peça por segundo em dois turnos. Guardar só os refugos dá 0,2 GB — "
            "34 vezes menos. Quem tem exigência de rastreabilidade guarda tudo por anos; "
            "quem não tem, guarda só a contagem. Essa pergunta define o dimensionamento e "
            "deve ser feita antes de orçar.",
        },
    ],
}

# ------------------------------------------------------------------ capitulo 2

DIMENSIONAMENTO = {
    "titulo": "Quanto servidor é preciso",
    "subtitulo": "Três tamanhos de operação.",
    "blocos": [
        {
            "tipo": "tabela",
            "titulo": "Espaço necessário por cenário",
            "colunas": ["Cenário", "Acervo de fotos", "1º ano", "4 anos"],
            "linhas": [
                ["5 empresas × 2.000 fotos", "45 GB", "~105 GB", "~285 GB"],
                ["20 empresas × 5.000 fotos", "450 GB", "~690 GB", "~1,4 TB"],
                ["50 empresas × 10.000 fotos", "2,25 TB", "~2,85 TB", "~4,7 TB"],
            ],
        },
        {
            "tipo": "aviso",
            "titulo": "armazenamento não é o gargalo",
            "texto": "16 TB úteis atendem 50 empresas por quatro anos. Isso é um servidor "
            "modesto, não um datacenter. O disco é a parte barata do problema.",
        },
        {
            "tipo": "paragrafo",
            "titulo": "A GPU também não é o gargalo",
            "texto": "Um treino leva de 12 a 18 minutos. Quatro treinos por mês por empresa, "
            "vezes 50 empresas, dão 50 horas de placa de vídeo num mês que tem 730. Uma "
            "única GPU dá conta com folga. O que aperta é pico — três clientes disparando "
            "treino às nove da manhã de segunda — e isso se resolve com fila, não com "
            "hardware maior.",
        },
    ],
}

# ------------------------------------------------------------------ capitulo 3

PECAS = {
    "titulo": "A cotação das peças",
    "subtitulo": "O servidor central, item a item.",
    "blocos": [
        {
            "tipo": "tabela",
            "titulo": "Configuração para até 50 empresas",
            "colunas": ["Item", "Faixa"],
            "linhas": [
                ["CPU Ryzen 9 ou Core i7, 12+ núcleos", "R$ 2.500 a 3.500"],
                ["Placa-mãe, 4 slots de RAM, 2 slots M.2", "R$ 1.200 a 2.000"],
                ["64 GB DDR5", "R$ 1.800 a 2.800"],
                ["GPU RTX 5060 Ti 16 GB", "R$ 3.500 a 4.500"],
                ["2 × NVMe 2 TB espelhados (sistema e banco)", "R$ 2.000 a 2.800"],
                ["4 × HD 8 TB em RAID10 — 16 TB úteis", "R$ 5.600 a 8.000"],
                ["Fonte 850 W 80+ Gold", "R$ 700 a 1.100"],
                ["Gabinete 4U rackeável", "R$ 2.000 a 4.000"],
                ["Nobreak senoidal 2 kVA", "R$ 2.500 a 4.000"],
                ["Total", "R$ 21.800 a 32.700"],
            ],
        },
        {
            "tipo": "aviso",
            "titulo": "por que não uma RTX 5090",
            "texto": "A RTX 5090 custa de R$ 20.000 a 33.000 no Brasil — sozinha, mais que "
            "o servidor inteiro. E não resolve nada aqui: o YOLO11 treina confortavelmente "
            "em 16 GB de VRAM, e a RTX 3060 de 6 GB usada no TCC já treina, apenas com "
            "batch menor. Pagar cinco vezes mais para reduzir um treino de 15 para 9 "
            "minutos, num servidor que fica 90% do mês ocioso, é dinheiro parado.",
        },
        {
            "tipo": "nota",
            "titulo": "sobre estes preços",
            "texto": "São faixas de varejo brasileiro, não cotação formal de fornecedor. "
            "Servem para dimensionar a ordem de grandeza do investimento e não devem ser "
            "citadas como orçamento fechado.",
        },
    ],
}

# ------------------------------------------------------------------ capitulo 4

ONDE_MORA = {
    "titulo": "Onde esse servidor mora",
    "subtitulo": "O custo mensal que costuma ser esquecido.",
    "blocos": [
        {
            "tipo": "paragrafo",
            "texto": "Comprar as peças é a parte fácil. Um servidor que atende clientes "
            "precisa de energia contínua, link com IP fixo e refrigeração — e é aí que "
            "entra a mensalidade.",
        },
        {
            "tipo": "tabela",
            "titulo": "Opções de abrigo",
            "colunas": ["Onde", "Mensal", "O que isso implica"],
            "linhas": [
                [
                    "No próprio escritório",
                    "~R$ 260",
                    "só a energia. Faltou luz, caiu para todos os clientes ao mesmo tempo",
                ],
                [
                    "Colocation de entrada, 4U",
                    "R$ 1.000 a 2.000",
                    "exige o gabinete rackeável que já está na cotação",
                ],
                [
                    "Colocation Tier III em São Paulo",
                    "R$ 1.500 a 3.000",
                    "energia e link redundantes: o que se promete ao vender disponibilidade",
                ],
                [
                    "Backup fora do site, 4 TB",
                    "R$ 145",
                    "Backblaze B2 a US$ 6,95 por TB. Some-se a qualquer uma das linhas acima",
                ],
            ],
        },
        {
            "tipo": "paragrafo",
            "titulo": "A conta da energia",
            "texto": "Os R$ 260 do escritório são conta feita, não chute: cerca de 400 W "
            "médios durante as 730 horas do mês dão 292 kWh, a aproximadamente R$ 0,90 o "
            "quilowatt-hora.",
        },
        {
            "tipo": "tabela",
            "titulo": "Consolidado",
            "colunas": ["", "Valor"],
            "linhas": [
                ["Investimento, uma vez", "R$ 21.800 a 32.700"],
                ["Mensalidade (colocation + backup)", "R$ 1.100 a 3.200"],
                ["Diluído em 20 empresas", "R$ 55 a 160 por cliente por mês"],
            ],
        },
        {
            "tipo": "aviso",
            "titulo": "o número que fecha o preço de assinatura",
            "texto": "R$ 55 a 160 por cliente por mês é o custo de infraestrutura de cada "
            "empresa atendida. É sobre esse número que se monta o preço da mensalidade — "
            "e ele cai conforme entram mais clientes, porque o servidor é o mesmo.",
        },
    ],
}

CAPITULOS = [MEDIDO, DIMENSIONAMENTO, PECAS, ONDE_MORA]

DADOS = {
    "titulo": "O servidor central",
    "corrente": "Servidor",
    "subtitulo": "Dimensionamento e cotação de um servidor próprio para hospedar a "
    "plataforma de vários clientes: quanto espaço, quais peças e quanto custa por mês.",
    "rodape": "VisãoComp &middot; TCC Sistema de Visão Computacional &middot; "
    "Felipe Furlan &middot; setembro de 2026<br>"
    "Tamanhos de arquivo <b>medidos</b> no acervo do projeto. Preços de peça são "
    "<b>faixa de varejo</b>, não cotação firme de fornecedor.",
    "apos_sumario": "",
    "anexos": "",
    "capitulos": CAPITULOS,
}


if __name__ == "__main__":
    json.dump(DADOS, open(sys.argv[1], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"capitulos: {len(CAPITULOS)} | blocos: {sum(len(c['blocos']) for c in CAPITULOS)}")
