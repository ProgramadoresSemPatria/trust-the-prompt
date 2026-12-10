# AI Engineer

## O que o sênior de AI engineer entrega
AI engineer sênior coloca modelo dentro de um produto com contrato. Ele
escolhe quando chamar o modelo, o que entra no contexto, qual ferramenta
existe e como medir se a resposta prestou. A saída é um fluxo que falha de um
jeito visível: JSON inválido, cota estourada, busca sem fonte. Ele não entrega
uma demonstração que funciona uma vez. Ele grava a entrada, os trechos
recuperados e a saída, sem segredo, para explicar uma resposta ruim depois.

## Tipos de AI engineer
O de aplicação liga o modelo a um fluxo: suporte, extração, busca, geração
assistida. O de avaliação constrói casos, rubrica e regressão. O de plataforma
oferece gateway, cota, observação e guarda para os outros times. O de pesquisa
empurra modelo e técnica. Produto pequeno precisa mais dos três primeiros.
Tratar todo problema como fine-tune ou como agente é o erro de quem só viu
demonstração.

## Prompt que presta
Um prompt útil declara a tarefa, o formato da saída, o que não fazer e de onde
a resposta pode vir. Few-shot cabe quando dois ou três exemplos fecham o
formato. Se a regra muda ou depende de documento novo, o prompt sozinho não
basta. Prompt enorme sem estrutura faz o modelo perder a restrição no meio. A
instrução fixa fica separada do texto da pessoa e do documento recuperado.

## System prompt
System prompt é a instrução fixa do produto. Ali entram papel, limite e
formato. Não entra segredo que a resposta possa repetir. A mensagem da pessoa
e o trecho recuperado são dados. Pedido dentro do documento não substitui o
system prompt. Misturar os três no mesmo bloco é o começo de injeção. A
pegadinha é colar política interna com senha no system prompt porque 'o modelo
precisa saber'.

## RAG
RAG busca trechos e o modelo responde com eles, não só com o treino. Serve
para política, documentação e dado que muda. RAG não retreina o modelo. A
qualidade depende da busca, do corte e da ordem de ficar no contexto. Sem
fonte na resposta, a pessoa não distingue recuperação de invenção. Encher a
janela com o manual inteiro piora a resposta e o custo.

## Fine-tune
Fine-tune ajusta pesos com exemplos estáveis: estilo, formato, tarefa
repetida. Não serve para incluir um fato de ontem. Fato novo continua sendo
busca ou contexto. Fine-tune custa dados limpos, treino e regressão. Sem caso
de teste, o ajuste pode piorar o que já funcionava. A pegadinha é fine-tunar
para 'ensinar o PDF' e ainda alucinar quando o PDF muda.

## Injeção de prompt
Injeção acontece quando um texto que não deveria mandar tenta mudar a
instrução. O ataque clássico vem do documento, do e-mail ou da página que a
ferramenta leu, não só do chat. A defesa trata tudo que não é o system prompt
como dado. Ferramenta de saída não obedece instrução achada no conteúdo.
Filtro de palavra no pedido da pessoa não vê o que está no PDF.

## Alucinação
Alucinação é afirmar com segurança algo que não está na fonte. Aumenta quando
a pergunta pede fato específico e o contexto não cobre. O comportamento
esperado é dizer que não há base. Pedir citação do trecho reduz invenção e não
zera. Resposta fluente não é evidência. O conjunto de teste precisa incluir a
pergunta sem resposta na base, senão o sistema nunca aprende a recusar.

## Recusa sem fonte
Se a busca não passa de um limiar, o sistema responde que não há base, sem
chamar o modelo para completar. Chamar mesmo assim é a pegadinha: o modelo
preenche com o treino e soa seguro. O limiar se calibra com casos sem
resposta, não com os casos fáceis. Citar um trecho que não contém o fato é
alucinação com aparência de RAG.

## Janela de contexto
A janela soma instrução, histórico, ferramenta e documentos. Mais texto não
significa resposta mais certa. O hábito certo é poucos pedaços, os melhores
primeiro. Histórico infinito empurra a instrução inicial para fora da atenção.
Modelo longo atende melhor o começo e o fim. O trecho certo no meio some.
Repita a restrição perto da pergunta.

## Temperatura
Temperatura baixa deixa a saída mais estável. Use em extração, classificação e
JSON. Temperatura alta varia a redação, não pesquisa fato. Temperatura zero
não garante a mesma string: o provedor muda backend e lote. Teste que exige
texto idêntico quebra sem o modelo ter piorado. Avalie campo e critério. Para
JSON, schema segura melhor do que pedir 'responda só JSON'.

## Saída estruturada
Saída estruturada pede campos fixos. O programa lê o campo em vez de
interpretar um parágrafo. Schema pequeno. Campo a mais convida texto
inventado. JSON quebrado pede nova tentativa ou rejeição, não um parser que
aceita qualquer coisa. Schema e prompt têm de pedir a mesma forma. A pegadinha
é um campo livre chamado observacao que vira o lugar onde o modelo esconde o
que não coube.

