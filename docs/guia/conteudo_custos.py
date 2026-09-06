"""Conteudo do PDF de custos: o que custa hoje, e o que custaria em producao.

Precos levantados em 06/09/2026 contra loja com preco visivel (Kabum, Bau da
Eletronica, Eletrorastro, 5F Systems, BSE Paineis) e contra a pagina oficial de
preco de cada servico de nuvem. Onde o item so existe sob consulta no Brasil,
esta escrito ESTIMATIVA.

Passou por uma rodada de refutacao: 57 checagens, 21 encontraram erro ou omissao
e foram corrigidas aqui. A frota morreu antes de fechar (61 de 74 agentes), e o
que faltou esta marcado como "nao pesquisado" em vez de preenchido no chute.
"""

from __future__ import annotations

import json
import sys

# ------------------------------------------------------------------ capitulo 1

RESUMO = {
    "titulo": "O resumo em uma página",
    "subtitulo": "Quanto custa hoje, e quanto custaria numa fábrica de verdade.",
    "blocos": [
        {
            "tipo": "paragrafo",
            "texto": "O VisãoComp roda inteiro na máquina de quem usa: o modelo roda na "
            "placa de vídeo, a câmera é USB, o banco é um arquivo em disco. Isso muda a "
            "conta de custo por completo — não há servidor para pagar por mês, e o que "
            "existe é hardware que se compra uma vez.",
        },
        {
            "tipo": "tabela",
            "titulo": "Os três cenários",
            "colunas": ["Cenário", "Investimento", "Mensalidade", "O que é"],
            "linhas": [
                [
                    "A — TCC, hoje",
                    "R$ 0 a 580",
                    "R$ 0",
                    "O notebook e o celular que já existem. O gasto opcional é uma webcam e uma luminária",
                ],
                [
                    "B — Estação piloto",
                    "R$ 10.000 a 11.800",
                    "R$ 0",
                    "Um primeiro cliente de verdade: PC com GPU, nobreak, quadro, sinaleiro",
                ],
                [
                    "C — Estação industrial",
                    "R$ 25.300 a 54.000",
                    "R$ 0",
                    "Câmera industrial, óptica, iluminação de visão de máquina. Faixa estimada",
                ],
                [
                    "Nuvem (opcional)",
                    "—",
                    "R$ 60 a 230",
                    "Só se a gestão for para a nuvem. Não é necessário para nada disso funcionar",
                ],
            ],
        },
        {
            "tipo": "aviso",
            "titulo": "o número que mais surpreende",
            "texto": "O MVP do TCC custa praticamente zero. Não porque foi feito de "
            "improviso, mas porque a arquitetura coloca o trabalho pesado numa placa de "
            "vídeo que já existe. Nenhum dos R$ 0 aqui é resultado de cortar qualidade: é "
            "resultado de não pagar aluguel por uma GPU que já está na mesa.",
        },
        {
            "tipo": "nota",
            "titulo": "de onde vêm os números",
            "texto": "Preços de loja brasileira com preço visível, e páginas oficiais de "
            "preço dos serviços de nuvem. O cenário C tem itens que no Brasil só se vendem "
            "sob consulta — esses estão marcados como ESTIMATIVA e não devem ser citados "
            "como preço firme.",
        },
    ],
}

# ------------------------------------------------------------------ capitulo 2

