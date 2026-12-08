"""Catálogo interno de materiais. A trilha só cita slugs daqui."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.modules.study_path.domain.models import ContentItem

THEMES = [
    "Arquitetura",
    "Modelagem de dados",
    "API e contrato",
    "Tratamento de erro",
    "Testes",
    "Código e legibilidade",
    "Depuração",
    "Terminal e execução",
    "Segurança",
    "Performance",
    "Uso de IA",
    "Conhecimento geral",
    "Comunicação técnica",
]

PREREQ = {
    "Arquitetura": ["Modelagem de dados"],
    "API e contrato": ["Arquitetura"],
    "Tratamento de erro": ["API e contrato"],
    "Testes": ["Tratamento de erro"],
    "Depuração": ["Código e legibilidade"],
    "Terminal e execução": ["Depuração"],
    "Segurança": ["API e contrato"],
    "Performance": ["Arquitetura"],
    "Uso de IA": ["Conhecimento geral"],
}

CODE = {
    "Arquitetura": "arq",
    "Modelagem de dados": "mod",
    "API e contrato": "api",
    "Tratamento de erro": "err",
    "Testes": "tes",
    "Código e legibilidade": "cod",
    "Depuração": "dbg",
    "Terminal e execução": "trm",
    "Segurança": "seg",
    "Performance": "prf",
    "Uso de IA": "ia",
    "Conhecimento geral": "ger",
    "Comunicação técnica": "com",
}

COPY = {
    "Arquitetura": {
        "diag": "Você desenha o sistema em caixas, mas a prova cobra o fluxo entre elas: quem chama quem, o que falha e o que persiste.",
        "video": "Limites do serviço, filas e o que fica síncrono. Um desenho claro evita retrabalho no laboratório.",
        "read": "Separe contrato, persistência e orquestração. Se uma peça muda, as outras não deveriam quebrar juntas.",
        "mid": "Quando o volume cresce, o desenho precisa de idempotência, retries e um lugar único de verdade.",
        "cards": [
            ("O que é um limite de contexto?", "Uma borda onde o modelo e a linguagem mudam. Cruzar essa borda pede um contrato."),
            ("Síncrono ou fila?", "Síncrono quando a resposta precisa voltar agora. Fila quando o trabalho pode esperar e falhar isolado."),
            ("Onde mora o estado?", "Num único dono. Duplicar estado entre serviços cria divergência."),
            ("O que é acoplamento?", "Quando mudar uma peça obriga a mudar a outra. Contrato estável reduz isso."),
        ],
        "ex": "Desenhe três caixas (API, fila, banco) e escreva o que acontece se a fila cair no meio de um pedido.",
        "qs": [
            ("Qual o risco de dois serviços gravarem o mesmo campo?", ["Nenhum, se o tipo for o mesmo", "Divergência de estado", "Só lentidão", "Só custo de rede"], 1),
            ("Quando a fila ajuda?", ["Quando a UI precisa da resposta na hora", "Quando o trabalho pode falhar e retentar", "Quando não há banco", "Quando o payload é um inteiro"], 1),
            ("O que um contrato estável protege?", ["O CSS", "Quem consome o serviço", "O nome do arquivo", "O timeout do DNS"], 1),
        ],
        "proj": "Escreva um README de 15 linhas descrevendo o fluxo de um pedido: entrada, persistência, falha e retry.",
        "extra": "Outro ângulo: desenhe o mesmo sistema como eventos, não como chamadas. O que some? O que aparece?",
    },
    "Modelagem de dados": {
        "diag": "A nota cai quando a tabela vira um saco de campos. A prova quer chave, cardinalidade e o que acontece no update.",
        "video": "Entidade, relacionamento e por que um campo repetido vira dor na consulta seguinte.",
        "read": "Normalize o que muda junto. Desnormalize só o que a leitura cobra com evidência, não por achismo.",
        "mid": "Índice, transação e o update que quebra dois agregados ao mesmo tempo.",
        "cards": [
            ("Chave primária serve para quê?", "Identificar a linha sem ambiguidade e apontar FKs."),
            ("1:N é o quê?", "Um lado tem várias linhas do outro. Ex.: um pedido, vários itens."),
            ("O que é transação?", "Um conjunto de escritas que entra inteiro ou não entra."),
            ("Índice ajuda em quê?", "Na busca. Custa escrita e espaço."),
        ],
        "ex": "Modele Pedido e Item. Diga a chave de cada um e o que acontece se o pedido for apagado.",
        "qs": [
            ("O que uma FK impede?", ["Timeout", "Órfãos sem pai", "JSON inválido", "CSS quebrado"], 1),
            ("Quando desnormalizar?", ["Sempre", "Quando a leitura mede a duplicação e vale a pena", "Nunca", "Só em Mongo"], 1),
            ("O que um índice não faz?", ["Acelera filtro", "Garante a regra de negócio sozinho", "Ocupa espaço", "Custa no insert"], 1),
        ],
        "proj": "Escreva o SQL (ou o equivalente) de Pedido + Item com FK e um índice no status.",
        "extra": "Refaça o modelo com um histórico de status, sem perder quem mudou e quando.",
    },
    "API e contrato": {
        "diag": "A prova olha o payload, o código de status e o que o cliente faz com o erro. Nome bonito não conta.",
        "video": "Recurso, verbo e o que 4xx e 5xx pedem de quem consome.",
        "read": "O contrato é o que você promete. Versionar, documentar o erro e não mudar o significado de um campo.",
        "mid": "Idempotência em POST, paginação e o header que o cliente precisa para retentar.",
        "cards": [
            ("PUT vs PATCH?", "PUT substitui o recurso. PATCH altera parte."),
            ("O que 422 pede?", "O cliente enviou um corpo que o servidor entendeu e rejeitou."),
            ("Idempotência?", "A mesma chamada duas vezes não cria dois efeitos."),
            ("O que um contrato quebra?", "Quem já integrou. Campo novo opcional dói menos que renomear."),
        ],
        "ex": "Especifique POST /pedidos: corpo, 201, 409 e o JSON de erro.",
        "qs": [
            ("201 significa?", ["Aceito na fila", "Criado", "Sem conteúdo", "Erro de validação"], 1),
            ("Por que 500 no cliente está errado?", ["É mais rápido", "O cliente não corrige um erro interno", "Fica bonito no log", "O CORS exige"], 1),
            ("Header de idempotência serve para?", ["Cache de imagem", "Evitar duplicar o efeito de um POST", "JWT", "Gzip"], 1),
        ],
        "proj": "Escreva três exemplos de payload: sucesso, validação e conflito. Sem código, só o contrato.",
        "extra": "Desenhe a mesma API com um campo novo opcional e o que o cliente antigo ainda precisa entender.",
    },
    "Tratamento de erro": {
        "diag": "Erro vira string solta. A prova quer tipo, contexto e se o usuário pode tentar de novo.",
        "video": "Erro de domínio vs erro de infra. O que sobe, o que loga, o que volta para a tela.",
        "read": "Não engula exceção. Traduza. Diga o que falhou, o que o cliente pode fazer e o id para o suporte.",
        "mid": "Retry com jitter, circuit breaker e o timeout que vira cascata.",
        "cards": [
            ("Erro de validação vai para quem?", "Para o cliente, com campo e motivo."),
            ("O que não se loga?", "Segredo, token, cartão, senha."),
            ("Retry cego causa o quê?", "Tempestade no serviço que já está mal."),
            ("Timeout curto demais?", "Falha o que ainda ia responder. Ajuste com evidência."),
        ],
        "ex": "Liste três falhas de um POST de pedido e o status + corpo de cada uma.",
        "qs": [
            ("Engolir Exception vazia esconde o quê?", ["O CSS", "A causa e o ponto de falha", "O nome da tabela", "O CORS"], 1),
            ("Quando retentar?", ["Em 400", "Em falha transitória, com limite", "Em 401", "Em 422"], 1),
            ("Id de correlação serve para?", ["Bonito no JSON", "Achar o mesmo pedido nos logs", "JWT", "Indexar CSS"], 1),
        ],
        "proj": "Escreva a função que classifica um erro em validação, conflito ou infra e devolve o payload.",
        "extra": "Pegue o mesmo fluxo e adicione um fallback: o que o usuário vê se a fila cair.",
    },
    "Testes": {
        "diag": "Teste que só printa passa na conversa e cai na prova. A prova chama a função com caso oculto.",
        "video": "Arrange, act, assert. Um caso feliz não cobre o bordão que a prova esconde.",
        "read": "Teste o comportamento, não o texto do log. Nomeie o caso pelo que quebra.",
        "mid": "Dobrando o caso de borda: vazio, duplicado, timeout e o valor que quase passa.",
        "cards": [
            ("O que um teste unitário não deveria fazer?", "Subir a rede de verdade sem necessidade."),
            ("Assert em quê?", "No resultado observável, não no print."),
            ("Caso oculto?", "Entrada que o enunciado não mostrou e a função precisa aguentar."),
            ("Nome ruim de teste?", "test1. Diga o comportamento."),
        ],
        "ex": "Escreva três asserts para uma função que soma itens de um pedido, incluindo lista vazia.",
        "qs": [
            ("Por que print não prova a lógica?", ["Porque a prova chama a função e compara o retorno", "Porque print é lento", "Porque o CSS quebra", "Porque JWT"], 0),
            ("O que um caso de borda testa?", ["O caminho feliz só", "Entrada extrema ou vazia", "O README", "O lint"], 1),
            ("Teste frágil nasce de quê?", ["Assertar detalhe irrelevante da implementação", "Cobrir o contrato", "Nome claro", "Um caso só"], 0),
        ],
        "proj": "Liste seis casos de uma função de desconto: zero, teto, negativo, nulo, cupom morto, cupom ok.",
        "extra": "Reescreva os testes sem olhar o código interno, só a interface pública.",
    },
    "Código e legibilidade": {
        "diag": "A prova lê o que você deixou. Nome genérico e função de 80 linhas pesam mais que o brilho.",
        "video": "Nome que diz a regra. Função curta. O comentário só quando o porquê não cabe no nome.",
        "read": "Um parâmetro a mais vira um buraco. Extraia. Não deixe mágica num literal solto.",
        "mid": "Cuidado com o else aninhado e o boolean que virou três estados.",
        "cards": [
            ("Nome bom?", "O que a função decide, não como ela itera."),
            ("Função longa demais?", "Quebra no eixo da regra, não no meio do if."),
            ("Comentário útil?", "O porquê de uma restrição que o código não mostra."),
            ("Literal mágico?", "Número sem nome. Vira constante com o sentido."),
        ],
        "ex": "Renomeie e quebre uma função `processa(d)` que valida, grava e dispara e-mail.",
        "qs": [
            ("O que mais ajuda o próximo leitor?", ["Uma letra só", "Nome da regra no identificador", "Comentário em cada linha", "Um arquivo só"], 1),
            ("Por que extrair um if enorme?", ["Para o git", "Para nomear a regra e testá-la", "Para o CSS", "Para o CORS"], 1),
            ("Boolean que virou status?", ["Vira enum ou tipo com nome", "Fica como está", "Vira string livre", "Vira CSS"], 0),
        ],
        "proj": "Reescreva 20 linhas suas (ou um exemplo) com nomes de regra e sem literal solto.",
        "extra": "Pegue o mesmo trecho e elimine um parâmetro que só existia para um if.",
    },
    "Depuração": {
        "diag": "A prova não quer o palpite. Quer a causa: o valor que chegou, o que saiu, o ponto da quebra.",
        "video": "Reproduzir, isolar, mudar uma coisa. Log com o id do caso, não um print cego.",
        "read": "O sintoma mente. Siga o dado. Se o teste oculto falha, o retorno não é o que você imaginou.",
        "mid": "Regressão: o conserto que quebra o caso que já passava.",
        "cards": [
            ("Primeiro passo?", "Reproduzir com a menor entrada possível."),
            ("O que um debugger mostra?", "O valor real naquele ponto, não o que você achava."),
            ("Mudar duas coisas?", "Você não sabe qual consertou."),
            ("Log útil?", "Id do caso, entrada, ramo tomado."),
        ],
        "ex": "Uma função deveria devolver 0 em lista vazia e devolve None. Escreva os três passos até o conserto.",
        "qs": [
            ("Por que o print-only falha na prova?", ["A prova chama a função e ignora o stdout como evidência", "Print é proibido em Python", "O CORS bloqueia", "O JWT expira"], 0),
            ("Isolar o bug é?", ["Apagar o teste", "Reduzir a entrada até o caso mínimo", "Renomear o arquivo", "Subir o log level"], 1),
            ("Regressão é?", ["Um teste a mais", "Um conserto que quebra o que já ia", "Um lint", "Um commit"], 1),
        ],
        "proj": "Descreva um bug seu (ou inventado fiel) em quatro linhas: sintoma, causa, conserto, teste.",
        "extra": "Refaça o mesmo bug só com testes, sem debugger. O que muda na ordem?",
    },
    "Terminal e execução": {
        "diag": "Comando que 'funciona na sua máquina' não basta. A prova olha cwd, env e o código de saída.",
        "video": "O processo, o stdin e o que 0 e 1 significam para quem chama o script.",
        "read": "Caminho relativo mente. Encoding quebra o JSON. Timeout não é erro de lógica.",
        "mid": "Pipeline, código de saída e o stderr que ninguém leu.",
        "cards": [
            ("cwd?", "O diretório de onde o processo enxerga caminhos relativos."),
            ("Código de saída 0?", "Terminou como combinado. Outro número é falha para o caller."),
            ("stderr serve para?", "Diagnóstico, não para o payload de sucesso."),
            ("Env var?", "Config fora do código. Ausente vira default explícito."),
        ],
        "ex": "Escreva o comando que roda um script com um env de teste e falha se o código não for 0.",
        "qs": [
            ("Por que caminho relativo quebra?", ["Depende do cwd", "O Python não lê", "O CSS", "O JWT"], 0),
            ("Onde vai o erro do processo?", ["stdout sempre", "stderr, se você não misturou", "DNS", "HTML"], 1),
            ("Env ausente deve?", [" explodir sem mensagem", "Ter default ou falha clara", "Usar o PATH", "Ignorar"], 1),
        ],
        "proj": "Monte um README de 10 linhas: como rodar, o env mínimo e o que é sucesso.",
        "extra": "Adicione um caso em que o script recebe JSON no stdin e responde código 2 se o JSON for inválido.",
    },
    "Segurança": {
        "diag": "A prova cobra o óbvio que o laboratório esquece: o que entra, o que vaza, o que o token autoriza.",
        "video": "Validar entrada, não confiar no cliente, e o segredo que não pode ir para o log.",
        "read": "Authn não é authz. Um JWT válido não dá o recurso do outro usuário.",
        "mid": "IDOR, injeção e o upload que vira execução.",
        "cards": [
            ("Authn?", "Quem você é."),
            ("Authz?", "O que você pode fazer."),
            ("IDOR?", "Trocar o id na URL e ver o recurso de outra pessoa."),
            ("Segredo no log?", "Vaza. Redija."),
        ],
        "ex": "Liste três checagens antes de devolver um pedido pelo id da URL.",
        "qs": [
            ("Validar no cliente basta?", ["Sim", "Não. O servidor valida de novo", "Só no mobile", "Só com HTTPS"], 1),
            ("O que um IDOR explora?", ["CSS", "Acesso a recurso sem checar dono", "Gzip", "DNS"], 1),
            ("Token no query string?", ["Vaza em log e referer", "É mais seguro", "É o padrão OAuth", "Não existe"], 0),
        ],
        "proj": "Escreva a regra: quem lê, quem escreve, o que um anônimo nunca vê.",
        "extra": "Revise um endpoint de upload: tipo, tamanho, nome e onde o arquivo mora.",
    },
    "Performance": {
        "diag": "Lento sem medida vira achismo. A prova quer o que você mediria e o que cortaria primeiro.",
        "video": "N+1, payload gordo e o trabalho que dá para não fazer na hora.",
        "read": "Meça. Depois corte o pior. Cache sem invalidação vira bug.",
        "mid": "Índice, batch e o timeout que mascara a fila.",
        "cards": [
            ("N+1?", "Um query por item da lista. Vira centenas sem você ver."),
            ("Primeiro passo?", "Medir o caminho lento, não otimizar o que não dói."),
            ("Cache perigoso?", "Dado que muda e ninguém invalida."),
            ("Payload gordo?", "Campo que a tela não usa e viaja assim mesmo."),
        ],
        "ex": "Uma lista de 50 pedidos dispara 50 queries de item. Escreva a query única ou o batch.",
        "qs": [
            ("O que você faz antes de cachear?", ["Mede a lentidão real", "Sobe Redis", "Muda o CSS", "Corta o log"], 0),
            ("N+1 se resolve com?", ["Mais print", "Busca em lote / join", "Mais timeout", "JWT maior"], 1),
            ("Cache sem TTL nem evento?", ["Fica fresco para sempre", "Pode servir dado morto", "É o ideal", "Não existe"], 1),
        ],
        "proj": "Descreva um p95 e o que você cortaria primeiro num GET de lista.",
        "extra": "Pegue o mesmo GET e tire dois campos que a tela não usa. Quanto o JSON encolhe na conta?",
    },
    "Uso de IA": {
        "diag": "A prova não quer a IA fazendo a prova. Quer você no comando: contexto, limite e o que você não aceita cego.",
        "video": "O que vai no prompt, o que fica de fora, e como checar a resposta antes de colar.",
        "read": "A IA inventa com confiança. Você testa. Você decide o próximo passo.",
        "mid": "Teto de tokens, dado sensível no prompt e o plano que a IA oferece sem implementar.",
        "cards": [
            ("O que não vai no prompt?", "Segredo, PII, chave, dado de outro aluno."),
            ("Como checar a resposta?", "Rodar, testar, ler o contrato. Não colar."),
            ("Por que pedir plano e não código?", "Você escolhe o próximo passo. A IA não faz a prova."),
            ("Alucinação?", "Texto plausível e falso. Teste desmonta."),
        ],
        "ex": "Escreva um prompt de 6 linhas para revisar um contrato de API, sem colar segredo.",
        "qs": [
            ("A IA pode ser a fonte da verdade?", ["Sim, se o tom for seguro", "Não. Você valida no código e no teste", "Só em JSON", "Só em Python"], 1),
            ("Dado de cliente no prompt público?", ["Vaza contexto", "É ok se resumir", "O modelo esquece", "O CORS barra"], 0),
            ("Teto de tokens existe para quê?", ["Cobrar mais", "Limitar o quanto a IA trabalha no seu lugar", "O CSS", "O ranking"], 1),
        ],
        "proj": "Monte um checklist de 5 itens antes de aceitar um trecho gerado.",
        "extra": "Pegue uma resposta da IA e escreva o teste que ela teria que passar para ficar.",
    },
    "Conhecimento geral": {
        "diag": "A prova mistura HTTP, git e o vocabulário do dia. Buraco aqui vaza nos outros temas.",
        "video": "Request, response, status e o que um commit deveria contar.",
        "read": "HTTP é o chão. Git é o rastro. Sem os dois, o resto escorrega.",
        "mid": "Cache-Control, HEAD vs GET, rebase com cuidado e o que um PR precisa mostrar.",
        "cards": [
            ("GET é seguro?", "Não deveria mudar estado. Por isso cacheia."),
            ("Commit pequeno?", "Uma ideia. Diff legível."),
            ("404 vs 403?", "404 não achou (ou não admite). 403 achou e negou."),
            ("JSON é formato, não banco.", "Você ainda precisa de modelo e regra."),
        ],
        "ex": "Explique em quatro frases a diferença entre 401 e 403 com um exemplo da conta.",
        "qs": [
            ("401 pede o quê?", ["CSS", "Autenticação", "Mais RAM", "Outro host"], 1),
            ("Um commit deve?", ["Misturar lint, feature e hotfix", "Contar uma mudança", "Ter 40 arquivos sempre", "Usar --force na main"], 1),
            ("HEAD em HTTP?", ["Baixa o corpo", "Pede só os headers", "Apaga", "Cria"], 1),
        ],
        "proj": "Escreva o texto de um PR de 8 linhas: o que mudou, como testou, o que não cobriu.",
        "extra": "Relacione status HTTP com três telas da plataforma: login, ranking, arquivo privado.",
    },
    "Comunicação técnica": {
        "diag": "A defesa cobra o porquê. Resposta vaga, mesmo com código certo, perde tema.",
        "video": "Fato, decisão, risco. Nessa ordem. Sem floreio.",
        "read": "Diga o que fez, o que recusou e o que quebraria se mudasse um pedaço.",
        "mid": "Escrever para quem não viu o seu editor: o próximo, a banca, o PR.",
        "cards": [
            ("Uma boa defesa?", "Aponta o trecho e a regra, não o sentimento."),
            ("O que cortar?", "Adjetivo. Fica o fato."),
            ("Risco?", "O que quebra se essa escolha estiver errada."),
            ("Próximo passo?", "Um, testável, não uma lista de sonhos."),
        ],
        "ex": "Em cinco linhas, defenda por que a fila entra no pedido e o que acontece se ela cair.",
        "qs": [
            ("O que a banca quer ouvir?", ["Eu acho que ficou legal", "A decisão e o trecho que a sustenta", "Um resumo da Wikipedia", "O nome da lib"], 1),
            ("Por que evitar 'simplesmente'?", ["É gíria", "Esconde o trade-off", "É inglês", "O linter barra"], 1),
            ("Um risco bem dito?", ["Pode dar ruim", "Se a fila cair, o pedido fica sem persistir até o retry", "Performance", "O CEO"], 1),
        ],
        "proj": "Reescreva uma defesa sua em fato + decisão + risco, 8 linhas no máximo.",
        "extra": "Grave (por escrito) a resposta para: por que essa função e não outra.",
    },
}


def catalog_rows() -> list[dict]:
    rows = []
    for theme in THEMES:
        pack = COPY[theme]
        code = CODE[theme]
        rows.extend(
            [
                {
                    "slug": f"{code}-diagnose-basic",
                    "theme": theme,
                    "kind": "diagnose",
                    "level": "basic",
                    "title": f"Diagnóstico: {theme}",
                    "summary": pack["diag"],
                    "body": pack["diag"] + "\n\nAntes de estudar o módulo, anote em uma frase o que você errou neste tema na prova.",
                    "duration_min": 8,
                    "extra": None,
                },
                {
                    "slug": f"{code}-video-basic",
                    "theme": theme,
                    "kind": "video",
                    "level": "basic",
                    "title": f"Vídeo · {theme} no chão",
                    "summary": pack["video"],
                    "body": pack["video"] + "\n\nAssista e pause para escrever o vocabulário do tema com as suas palavras.",
                    "duration_min": 12,
                    "extra": None,
                },
                {
                    "slug": f"{code}-reading-basic",
                    "theme": theme,
                    "kind": "reading",
                    "level": "basic",
                    "title": f"Leitura · {theme}",
                    "summary": pack["read"],
                    "body": pack["read"],
                    "duration_min": 14,
                    "extra": None,
                },
                {
                    "slug": f"{code}-reading-intermediate",
                    "theme": theme,
                    "kind": "reading",
                    "level": "intermediate",
                    "title": f"Leitura · {theme} no meio do caminho",
                    "summary": pack["mid"],
                    "body": pack["mid"],
                    "duration_min": 16,
                    "extra": None,
                },
                {
                    "slug": f"{code}-flashcard-basic",
                    "theme": theme,
                    "kind": "flashcard",
                    "level": "basic",
                    "title": f"Flashcards · {theme}",
                    "summary": "Quatro cartas para cravar o vocabulário deste tema.",
                    "body": "",
                    "duration_min": 10,
                    "extra": {"cards": [{"front": a, "back": b} for a, b in pack["cards"]]},
                },
                {
                    "slug": f"{code}-exercise-basic",
                    "theme": theme,
                    "kind": "exercise",
                    "level": "basic",
                    "title": f"Prática · {theme}",
                    "summary": pack["ex"],
                    "body": pack["ex"] + "\n\nEscreva a resposta aqui na plataforma. O checkpoint depois cobra o mesmo raciocínio.",
                    "duration_min": 18,
                    "extra": None,
                },
                {
                    "slug": f"{code}-exercise-intermediate",
                    "theme": theme,
                    "kind": "exercise",
                    "level": "intermediate",
                    "title": f"Prática cronometrada · {theme}",
                    "summary": "Mesmo tema, com relógio. Se na prova você acertou lento, treine o tempo.",
                    "body": pack["ex"] + "\n\nFaça em até 12 minutos. Depois compare com a leitura.",
                    "duration_min": 12,
                    "extra": {"timed": True, "minutes": 12},
                },
                {
                    "slug": f"{code}-checkpoint-basic",
                    "theme": theme,
                    "kind": "checkpoint",
                    "level": "basic",
                    "title": f"Checkpoint · {theme}",
                    "summary": "Três perguntas. 70% libera o próximo módulo.",
                    "body": "",
                    "duration_min": 8,
                    "extra": {
                        "questions": [
                            {"prompt": q, "choices": choices, "answer": ans} for q, choices, ans in pack["qs"]
                        ]
                    },
                },
                {
                    "slug": f"{code}-reinforce-basic",
                    "theme": theme,
                    "kind": "reinforce",
                    "level": "basic",
                    "title": f"Reforço · {theme}",
                    "summary": pack["extra"],
                    "body": pack["extra"] + "\n\nMaterial diferente do que você já viu neste módulo.",
                    "duration_min": 15,
                    "extra": None,
                },
                {
                    "slug": f"{code}-project-intermediate",
                    "theme": theme,
                    "kind": "project",
                    "level": "intermediate",
                    "title": f"Desafio · {theme}",
                    "summary": pack["proj"],
                    "body": pack["proj"],
                    "duration_min": 25,
                    "extra": None,
                },
            ]
        )
    return rows


def seed_content_catalog(db: Session) -> int:
    existing = {row.slug: row for row in db.scalars(select(ContentItem)).all()}
    added = 0
    for item in catalog_rows():
        row = existing.get(item["slug"])
        if row:
            for key, value in item.items():
                setattr(row, key, value)
            db.add(row)
            continue
        db.add(ContentItem(**item))
        added += 1
    db.commit()
    return added


def items_by_theme(db: Session, theme: str | None = None) -> list[ContentItem]:
    stmt = select(ContentItem)
    if theme:
        stmt = stmt.where(ContentItem.theme == theme)
    return list(db.scalars(stmt.order_by(ContentItem.slug)).all())