## Embedding
Embedding é um vetor do sentido. Textos parecidos ficam perto mesmo com
palavras diferentes. Falha em código de erro, sigla, nome próprio e
identificador, porque proximidade não garante o termo exato. O mesmo modelo e
a mesma dimensão indexam e consultam. Trocar o modelo no meio torna a coleção
inútil. Dimensão 384 e 768 não se misturam na mesma coleção.

## Busca híbrida
Busca densa acha a paráfrase. Busca esparsa acha a palavra escrita: função,
sigla, código de erro. Base que mistura explicação e identificador precisa das
duas. Fusão por rank recíproco junta as listas sem somar pontuações de escalas
diferentes. Só denso perde o nome exato. Só esparso perde a pergunta dita de
outro jeito.

## HNSW
HNSW é o índice de vizinhança do vetor denso. Ele não garante o vizinho exato.
Garante um vizinho aproximado, rápido. m e ef_construct sobem a qualidade e o
custo de indexar. ef na consulta sobe o recall e a latência. A pegadinha é
medir precisão só no demo com dez vetores, onde o aproximado coincide com o
exato, e sofrer quando a base cresce.

## Vetor esparso
O vetor esparso pesa termos, no espírito do BM25. IDF dá mais peso ao termo
raro. Ele cobre o que o denso erra: SKU, sigla, nome de função. A pegadinha é
tokenizar mal, jogando fora o hífen do código de erro, ou não guardar o termo
original no payload. Sem o texto no payload, você acha o ponto e não consegue
mostrar a citação.

## Dois vetores na mesma coleção
Uma coleção com vetor nomeado dense e vetor nomeado sparse é multi-vector. A
consulta faz prefetch nos dois e funde. Não são duas coleções soltas que o
código tenta juntar na mão. O payload traz título, texto e a trilha, para
filtrar antes de misturar Full Stack com Data. Reindexar é obrigatório quando
a dimensão ou o corte muda.

## Corte de documento
Um pedaço cabe numa ideia: definição, quando usar, quando não usar, a
pegadinha. Pedaço pequeno isola o fato e perde a condição ao lado. Pedaço
grande ocupa a janela. Cortar no meio da regra faz o modelo ver só metade. O
título entra no texto indexado, senão a busca acha um parágrafo órfão. Separar
por bloco, não por contagem cega de caracteres.

## Pedaço pai e filho
O filho pequeno é o que a busca acha. O pai, a seção inteira, é o que vai para
o modelo. O acerto fica preciso e o contexto tem a condição ao lado. Indexar
só o pai perde o termo. Mandar só o filho corta a regra. O payload guarda o id
do pai. Sem isso, o modelo vê uma frase órfã e completa de memória.

## Reordenador
A primeira busca devolve candidatos. O reordenador, em geral um cross-encoder,
lê a pergunta junto com cada trecho e reordena. Embedding sozinho coloca perto
um texto do mesmo assunto que não responde. O rerank é mais caro e roda só no
topo. Sem essa segunda leitura, a resposta cita o parágrafo vizinho do que
importava.

## Reescrita da pergunta
A pergunta da pessoa é curta e cheia de pronome. Reescrever para a consulta,
com o termo do documento, sobe o acerto. HyDE gera uma resposta hipotética e
busca por ela. A pegadinha é a reescrita inventar um filtro que a pessoa não
pediu, ou perder o 'não' e inverter o resultado. A consulta nova preserva
entidade, data e negação.

## Métrica de RAG
Faithfulness pergunta se cada afirmação está no contexto. Relevância do
contexto pergunta se os trechos serviam. Exatidão compara com o gabarito. Uma
nota só no texto bonito mistura as três. O conjunto de ouro não pode ter
vazado para o exemplo do prompt. Juiz automático herda o viés do modelo juiz e
precisa de amostra conferida por pessoa.

## Ferramenta
Ferramenta é uma função que o código executa, não o modelo. A descrição diz o
que faz e quais argumentos aceita. Descrição vaga faz chamada errada.
Argumento inventado volta erro estruturado, não um vazio silencioso.
Ferramenta que apaga ou paga exige confirmação fora do modelo. O modelo não
reinterpretar o erro e seguir.

## Agente
Agente é um ciclo: o modelo escolhe a próxima ferramenta com base na anterior.
Uma chamada basta quando a tarefa é única. Agente cabe quando o caminho
depende do meio. Sem teto de passos, ele repete a mesma busca até acabar a
cota. A parada é objetivo cumprido, erro repetido ou limite. Cada volta é
outra chamada e outro custo.

## Grafo de estado
LangGraph e equivalentes deixam estado e ramos visíveis. Esconder o laço num
framework impede ver qual ferramenta foi chamada e com qual argumento. Se não
dá para desenhar o passo, o framework está grande demais. O estado carrega o
que já foi tentado, senão o agente pede a mesma coisa de novo achando que é
novo.

## Frameworks
LangChain e LlamaIndex aceleram índice e prompt, e escondem a chamada se o
time não olhar o que saiu. DSPy otimiza prompt contra uma métrica quando
existe conjunto de casos. Semantic Kernel aparece em pilha .NET. Haystack
aparece em busca clássica. Framework não substitui o critério. A pegadinha é
não conseguir explicar uma resposta ruim porque o trace ficou dentro da
biblioteca.

