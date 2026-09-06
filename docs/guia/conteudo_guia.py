"""Conteudo do guia impresso da equipe de captura.

Numeros conferidos contra o codigo, nao contra a memoria:
  - metas 270 fotos / 3 cenas / 4 sessoes de 40-60  -> backend/app/api/projetos.py
  - classe abaixo de 15% das caixas vira alerta     -> mesmo arquivo
  - gap de 3 min separa sessoes                     -> app/services/importacao.py
  - atalhos do editor                               -> frontend/.../rotular/Rotular.tsx
  - tolerancias das fixtures                        -> PLANO.md §14
"""

from __future__ import annotations

import json
import re
import sys

# --------------------------------------------------------------- perfil do objeto
#
# O guia nao cita "tubo" em lugar nenhum - ele fala em "peca", que serve para
# qualquer objeto. O que MUDA com o objeto e o tipo de tarefa:
#
#   deteccao de defeito  -> as classes sao "boa" e "com defeito"
#   classificacao        -> as classes sao variedades (sabor, modelo, cor)
#
# A plataforma trata os dois do mesmo jeito: classes sao do projeto, e cada uma
# pode ser marcada como nao conforme. A diferenca e so de vocabulario - e e por
# isso que o guia usa marcadores em vez de texto fixo.
#
# Trocar o perfil aqui e rodar de novo regenera o PDF inteiro.

PERFIL_DEFEITO = {
    "tarefa": "dizer se a peça está boa ou com defeito",
    "condicao": "condição",
    "condicoes": "condições",
    "cond_a": "peças boas",
    "cond_b": "peças com defeito",
    "o_que_variar": "o tipo e o tamanho do defeito, não repita o mesmo amassado",
    "erro_so_uma": "Só peças boas, ou só com defeito",
    "combinar_titulo": "combinem o que é defeito ANTES da primeira foto",
    "combinar_texto": (
        "Peçam ao Felipe a lista dos defeitos que contam, com uma foto de exemplo de cada "
        "um. Uma peça só é “boa” quando não tem nenhum defeito dessa lista; sujeira e "
        "marcas fora da lista contam como peça boa."
    ),
    "duvida_limite": "uma peça com um risquinho que talvez seja defeito, talvez não",
    "ficha_a": "Quantas eram boas",
    "ficha_b": "Quantas tinham defeito",
    "leva_para_banca": "pelo menos 6 boas e 6 com defeito, embaladas separadas",
}

PERFIL_VARIEDADE = {
    "tarefa": "dizer de que tipo é cada peça",
    "condicao": "classe",
    "condicoes": "classes",
    "cond_a": "peças da classe A",
    "cond_b": "peças das outras classes",
    "o_que_variar": "a posição e o ângulo, não repita a mesma pose",
    "erro_so_uma": "Só peças de uma classe",
    "combinar_titulo": "combinem como reconhecer cada classe ANTES da primeira foto",
    "combinar_texto": (
        "Peçam ao Felipe a lista das classes, com uma foto de exemplo de cada uma. Se uma "
        "peça não se encaixa em nenhuma, não invente: fotografe e anote o número dela na "
        "ficha para ele decidir."
    ),
    "duvida_limite": "uma peça que parece de duas classes ao mesmo tempo",
    "ficha_a": "Quantas de cada classe",
    "ficha_b": "Classe que ficou com menos",
    "leva_para_banca": "pelo menos 6 de cada classe, embaladas separadas",
}

# Trocar aqui. O `--variedade` na linha de comando tambem troca.
PERFIL = PERFIL_DEFEITO

# Embalagem metalizada (sache, gel, blister) reflete a luz da luminaria e o
# brilho estoura justamente sobre a impressao. Vale para qualquer produto
# embalado, entao o bloco existe sempre.
OBJETO_BRILHANTE = True


def aplicar_perfil(no, perfil: dict[str, str]):
    """Troca os marcadores {chave} pelo texto do perfil, recursivamente."""
    if isinstance(no, str):
        for chave, valor in perfil.items():
            no = no.replace("{" + chave + "}", valor)
        return no
    if isinstance(no, list):
        return [aplicar_perfil(i, perfil) for i in no]
    if isinstance(no, dict):
        return {k: aplicar_perfil(v, perfil) for k, v in no.items()}
    return no


# ----------------------------------------------------------------- capitulo 1

COMBINADO = {
    "titulo": "O combinado",
    "subtitulo": "O que vocês vão fazer, por que isso decide o resultado, e o que devolver.",
    "blocos": [
        {
            "tipo": "paragrafo",
            "titulo": "O que é este sistema",
            "texto": "É um site que olha uma peça pela câmera e consegue {tarefa}, "
            "contando cada peça uma vez só. Ele aprende olhando fotos que alguém já "
            "marcou: nesta foto tem uma peça deste tipo aqui, nesta tem uma daquele "
            "outro ali. Depois de ver fotos suficientes, ele passa a acertar sozinho.",
        },
        {
            "tipo": "aviso",
            "titulo": "leia isto antes de qualquer coisa",
            "texto": "As fotos decidem o teto do sistema. Se as fotos forem ruins, nenhum "
            "ajuste no computador conserta — o Felipe pode passar a semana inteira mexendo "
            "no programa e o resultado não sobe. Se as fotos forem boas, o resto é rápido. "
            "Vocês não estão ajudando na parte fácil: vocês estão fazendo a parte que "
            "define o resultado.",
        },
        {
            "tipo": "paragrafo",
            "titulo": "A divisão",
            "texto": "O Felipe faz o programa. Ele já está pronto e funcionando. O que "
            "falta é tudo o que acontece fora do computador: montar a bancada, fotografar, "
            "marcar as fotos, gravar três vídeos curtos e ensaiar a apresentação. É isso "
            "que está neste guia.",
        },
        {
            "tipo": "tabela",
            "titulo": "As seis tarefas, na ordem",
            "colunas": ["#", "Tarefa", "Quanto tempo", "Depende de"],
            "linhas": [
                ["1", "Montar o rig (a bancada de fotos)", "1 dia", "—"],
                ["2", "Campanha de captura: 4 sessões de fotos", "4 dias diferentes, ~1 h cada", "tarefa 1"],
                ["3", "Marcar as fotos no site", "~5 h (2 pessoas: ~3 h)", "tarefa 2"],
                ["4", "Gravar 3 vídeos curtos no rig", "~40 min", "tarefa 1"],
                ["5", "Ensaiar a apresentação, 2 vezes", "~1 h", "tarefas 2 e 3 + o Felipe treinar"],
                ["6", "Medir o tempo de resposta no rig", "~30 min", "tarefa 1 + o Felipe treinar"],
            ],
        },
        {
            "tipo": "aviso",
            "titulo": "a única coisa que não dá para espremer",
            "texto": "A tarefa 2 exige QUATRO DIAS DIFERENTES, um por sessão. Não é "
            "frescura: se as fotos saírem todas com a mesma luz e o mesmo fundo, o sistema "
            "aprende a luz daquele dia em vez de aprender a peça, e a nota que ele tira não "
            "significa nada. E não contem com o site para pegar esse erro: ele só recusa "
            "quando existe uma única cena, e o projeto precisa de pelo menos três. Duas "
            "cenas passam pelo site e mesmo assim estragam o resultado. Quem garante as "
            "quatro cenas diferentes são vocês.",
        },
        {
            "tipo": "aviso",
            "titulo": "as tarefas 5 e 6 têm um pré-requisito escondido",
            "texto": "Elas só começam depois que o Felipe avisar que treinou o sistema com "
            "as fotos novas. Antes disso o que está no computador é o modelo antigo, e tudo "
            "o que vocês medirem ou demonstrarem não vale. A tarefa 6 também não usa os "
            "vídeos da tarefa 4: ela é feita ao vivo, com peças descendo a calha.",
        },
        {
            "tipo": "aviso",
            "titulo": "prazo — escrevam as datas hoje",
            "texto": "A conta é de trás para frente. Depois da última sessão ainda vem "
            "marcar as fotos (5 h), o Felipe treinar e avaliar (2 a 3 dias), e só então o "
            "ensaio e a medição. Por isso a última sessão precisa acontecer no mínimo 10 "
            "dias antes da banca. Sessão atrasada não se recupera correndo: as fotos exigem "
            "dias diferentes, então não existe fazer tudo no sábado.",
        },
        {
            "tipo": "passos",
            "titulo": "O que devolver ao Felipe, e como",
            "itens": [
                "Assim que o rig estiver montado, no MESMO dia: mandem duas fotos ao Felipe "
                "— uma do rig inteiro visto de lado, e uma tirada pela própria webcam com "
                "uma peça na calha. Esperem ele responder “pode fotografar”. Custa dez "
                "minutos e evita o pior erro possível: um rig torto estraga as quatro "
                "sessões de uma vez.",
                "Depois das 10 PRIMEIRAS fotos da rig-A: pare, mande essas 10 e espere a "
                "confirmação antes de continuar. Se algo estiver errado, o erro está em 10 "
                "fotos e não em 200.",
                "Depois de cada sessão de fotos: uma pasta com o nome da sessão "
                "(rig-A, rig-B, celular-C, celular-D), com as fotos originais dentro, "
                "SEM renomear nada, e a ficha de papel preenchida (está no fim deste guia).",
                "Depois de marcar as fotos: só avisar, não tem arquivo para mandar. Mas "
                "atenção: a marcação de uma foto é gravada quando você passa para a próxima "
                "com a seta ou aperta Ctrl+S — não existe salvamento sozinho de tempos em "
                "tempos. Antes de fechar o site ou trocar de pessoa, aperte Ctrl+S. Mandem "
                "também o papel de decisões preenchido.",
                "Depois dos vídeos: os três arquivos mais as três fichas. A quantidade de "
                "peças de cada vídeo é FIXA, não é escolha de vocês: 10, 5 e 6. O Felipe "
                "compara a contagem do sistema com esse número exato.",
                "Depois do ensaio: a folha com os tempos anotados e a lista do que travou.",
                "Depois da medição: a tabela preenchida à mão.",
            ],
        },
        {
            "tipo": "nota",
            "titulo": "como transferir as fotos",
            "texto": "Cabo USB, cartão de memória ou pen drive. NUNCA por WhatsApp, "
            "Telegram ou Instagram: esses aplicativos encolhem a foto e apagam o horário "
            "dela. O site usa o horário do arquivo para separar as sessões sozinho, e sem "
            "ele o trabalho de vocês vira uma pilha só.",
        },
    ],
}