CENARIO_A = {
    "titulo": "Cenário A — o TCC, hoje",
    "subtitulo": "O que já está em uso, e o que valeria a pena comprar.",
    "blocos": [
        {
            "tipo": "tabela",
            "titulo": "Itens",
            "colunas": ["Item", "Preço", "Situação"],
            "linhas": [
                ["Notebook com RTX 3060 Laptop 6 GB", "R$ 0", "já existe — é onde tudo roda"],
                ["Celular como câmera de demonstração", "R$ 0", "já existe — manda a foto pela tela"],
                ["Webcam USB Logitech C920s", "R$ 429,99", "opcional, para fixar a câmera no rig"],
                ["Ring light 26 cm com tripé", "R$ 149,90", "opcional, para a luz não mudar entre sessões"],
                ["Tábua, papel-cartão, papelão, braçadeiras", "~R$ 60", "o rig improvisado do guia"],
                ["Domínio (subdomínio de um que já existe)", "R$ 0", "detecta.felipefurlan.com.br"],
                ["Página estática na Netlify", "R$ 0", "plano gratuito cobre"],
                ["Túnel Cloudflare para a demonstração", "R$ 0", "um comando, sem conta"],
                ["Certificado HTTPS", "R$ 0", "emitido automaticamente"],
            ],
        },
        {
            "tipo": "paragrafo",
            "titulo": "Total",
            "texto": "Entre R$ 0 e R$ 580, dependendo de quanto se improvisa. Mensalidade: "
            "zero. O domínio já é pago e o subdomínio não custa nada a mais.",
        },
        {
            "tipo": "nota",
            "titulo": "o que não entra nesta conta",
            "texto": "As horas de trabalho — montar o rig, fotografar, rotular, ensaiar. É "
            "o custo real do projeto e ele não é financeiro. São cerca de 1 dia para o rig, "
            "4 sessões de 1 hora, 5 horas de rotulagem e 2 ensaios.",
        },
    ],
}

# ------------------------------------------------------------------ capitulo 3

CENARIO_B = {
    "titulo": "Cenário B — estação piloto",
    "subtitulo": "Um primeiro cliente de verdade, numa linha que já existe.",
    "blocos": [
        {
            "tipo": "paragrafo",
            "texto": "É o degrau realista entre o TCC e uma instalação industrial. Serve "
            "para provar valor numa linha durante semanas, com equipamento comprado em "
            "loja comum, sem importação e sem projeto elétrico.",
        },
        {
            "tipo": "tabela",
            "titulo": "Itens",
            "colunas": ["Item", "Preço"],
            "linhas": [
                ["PC Ryzen 5 5500 + RTX 5060 8 GB + 32 GB + SSD 1 TB + Windows 11 Pro", "R$ 7.478,40"],
                ["Câmera: webcam C920s", "R$ 429,99"],
                ["ou câmera USB global shutter 5 MP 50 fps", "R$ 1.767,77"],
                ["Ring light 26 cm com tripé", "R$ 149,90"],
                ["Perfil de alumínio 30×30 para fixação, ~3 m", "R$ 90 a 261"],
                ["Nobreak SMS Lite 1200 VA", "R$ 719,99"],
                ["Quadro de comando IP54 400×300×200", "R$ 132 a 470"],
                ["Cabo extensor USB 3.0 ativo 10 m", "R$ 359,99"],
                ["Sinalizador torre Metaltex 24 V, 3 cores com buzzer", "R$ 597,84"],
                ["Módulo relé 5 V, 4 canais", "R$ 27,50"],
            ],
        },
        {
            "tipo": "paragrafo",
            "titulo": "Total",
            "texto": "R$ 9.986 a R$ 11.805, uma vez. Mensalidade: zero, se a gestão "
            "continuar rodando na própria máquina.",
        },
        {
            "tipo": "aviso",
            "titulo": "o item que decide a qualidade não é o mais caro",
            "texto": "Entre a webcam de R$ 430 e a câmera global shutter de R$ 1.768, a "
            "diferença aparece quando a peça se move rápido: o obturador rolante da webcam "
            "distorce objeto em movimento, e o global shutter congela. Numa esteira lenta a "
            "webcam resolve; numa rápida, não. Isso se decide medindo a velocidade da linha "
            "do cliente, não pelo orçamento.",
        },
    ],
}

# ------------------------------------------------------------------ capitulo 4