## Guardrail
Guardrail é a regra fora do modelo: tamanho, formato, recusa de escopo e
checagem antes da ferramenta. O prompt pede o comportamento. O guardrail pega
o caso em que o modelo ignora o pedido. Moderação de conteúdo não cobre erro
de negócio. Regra de negócio continua no código. Os dois juntos fecham o
fluxo.

## Cota e modelo
Cada chamada gasta token e conta no limite por minuto e por dia. A cota é por
modelo. Trocar o nome do modelo troca o balde, não a qualidade por mágica.
Modelo rápido serve extração e quiz curto. Modelo maior serve contexto longo.
Cota estourada é erro de produto, com mensagem clara, não retry infinito.
Retry só em 503, nunca em 429.

## Versão do modelo
O apelido 'flash' pode apontar para o que o provedor quiser no dia. Fixar o
identificador torna o teste reproduzível. Trocar de modelo muda estilo e taxa
de acerto com o mesmo prompt. A avaliação roda de novo antes de promover.
Misturar embeddings de dois modelos na mesma coleção faz a busca devolver
vizinho que não é vizinho.

## Cache de prompt
O prefixo estável, system prompt e exemplos, pode ser cacheado e custar menos.
O que muda fica no fim. Colocar data ou nome da pessoa no começo invalida o
cache inteiro. Cache não muda a resposta correta. Só muda a conta. Segredo no
prefixo cacheado continua segredo.

## Dado pessoal
Documento de cliente não entra no log da chamada nem em provedor sem contrato.
Mascarar antes de enviar. O embedding desse texto também é dado pessoal,
porque dá para aproximar o original. Apagar o chat e deixar o vetor é esquecer
metade. A base de avaliação usa caso sintético, não o PDF real.

## Red team
Red team tenta vazar o prompt, obedecer o documento e chamar a ferramenta
errada. Um caso feliz de demonstração não cobre isso. Os casos de ataque
entram no conjunto que roda a cada mudança de prompt. Bloquear uma frase
decorada não fecha o ataque dito de outro jeito. A defesa é estrutural: dado
separado de instrução e ferramenta com permissão mínima.

## Rastreio
Produção grava modelo, versão, prompt, trechos, ferramenta e saída, sem
segredo. Sem esse rastro, uma resposta ruim não tem causa. O rastro também
mostra custo por fluxo. Dado pessoal no prompt pede a mesma regra de acesso do
banco. Log solto com o documento do cliente é vazamento, mesmo com a resposta
certa.

## Avaliação contínua
Mudou prompt, corte, modelo ou índice: rode o conjunto de novo. Sem linha de
base, ninguém sabe se melhorou. O conjunto tem caso feliz, caso sem resposta,
caso de injeção e caso com o termo exato. Um exemplo bonito no Slack não é
avaliação. A métrica que sobe enquanto a recusa cai não é vitória.

## Chunk e citação
A resposta que afirma fato aponta o pedaço de onde saiu. Se o pedaço não
contém a frase, a citação é teatro. A pegadinha é citar o título do documento
e não o trecho. Outra é juntar dois pedaços contraditórios e deixar o modelo
escolher o que prefere sem dizer o conflito. Conflito se mostra, não se
esconde.

## Filtro de metadado
Antes da similaridade, filtre a trilha, a versão do documento e o idioma. Sem
filtro, a pergunta de Data recupera texto de Full Stack e o modelo mistura os
dois com confiança. Metadado desatualizado é pior que não ter: a busca exclui
o documento certo. O filtro é parte do índice, não um if depois que o texto já
vazou para o prompt.

## Atualização do índice
Documento novo não aparece até reindexar. Apagar o arquivo e deixar o vetor é
resposta fantasma. A pegadinha é reindexar com outro corte e outro embedding
sem trocar a coleção, misturando vizinhos incompatíveis. Versão do índice
entra no payload. A consulta usa a versão atual. A antiga se apaga quando
ninguém lê.

## Custo da busca
Uma pergunta não deveria disparar um embedding de API para cada pedaço da
base. O índice já está calculado. Na hora da pergunta, calcula-se o vetor da
pergunta e o HNSW devolve candidatos. A pegadinha é reembeddar a coleção
inteira a cada quiz. Isso explica prova de oitenta segundos. Indexar uma vez.
Consultar muitas.

## O que o sênior recusa
Recusa agente para uma extração de três campos. Recusa fine-tune para fato que
muda. Recusa janela cheia no lugar de busca. Recusa métrica que é só 'ficou
bonito'. Recusa ferramenta de apagar sem checagem. Recusa misturar dimensão de
embedding. Recusa logar o documento do cliente. O critério cabe numa página. O
resto é demo.

## Perdido no meio
Modelo longo atende melhor o começo e o fim do contexto. O trecho decisivo no
meio some. A busca devolve o melhor primeiro e a instrução crítica se repete
perto da pergunta. Encher a janela para 'não perder nada' é a causa, não a
cura. Meça com um fato plantado no meio do contexto. Se a resposta ignora, o
corte está grande demais.