# ----------------------------------------------------------------- capitulo 2

RIG = {
    "titulo": "Tarefa 1 — Montar o rig",
    "subtitulo": "A bancada onde as peças são fotografadas e, depois, inspecionadas ao vivo.",
    "blocos": [
        {
            "tipo": "paragrafo",
            "texto": "Rig é só um nome curto para a bancada. Uma tábua com uma câmera "
            "presa em cima, um fundo liso, uma luminária do lado e uma rampa por onde a "
            "peça desliza. Ele existe para que TODA foto saia parecida com o que a câmera "
            "da fábrica veria — e para que, no dia da apresentação, a mesma bancada "
            "funcione em cima da mesa da sala.",
        },
        {
            "tipo": "tabela",
            "titulo": "Lista de materiais",
            "colunas": ["Item", "Especificação", "Faixa de preço", "Dá para improvisar?"],
            "linhas": [
                ["Base", "Tábua ou MDF de ~60 × 40 cm", "R$ 25 a 50", "Sim: tampo de caixote, prancheta grande"],
                ["Webcam USB", "1280 × 720 ou melhor, com cabo de 1,5 m", "R$ 90 a 200", "Não. A do notebook não serve: não dá para prender de cima"],
                ["Haste ou braço", "Suporte de braçadeira, altura ~40 cm", "R$ 40 a 90", "Sim: cabo de vassoura preso com abraçadeira"],
                ["Braçadeiras", "Abraçadeiras plásticas ou fita isolante", "R$ 10", "Sim"],
                ["Fundo", "DUAS folhas de papel-cartão cinza fosco, 50 × 70 cm", "R$ 16 a 30", "Sim: cartolina cinza, EVA cinza"],
                ["Luminária", "LED de mesa, luz branca, braço articulado", "R$ 50 a 120", "Sim: luminária de casa, desde que fique FIXA"],
                ["Rampa", "Papelão em forma de calha, ~40 cm", "R$ 0", "É improviso mesmo"],
                ["Extensão", "Tomada com 3 saídas", "R$ 20", "Sim"],
            ],
        },
        {
            "tipo": "nota",
            "titulo": "gasto total",
            "texto": "Comprando tudo novo, algo entre R$ 250 e R$ 500. Improvisando o que "
            "dá, fica na webcam mais o papel-cartão: por volta de R$ 110. A webcam é o "
            "único item em que não vale economizar, porque é ela que vai ficar na "
            "apresentação.",
        },
        {
            "tipo": "passos",
            "titulo": "Montagem",
            "itens": [
                "Cole uma folha de papel-cartão cinza na tábua, cobrindo toda a "
                "superfície. Sem dobras marcadas: uma dobra vira uma linha na foto e o "
                "sistema aprende a linha junto com a peça.",
                "Prenda a SEGUNDA folha subindo por trás, curvando sem vinco até uns 25 cm "
                "de altura, formando um fundo contínuo. A câmera fica inclinada e olha para "
                "a frente: sem esse fundo levantado ela pega a mesa e a parede no alto de "
                "toda foto, e o sistema aprende a sua cozinha junto com a peça.",
                "Ligue a webcam no notebook e abra o programa Câmera do Windows (tecla "
                "Windows, escreva Camera). Deixe essa janela aberta até o fim da montagem: "
                "todo ajuste de altura, ângulo e luz é feito olhando a TELA, nunca a olho "
                "nu. Quem decide se a foto está boa é a câmera.",
                "Prenda a haste numa das bordas curtas da tábua. Ela precisa ficar firme a "
                "ponto de você conseguir empurrar a bancada pela mesa sem a câmera "
                "balançar.",
                "Prenda a webcam no alto da haste, a mais ou menos 40 cm da tábua, "
                "apontada para baixo num ângulo de uns 45 graus — olhando a bancada meio "
                "de cima, meio de frente, não perpendicular.",
                "Monte a calha de papelão atravessando o campo da câmera, da ESQUERDA para "
                "a DIREITA, com inclinação suficiente para a peça descer sozinha. Comece "
                "com a ponta de cima 5 cm mais alta que a de baixo e vá subindo de 1 em 1 cm.",
                "Deixe um trecho PLANO de uns 10 cm bem no meio do quadro, com um batente "
                "removível (um pedaço de papelão dobrado). Nas fotos você solta a peça, ela "
                "para no batente e você fotografa; nos vídeos você tira o batente e ela "
                "desce direto. Sem esse trecho só sobra segurar a peça com a mão, e mão no "
                "quadro estraga a foto.",
                "Prenda a luminária numa das laterais, apontada para a bancada de lado, "
                "não de cima. Luz de cima faz a peça brilhar e apagar justamente o que "
                "diferencia uma peça da outra.",
                "Marque a caneta onde ficam o pé da haste e a base da luminária — na "
                "LATERAL da tábua, na espessura, ou por baixo. Nunca escreva em cima do "
                "papel cinza: risco de caneta no fundo aparece em toda foto, e o sistema "
                "aprende o risco junto com a peça.",
            ],
        },
        {
            "tipo": "aviso",
            "titulo": "se a peça for embalagem brilhante, leia isto",
            "texto": "Sachê, embalagem metalizada, plástico laminado e blister refletem a "
            "luz da luminária, e o brilho estoura um borrão branco bem em cima da "
            "impressão — que costuma ser justamente o que distingue uma peça da outra. "
            "Três correções, nesta ordem: (1) ponha uma folha de papel-manteiga ou papel "
            "vegetal na frente da luminária, presa com fita, para espalhar a luz; (2) baixe "
            "a luminária e deixe a luz entrar quase rasante, de lado, e não de frente; "
            "(3) se ainda estourar, afaste a luminária e acenda a luz do teto para "
            "compensar. Confira na tela do programa Câmera, não no olho: gire a peça devagar "
            "e veja se em algum ângulo aparece uma mancha branca sem detalhe. Se aparecer "
            "em muitos ângulos, o rig não está pronto.",
        },
        {
            "tipo": "checklist",
            "titulo": "Antes de dar por pronto, confira",
            "itens": [
                "A peça desce a calha sozinha, sem empurrão, e sai do outro lado.",
                "A peça atravessa o quadro em 3 a 4 segundos, cronometrado no celular. "
                "Mais rápido que isso ela pode passar sem o sistema ver nenhuma vez.",
                "A peça ocupa entre um terço e metade da largura da imagem.",
                "A sombra da peça não é mais escura que a própria peça.",
                "Girando a peça devagar, não aparece mancha branca sem detalhe (brilho "
                "estourado) em nenhum ângulo.",
                "Não aparece nada além da bancada no quadro: nem mão, nem mesa, nem parede.",
                "Balançando de leve a mesa, a imagem não sai do lugar.",
                "Com a luminária acesa e a luz do teto apagada, ainda dá para reconhecer "
                "a peça pela tela.",
            ],
        },
        {
            "tipo": "tabela",
            "titulo": "Erros de montagem, e como eles aparecem depois",
            "colunas": ["Erro", "Como aparece nas fotos", "Estraga o quê"],
            "linhas": [
                ["Fundo com estampa, textura ou madeira à mostra", "O fundo tem mais detalhe que a peça", "O sistema aprende o fundo. Em outro fundo, erra tudo"],
                ["Câmera solta, que se mexe entre as fotos", "Enquadramento diferente a cada foto", "Vira ruído; parte das fotos não ajuda"],
                ["Luz vindo de cima", "Brilho branco em cima da peça", "Some justamente com o que interessa reconhecer"],
                ["Peça grande demais no quadro", "A peça encosta nas bordas", "O sistema nunca vê a peça inteira"],
                ["Peça pequena demais", "A peça é um pontinho no meio", "O detalhe que distingue fica com poucos pixels e some"],
                ["Calha que devolve a peça", "A peça volta para trás no vídeo", "O sistema conta a mesma peça duas vezes"],
            ],
        },
        {
            "tipo": "checklist",
            "titulo": "Remontagem em 5 minutos (para o dia da apresentação)",
            "itens": [
                "Apoiar a tábua na mesa e conferir se ela não balança.",
                "Encaixar a haste na marca de caneta e apertar.",
                "Ligar a webcam no notebook e esperar a luz acender.",
                "Encaixar a luminária na marca e ligar.",
                "Posicionar a calha e passar UMA peça de teste.",
                "Abrir a tela de Inspeção no site e conferir se a imagem aparece.",
            ],
        },
        {
            "tipo": "lista",
            "titulo": "Lista de transporte",
            "itens": [
                "Tábua com o fundo já colado",
                "Haste COM a webcam presa nela, as duas embrulhadas juntas numa toalha — "
                "nunca solte a webcam da haste, senão o enquadramento muda entre rig-A e rig-B",
                "Luminária e a calha de papelão",
                "Extensão de tomada",
                "As peças: {leva_para_banca}",
                "Este guia impresso",
            ],
        },
        {
            "tipo": "nota",
            "titulo": "sobre mexer na câmera entre as sessões",
            "texto": "Deixe a câmera do rig FIXA nas duas sessões dela (rig-A e rig-B). O "
            "que deve mudar entre as duas é o dia e a luz, não o enquadramento — porque o "
            "enquadramento precisa continuar parecido com o da câmera que ficaria "
            "instalada na fábrica. A variação de ângulo e distância vem das sessões de "
            "celular, que são feitas na mão de propósito.",
        },
    ],
}

