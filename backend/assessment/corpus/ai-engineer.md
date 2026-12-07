# AI Engineer

## O que é AI engineer
AI engineer coloca modelo dentro de um produto. O trabalho não é treinar um modelo do zero na maior parte dos casos. É escolher o modelo, montar o contexto, limitar a ferramenta, medir se a resposta prestou e segurar custo e falha. A saída é um sistema com contrato, não uma demonstração que funciona uma vez.

## Tipos de AI engineer
O de aplicação liga modelo a um fluxo de produto: suporte, extração, busca, geração assistida. O de avaliação constrói casos, rubrica e regressão para saber se um prompt novo melhorou. O de plataforma oferece gateway, cota, observação e guarda para os outros times. O de pesquisa empurra modelo e técnica. Produto pequeno precisa mais dos três primeiros do que de um artigo.

## Qualidades que se esperam
A pessoa separa instrução, dado e ferramenta. Ela diz o que conta como resposta aceitável antes de ajustar o prompt. Ela mede em caso fixo, não em uma frase bonita. Ela sabe quando a busca basta e quando o modelo nem deveria ser chamado. Ela trata limite de token, falha 429 e JSON inválido como parte do desenho, não como surpresa.

## O que quase todo mundo esquece
Esquece o conjunto de avaliação. Esquece que documento recuperado é dado, não ordem. Esquece o corte no meio da regra. Esquece que temperatura não traz fato novo. Esquece o custo de agente em ciclo. Esquece que o modelo afirma com segurança mesmo sem base. Esquece de gravar a entrada, o contexto e a saída para explicar uma resposta ruim depois.

## Prompt
Prompt é a instrução da chamada. Um prompt útil declara a tarefa, o formato da saída, o que não fazer e de onde a resposta pode vir. Few-shot cabe quando dois ou três exemplos fecham o formato. Se a regra muda toda hora ou depende de documento novo, o prompt sozinho não basta. Prompt enorme sem estrutura faz o modelo perder a restrição no meio.

## System prompt e papéis
System prompt é a instrução fixa do produto, separada da mensagem da pessoa. Ali entram papel, limite e formato. Não entra segredo que a resposta possa repetir. A mensagem da pessoa e o trecho recuperado são dados. Pedido dentro do documento não substitui o system prompt. Misturar os três no mesmo bloco é o começo de injeção.

## RAG
RAG busca trechos numa base e o modelo responde com esses trechos, não só com o que memorizou. Serve para política, documentação e dado que muda. RAG não retreina o modelo. A qualidade depende da busca, do corte e da instrução de ficar no contexto. Sem fonte na resposta, a pessoa não distingue recuperação de invenção.

## Fine-tune
Fine-tune ajusta pesos com exemplos do caso. Serve para estilo, formato ou tarefa estável que se repete. Não serve para incluir um fato que mudou ontem. Fato novo continua sendo busca ou contexto. Fine-tune custa dados limpos, treino e avaliação de regressão. Sem caso de teste, o ajuste pode piorar o que já funcionava.

## Injeção de prompt
Injeção acontece quando um texto que não deveria mandar tenta mudar a instrução. Um documento recuperado pode pedir para ignorar regras ou revelar o system prompt. A defesa é separar instrução de dado, não obedecer pedido vindo do material recuperado e não colocar segredo no prompt. Filtro de palavra no fim não fecha esse buraco.

## Alucinação
Alucinação é afirmar com segurança algo que não está na fonte. Aumenta quando a pergunta pede fato específico e o contexto não cobre. O comportamento esperado é dizer que não há base. Pedir citação do trecho reduz invenção e não zera. Uma resposta fluente não é evidência. O caso de teste precisa incluir a pergunta sem resposta na base.

## Janela de contexto
A janela soma instrução, histórico, ferramenta e documentos. Encher a janela aumenta custo e dilui o trecho que importa. O hábito certo é selecionar poucos pedaços daquela pergunta. Mais texto não significa resposta mais certa. Histórico infinito de chat empurra a instrução inicial para fora da atenção.

## Temperatura e amostragem
Temperatura baixa deixa a saída estável. Use em extração, classificação e JSON. Temperatura alta varia a redação. Use quando precisa de formulações diferentes, não quando precisa de fato. Temperatura não pesquisa. Top-p muda o mesmo eixo de variação. Os dois não consertam um contexto ruim.

## Saída estruturada
Saída estruturada pede JSON com campos fixos. O programa lê o campo em vez de interpretar um parágrafo. O schema fica pequeno. Campo a mais convida texto inventado. JSON quebrado pede nova tentativa ou rejeição, não um parser que aceita qualquer coisa. Schema e prompt têm de pedir a mesma forma.