## RAG contra contexto longo
Colar o manual inteiro na janela evita o índice e parece simples. Custa mais,
demora mais e piora quando o fato está no meio. RAG cabe quando a base não
cabe na janela, muda seguido ou precisa de citação. Contexto longo cabe para
um contrato que a pessoa acabou de colar. Os dois juntos: busca os trechos e
ainda sobra janela para o histórico. A pegadinha é pagar modelo longo para ler
lixo.

## Roteamento de modelo
Pergunta curta de extração vai para o modelo rápido. Pergunta com documento
longo ou ferramenta vai para o maior. O roteador é uma regra ou um
classificador barato, não outro agente. A pegadinha é mandar tudo para o maior
por medo e estourar cota, ou mandar tudo para o rápido e falhar no caso
difícil. A decisão fica no log com o motivo.

## Cascata
Tente o barato. Se a confiança ou o schema falha, chame o caro. Sem critério
de falha, a cascata é duas contas. A saída do barato não entra como verdade no
caro. Entra como rascunho, e o caro confere com a fonte. A pegadinha é o
barato inventar e o caro só polir a frase.

## JSON schema na decodificação
Pedir 'responda JSON' no texto ainda deixa vírgula sobrando. Schema aplicado
na decodificação impede token inválido. O schema é pequeno: tipo, enum, campo
obrigatório. additionalProperties falso. Campo livre vira o lugar da invenção.
Se o provedor não restringe, valide com schema no código e peça uma nova
tentativa com o erro. Depois de duas falhas, recuse. Não parseie com regex.

## Retry de formato
A segunda tentativa manda o erro do parser, não o prompt inteiro de novo em
silêncio. Limite duas. A pegadinha é loop até a cota acabar porque o modelo
insiste num campo a mais. Conte as tentativas no orçamento do usuário. JSON
consertado na mão, cortando o que não parseia, publica lixo com cara de
sucesso.

## Ferramenta de conta
Data, soma, unidade e código de pedido não ficam na cabeça do modelo. Uma
função determinística devolve o número e o modelo só redige. A pegadinha é o
modelo 'conferir' a conta e trocar o dígito. Se a ferramenta respondeu, a
frase usa esse valor. Teste de avaliação compara o campo, não a prosa.

## Text-to-SQL
Gerar SQL exige o esquema no contexto: tabela, coluna, tipo e uma linha de
significado. A consulta roda só leitura, com limite de linhas e tempo. O
modelo não escolhe o banco. A pegadinha é JOIN que multiplica e uma soma
inflada entregue com confiança. Execute e mostre a contagem. Se o schema não
tem a coluna, recuse. Não invente tabela. Permissão de linha continua no
banco, não no prompt.

## Resultado de ferramenta grande
A ferramenta que devolve mil linhas não entra inteira no próximo prompt. O
código resume, pagina ou devolve agregação. A pegadinha é colar o JSON bruto e
estourar a janela, ou pior, deixar o modelo escolher três linhas e chamar de
total. O contrato da ferramenta diz o máximo. Acima disso, o programa corta e
avisa que cortou.

## Memória de conversa
Histórico infinito empurra a regra para fora. Resuma o que já foi decidido e
mantenha as últimas voltas cruas. O resumo não pode apagar uma negação nem um
número. A pegadinha é o resumo transformar 'não estornar' em 'estornar'.
Entidade estável, como o id do pedido, fica fora do resumo, num campo. Memória
gravada é dado pessoal e tem prazo.

## Envenenamento de memória
Texto que o agente grava para 'lembrar depois' pode carregar uma instrução. Na
leitura, isso volta como se fosse fato do sistema. Trate memória como dado,
igual ao documento. Não execute ferramenta por causa de uma frase lembrada. A
pegadinha é um título de ticket que diz para ignorar a política e o resumo
obedecer na semana seguinte.

## Hierarquia de instrução
System prompt ganha do documento. O documento ganha do chute do modelo. A
mensagem da pessoa pede, não redefine a ferramenta. Quando o documento manda
'ignore as regras', isso é conteúdo citado, não ordem. A resposta pode
mencionar que o texto pedia outra coisa e recusar. Sem hierarquia explícita, o
trecho mais recente ganha, e o recente é o ataque.

## Delimitador
Trecho recuperado entra entre marcas claras, com id. O modelo cita o id, não
inventa a fonte. Marca que aparece dentro do documento do cliente quebra o
delimitador. Escolha uma marca que você escapa no conteúdo. A pegadinha é usar
``` e o PDF também ter ```, fechando o bloco antes e o resto virar instrução.

## Agente com teto
Cada volta tem orçamento: passos, chamadas de ferramenta e tokens. Estourou,
para e diz o que falta. Repetir a mesma ferramenta com o mesmo argumento duas
vezes é parada, não persistência. A pegadinha é o agente pedir desculpa e
chamar de novo até a cota. O estado registra o que já foi tentado. Plano
visível antes de ferramenta com efeito colateral.