# ----------------------------------------------------------------- capitulo 3

CAMPANHA = {
    "titulo": "Tarefa 2 — Campanha de captura",
    "subtitulo": "Quatro sessões, em dias diferentes. É a tarefa mais importante do guia.",
    "blocos": [
        {
            "tipo": "paragrafo",
            "titulo": "O que é uma sessão",
            "texto": "Uma sessão é um conjunto de fotos tiradas na mesma situação: mesmo "
            "dia, mesma câmera, mesmo lugar, mesma luz. São quatro sessões, e o que "
            "importa não é o que elas têm em comum — é o que elas têm de DIFERENTE entre si.",
        },
        {
            "tipo": "tabela",
            "titulo": "As quatro sessões",
            "colunas": ["Sessão", "Câmera", "Quando", "Luz e fundo", "Fotos"],
            "linhas": [
                ["rig-A", "webcam do rig", "dia 1", "luminária acesa, luz do teto apagada", "40 a 60"],
                ["rig-B", "webcam do rig", "outro dia", "luz do teto acesa, luminária apagada", "40 a 60"],
                ["celular-C", "celular", "outro dia", "bancada clara, perto da janela, de dia", "40 a 60"],
                ["celular-D", "celular", "outro dia", "fundo escuro, à noite, luz artificial", "40 a 60"],
            ],
        },
        {
            "tipo": "aviso",
            "titulo": "celular-D é a prova final",
            "texto": "As três primeiras sessões o sistema usa para estudar. A celular-D "
            "ele NUNCA vê enquanto aprende — ela fica guardada e só é usada no fim, para "
            "medir se ele realmente aprendeu. É a prova surpresa: se o aluno estudar pela "
            "própria prova, a nota não vale nada. Por isso a celular-D tem que ser a mais "
            "diferente de todas. Se ela sair igual às outras, o número que vai para a "
            "monografia deixa de significar alguma coisa.",
        },
        {
            "tipo": "passos",
            "titulo": "Como enquadrar cada foto",
            "itens": [
                "A peça ocupa entre um terço e metade da largura da imagem. Nem "
                "encostando nas bordas, nem perdida no meio.",
                "Nas sessões do rig, não mexa na câmera: coloque a peça e fotografe.",
                "Nas sessões de celular, fique a mais ou menos 30 a 40 cm da peça, olhando "
                "de cima em ângulo — parecido com o do rig, não perpendicular.",
                "Confira o foco ANTES de disparar. Foto tremida ensina errado e é pior que "
                "foto nenhuma.",
                "Se estiver escuro, acenda mais luz. Não aumente o brilho no aplicativo, e "
                "não use flash direto na peça.",
                "Gire a peça entre uma foto e outra. Quarenta fotos do mesmo lado valem "
                "por uma.",
            ],
        },
        {
            "tipo": "tabela",
            "titulo": "A mistura dentro de cada sessão de 50 fotos",
            "colunas": ["O quê", "Quantas", "Por quê"],
            "linhas": [
                ["{cond_a}", "~25", "Divida por igual entre as {condicoes}. Se uma ficar com menos de 15% das marcações, o site avisa que a base está torta"],
                ["{cond_b}", "~25", "Varie {o_que_variar}"],
                ["Fotos com 2 peças juntas", "~10 das 50", "Ensina o sistema a não se confundir quando duas peças se encostam"],
                ["Fotos com peça meio encoberta", "~5 das 50", "Na esteira real as peças se sobrepõem"],
                ["Ângulos por peça", "3 a 4", "Gire a peça; não faça rajada do mesmo lado"],
            ],
        },
        {
            "tipo": "nota",
            "titulo": "a conta que fecha",
            "texto": "4 sessões × 50 fotos = 200 fotos. A meta do sistema é pelo menos "
            "270 no total, e já existem 108 fotos antigas guardadas. 200 + 108 = 308. "
            "Fecha com folga. Se alguma sessão sair com menos de 40 fotos, ela conta "
            "pouco — melhor tirar 55 e sobrar.",
        },
        {
            "tipo": "tabela",
            "titulo": "Erros que fazem a sessão inteira não valer nada",
            "colunas": ["Erro", "Consequência"],
            "linhas": [
                ["Duas sessões no mesmo dia, mesma câmera, mesmo lugar", "Para o site as duas viram UMA cena. Trocar a luz não separa: ele olha dia + câmera + lugar"],
                ["Rajada de 20 fotos do mesmo ângulo", "Contam como uma foto só. Dá o mesmo trabalho e não rende"],
                ["Recortar ou editar as fotos depois", "A câmera da fábrica não recorta nada. O sistema aprende errado"],
                ["Mandar por aplicativo de mensagem", "A foto encolhe e perde o horário. As sessões se misturam"],
                ["Recortar, girar, filtrar ou salvar de novo", "O site usa o horário que a câmera gravou DENTRO da foto; editar apaga esse horário e as sessões não se separam"],
                ["Renomear os arquivos", "O nome é o plano B do horário. Sem ele e sem o horário interno, a foto cai num bloco sem data"],
                ["Misturar peças de outro produto", "A base fica ambígua e a nota cai sem ninguém entender por quê"],
                ["{erro_so_uma}", "O sistema decora a resposta em vez de olhar a peça"],
            ],
        },
        {
            "tipo": "aviso",
            "titulo": "as peças também precisam variar",
            "texto": "Marque cada peça com um número, usando fita e caneta. Use pelo menos "
            "12 peças diferentes por sessão. E separe 5 peças que só aparecem na celular-D "
            "— elas não podem entrar em nenhuma outra sessão. Se a mesma peça, com o mesmo "
            "marca, aparece no estudo e na prova, o sistema reconhece a PEÇA e não o "
            "que ela tem, e a nota sobe sem ele ter aprendido nada.",
        },
        {
            "tipo": "aviso",
            "titulo": "{combinar_titulo}",
            "texto": "{combinar_texto} Na dúvida, fotografe assim mesmo e anote o número "
            "da peça na ficha. Se cada um classificar de um jeito, o sistema recebe "
            "respostas que se contradizem.",
        },
        {
            "tipo": "passos",
            "titulo": "Durante a sessão, anote no papel",
            "itens": [
                "Nome da sessão (rig-A, rig-B, celular-C ou celular-D)",
                "Data, hora que começou e hora que terminou",
                "Que câmera foi usada",
                "Como estava a luz, em uma frase",
                "Onde foi (cozinha, garagem, laboratório)",
                "Quantas fotos saíram, e quantas peças diferentes passaram",
            ],
        },
        {
            "tipo": "aviso",
            "titulo": "não pare no meio por muito tempo",
            "texto": "O site separa as sessões sozinho pelo intervalo entre as fotos: mais "
            "de 3 minutos parado e ele entende que começou outra sessão. Isso vale para "
            "TUDO, não só para o almoço — trocar de peça, montar a cena das duas peças "
            "juntas, preencher a ficha. Preencha a ficha antes de começar e depois de "
            "terminar, nunca no meio. Trabalhem em dois: um fotografa, o outro deixa a "
            "próxima peça pronta. Se mesmo assim parar mais que isso, anote a hora exata em "
            "que parou e voltou, e avise o Felipe.",
        },
        {
            "tipo": "passos",
            "titulo": "Como entregar",
            "itens": [
                "Uma pasta por sessão, com o nome da sessão.",
                "As fotos originais dentro, sem renomear e sem editar.",
                "Transferência por cabo, cartão ou pen drive.",
                "A ficha de papel preenchida junto.",
                "Pode mandar a mesma foto duas vezes sem medo: o site reconhece repetida e "
                "ignora sozinho. Mas NUNCA copie foto de uma pasta de sessão para outra "
                "para completar número — isso destrói a prova final.",
                "Antes de entregar, confira uma foto de cada sessão: botão direito, "
                "Propriedades, aba Detalhes, procure “Data de captura”. Se estiver em "
                "branco, alguma coisa apagou o horário — pare e avise.",
            ],
        },
    ],
}