CENARIO_C = {
    "titulo": "Cenário C — estação industrial",
    "subtitulo": "Equipamento de chão de fábrica. Os números aqui são estimativa.",
    "blocos": [
        {
            "tipo": "aviso",
            "titulo": "leia antes de citar qualquer número desta página",
            "texto": "No Brasil, câmera industrial e iluminação de visão de máquina são "
            "vendidas sob consulta — não há preço público. As faixas abaixo partem de preço "
            "internacional mais uma margem de importação que varia muito. São ordem de "
            "grandeza, não orçamento.",
        },
        {
            "tipo": "tabela",
            "titulo": "Itens",
            "colunas": ["Item", "Faixa estimada"],
            "linhas": [
                ["Câmera industrial USB3, global shutter, 4.1 MP 90 fps", "R$ 8.500 a 10.500"],
                ["Lente C-mount 5 MP industrial", "R$ 2.000 a 7.000"],
                ["Iluminação de visão de máquina 24 V + controlador de disparo", "R$ 3.000 a 10.000"],
                ["Computador com RTX 5060 ou superior", "R$ 7.478 a 12.000"],
                ["Quadro IP54/IP65 maior, com ventilação", "R$ 1.500 a 4.000"],
                ["Nobreak senoidal puro dimensionado", "R$ 720 a 2.500"],
                ["Acionamento: relé industrial ou CLP + sinaleiro torre", "R$ 600 a 3.500"],
                ["Estrutura, pórtico, fixação, enclausuramento óptico", "R$ 1.000 a 3.000"],
                ["Cabeamento, conectores travados, fonte 24 V, disjuntores", "R$ 500 a 1.500"],
            ],
        },
        {
            "tipo": "paragrafo",
            "titulo": "Total de hardware",
            "texto": "R$ 25.300 a R$ 54.000, como estimativa.",
        },
        {
            "tipo": "aviso",
            "titulo": "o que NÃO foi pesquisado, e provavelmente é o maior custo",
            "texto": "Integração, instalação elétrica, adequação à NR-12, calibração e "
            "comissionamento. Manutenção, reposição de LED e limpeza óptica. Energia da "
            "estação ligada 24 horas. Em projeto industrial, a integração costuma custar "
            "tanto quanto o equipamento — e nada disso está nas faixas acima. Citar o total "
            "de hardware como custo do projeto seria erro grosseiro.",
        },
    ],
}

# ------------------------------------------------------------------ capitulo 5

NUVEM = {
    "titulo": "Nuvem — só se a gestão sair da máquina",
    "subtitulo": "Nada disso é necessário para o sistema funcionar.",
    "blocos": [
        {
            "tipo": "paragrafo",
            "texto": "Hoje a plataforma inteira roda na máquina e a nuvem não entra na "
            "conta. Se um dia a camada de gestão — projetos, acervo, rotulagem, dashboard, "
            "histórico — for para a nuvem, com um agente local rodando treino e inspeção, "
            "os números são estes. O treino e a inspeção continuam na máquina em qualquer "
            "cenário: não existe placa de vídeo nesses serviços, nem acesso à câmera USB.",
        },
        {
            "tipo": "tabela",
            "titulo": "Porte pequeno: 1 a 3 clientes, 5 linhas, 50 mil eventos/mês, 20 GB de imagens",
            "colunas": ["Opção", "Mensal (US$)", "Mensal (R$)"],
            "linhas": [
                ["Fly.io — API 512 MB + Postgres próprio + 50 GB de saída", "11,74", "~60"],
                ["Railway — API + Postgres + 50 GB de saída + assinatura", "17 a 25", "87 a 128"],
                ["Supabase Pro — banco + 100 GB de armazenamento", "25", "~128"],
                ["Imagens no Cloudflare R2", "0,15 a 0,30", "1 a 2"],
                ["Imagens no Backblaze B2", "0,07", "~0,36"],
                ["Imagens na AWS S3", "0,79 a 5,30", "4 a 27"],
                ["Domínio .com.br, renovação anual", "—", "R$ 40/ano"],
                ["Certificado HTTPS", "0", "0"],
                ["Túnel Cloudflare para o agente local", "0", "0"],
            ],
        },
        {
            "tipo": "tabela",
            "titulo": "Estimativa fechada",
            "colunas": ["Cenário", "Mensal"],
            "linhas": [
                ["Mínimo — Fly.io enxuto + R2 + domínio", "US$ 12,50 / ~R$ 64"],
                ["Confortável — compute com folga + banco gerenciado + R2", "US$ 38 a 45 / R$ 195 a 230"],
            ],
        },
        {
            "tipo": "aviso",
            "titulo": "os planos gratuitos não servem para produção",
            "texto": "O Supabase gratuito pausa o projeto depois de uma semana sem uso, e o "
            "Postgres gratuito da Render expira em 30 dias. Servem para experimentar, não "
            "para um cliente que depende do sistema.",
        },
        {
            "tipo": "nota",
            "titulo": "onde a conta se decide",
            "texto": "Neste porte o custo é dominado por computador ocioso, não por dados. "
            "Guardar 20 GB de imagens custa menos de R$ 2 por mês no armazenamento de "
            "objetos; o que pesa é manter uma máquina de pé 24 horas. Por isso a diferença "
            "entre Fly.io e Railway é grande em porcentagem e pequena em reais.",
        },
    ],
}