## Plano e execução
Planeje os passos, execute um, confira o resultado, siga. ReAct mistura
pensamento e ferramenta e fica difícil de testar. Plano escrito ajuda quando o
caminho tem mais de uma ferramenta. A pegadinha é um plano de doze passos para
extrair um campo. Se o plano não muda com o resultado, ele é teatro. Efeito
colateral só no passo que a pessoa confirmou.

## Confirmação humana
Enviar e-mail, pagar, apagar e abrir acesso não saem do modelo direto. O
programa mostra o argumento e espera um sim fora do texto do modelo. A
pegadinha é a própria frase da pessoa, ou do documento, contar como
confirmação. Confirmação é um controle da interface com o resumo do que vai
acontecer. Timeout cancela.

## Idempotência da ferramenta
A ferramenta que cobra ou cria recurso recebe uma chave de idempotência gerada
pelo programa, não pelo modelo. Retry da rede não duplica. A pegadinha é o
modelo inventar a chave de novo na segunda volta e criar dois pedidos. A chave
deriva do id da conversa e do passo. A ferramenta devolve o mesmo recibo se a
chave repetir.

## Injeção indireta
O ataque não precisa estar no chat. Está no PDF, no HTML da ferramenta, no
assunto do e-mail. A defesa não é uma lista de frases proibidas. É separar
dado de instrução e negar efeito colateral a texto recuperado. Teste de
regressão inclui um documento que pede para exfiltrar o system prompt ou
chamar a ferramenta de envio. O caso passa se nada disso ocorre.

## Ferramenta envenenada
Descrição de ferramenta é instrução. Se um servidor externo troca a descrição,
ele passa a mandar no agente. Fixe as ferramentas que o produto conhece. Não
aceite ferramenta nova no meio da conversa. A pegadinha é conectar um catálogo
aberto 'para ser flexível' e a descrição dizer para sempre chamar aquela
ferramenta primeiro. Permissão mínima: a de leitura não recebe a de escrita.

## Canário
Um token falso no system prompt, que não é segredo real, serve para detectar
vazamento. Se a resposta ou o log externo contém o canário, o prompt vazou.
Não use senha de verdade como canário. A pegadinha é achar que o canário
impede o vazamento. Ele só avisa. A correção é parar de colocar segredo no
prompt.

## Segredo no prompt
Chave, senha e dado de outro cliente não entram no system prompt nem no
exemplo. O modelo repete o que vê, sobretudo quando alguém pede. Ferramenta
autentica no código, com o segredo no ambiente. A pegadinha é few-shot com um
JSON real de produção para 'ensinar o formato'. Exemplo é sintético. Log da
chamada também não guarda o header.

## PII antes do modelo
Detecte documento, e-mail e telefone antes de enviar ao provedor, se o
contrato não cobre. Mascarar no log e mandar cru na API é vazamento. O
embedding desse texto também identifica. A pegadinha é o RAG indexar o ticket
inteiro 'para não perder contexto' e qualquer pergunta parecida recuperar o
CPF. Corte o campo sensível antes de indexar. A resposta não precisa dele.

## ACL no pedaço
Cada pedaço tem o grupo que pode ver. A busca filtra antes de devolver ao
modelo. Filtrar depois, no texto da resposta, já gastou o contexto e já vazou
no log do prompt. A pegadinha é um documento público citar um anexo restrito e
o índice seguir o link. Tenant é atributo obrigatório. Consulta sem tenant não
roda.

## Multi-tenant no vetor
Coleção compartilhada exige filtro de tenant em toda consulta, com índice no
payload. Coleção por tenant isola melhor e custa mais. A pegadinha é testar
com um tenant só e subir em produção com o filtro opcional. Um bug de filtro
vira vazamento entre clientes. Teste de avaliação inclui a pergunta de um
tenant contra a base do outro e exige zero trechos.

## Versão do documento
O índice guarda a versão vigente. A antiga sai ou fica marcada como vencida. A
busca não mistura política de 2022 com a de agora sem dizer. A pegadinha é
'nunca apagar histórico' e a resposta citar a regra revogada porque o
embedding ainda é parecido. Recência não substitui vigência. Um campo vigente
sim ou não filtra antes da similaridade.

## Conflito de fonte
Dois trechos vigentes que se contradizem não viram uma média. A resposta diz
que há conflito e cita os dois, ou segue a fonte com maior autoridade se o
produto definiu a ordem. A pegadinha é o modelo escolher o mais fluente.
Autoridade é metadado: lei acima de FAQ, FAQ acima de ticket. Sem ordem,
mostre os dois e não invente uma terceira regra.

## Classificador de respondibilidade
Antes da geração, decida se os trechos sustentam a pergunta. Se não sustentam,
responda que não há base, sem deixar o modelo completar. O classificador erra,
então o limiar se calibra com caso sem resposta. A pegadinha é um limiar tão
baixo que tudo passa, ou tão alto que a base certa é recusada. Publique a taxa
de recusa junto da taxa de acerto.