# ----------------------------------------------------------------- capitulo 4

ROTULAR = {
    "titulo": "Tarefa 3 — Marcar as fotos",
    "subtitulo": "Desenhar uma caixa em volta de cada peça e dizer se ela é boa ou defeituosa.",
    "blocos": [
        {
            "tipo": "paragrafo",
            "titulo": "O que é isso",
            "texto": "O sistema não sabe o que é uma peça até alguém mostrar. Marcar é "
            "abrir a foto, arrastar um retângulo em volta de cada peça e apertar uma tecla "
            "dizendo se ela é boa ou defeituosa. É repetitivo e é rápido depois das "
            "primeiras dez.",
        },
        {
            "tipo": "aviso",
            "titulo": "caixa torta é pior que foto nenhuma",
            "texto": "Uma foto que não existe apenas não ajuda. Uma foto marcada errado "
            "ENSINA errado, e o sistema leva essa informação a sério. Na dúvida entre "
            "marcar rápido e marcar certo, marque certo.",
        },
        {
            "tipo": "aviso",
            "titulo": "passo 0 — antes de abrir o site",
            "texto": "Os três sentam juntos, pegam cinco peças duvidosas e decidem, uma por "
            "uma, em que classe ela entra. Escrevam a decisão no papel de decisões "
            "que está no fim deste guia e deixem ao lado do computador. Ninguém marca nada "
            "antes disso: o que estraga a base não é escolher errado, é cada um escolher "
            "diferente.",
        },
        {
            "tipo": "paragrafo",
            "titulo": "O que marcar",
            "texto": "Todas as fotos das quatro sessões que vocês tiraram — rig-A, rig-B, "
            "celular-C e celular-D. Se cada sessão saiu com 50 fotos, são 200 no total. "
            "Sim, a celular-D também: ela é a prova final, e prova sem gabarito não mede "
            "nada. As fotos antigas que já estavam no sistema não são de vocês — não abra, "
            "não mexa. Se a lista mostrar muito mais ou muito menos fotos do que vocês "
            "tiraram, pare e chame o Felipe antes de começar.",
        },
        {
            "tipo": "passos",
            "titulo": "Passo a passo",
            "itens": [
                "Abra o site no computador do Felipe e entre com o usuário que ele passou.",
                "Clique em Rotular no menu da esquerda.",
                "A foto aparece no meio da tela e a lista de fotos fica do lado.",
                "Clique e arraste em volta da primeira peça para desenhar a caixa.",
                "Com a caixa selecionada, aperte o número da classe. Os nomes e os números "
                "aparecem na tela do site — confira contra a folha de classes antes de "
                "desenhar a primeira caixa.",
                "Repita para cada peça que aparece na foto.",
                "Aperte a seta para a direita e vá para a próxima. O site salva sozinho.",
            ],
        },
        {
            "tipo": "tabela",
            "titulo": "Teclas",
            "colunas": ["Tecla", "O que faz"],
            "linhas": [
                ["1 a 9", "Escolhe a classe da caixa selecionada"],
                ["seta direita / esquerda", "Próxima foto / foto anterior (salva sozinho)"],
                ["Delete", "Apaga a caixa selecionada"],
                ["N", "Marca a foto como “não tem nenhuma peça aqui”"],
                ["Esc", "Cancela o desenho em andamento"],
                ["Ctrl + S", "Salva agora (raramente necessário)"],
            ],
        },
        {
            "tipo": "tabela",
            "titulo": "Como desenhar a caixa — os casos que aparecem",
            "colunas": ["Situação", "O que fazer"],
            "linhas": [
                ["Peça inteira e visível", "Caixa colada no contorno, sem sobrar fundo e sem cortar a peça"],
                ["Peça cortada pela borda da foto", "Marque só a parte que aparece, até a borda. Não invente o resto"],
                ["Peça atrás de outra", "Marque a parte visível, se der para reconhecer que é uma peça"],
                ["Peça quase toda escondida", "Não marque. Se você não tem certeza do que é, o sistema também não terá"],
                ["Peça desfocada", "Se dá para ver o que é, marque. Se não dá, deixe SEM caixa nenhuma, NÃO aperte N, e anote o nome do arquivo"],
                ["Errei a caixa", "Clique nela, aperte Delete e desenhe de novo. Esc só cancela o retângulo que você está arrastando; não desfaz caixa pronta"],
                ["Duas peças encostadas", "Duas caixas separadas, uma para cada. Nunca uma caixa em volta das duas"],
                ["Foto sem nenhuma peça", "Aperte N. Isso é informação útil, não é foto perdida"],
            ],
        },
        {
            "tipo": "aviso",
            "titulo": "a regra de ouro quando a peça está no limite",
            "texto": "Vai acontecer: {duvida_limite}. "
            "O que estraga a base não é escolher errado — é escolher DIFERENTE "
            "a cada vez. Todo mundo segue o mesmo papel de decisões. Se aparecer um caso "
            "novo que o papel não cobre, anotem a decisão nova ANTES de continuar. E não "
            "use a tecla N para dizer “essa aqui não dá”: N quer dizer “aqui não tem peça "
            "nenhuma”, e usar isso numa foto que tem peça ensina o sistema a ignorar peça.",
        },
        {
            "tipo": "tabela",
            "titulo": "Quanto tempo leva",
            "colunas": ["Quem", "200 fotos", "Como fazer"],
            "linhas": [
                ["1 pessoa", "~5 h", "Blocos de 45 min com 10 min de pausa"],
                ["2 pessoas revezando", "~3 h", "Uma marca, a outra descansa e depois confere"],
            ],
        },
        {
            "tipo": "aviso",
            "titulo": "confira as 30 primeiras, leva dois minutos",
            "texto": "Ao terminar as 30 primeiras fotos, conte no papel quantas caixas de "
            "cada classe você fez. Se uma classe ficar com menos de 15% do total — menos de "
            "1 caixa a cada 7 — pare e chame o Felipe. Abaixo disso o site avisa que a base "
            "está torta, e a saída é fotografar de novo. Melhor descobrir agora. Refaça a "
            "conta no fim de cada bloco de 45 minutos.",
        },
        {
            "tipo": "nota",
            "titulo": "pausa não é preguiça",
            "texto": "Depois de uns 45 minutos a caixa começa a sair torta e ninguém "
            "percebe. Levantem, tomem água, voltem. Cinco caixas boas valem mais que "
            "vinte apressadas.",
        },
        {
            "tipo": "paragrafo",
            "titulo": "E a foto ruim?",
            "texto": "Vocês não apagam foto — nem no site, nem na pasta original. A pasta é "
            "a prova de que a sessão existiu, e a tecla Delete apaga caixa, não foto. Foto "
            "meio escura ou meio torta: marque normal, ela ensina o sistema a aguentar foto "
            "assim, e na fábrica vai ter foto assim. Foto que nem uma pessoa interpreta "
            "(borrão total, dedo na lente): deixe sem caixa, anote o nome do arquivo na "
            "folha e siga. Quem tira do sistema é o Felipe.",
        },
    ],
}