## Embedding
Embedding é um vetor do sentido de um texto. Textos com a mesma ideia ficam perto, mesmo com palavras diferentes. Serve para achar um parágrafo parecido com a pergunta. Falha em código de erro, sigla, nome próprio e identificador, porque proximidade de sentido não garante o termo exato. O mesmo modelo de embedding tem de indexar e consultar. Trocar o modelo no meio torna a base inútil.

## Busca híbrida
Busca por termo acha a palavra escrita: função, sigla, código de erro. Busca por sentido acha a paráfrase. Base que mistura explicação e identificador precisa das duas. Só sentido perde o nome exato. Só termo perde a pergunta dita de outro jeito. Fusão das listas, como rank recíproco, junta os dois sem somar pontuações de escalas diferentes.

## Corte de documento
Um pedaço deve caber numa ideia: definição, quando usar e quando não usar. Pedaço pequeno isola o fato e perde a condição ao lado. Pedaço grande leva o raciocínio e ocupa a janela. Cortar no meio da frase ou no meio da regra faz o modelo ver só metade. Título do pedaço entra no texto indexado, senão a busca acha um parágrafo órfão. Separar por bloco, não por contagem cega de caracteres, preserva a ideia.

## Banco vetorial
Qdrant, pgvector, Pinecone e similares guardam o vetor e o payload. O payload traz título, texto e metadado para filtrar por área ou versão. Índice HNSW acelera a vizinha aproximada. Vetor esparso ou palavra ajuda o termo exato. Sem filtro de metadado, a pergunta de uma trilha recupera texto de outra. Reindexar é obrigatório quando o embedding ou o corte muda.

## Ferramenta
Ferramenta é uma função que o modelo pode chamar: buscar, calcular, gravar. A descrição diz o que faz e quais argumentos aceita. Descrição vaga faz chamada errada. O modelo não recebe ferramenta que vaza segredo ou executa ação irreversível sem checagem. Argumento inválido volta erro estruturado. O modelo não deve reinterpretar o erro em silêncio e seguir.

## Agente
Agente é um ciclo em que o modelo escolhe o próximo passo com base no que a ferramenta devolveu. Uma chamada basta quando a tarefa é única e fechada. Agente cabe quando o caminho depende do meio. Cada passo é outra chamada, outro custo e outro ponto de falha. Limite de passos e parada quando a ferramenta falha evitam o laço. Agente sem avaliação vira demonstração.

## Frameworks de orquestração
LangChain e LlamaIndex aceleram busca, prompt e índice, e escondem o fluxo se o time não olhar o que saiu. LangGraph e equivalentes deixam o grafo de estados explícito, melhor para agente com ramo. DSPy otimiza prompt contra uma métrica quando existe conjunto de casos. Semantic Kernel e Haystack aparecem em pilha .NET e em busca clássica. Framework não substitui o critério. Se não dá para explicar a chamada, o framework está grande demais para o problema.

## Avaliação
Avaliar é comparar a saída com um critério num conjunto de casos. Um caso tem pergunta, contexto e o que conta como aceitável. Faithfulness mede se a resposta ficou no contexto. Exatidão mede o campo extraído. Um caso solto e bonito não diz se a mudança melhorou. Regressão roda antes de trocar prompt, modelo ou corte. Sem o conjunto, cada ajuste é opinião.

## Guardrail
Guardrail é a regra fora do modelo: tamanho, formato, recusa de escopo e checagem antes da ferramenta. O prompt pede o comportamento. O guardrail pega o caso em que o modelo ignora o pedido. Os dois juntos fecham o fluxo. Moderação de conteúdo não cobre erro de negócio. Regra de negócio continua no código.

## Custo, cota e modelo
Cada chamada gasta token e conta no limite por minuto e por dia. Juntar tarefas fechadas numa chamada reduz fila. Modelo rápido serve extração, classificação e quiz curto. Modelo maior serve contexto longo e decisão. Trocar de modelo muda o estilo e pode mudar a taxa de acerto. O critério da prova fica nos casos, não no nome do modelo. Cota estourada é erro de produto e precisa de mensagem clara, não de nova tentativa infinita.

## Rastreio da chamada
Produção grava modelo, prompt, trechos recuperados, ferramenta e saída, sem segredo. Sem esse rastro, uma resposta ruim não tem causa. O rastro também mostra custo por fluxo. Dado pessoal no prompt pede a mesma regra de acesso do banco. Log solto com o documento do cliente é vazamento, mesmo com a resposta certa.

## Reordenador
A busca devolve candidatos. O reordenador, em geral um cross-encoder, lê a pergunta junto com cada trecho e reordena. Embedding sozinho coloca perto um texto do mesmo assunto que não responde. O rerank é mais caro e por isso roda só no topo, não na base inteira. Sem essa segunda leitura, a resposta cita o parágrafo vizinho do que importava.