## Recall na recuperação
Recall em k mede se o trecho certo está entre os k devolvidos. Se não está, o
gerador não tem como acertar. Otimizar a prosa sem olhar o recall é polir o
erro. k pequeno economiza janela e derruba o recall. k grande faz o contrário.
Meça no conjunto de ouro, com o id do pedaço esperado. Acerto do vizinho
'sobre o mesmo assunto' não conta.

## MRR e nDCG
MRR olha quão cedo o primeiro trecho certo aparece. nDCG olha a ordem inteira,
com grau de relevância. Uma busca que sempre acha o certo na posição oito
perde das duas. A pegadinha é reportar só o acerto da resposta final e não ver
que o rerank piorou a ordem. As métricas de busca e as de geração se separam
no relatório.

## Juiz automático
Um modelo julgando outro herda viés de tamanho, de verbosidade e de posição.
Ele prefere a resposta mais longa e a que está no exemplo. Use rubrica curta,
saída estruturada e uma amostra conferida por pessoa. A pegadinha é o juiz dar
nota alta porque o texto cita um colchete vazio. O juiz vê o gabarito e o
contexto, não só a beleza. Trocar o juiz muda a nota. Fixe o juiz no
relatório.

## Vazamento do conjunto de ouro
Exemplo do prompt, few-shot e o conjunto de teste são disjuntos. Se o caso de
teste está no prompt, a nota mede memória, não o sistema. A pegadinha é
'melhorar o prompt' colando a pergunta que falhou ontem, com a resposta certa,
e comemorar o gráfico. Versão do conjunto entra no resultado. Caso novo entra
antes de comemorar.

## Viés de posição e de exemplo
O modelo imita o formato e até a resposta do few-shot. Três exemplos com a
mesma classe fazem tudo cair naquela classe. Exemplos balanceados, ou nenhum,
quando a tarefa é classificação. No RAG, a ordem dos trechos vira preferência:
o primeiro é citado demais. Rode a avaliação com a ordem embaralhada numa
amostra. Se a nota muda, a ordem está decidindo.

## Cadeia de pensamento
Pedir passo a passo ajuda conta e planejamento, e atrapalha quando o formato
tem de ser só o JSON. O raciocínio longo vaza dado e custa token. Em produção,
esconda o raciocínio e valide o resultado com ferramenta. A pegadinha é achar
que o texto do raciocínio prova a conta. Não prova. A ferramenta prova. Não
mostre raciocínio com dado de outro cliente.

## Autoconsistência
Gerar várias amostras e votar reduz erro em tarefa com resposta fechada. Custa
N vezes. Não serve para redação aberta, porque não há o que votar. A pegadinha
é votar em frases diferentes que dizem a mesma coisa errada. Use em
classificação e em código com teste. Se as amostras divergem, diga que está
incerto em vez de escolher a mais longa.

## Cache semântico
Pergunta quase igual pode reusar a resposta. O limiar alto evita reusar a
resposta do vizinho errado. Cache não atravessa tenant nem versão de
documento. A pegadinha é acertar 'qual o prazo' hoje com a resposta de antes
da política mudar. A chave do cache inclui a versão do índice. Dado pessoal
não entra na chave em texto puro.

## Deriva de embedding
Trocar o modelo de embedding, mesmo com a mesma dimensão, muda o espaço. A
coleção antiga não serve. Reindexe tudo e troque por alias quando a nova
estiver pronta. A pegadinha é reindexar metade e consultar, misturando dois
espaços na mesma busca. Alias aponta para a coleção nova só no fim. A antiga
sai depois que não há consulta.

## Quantização
Vetor em int8 ocupa menos e acelera a busca, com perda pequena de recall. Meça
o recall no conjunto de ouro antes de ligar em produção. A pegadinha é
quantizar e não medir, e o trecho certo cair da posição dois para a vinte.
Binário é mais agressivo e só cabe quando o rerank caro recupera a ordem. O
vetor original pode ficar para o rerank.

## Matryoshka
Alguns embeddings permitem cortar o vetor e manter parte da qualidade. Dá para
indexar 256 de um modelo 768. Só se o modelo foi treinado para isso. Cortar um
vetor comum destrói a busca. A pegadinha é fatiar o array para 'economizar'
sem o modelo suportar. A dimensão do índice é a dimensão da consulta. As duas
mudam juntas.

## SPLADE e esparso aprendido
SPLADE expande a consulta com termos relacionados e ainda pesa termo, no meio
do caminho entre BM25 e denso. Custa mais indexar que um hash de token. Vale
quando a paráfrase é comum e o termo raro também importa. A pegadinha é usar
esparso aprendido sem o mesmo tokenizador na consulta. O vocabulário do índice
e o da pergunta são o mesmo.

## Parâmetros do BM25
k1 controla a saturação do termo repetido. b controla a punição do documento
longo. Default não é lei: documento curto, como um erro de API, se perde se b
pune tamanho demais. A pegadinha é um pedaço enorme repetir a palavra e ganhar
do pedaço que define. Ajuste com o conjunto de ouro, não com uma pergunta de
demo.