# ----------------------------------------------------------------- capitulo 5

FIXTURES = {
    "titulo": "Tarefa 4 — Gravar os três vídeos de contagem",
    "subtitulo": "Três vídeos curtos que viram o teste automático da contagem.",
    "blocos": [
        {
            "tipo": "paragrafo",
            "titulo": "Para que servem",
            "texto": "O sistema promete contar cada peça UMA vez. Esses três vídeos são a "
            "prova disso: o Felipe roda o sistema em cima deles e compara o que o sistema "
            "contou com o que vocês anotaram no papel. Se bater, a promessa está provada. "
            "Se não bater, ele ajusta antes da apresentação, e não na frente da banca.",
        },
        {
            "tipo": "aviso",
            "titulo": "a ficha de papel é metade do trabalho",
            "texto": "Um vídeo sem a contagem anotada não serve para nada, porque não há "
            "com o que comparar. Anote ENQUANTO grava, não depois de memória.",
        },
        {
            "tipo": "tabela",
            "titulo": "Os três vídeos",
            "colunas": ["Nome do arquivo", "O que tem que acontecer", "Duração"],
            "linhas": [
                ["simples_10", "10 peças, uma de cada vez, com 2 a 3 segundos entre elas. Nenhuma volta", "~40 s"],
                ["reentrada_5", "5 peças; DUAS delas saem de cena e voltam a entrar", "~30 s"],
                ["duplas_6", "6 peças, sempre 2 em cena ao mesmo tempo", "~30 s"],
            ],
        },
        {
            "tipo": "passos",
            "titulo": "simples_10 — o principal",
            "itens": [
                "Separe 10 peças e deixe-as em fila ao lado da bancada.",
                "Escolha 3 delas para serem DIFÍCEIS de propósito: uma virada de lado, uma "
                "meio na sombra, uma um pouco fora de foco.",
                "Comece a gravar e espere 2 segundos com a cena vazia.",
                "Solte uma peça pela calha. Espere ela sair completamente do quadro.",
                "Conte até 2 e solte a próxima. Nunca duas ao mesmo tempo neste vídeo.",
                "Marque um risco na ficha a cada peça que passa, e um B ou D ao lado "
                "dizendo de que classe ela era.",
                "Depois da décima, espere 2 segundos com a cena vazia e pare a gravação.",
            ],
        },
        {
            "tipo": "nota",
            "titulo": "por que as três peças difíceis são obrigatórias",
            "texto": "Um vídeo em que tudo é fácil prova que o sistema funciona quando "
            "está fácil — o que ninguém duvidava. As peças difíceis são as que testam se "
            "ele conta a peça mesmo quando não tem certeza do que ela é. Sem elas, o teste "
            "não testa nada.",
        },
        {
            "tipo": "passos",
            "titulo": "reentrada_5 — a peça que volta",
            "itens": [
                "Passe a primeira peça normalmente.",
                "Na segunda, deixe-a sair do quadro e traga-a de volta pelo mesmo lado, "
                "com a mão, depois de uns 2 segundos.",
                "Terceira e quarta, normais.",
                "Na quinta, repita o vaivém da segunda.",
                "Na ficha, anote 5 peças e escreva ao lado quais foram as que voltaram.",
            ],
        },
        {
            "tipo": "passos",
            "titulo": "duplas_6 — duas em cena",
            "itens": [
                "Solte duas peças quase juntas, com meio segundo de diferença.",
                "Espere as duas saírem.",
                "Repita mais duas vezes, sempre em par. Total: 6 peças.",
                "Em pelo menos um dos pares, deixe as peças se encostarem no meio do quadro.",
                "Na ficha, anote 6 peças e quantas eram defeituosas.",
            ],
        },
        {
            "tipo": "checklist",
            "titulo": "Requisitos da gravação",
            "itens": [
                "Gravar pela WEBCAM DO RIG, não pelo celular.",
                "Luminária acesa e cortinas fechadas, nos três vídeos.",
                "Resolução 1280 × 720. Se o programa de gravação perguntar, é essa.",
                "Formato .mp4.",
                "Nomes exatos dos arquivos: simples_10.mp4, reentrada_5.mp4, duplas_6.mp4.",
                "Nada aparecendo além da bancada: nem mão parada no quadro, nem sombra de "
                "quem grava.",
            ],
        },
        {
            "tipo": "lista",
            "titulo": "O que invalida o vídeo",
            "itens": [
                "Câmera se mexeu durante a gravação.",
                "Duas peças em cena no simples_10 (ele é de uma por vez).",
                "A ficha não bate com o vídeo, ou não foi preenchida.",
                "A luz mudou no meio (alguém acendeu o teto).",
                "A peça ficou parada no meio do quadro por mais de 5 segundos.",
            ],
        },
    ],
}

# ----------------------------------------------------------------- capitulo 6