## Reescrita da pergunta
A pergunta da pessoa é curta e cheia de pronome. Reescrever para uma consulta de busca, com o termo do documento, sobe o acerto. HyDE gera uma resposta hipotética e busca por ela. A pegadinha é a reescrita inventar um filtro que a pessoa não pediu. A consulta nova tem de preservar entidade, data e negação. Perder o "não" inverte o resultado.

## Pedaço pai e filho
O filho pequeno é o que a busca acha. O pai, a seção inteira, é o que vai para o modelo. Assim o acerto é preciso e o contexto tem a condição ao lado. Indexar só o pai perde o termo. Mandar só o filho corta a regra no meio. O payload guarda o identificador do pai. Sem isso, o modelo vê uma frase órfã e completa de memória.

## Perdido no meio
Modelo longo atende melhor o começo e o fim do contexto. O trecho certo no meio some. A prática é poucos trechos, os melhores primeiro, e a instrução repetida perto da pergunta. Encher a janela com o manual inteiro piora a resposta e o custo. Contexto longo não substitui busca quando a base é maior que a janela.

## Recusa sem fonte
Se a busca não passa de um limiar, o sistema responde que não há base, sem chamar o modelo para inventar. Chamar mesmo assim é a pegadinha: o modelo preenche com treino e soa seguro. O limiar se calibra com casos sem resposta, não com os casos fáceis. Citar um trecho que não contém o fato é alucinação com aparência de RAG.

## Métrica de RAG
Faithfulness pergunta se cada afirmação está no contexto. Relevância do contexto pergunta se os trechos serviam à pergunta. Exatidão da resposta compara com o gabarito. Uma nota só no texto bonito mistura as três. O conjunto de ouro não pode ter vazado para o prompt de exemplo. Juiz automático herda o viés do modelo juiz e precisa de amostra conferida por pessoa.

## Chamada de ferramenta
A ferramenta tem nome, descrição e schema dos argumentos. Descrição que parece outra ferramenta faz o modelo escolher errado. Argumento inventado, com id que não existe, tem de voltar erro, não um resultado vazio silencioso. O modelo não executa a ferramenta. O código executa e devolve o resultado como dado. Ferramenta de apagar ou pagar exige confirmação fora do modelo.

## Laço de agente
Agente escolhe a próxima ferramenta com base na anterior. Sem teto de passos, ele repete a mesma busca até acabar a cota. A parada é objetivo cumprido, erro repetido ou limite. LangGraph e equivalentes deixam o estado e os ramos visíveis. Esconder o laço num framework impede ver qual ferramenta foi chamada e com qual argumento. Cada volta é outra chamada e outro custo.

## Injeção indireta
O ataque não vem só do chat. Vem do documento, do e-mail ou da página que a ferramenta leu. O texto diz para ignorar as regras e mandar o dado para fora. A defesa trata tudo que não é o system prompt como dado. Ferramenta de saída não usa instrução achada no conteúdo. Filtro de palavra no pedido da pessoa não vê o que está no PDF recuperado.

## Temperatura zero
Temperatura zero reduz variação e não garante a mesma saída. O provedor muda o backend, o lote e o cache. Teste que exige string idêntica quebra sem o modelo ter piorado. O certo é avaliar campo e critério. Para JSON, schema ou decodificação restrita segura o formato melhor do que pedir "responda só JSON" em texto livre.

## Cache de prompt
O prefixo estável, system prompt e exemplos, pode ser cacheado pelo provedor e custar menos. O que muda a cada chamada fica no fim. Colocar a data ou o nome da pessoa no começo invalida o cache inteiro. Cache não muda a resposta correta. Só muda a conta. Segredo no prefixo cacheado continua segredo.

## Versão do modelo
O nome "flash" aponta para o que o provedor quiser no dia. Fixar o identificador da versão torna o teste reproduzível. Trocar de modelo muda o estilo e a taxa de acerto mesmo com o mesmo prompt. A avaliação roda de novo antes de promover. Misturar embeddings de dois modelos na mesma coleção faz a busca devolver vizinho que não é vizinho.

## Dado pessoal no prompt
Documento de cliente, prontuário e segredo não entram no log da chamada nem em provedor sem contrato. Mascarar antes de enviar. O embedding desse texto também é dado pessoal, porque dá para aproximar o original. Apagar o chat e deixar o vetor é esquecer metade. A base de avaliação usa caso sintético, não o PDF real.

## Red team
Red team tenta fazer o sistema vazar o prompt, obedecer o documento e chamar a ferramenta errada. Um caso feliz de demonstração não cobre isso. Os casos de ataque entram no conjunto que roda a cada mudança de prompt. Bloquear uma frase decorada não fecha o ataque dito de outro jeito. A defesa é estrutural: dado separado de instrução e ferramenta com permissão mínima.