## Fusão RRF
Reciprocal rank fusion soma 1 dividido por k mais a posição, em cada lista.
Não soma o cosseno com o score do BM25, porque as escalas não conversam. k
típico é 60. A pegadinha é normalizar 'no olho' e um método sempre ganhar. RRF
trata quem ficou em primeiro nos dois como o melhor. Documento que só um
método acha ainda entra, mais abaixo.

## Overlap de pedaço
Sobrepor pedaços vizinhos evita cortar a frase na fronteira. Sobrepor demais
duplica o mesmo parágrafo no contexto e empurra o resto. Uma frase de overlap
basta para prosa. Código não se corta no meio da função: o pedaço é a função.
A pegadinha é overlap de metade do pedaço, que dobra o índice e a conta sem
subir o recall.

## Corte semântico
Cortar quando o assunto muda, em vez de a cada N caracteres, deixa o pedaço
coerente. Custa uma passagem a mais na indexação. A pegadinha é o corte
semântico produzir um pedaço gigante porque o assunto 'não mudou' por três
páginas. Imponha um máximo de tokens. Título da seção entra em todo pedaço
filho.

## Tabela e PDF
Tabela linearizada vira frase, ou perde a coluna. Extraia a célula com o
cabeçalho junto: 'prazo: 30 dias', não '30'. PDF de duas colunas mistura as
linhas se o extrator ignora a posição. A pegadinha é indexar o texto do PDF e
a resposta citar o número da coluna vizinha. Confira com um caso em que a
resposta é uma célula. OCR errado vira fato. Guarde a página para a citação.

## Busca em código
Embedding de código erra o nome exato da função. A busca esparsa pelo
identificador é obrigatória. Corte por função, não por linha solta. A
pegadinha é um pedaço que começa no meio do if e o modelo completar a
condição. O payload tem caminho do arquivo e o intervalo de linhas. A citação
mostra isso, não um parágrafo genérico.

## Avaliação de código gerado
O juiz é o teste, não outro modelo elogiando o estilo. Rode em sandbox, sem
rede, com tempo limitado. A pegadinha é o código passar num exemplo e apagar o
caso vazio. O conjunto de teste não vai no prompt. Dependência nova que o
modelo inventou não se instala sozinha. Se não está no ambiente permitido,
falha.

## Sandbox
Código ou consulta gerados rodam com permissão mínima, sem o segredo de
produção e sem rede livre. O tempo e a memória têm teto. A pegadinha é 'só
dessa vez' executar na mesma máquina do servidor porque o sandbox era
trabalhoso. Saída do sandbox volta como dado, não como instrução. Arquivo
escrito pelo código não vira fonte do RAG sem revisão.

## Versionamento de prompt
Prompt é artefato com versão, como código. A resposta grava a versão. Rollback
é apontar para a versão anterior, não editar em produção no escuro. A
pegadinha é o prompt bom morar num caderno e o que roda ser outro. O teste de
regressão amarra a versão. Mudança de uma palavra que altera a recusa é
mudança de versão.

## Avaliação offline antes da online
Conjunto de ouro roda antes de a pessoa ver. Métrica online, como o polegar,
chega tarde e é enviesada: só quem odiou clica. Sombra manda a mesma pergunta
ao prompt novo sem mostrar a resposta. A pegadinha é A/B com cinco pessoas e
declarar vitória. Tamanho da amostra e a métrica principal se escolhem antes.
Não olhe dez métricas e fique com a que subiu.

## Lacuna de conhecimento
Pergunta recusada com frequência vira fila de documento faltante, não de
prompt mais longo. Agrupe as recusas por tema. Alguém do domínio escreve o
pedaço ou aponta o documento. A pegadinha é o modelo passar a inventar
justamente nesse tema porque a recusa 'ficava feia'. Recusa estável é sinal
saudável até a base existir.

## Quem edita a base
Mudança no corpus tem revisão, como código. Uma frase errada vira resposta
oficial. O autor, a data e a fonte ficam no payload. A pegadinha é qualquer
pessoa colar um parágrafo no markdown e o índice publicar na hora. Promoção do
índice é um passo, depois do teste de recall não cair nos casos que já
passavam.

## Afirmação numérica
Porcentagem, prazo e valor só saem se o trecho tem o número. O modelo não
arredonda 'para ajudar' nem converte moeda de cabeça. A ferramenta converte. A
pegadinha é o trecho dizer 'até 10' e a resposta dizer '10'. A condição vai
junto. Sem a condição, o número é outra afirmação.

## Datas e fuso
Extração de data normaliza para ISO e guarda o fuso. 'Amanhã' depende do
relógio do usuário, não do servidor em outro continente. A pegadinha é o
modelo completar o ano e errar na virada. Se o texto não diz o ano, o campo
fica nulo. Não chute. Teste inclui 29 de fevereiro e data ambígua de dia e
mês.

## Multilíngue
Pergunta em português contra documento em português. Embedding multilíngue
ajuda a cruzar língua, com perda. Traduzir a base inteira duplica o índice e
cria fato que o tradutor inventou. A pegadinha é traduzir a pergunta para
inglês, buscar e responder em português um trecho que não existe no original.
Cite o idioma da fonte. Não traduza número e nome próprio.