ENSAIO = {
    "titulo": "Tarefa 5 — Ensaiar a apresentação",
    "subtitulo": "Duas vezes, cronometrado, com vocês fazendo o papel da banca.",
    "blocos": [
        {
            "tipo": "paragrafo",
            "titulo": "Por que ensaiar",
            "texto": "O objetivo NÃO é o Felipe decorar a fala. É descobrir qual passo "
            "quebra. Toda apresentação com equipamento tem um passo que trava, e é muito "
            "melhor descobrir qual é na cozinha da casa dele do que na frente de três "
            "professores.",
        },
        {
            "tipo": "aviso",
            "titulo": "o ensaio é com o rig montado",
            "texto": "Nada de ensaiar só a fala. Rig montado, câmera ligada, tela de "
            "Inspeção aberta, e pelo menos 10 peças de verdade passando pela calha, sendo 3 "
            "da classe que aciona o sinal. O passo que trava numa apresentação com "
            "equipamento é quase "
            "sempre o equipamento — e ele só trava se estiver ligado.",
        },
        {
            "tipo": "aviso",
            "titulo": "os dois ensaios são diferentes",
            "texto": "No PRIMEIRO ninguém interrompe: a banca anota as dúvidas e pergunta "
            "tudo no final. É esse que mede o tempo. No SEGUNDO a banca interrompe à "
            "vontade, e o cronômetro serve só para o total. Pergunta no meio entra no tempo "
            "do bloco, e aí o número não diz mais se a apresentação cabe.",
        },
        {
            "tipo": "tabela",
            "titulo": "Quem faz o quê",
            "colunas": ["Papel", "O que faz"],
            "linhas": [
                ["Felipe", "Apresenta do começo ao fim, sem pular nada, mesmo se travar"],
                ["Cronometrista", "Marca o tempo de cada bloco e anota onde passou do previsto"],
                ["Banca", "Interrompe, pergunta, e presta atenção no que ficou confuso"],
            ],
        },
        {
            "tipo": "nota",
            "titulo": "regra do ensaio",
            "texto": "Ninguém socorre o Felipe. Se travar, deixa travar e anota. O ensaio "
            "em que todo mundo ajuda não descobre nada.",
        },
        {
            "tipo": "lista",
            "titulo": "Perguntas para dispararem nele",
            "itens": [
                "Qual é a acurácia? Medida em quais fotos?",
                "Como você sabe que ele não decorou as fotos do treino?",
                "Funciona com qualquer peça, ou só com essa?",
                "Quantas fotos foram usadas ao todo?",
                "E se a internet cair no meio?",
                "Por que não usaram a nuvem?",
                "Quanto tempo demora entre a peça passar e o sinal aparecer?",
                "O que acontece se duas peças passarem grudadas?",
                "Como você garante que não contou a mesma peça duas vezes?",
                "O que este sistema NÃO faz?",
            ],
        },
        {
            "tipo": "aviso",
            "titulo": "vocês não precisam entender de IA para julgar",
            "texto": "Use esta regra: a resposta só vale se tiver um NÚMERO ou um “não "
            "sei”. “Funciona bem”, “é rápido”, “é bastante foto” contam como não "
            "respondeu. Quatro respostas vocês conferem sozinhos: (1) quantas fotos ao "
            "todo — tem que ser um número, e o mínimo é 270; (2) como sabe que não decorou "
            "— ele tem que citar a celular-D, que ficou separada; (3) a acurácia foi medida "
            "em quais fotos — a resposta certa é na celular-D; (4) quanto tempo entre a "
            "peça passar e o sinal — o número da tarefa 6, comparado com a meta de 500 ms.",
        },
        {
            "tipo": "checklist",
            "titulo": "O que anotar",
            "itens": [
                "Tempo de cada bloco, e o total.",
                "Em que passo exato travou, e o que apareceu na tela.",
                "Que pergunta ele não soube responder.",
                "Em que momento vocês, ouvindo, se perderam.",
                "O que ele falou que soou como exagero.",
            ],
        },
        {
            "tipo": "aviso",
            "titulo": "um dos ensaios é com o Wi-Fi desligado",
            "texto": "Desliguem o Wi-Fi do notebook antes de começar o segundo ensaio. O "
            "sistema foi feito para rodar sozinho, sem internet, e a rede da faculdade é "
            "imprevisível. Se alguma coisa quebrar com o Wi-Fi desligado, isso é um "
            "problema de verdade e precisa ser consertado antes.",
        },
    ],
}

# ----------------------------------------------------------------- capitulo 7

LATENCIA = {
    "titulo": "Tarefa 6 — Medir o tempo de resposta",
    "subtitulo": "Quanto tempo passa entre a peça aparecer e o sistema avisar.",
    "blocos": [
        {
            "tipo": "paragrafo",
            "titulo": "O que essa medida significa",
            "texto": "É o tempo entre o primeiro instante em que a peça aparece na câmera "
            "e o instante em que o sistema emite o aviso de que ela é ruim. Essa é a "
            "pergunta que um supervisor de fábrica faria: quanto tempo depois da peça "
            "passar eu fico sabendo?",
        },
        {
            "tipo": "aviso",
            "titulo": "por que a medição precisa ser refeita",
            "texto": "O número que existe hoje é 3064 milissegundos, e ele veio de um "
            "vídeo de bancada em que as peças ficam PARADAS 2 a 3 segundos na frente da "
            "câmera. Como a medida inclui o tempo em que a peça fica em cena, esse número "
            "está medindo a peça parada, não o sistema. No rig a peça desliza e sai, então "
            "o número deve cair bastante. Mas ninguém sabe quanto até medir.",
        },
        {
            "tipo": "paragrafo",
            "titulo": "O número tem três partes",
            "texto": "Primeira: o tempo que a peça fica em cena — depende da rampa, não do "
            "sistema. Segunda: uma espera fixa até o sistema concluir que a peça saiu de "
            "vez — essa é escolha de projeto e entra em toda peça. Terceira: o envio do "
            "aviso, que é quase instantâneo. O site grava as três separadas. Isso importa "
            "porque, se o total ficar alto, dá para mostrar QUAL parte é alta em vez de "
            "ficar sem resposta.",
        },
        {
            "tipo": "passos",
            "titulo": "Procedimento",
            "itens": [
                "Monte o rig e abra a tela de Inspeção no site.",
                "Comece uma sessão de inspeção com a câmera do rig.",
                "Passe 20 peças pela calha, uma de cada vez, em velocidade normal — do "
                "jeito que elas desceriam numa esteira. Pelo menos 6 delas da classe que "
                "aciona o sinal.",
                "Não segure a peça, não freie, não empurre. Solte e deixe descer.",
                "Ao terminar, encerre a sessão e abra o Histórico.",
                "Copie da tela para a tabela abaixo: peças contadas, não conformes, tempo "
                "de resposta e FPS.",
                "Repita tudo mais duas vezes, para ter três medições.",
            ],
        },
        {
            "tipo": "tabela",
            "titulo": "Preencha à mão",
            "colunas": ["Rodada", "Peças soltas", "Peças contadas", "Que acionaram", "Tempo de resposta (p95)", "FPS"],
            "linhas": [
                ["1", "20", "", "", "", ""],
                ["2", "20", "", "", "", ""],
                ["3", "20", "", "", "", ""],
            ],
        },
        {
            "tipo": "aviso",
            "titulo": "a regra que não se negocia",
            "texto": "Se o número der acima da meta de 500 ms, ANOTE O NÚMERO QUE DEU. Não "
            "arredonde, não repita até sair um valor bonito, não escolha a melhor das três "
            "rodadas. Um resultado acima da meta, explicado em suas três partes, é "
            "trabalho científico. Um número inventado é o contrário disso, e é o tipo de "
            "coisa que uma banca descobre perguntando duas vezes.",
        },
        {
            "tipo": "nota",
            "titulo": "meça no computador, não pela internet",
            "texto": "A medição tem que ser feita na tela do próprio notebook, com o "
            "sistema rodando ali. Se for feita por um endereço da internet, o número passa "
            "a incluir a viagem dos dados até o servidor e de volta — aí você mede a "
            "internet, não o sistema.",
        },
    ],
}

# ----------------------------------------------------------------- capitulo 8