# ------------------------------------------------------------------ capitulo 6

INTERNET = {
    "titulo": "Custo de colocar na internet",
    "subtitulo": "O que se paga para o projeto ter endereço.",
    "blocos": [
        {
            "tipo": "tabela",
            "titulo": "Comparação",
            "colunas": ["Caminho", "Mensal", "O que entrega", "O que custa além do dinheiro"],
            "linhas": [
                [
                    "Vitrine estática + túnel na hora",
                    "R$ 0",
                    "Endereço sempre no ar; demonstração ao vivo quando quiser",
                    "A URL da demonstração muda a cada abertura — resolvido pelo QR code",
                ],
                [
                    "Túnel nomeado da Cloudflare",
                    "R$ 0",
                    "O mesmo endereço serve a vitrine e a plataforma",
                    "Mover o domínio inteiro para o DNS da Cloudflare, mexendo no site que já está no ar",
                ],
                [
                    "ngrok com domínio próprio",
                    "US$ 20 (~R$ 102)",
                    "Igual ao anterior, sem mexer no DNS",
                    "US$ 20 por mês",
                ],
                [
                    "Cloudflare mantendo o DNS na Netlify",
                    "US$ 250 (~R$ 1.280)",
                    "Igual",
                    "Exige plano Business. Fora de questão",
                ],
            ],
        },
        {
            "tipo": "aviso",
            "titulo": "duas ressalvas do túnel nomeado que só apareceram na verificação",
            "texto": "Primeira: o vídeo ao vivo só atravessa o túnel a partir do "
            "cloudflared 2025.5.0 — versões anteriores acumulam a resposta em vez de "
            "transmitir, e a imagem simplesmente não aparece. Segunda: o proxy da "
            "Cloudflare tem um tempo limite de 125 segundos por resposta, e a documentação "
            "não diz se ele reinicia a cada pedaço enviado. Isso precisa ser testado com o "
            "vídeo aberto por 10 minutos antes de confiar.",
        },
        {
            "tipo": "nota",
            "titulo": "sobre os termos de uso",
            "texto": "Os planos gratuito, Pro e Business da Cloudflare proíbem servir vídeo "
            "pela rede de distribuição deles. Um vídeo de inspeção contínuo se encaixa "
            "nesse texto. Para um trabalho acadêmico com um usuário o volume é desprezível "
            "e a consequência prevista é limitar o acesso, com aviso — mas isso é avaliação "
            "de risco, não permissão. Num produto de verdade, esse caminho precisa ser "
            "revisto.",
        },
    ],
}

CAPITULOS = [RESUMO, CENARIO_A, CENARIO_B, CENARIO_C, NUVEM, INTERNET]

DADOS = {
    "titulo": "Quanto custa",
    "corrente": "Custos",
    "subtitulo": "O sistema de inspeção por visão computacional: o que custa hoje no TCC, "
    "e o que custaria numa linha de produção de verdade.",
    "rodape": "VisãoComp &middot; TCC Sistema de Visão Computacional &middot; "
    "Felipe Furlan &middot; setembro de 2026<br>"
    "Preços de setembro de 2026. Itens marcados <b>ESTIMATIVA</b> não têm preço "
    "público no Brasil e não devem ser citados como orçamento.",
    "apos_sumario": "",
    "anexos": "",
    "capitulos": CAPITULOS,
}


if __name__ == "__main__":
    json.dump(DADOS, open(sys.argv[1], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"capitulos: {len(CAPITULOS)} | blocos: {sum(len(c['blocos']) for c in CAPITULOS)}")