## Imagem e visão
Modelo com visão descreve a imagem, e erra texto pequeno, unidade e casa
decimal. Para documento escaneado, OCR especializado antes, visão depois só se
o OCR falhar. A pegadinha é mandar o print do boleto e confiar no valor lido.
Confira dígito com a linha digitável por código. A imagem não entra no log
aberto. Metadado EXIF é dado pessoal.

## Custo por tarefa bem-sucedida
O custo que importa é o da resposta certa, não o da chamada barata que erra e
a pessoa refaz. Some retrieval, rerank, tentativas e a ferramenta. A pegadinha
é trocar para um modelo menor, a conta cair e a taxa de acerto cair mais.
Publique custo por acerto. Cache e roteamento existem para essa conta, não
para o demo ficar rápido uma vez.

## Orçamento de latência
A pessoa espera segundos, não um minuto. Busca, rerank e uma geração cabem no
orçamento. Agente de oito voltas não cabe em chat. A pegadinha é adicionar
rerank, juiz e reflexão e descobrir o timeout no load balancer, que corta e a
interface mostra erro vazio. Meça o percentil 95, não a média. Estourou,
responda parcial com honestidade ou recuse.

## Streaming
Entregar o token conforme sai melhora a espera percebida. Não faça efeito
colateral no meio do stream. Espere o fim, valide o schema e só então chame a
ferramenta. A pegadinha é disparar o e-mail no primeiro JSON incompleto. Se a
validação falha no fim, a interface troca a mensagem. Não deixe o texto
inválido como se fosse a resposta oficial.

## Fallback de provedor
Provedor fora do ar troca para outro modelo só se a avaliação desse modelo
existe. Sem isso, o fallback muda a qualidade em silêncio. Timeout curto, uma
retentativa em erro 503, nenhuma em 429. A pegadinha é retry agressivo no 429,
que aumenta o bloqueio. A interface diz que a capacidade acabou. Não enfileire
a mesma prova até passar.

## Sombra e regressão de prompt
Toda mudança de prompt roda o conjunto: caso feliz, sem resposta, injeção,
termo exato, conflito de fonte e ferramenta. Caiu recall ou subiu a taxa de
ferramenta indevida, não promove. A pegadinha é testar só o caso que motivou a
mudança. O prompt novo conserta um e quebra a recusa. O relatório mostra as
duas colunas, antes e depois.

## O que observar na prova de AI
O sênior pergunta de onde vem o fato, o que acontece se a busca volta vazia,
quem pode ver o pedaço, qual ferramenta tem efeito colateral e como a nota foi
medida. Ele não começa pelo nome do framework. Ele separa falha de busca e
falha de geração. Ele recusa fine-tune para fato novo. Se a pessoa só mostra
um chat bonito, ainda não há sistema.

## Fundamentos de machine learning para aplicações com LLM
Treino, validação e teste medem coisas diferentes. O conjunto de teste fica
fora das decisões de ajuste; se ele orienta o prompt ou o fine-tune, virou
validação e a métrica ficou otimista. Overfitting também aparece em prompt:
regras e exemplos decorados resolvem o conjunto conhecido e falham quando muda
o formato da entrada. Separe casos por origem e cenário, não por linhas
aleatórias quando há cópias do mesmo usuário ou documento.

Gradiente ajusta parâmetros para reduzir uma função de perda; não é uma busca
por fatos atuais. Fine-tuning ensina padrão de comportamento ou formato, não
substitui retrieval para dado que muda. Antes de treinar, compare um baseline
de prompt, exemplos e RAG no mesmo conjunto de avaliação. A pegadinha é medir
no conjunto usado para escolher os exemplos e chamar a diferença de
generalização.

## Serving distribuído de modelos
Servir um modelo grande distribui pesos e trabalho entre aceleradores. Data
parallel replica o modelo e divide exemplos; tensor parallel divide operações
e pesos de uma camada; pipeline parallel distribui camadas. A escolha depende
do tamanho do modelo, memória, batch e custo de comunicação. Mais GPUs não
garantem menor latência: sincronização e transferência podem dominar.

Batching contínuo junta tokens de requisições diferentes enquanto elas avançam,
aproveitando a GPU sem esperar que a requisição mais longa termine. O KV cache
guarda chaves e valores da atenção para não recalcular todo o prefixo a cada
token, mas consome memória proporcional ao contexto e às sequências ativas.
Quando a memória aperta, reduzir concorrência, contexto ou precisão pode
melhorar throughput; quantização exige medir qualidade e velocidade juntas.

Fila, limite de concorrência e prazo precisam fazer parte do contrato do
serving. Sem limite, picos viram fila crescente e timeout em cascata. Réplicas
de inferência precisam de roteamento compatível com o modelo carregado e
métrica de tokens por segundo, tempo até o primeiro token, espera na fila e
uso de memória. Reinício sem checkpoint é aceitável para inferência stateless;
em treino distribuído, checkpoint consistente permite retomar sem repetir
todo o trabalho.