DUVIDAS = {
    "titulo": "Dúvidas frequentes",
    "subtitulo": "O que costuma dar errado, e o que fazer.",
    "blocos": [
        {
            "tipo": "tabela",
            "colunas": ["Pergunta", "Resposta"],
            "linhas": [
                ["Não consigo abrir o site", "Endereço: ____________________ (o Felipe preenche antes de imprimir). Confira três coisas antes de dizer que caiu: o computador está ligado e desbloqueado; a janela do programa que ele deixou aberta continua aberta (nunca fechem essa janela); o endereço foi digitado igual, sem espaço"],
                ["O computador dele precisa estar ligado?", "Sim, sempre. Não existe versão na internet que funcione sozinha: a câmera e a placa de vídeo estão na máquina dele"],
                ["A câmera não aparece na tela", "Olhe QUAL câmera está na tela: tem que aparecer a bancada vista de cima. Se aparecer o rosto de vocês, é a do notebook — pare e chame o Felipe, e não grave nem meça nada assim. Se não aparecer imagem, clique no ícone de câmera na barra de endereço e autorize. Só depois reconecte o cabo e feche Teams, Meet e Zoom"],
                ["Fotografei tudo no mesmo dia sem querer", "Avise agora. Refaçam DUAS das quatro sessões, cada uma num dia diferente. Refazer só uma não resolve: o sistema precisa de pelo menos 3 situações diferentes, e com uma refeita vocês ficam com duas"],
                ["Tirei só 30 fotos numa sessão", "Trinta não serve: cada sessão precisa de 40 a 60. Complete no mesmo dia, com a mesma luz, voltando em menos de 3 minutos. Se já parou por mais tempo, complete assim mesmo, anote a hora em que parou e voltou, e avise. Se o dia já passou, refaça a sessão inteira em outro dia"],
                ["A peça aparece cortada na foto", "Não apague. Se dá para reconhecer que é uma peça, marque só a parte que aparece, até a borda. Se nem dá, deixe sem caixa, NÃO aperte N, e anote o nome do arquivo"],
                ["Achei uma peça que não sei classificar", "Pare, consulte o papel de decisões. Se o caso não estiver lá, decidam em grupo e ESCREVAM no papel antes de continuar"],
                ["Posso usar o celular de outra pessoa?", "Pode, e até ajuda — desde que uma sessão inteira seja feita com o mesmo aparelho, não metade em cada"],
                ["Posso mandar as fotos pelo WhatsApp?", "Não. Ele encolhe a foto e apaga o horário. Use cabo, cartão ou pen drive"],
                ["Apaguei uma foto sem querer", "Se ainda não foi importada, tire outra parecida. Se já foi, avise o Felipe — dá para apagar do sistema também"],
                ["Importei as mesmas fotos duas vezes", "Sem problema: o site reconhece o arquivo repetido e ignora. Mas isso só vale para o arquivo original, igualzinho — NUNCA copie foto de uma pasta de sessão para outra para completar número"],
                ["Posso marcar as fotos de casa?", "Não. A marcação é feita no computador do Felipe, que é onde o sistema roda. Combinem um horário com ele"],
            ],
        },
        {
            "tipo": "aviso",
            "titulo": "quando parar e chamar o Felipe",
            "texto": "Pare e chame se: o site der uma mensagem de erro vermelha que não "
            "desaparece; a câmera parar de funcionar no meio de uma gravação; vocês "
            "perceberem que uma sessão inteira saiu errada; ou surgir uma dúvida de "
            "classificação que muda muitas fotos. Nenhuma dessas coisas é culpa de vocês, "
            "e todas ficam mais caras quanto mais tarde forem descobertas.",
        },
    ],
}

CAPITULOS = [COMBINADO, RIG, CAMPANHA, ROTULAR, FIXTURES, ENSAIO, LATENCIA, DUVIDAS]

APOS_SUMARIO = """
<div class="nota" style="margin-top:8mm">
<span class="rot">antes de começar</span>
Leiam o capítulo 1 juntos, os três, de uma vez só. São duas páginas e elas
evitam a maior parte do retrabalho. O resto dá para ler tarefa por tarefa,
na hora de fazer.
</div>
"""


def _ficha_sessao(nome: str, camera: str, luz: str) -> str:
    linhas = "".join(
        f'<div class="linha-preencher"><span class="r">{r}</span><span class="v"></span></div>'
        for r in (
            "Data",
            "Hora de início",
            "Hora de término",
            "Local",
            "Quantas fotos saíram",
            "Quantas peças diferentes passaram",
            "{ficha_a}",
            "{ficha_b}",
        )
    )
    return f"""<div class="ficha">
<h3>Ficha da sessão {nome}</h3>
<p style="font-size:9pt;color:#5c5852;margin-bottom:3mm">
Câmera: <b>{camera}</b> &middot; Luz e fundo: <b>{luz}</b></p>
{linhas}
<div class="linha-preencher"><span class="r">Observações</span><span class="v"></span></div>
<div class="linha-preencher"><span class="r"></span><span class="v"></span></div>
</div>"""


def _ficha_video(nome: str, quantas: str) -> str:
    return f"""<div class="ficha">
<h3>Ficha do vídeo {nome}</h3>
<p style="font-size:9pt;color:#5c5852;margin-bottom:3mm">Esperado: <b>{quantas}</b></p>
<div class="linha-preencher"><span class="r">Data da gravação</span><span class="v"></span></div>
<div class="linha-preencher"><span class="r">Peças que passaram (um risco cada)</span><span class="v"></span></div>
<div class="linha-preencher"><span class="r"></span><span class="v"></span></div>
<div class="linha-preencher"><span class="r">Total de peças</span><span class="v"></span></div>
<div class="linha-preencher"><span class="r">Quantas com defeito</span><span class="v"></span></div>
<div class="linha-preencher"><span class="r">Algo estranho na gravação?</span><span class="v"></span></div>
</div>"""


ANEXOS = f"""
<section class="anexo">
  <div class="corrente">Guia da equipe &middot; VisãoComp</div>
  <h2 style="margin:0;font-size:19pt;font-weight:600">Fichas para preencher</h2>
  <p class="sub" style="margin:2mm 0 7mm;color:#5c5852;font-size:10.6pt">
    Destaque estas páginas e leve para a bancada. Preencha durante, não depois.</p>
  {_ficha_sessao("rig-A", "webcam do rig", "luminária acesa, teto apagado")}
  {_ficha_sessao("rig-B", "webcam do rig", "teto aceso, luminária apagada")}
</section>
<section class="anexo">
  <div class="corrente">Guia da equipe &middot; VisãoComp</div>
  {_ficha_sessao("celular-C", "celular", "bancada clara, de dia, perto da janela")}
  {_ficha_sessao("celular-D", "celular", "fundo escuro, à noite, luz artificial")}
  <div class="aviso" style="margin-top:4mm">
    <span class="rot">lembrete</span>
    A celular-D é a prova final. Ela precisa ser a mais diferente de todas as outras.
  </div>
</section>
<section class="anexo">
  <div class="corrente">Guia da equipe &middot; VisãoComp</div>
  <h2 style="margin:0;font-size:19pt;font-weight:600">Fichas dos vídeos</h2>
  <p class="sub" style="margin:2mm 0 7mm;color:#5c5852;font-size:10.6pt">
    Um vídeo sem ficha preenchida não serve: não há com o que comparar.</p>
  {_ficha_video("simples_10", "10 peças, uma por vez")}
  {_ficha_video("reentrada_5", "5 peças, sendo 2 que saem e voltam")}
  {_ficha_video("duplas_6", "6 peças, sempre 2 em cena")}
</section>
<section class="anexo">
  <div class="corrente">Guia da equipe &middot; VisãoComp</div>
  <h2 style="margin:0;font-size:19pt;font-weight:600">Folhas da marcação</h2>
  <div class="ficha">
    <h3>Classes deste projeto</h3>
    <p style="font-size:9pt;color:#5c5852;margin-bottom:3mm">
      O Felipe preenche à mão antes de imprimir; risque as linhas que sobrarem.
      Confira contra a tela do site ANTES de desenhar a primeira caixa: se a tela
      mostrar uma classe que não está aqui, ou o contrário, pare e chame o Felipe.
      Marcar com a classe errada é pior que não marcar.</p>
    <div class="linha-preencher"><span class="r">tecla 1 =</span><span class="v"></span></div>
    <div class="linha-preencher"><span class="r">tecla 2 =</span><span class="v"></span></div>
    <div class="linha-preencher"><span class="r">tecla 3 =</span><span class="v"></span></div>
    <div class="linha-preencher"><span class="r">tecla 4 =</span><span class="v"></span></div>
    <div class="linha-preencher"><span class="r">endereço do site</span><span class="v"></span></div>
  </div>
  <div class="ficha">
    <h3>Fotos para o Felipe ver</h3>
    <p style="font-size:9pt;color:#5c5852;margin-bottom:3mm">
      Foto que vocês não conseguiram marcar. Não apaguem e não apertem N —
      anotem o nome do arquivo aqui, sigam, e avisem no mesmo dia.</p>
    <div class="linha-preencher"><span class="r">1.</span><span class="v"></span></div><div class="linha-preencher"><span class="r">2.</span><span class="v"></span></div><div class="linha-preencher"><span class="r">3.</span><span class="v"></span></div><div class="linha-preencher"><span class="r">4.</span><span class="v"></span></div><div class="linha-preencher"><span class="r">5.</span><span class="v"></span></div><div class="linha-preencher"><span class="r">6.</span><span class="v"></span></div><div class="linha-preencher"><span class="r">7.</span><span class="v"></span></div><div class="linha-preencher"><span class="r">8.</span><span class="v"></span></div><div class="linha-preencher"><span class="r">9.</span><span class="v"></span></div><div class="linha-preencher"><span class="r">10.</span><span class="v"></span></div>
  </div>
  <div class="ficha">
    <h3>Contagem de caixas por classe</h3>
    <p style="font-size:9pt;color:#5c5852;margin-bottom:3mm">
      Faça a cada 30 fotos, e no fim de cada bloco de 45 minutos. Nenhuma classe
      pode ficar abaixo de 15% do total — menos de 1 caixa a cada 7. Se ficar,
      pare e chame o Felipe: descobrir agora custa dois minutos, descobrir no fim
      custa refotografar.</p>
    <table class="preencher"><thead><tr>
      <th>bloco</th><th>classe 1</th><th>classe 2</th><th>classe 3</th><th>total</th><th>menor %</th>
    </tr></thead><tbody><tr><td class="vazia"></td><td class="vazia"></td><td class="vazia"></td><td class="vazia"></td><td class="vazia"></td><td class="vazia"></td></tr><tr><td class="vazia"></td><td class="vazia"></td><td class="vazia"></td><td class="vazia"></td><td class="vazia"></td><td class="vazia"></td></tr><tr><td class="vazia"></td><td class="vazia"></td><td class="vazia"></td><td class="vazia"></td><td class="vazia"></td><td class="vazia"></td></tr><tr><td class="vazia"></td><td class="vazia"></td><td class="vazia"></td><td class="vazia"></td><td class="vazia"></td><td class="vazia"></td></tr><tr><td class="vazia"></td><td class="vazia"></td><td class="vazia"></td><td class="vazia"></td><td class="vazia"></td><td class="vazia"></td></tr></tbody></table>
  </div>
</section>
<section class="anexo">
  <div class="corrente">Guia da equipe &middot; VisãoComp</div>
  <h2 style="margin:0;font-size:19pt;font-weight:600">Folha do ensaio</h2>
  <p class="sub" style="margin:2mm 0 7mm;color:#5c5852;font-size:10.6pt">
    O Felipe escreve os blocos e o tempo previsto ANTES do primeiro ensaio. Sem
    isso o cronômetro só diz que demorou, não onde.</p>
  <div class="ficha">
    <h3>Tempo por bloco</h3>
    <table class="preencher"><thead><tr>
      <th>bloco da apresentação</th><th>previsto</th><th>1º ensaio</th><th>2º ensaio</th>
    </tr></thead><tbody><tr><td class="vazia"></td><td class="vazia"></td><td class="vazia"></td><td class="vazia"></td></tr><tr><td class="vazia"></td><td class="vazia"></td><td class="vazia"></td><td class="vazia"></td></tr><tr><td class="vazia"></td><td class="vazia"></td><td class="vazia"></td><td class="vazia"></td></tr><tr><td class="vazia"></td><td class="vazia"></td><td class="vazia"></td><td class="vazia"></td></tr><tr><td class="vazia"></td><td class="vazia"></td><td class="vazia"></td><td class="vazia"></td></tr><tr><td class="vazia"></td><td class="vazia"></td><td class="vazia"></td><td class="vazia"></td></tr></tbody></table>
    <div class="linha-preencher"><span class="r">tempo total que a banca dá</span><span class="v"></span></div>
  </div>
  <div class="ficha">
    <h3>O que travou</h3>
    <div class="linha-preencher"><span class="r">1.</span><span class="v"></span></div><div class="linha-preencher"><span class="r">2.</span><span class="v"></span></div><div class="linha-preencher"><span class="r">3.</span><span class="v"></span></div><div class="linha-preencher"><span class="r">4.</span><span class="v"></span></div><div class="linha-preencher"><span class="r">5.</span><span class="v"></span></div><div class="linha-preencher"><span class="r">6.</span><span class="v"></span></div><div class="linha-preencher"><span class="r">7.</span><span class="v"></span></div><div class="linha-preencher"><span class="r">8.</span><span class="v"></span></div>
  </div>
  <div class="ficha">
    <h3>Perguntas que ele não soube responder</h3>
    <p style="font-size:9pt;color:#5c5852;margin-bottom:3mm">
      Vale como resposta só o que tiver um NÚMERO ou um “não sei”.
      “Funciona bem” e “é rápido” contam como não respondeu.</p>
    <div class="linha-preencher"><span class="r">1.</span><span class="v"></span></div><div class="linha-preencher"><span class="r">2.</span><span class="v"></span></div><div class="linha-preencher"><span class="r">3.</span><span class="v"></span></div><div class="linha-preencher"><span class="r">4.</span><span class="v"></span></div><div class="linha-preencher"><span class="r">5.</span><span class="v"></span></div><div class="linha-preencher"><span class="r">6.</span><span class="v"></span></div>
  </div>
</section>
<section class="anexo">
  <div class="corrente">Guia da equipe &middot; VisãoComp</div>
  <h2 style="margin:0;font-size:19pt;font-weight:600">Papel de decisões</h2>
  <p class="sub" style="margin:2mm 0 7mm;color:#5c5852;font-size:10.6pt">
    Toda dúvida de classificação que vocês resolverem, escrevam aqui. Todo mundo
    segue este papel — é ele que mantém as marcações coerentes entre as pessoas.</p>
  <div class="ficha">
    <h3>Combinado da equipe</h3>
    {"".join('<div class="linha-preencher"><span class="r">' + str(n) + '.</span><span class="v"></span></div>' for n in range(1, 15))}
  </div>
</section>
"""

DADOS = {
    "titulo": "Guia da equipe de captura",
    "corrente": "Guia da equipe",
    "subtitulo": "As seis tarefas que fazem o sistema de inspeção existir de verdade — "
    "montar a bancada, fotografar, marcar, gravar, ensaiar e medir. "
    "Escrito para quem nunca fez isso.",
    "rodape": "VisãoComp &middot; TCC Sistema de Visão Computacional &middot; "
    "Felipe Furlan &middot; setembro de 2026<br>"
    "<b>Dúvida que trava o trabalho? Pare e chame o Felipe.</b> "
    "É sempre mais barato perguntar do que refazer.",
    "apos_sumario": APOS_SUMARIO,
    "anexos": ANEXOS,
    "capitulos": CAPITULOS,
}


if __name__ == "__main__":
    perfil = PERFIL_VARIEDADE if "--variedade" in sys.argv else PERFIL_DEFEITO
    dados = aplicar_perfil(DADOS, perfil)
    json.dump(dados, open(sys.argv[1], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    # O risco real e marcador com ERRO DE DIGITACAO: `{condicos}` no lugar de
    # `{condicoes}` nao bate com chave nenhuma, ninguem substitui, e ele sai
    # impresso no PDF entregue a equipe. Entao a checagem procura o FORMATO de
    # marcador, nao as chaves conhecidas.
    #
    # (A primeira versao disto procurava "{" e acusava tudo, porque o proprio
    # `json.dumps` de um dicionario comeca com "{". A segunda so procurava as
    # chaves do perfil - e essas, por construcao, sempre sao substituidas.)
    orfaos = sorted(set(re.findall(r"\{[a-z_]{3,}\}", json.dumps(dados, ensure_ascii=False))))
    if orfaos:
        raise SystemExit(f"marcador sem correspondencia no perfil: {orfaos}")
    print(
        f"perfil: {'variedade' if perfil is PERFIL_VARIEDADE else 'defeito'} | "
        f"capitulos: {len(CAPITULOS)} | blocos: {sum(len(c['blocos']) for c in CAPITULOS)}"
    )
