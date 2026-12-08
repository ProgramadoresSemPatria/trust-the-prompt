# Full Stack

## O que o sênior de full stack entrega
Full stack sênior não é quem mexe um pouco em tudo. É quem fecha um fluxo de
produto de ponta a ponta: a pessoa age na tela, o contrato da API segura a
regra, o banco grava de forma que dá para repetir, e o erro volta dizendo o
que fazer. O sênior escolhe o corte do sistema, o que fica síncrono, o que vai
para fila, e o que não entra nesta entrega. Ele escreve o critério de pronto
antes do framework. Ele olha log, query e teste de contrato, não só a tela
verde. Ele recusa abstração que o time não consegue explicar numa frase.

## Tipos de full stack
Há o de produto, que entrega funcionalidade num time pequeno e dono do fluxo.
Há o de plataforma, que cuida de autenticação, design system, observabilidade
e o caminho de deploy. Há o de borda, mais fundo em interface, acessibilidade
e cache. Há o de núcleo, mais fundo em transação, modelo e integração. Os
quatro compartilham o contrato. Muda a profundidade. Tratar todo mundo como
generalista raso faz a regra de negócio morar no componente e a tela ignorar o
409.

## Monólito modular
Monólito modular é um processo só, com módulos que não se importam por dentro.
Cada módulo tem dono, esquema e API interna. Serve enquanto o time cabe num
repositório e o deploy único não dói. A pegadinha é chamar de módulo o que é
uma pasta compartilhando tabela e transação com todo mundo. Quando um módulo
só existe se o outro estiver na mesma memória, não é módulo. Extrair serviço
antes de ter fronteira clara só muda o bug de lugar e acrescenta rede.

## Microsserviço
Microsserviço separa deploy, dado e falha. Cabe quando times distintos
precisam soltar em ritmos diferentes e o domínio já tem fronteira. Não cabe
para encolher um monólito confuso. Cada serviço tem seu banco. Join pela rede
vira acoplamento pior que o join SQL. A pegadinha é transação distribuída
escondida: o pedido grava num serviço e o estoque noutro, e no meio a rede
cai. Sem idempotência e sem compensação, o retry duplica cobrança.
Observabilidade deixa de ser opcional no dia em que são cinco repositórios.

## Hexagonal e portas
Arquitetura hexagonal coloca a regra no centro e o mundo fora atrás de porta:
repositório, relógio, fila, HTTP. O teste da regra não sobe banco nem
navegador. O adaptador HTTP só traduz status e JSON. A pegadinha é injetar o
framework no domínio: anotação de ORM na entidade, request na regra. Aí o
teste vira integração e a troca de banco reescreve o negócio. Porta pequena,
com método que a regra entende, vale mais do que interface genérica de doze
métodos.

## BFF
Backend for frontend é uma API desenhada para uma tela, não para todos os
clientes do mundo. Ela agrega, corta campo e fala o idioma da página. Cabe
quando mobile e web precisam de formatos diferentes. Não cabe como lugar de
regra que o serviço de baixo também precisa. A pegadinha é duplicar a
autorização só no BFF e deixar o serviço de baixo aberto. O BFF pode compor.
Quem decide se o pedido existe é o serviço dono do pedido.

## CQRS leve
CQRS separa o modelo de escrita do modelo de leitura. A escrita guarda o
comando válido. A leitura guarda a tela pronta, às vezes desnormalizada. Cabe
quando a lista é pesada e a regra de gravar é outra. A pegadinha é usar dois
modelos para um CRUD que cabe numa tabela. A leitura atrasa. A tela que lê o
próprio write e exige o número na hora precisa saber que a projeção pode estar
um segundo atrás, ou ler da escrita nesse caso.

## Eventos
Evento diz um fato que já aconteceu: pedido criado, pagamento confirmado. Não
é um pedido para outro time fazer algo. O produtor não conhece os
consumidores. A pegadinha é usar evento como chamada síncrona disfarçada e
esperar resposta. Outra é publicar o evento e gravar o banco em passos
separados. Outbox grava os dois na mesma transação. Consumidor sem
idempotência conta o fato duas vezes quando a fila reentrega.

## Saga
Saga quebra uma transação que não cabe num banco só em passos com compensação.
Reservou estoque, cobrou, falhou o nota: cancela a cobrança e devolve o
estoque. Cada passo é idempotente. A compensação também. A pegadinha é
compensar com uma regra diferente da reserva e deixar saldo negativo.
Orquestrador central é mais fácil de ler. Coreografia por eventos espalha o
fluxo e dificulta responder em que passo parou. Sem estado da saga, ninguém
sabe.

## Contrato da API
Contrato é caminho, método, campos, obrigatoriedade e códigos de erro. Campo
novo opcional é compatível. Renomear, mudar tipo ou alterar o sentido de um
código quebra quem já está no ar. Versão entra quando a mudança é
incompatível, com prazo para a antiga. OpenAPI, protobuf ou tRPC geram
cliente. Documento que ninguém gera envelhece na semana seguinte. O teste de
contrato manda pedido inválido e exige 400, não só o caso feliz.

## HTTP de verdade
GET lê e pode ser cacheado. Não grava. POST cria e não é idempotente sem
chave. PUT substitui o recurso inteiro. PATCH manda a parte e exige cuidado
com campo ausente versus campo nulo. DELETE remove. 200 traz corpo. 201 cria.
204 acaba sem corpo. 400 é sintaxe. 401 é sem identidade. 403 é sem permissão.
404 é ausente, e às vezes se usa no lugar de 403 para não revelar que o
recurso existe. 409 é conflito de versão ou chave. 422 é regra de campo. 429 é
taxa. 500 não leva stack para o navegador.

## REST, GraphQL e RPC
REST modela recurso e usa o cache de GET. GraphQL entrega um grafo sob medida
e cobra autorização por campo, complexidade de query e N+1, resolvido com
dataloader. tRPC e RPC encaixam quando tela e servidor são o mesmo time e o
tipo é compartilhado. Nenhum dos três valida sozinho. A pegadinha do GraphQL é
resolver autorização só na porta e deixar um campo aninhado vazar. A pegadinha
do REST é devolver o banco inteiro em todo GET.

## Next.js e React
Next.js com App Router mistura componente de servidor e de cliente. Dado
secreto e acesso a banco ficam no servidor. O componente com estado e evento
roda no cliente e não pode importar segredo. A pegadinha é cache de fetch
autenticado sem variar pela pessoa, e hidratação com data ou aleatório
diferente do HTML. React Query ou SWR no cliente precisam de chave que inclua
usuário e filtro. Invalidar a lista e esquecer o detalhe deixa as telas
discordando.

## Vue, Angular e Svelte
Vue com Nuxt cobre o mesmo corte de servidor e tela, com composables no lugar
dos hooks. Angular continua forte em base grande, com injeção e formulário
reativo explícitos. Svelte e SvelteKit reduzem indireção. A regra não muda com
o framework: a tela só confirma depois da resposta, o erro de campo não é o
erro de rede, e o framework não valida o JSON que chegou de outro cliente.
Trocar de framework não conserta contrato ausente.

## Node, Nest e Fastify
Node serve quando o time quer um idioma nas duas pontas. Fastify é servidor
rápido com schema. Nest organiza módulo, guarda e pipe, e esconde o HTTP se o
time parar de olhar o status. A pegadinha é regra de negócio no controller e
await de serviço externo dentro de transação. Outra é misturar callback antigo
com promise e perder o erro. Tipar com TypeScript não valida o corpo em
runtime. O schema da rota valida.

## Python, FastAPI e Django
FastAPI deixa o contrato no tipo e no Pydantic, bom para API nova. Django
continua melhor quando o produto é servidor, admin e ORM juntos. A pegadinha
do FastAPI é depender do tipo do editor e não do modelo que roda. A do Django
é lógica no signal que dispara em todo save e quebra um comando de gestão.
Transação atômica curta. Chamada HTTP dentro do atomic segura conexão do pool.

## Java, Spring, C# e Go
Spring e ASP.NET cabem em domínio grande, transação e time que já vive neles.
Go cabe em API pequena, estável e com pouca mágica. A escolha é quem vai
manter daqui a dois anos. A pegadinha do ecossistema grande é anotação que
abre transação num método que chama a rede. A do Go é copiar handler sem prazo
de contexto e deixar a request pendurada. Os três precisam do mesmo código de
erro e da mesma idempotência.

## PostgreSQL
PostgreSQL é o padrão quando há relação, restrição e transação. Chave de
negócio impede duplicata que o id interno esconde. Índice existe para o filtro
real. EXPLAIN mostra seq scan. Índice em toda coluna deixa o insert lento.
Transação curta. Isolamento read committed permite fantasma que o unique
constraint é quem segura. Lock de linha para saldo. Não use lock de tabela
para um pedido. JSONB cabe em atributo flexível, não em tudo, senão perde a
restrição.

## Pool, timeout e deadlock
Pool pequeno demais fila a request. Pool grande demais derruba o banco.
Timeout de statement evita query infinita. Timeout de conexão evita segurar o
cliente. Deadlock nasce de dois fluxos travando as mesmas linhas em ordem
diferente. A ordem de lock é convenção do time. Retry de deadlock é curto e
limitado. Retry cego de qualquer erro duplica POST. A pegadinha é aumentar o
pool achando que é capacidade, quando a query é que não tem índice.

## Redis
Redis guarda sessão, trava, limite de taxa e fila curta. Não é a fonte da
verdade do pedido. Cache aside: lê, se falta busca no banco e grava com TTL. A
pegadinha é cache sem a identidade na chave, vazando dado entre pessoas. Outra
é invalidar por tempo num dado que mudou agora. Trava distribuída precisa de
expiração, senão o processo que morreu segura a chave para sempre.
Persistência do Redis não substitui o banco do pedido.

## ORM e N+1
Prisma, SQLAlchemy, Hibernate e Entity Framework aceleram o CRUD e escondem o
N+1: a lista dos pais dispara uma query por filho. A correção é join ou busca
por lista de chaves. A pegadinha é confiar no log desligado em produção. Outra
é select de todas as colunas numa tabela larga. O ORM não decide transação. O
sênior olha o SQL. Query que o ORM não expressa bem se escreve em SQL, sem
vergonha.

## Migração expandir e contrair
Migração roda de novo sem estragar e acompanha o código que ainda está no ar
durante o deploy. Expandir adiciona coluna sem tirar a antiga. O código
escreve nos dois. Depois só lê a nova. Contrair apaga quando ninguém lê. A
pegadinha é renomear e apagar no mesmo release, com duas versões da API
juntas. Editar migração já aplicada mente o histórico. Banco de
desenvolvimento, teste e produção não compartilham esse histórico.

## Autenticação e sessão
Autenticação diz quem é. Autorização diz o que pode. Senha não volta e não
entra no log. Sessão em cookie HttpOnly e SameSite reduz roubo por script. JWT
exige checar emissor, audiência, expiração e algoritmo. Algoritmo none ou
chave pública usada como segredo é a falha clássica. Token no localStorage
vaza por XSS. Refresh gira e invalida o anterior. A pegadinha é checar o papel
só na tela e deixar a rota aberta para quem monta o pedido à mão.

## OAuth e OIDC
Authorization code com PKCE é o fluxo do navegador. O client secret não mora
no JavaScript. O redirect é lista fechada, não prefixo aberto. OIDC acrescenta
identidade em cima do OAuth, que por si só é autorização delegada. A pegadinha
é tratar access token opaco como se fosse seu JWT sem validar. Outra é guardar
o token de terceiro no banco sem prazo e sem como revogar. Escopo pede o
mínimo. Escopo amplo vira chave mestra.

## RBAC e ABAC
RBAC dá papel: admin, operador, leitor. Cabe quando a regra é estável. ABAC
olha atributo: dono do recurso, time, horário. Cabe quando a mesma ação muda
conforme o registro. A pegadinha é papel genérico de editor que edita o
recurso de outra pessoa. A checagem é no servidor, no id do recurso, não no
menu. Esconder o botão não é autorização. 403 e 404 precisam de política para
não revelar existência.

## Validação nos dois lados
A tela avisa cedo. A API recusa de novo, porque existe outro cliente. O erro
aponta o campo e a regra. Tipo, tamanho, formato e vínculo com registro
existente são checagens diferentes. Tipo do TypeScript não valida o JSON da
rede. A pegadinha é aceitar campo a mais e gravar papel de admin por
atribuição em massa. Lista branca dos campos que a pessoa pode mudar. Nulo e
ausente não são a mesma coisa no PATCH.

## Idempotência do pedido
Timeout faz a pessoa clicar de novo. Sem chave, nascem dois pedidos. A chave
identifica o envio, não o relógio. A segunda chamada devolve o resultado da
primeira e o mesmo código. A resposta fica guardada pelo prazo da chave. A
pegadinha é usar a chave só no cliente e o servidor ignorar. Outra é
considerar idempotente um POST que manda e-mail toda vez. O efeito externo
também entra na chave.

## Concorrência e ETag
Duas pessoas salvam o mesmo registro. A última escrita apaga a primeira. ETag
ou versão no recurso faz o segundo PATCH voltar 409. A tela recarrega e mostra
o conflito. Trava de linha serve para saldo dentro da transação curta. Não
serve enquanto a pessoa olha o formulário. A pegadinha é ler fora da transação
e gravar depois, achando que o unique resolve lógica que não é única.

## Paginação
Lista grande não volta inteira. Página com número é simples e mente quando
entram linhas no meio: pula ou repete. Cursor usa o último item estável, em
geral a chave ordenada, e aguenta inserção melhor. A pegadinha é cursor opaco
que vaza id interno sem necessidade, ou cursor que inclui coluna que muda e
faz a pessoa perder a página. Todo filtro da tela tem índice ou limite. Sem
limite, uma busca larga derruba API e navegador.

## Cache HTTP e CDN
Cache de GET precisa de prazo ou de validação. Dado de uma pessoa não vai para
cache compartilhado sem a identidade na chave e sem Vary. A pegadinha do CDN é
cachear resposta autenticada porque a URL é a mesma. Outra é esquecer de
invalidar quando o dado muda e mostrar número velho com cara de atual.
Cache-Control no-store para o que é privado. ETag ajuda o 304. Não cacheie
erro 500.

## Estado da tela
Estado local é rascunho. Estado do servidor é o que foi salvo. Atualizar a
tela antes da resposta confirma gravação que pode falhar. O fluxo seguro
espera, mostra o erro e só então fecha. A pegadinha do otimismo é não saber
desfazer quando vem 409. Lista, detalhe e formulário da mesma entidade leem a
mesma fonte. Senão a pessoa salva num lugar e vê o valor velho no outro.

## Erros na interface
Falha de rede pede tentar de novo. Validação pede corrigir o campo. Lista
vazia não é falha. Permissão negada não é bug. 429 pede espera, não um clique
furioso. Juntar tudo na mesma frase faz a pessoa reenviar o que o servidor já
recusou. Cada estado tem texto e próxima ação. A pegadinha é toast genérico
que some e o campo continua inválido sem foco.

## XSS e CSP
XSS é script do atacante na origem da aplicação. Conteúdo rico sem escape
guarda o ataque. Perigoso é innerHTML e markdown sem sanitizar. CSP diz de
onde script e imagem podem vir. unsafe-inline anula a política. Cookie
HttpOnly tira o token do alcance do script. A pegadinha é sanitizar na tela e
gravar o HTML cru, que outro cliente renderiza. A saída se escapa no momento
de mostrar.

## CSRF e CORS
CSRF engana o navegador autenticado a mandar um pedido que a pessoa não fez.
Cookie de sessão pede SameSite e, em ação, um token que o outro site não
consegue ler. CORS não é login e não impede CSRF. CORS libera a origem da
aplicação. Liberar qualquer origem com credencial entrega o endpoint a
qualquer site. A pegadinha é resolver CORS com asterisco e achar que fechou
segurança.

## Upload
Arquivo se valida pelo conteúdo, não pela extensão. Tamanho máximo fica na
API. Nome original não vira caminho. Antivírus e tipo MIME real importam para
o que será servido de volta. Presigned URL deixa o arquivo ir direto ao
armazenamento, e a API só guarda a chave depois de confirmar. A pegadinha é
URL assinada longa demais e pública. Outra é servir upload do mesmo domínio
sem nosniff e transformar arquivo em script.

## Webhook
Webhook é o outro sistema chamando você. Sem assinatura no corpo cru, qualquer
um manda um pagamento falso. A assinatura não se calcula depois de reparsear o
JSON, porque a ordem dos campos muda. O mesmo evento chega duas vezes. A chave
do evento torna o processamento idempotente. A pegadinha é responder 200 antes
de gravar e perder o evento se o processo cair. Responda depois da escrita, ou
grave um inbox na mesma transação.

## Fila e retentativa
Trabalho pesado sai da request. A resposta diz que aceitou, não que terminou.
BullMQ, Celery, Sidekiq ou a fila do banco executam depois. Retentativa sem
espera multiplica a carga que já caiu. Espera cresce. Dead-letter guarda o que
esgotou, com o erro. A pegadinha é retry de um POST que cobra de novo. A
tarefa é idempotente. Outra é fila sem limite, que atrasa a hora e ninguém vê.

## Outbox
Gravar o pedido e publicar na fila em chamadas separadas perde um dos dois.
Outbox grava o evento na mesma transação da regra. Um processo lê a tabela e
publica. Marcado como publicado, não manda de novo. A pegadinha é o publicador
mandar e cair antes de marcar: o consumidor precisa ser idempotente mesmo
assim. Outbox não é fila infinita de debug. Tem prazo e alerta de atraso.

## Dinheiro e fuso
Dinheiro não é float. Centavo em inteiro ou decimal evita o arredondamento
fantasma. A moeda viaja com o valor. Data de negócio sem fuso muda o dia
conforme o servidor. Instante em UTC. Tela no fuso da pessoa. A pegadinha é
comparar string de data local e ordenar errado. Meia-noite no fuso errado
fecha o relatório no dia anterior. Relatório e API usam o mesmo corte de dia.

## Multi-tenant
Tenant é a fronteira do cliente. A query sempre filtra pelo tenant da sessão,
não pelo que veio no corpo. Índice começa pelo tenant. A pegadinha é esquecer
o filtro num relatório e misturar dados. Outra é cache global. Teste
automatizado tenta ler o recurso de outro tenant e espera 404. Banco separado
isola melhor e custa mais. Linha com tenant id exige disciplina em todo
acesso, inclusive no job noturno.

## Auditoria
Auditoria registra quem mudou o quê, quando, e o valor anterior quando a regra
pede. Não registra senha nem token. Não substitui o log de request. A
pegadinha é trigger que grava tudo e explode a tabela, ou auditoria só na
tela. Job e API passam pelo mesmo caminho. Retenção tem prazo. Auditoria que
não dá para consultar não existe no incidente.

## Teste de unidade e contrato
Unidade cobre a regra com feliz, vazio, limite e inválido, sem rede. Contrato
chama a API com válido, inválido e não autorizado e quebra quando o JSON muda
de forma. A pegadinha é teste que sobe o banco para somar dois números, e
teste de tela que não vê o servidor aceitar campo a mais. Mock que devolve
sempre sucesso esconde o 409. O teste do erro é o que segura produção.

## Teste de ponta
Playwright ou Cypress cobrem poucos fluxos que a pessoa vê: entrar, criar, ver
o erro de campo. Não cobrem as cem regras. A pegadinha é suite de ponta
frágil, dependente de relógio e de dado compartilhado, que o time começa a
ignorar. Dado de teste se cria e se apaga. Seletores estáveis, não o texto que
o marketing muda. Falha de ponta não substitui o contrato da API.

## Observabilidade
Log, métrica e trace respondem perguntas diferentes. Log conta uma chamada,
com id, sem senha. Métrica conta taxa, latência e erro. Trace liga tela, API e
banco. OpenTelemetry é o caminho comum. A pegadinha é logar o corpo inteiro e
vazar dado, ou alertar CPU e não a pessoa que não consegue pagar. Alerta
acionável tem dono. Trace sem o id atravessando a fila perde o passo
assíncrono.

## Entrega e rollback
Build gera o artefato. A entrega sobe esse artefato, não um arquivo editado no
servidor. Migração compatível sobe antes do código que lê a coluna nova.
Rollback de código com migração que já apagou coluna não volta. Por isso
contrair é outro release. A pegadinha é variável de ambiente diferente do que
foi testado. O que está no ar tem identificador de commit. Feature flag separa
exposição de deploy.

## Saúde e prontidão
Health diz se o processo subiu. Readiness diz se pode receber tráfego: banco
alcançável, migração aplicada. O balanceador usa readiness. A pegadinha é
health que faz escrita, ou que falha quando uma dependência lenta pisca e
derruba todo mundo. Probe leve. Rota de saúde não vaza versão interna demais
nem exige autenticação que impede o balanceador.

## Doze fatores e configuração
Código igual em todo ambiente. Configuração muda. Segredo vem de ambiente ou
cofre, não do repositório. Processo é descartável. Log vai para a saída, não
para um arquivo esquecido no disco. A pegadinha é URL da API escrita no fonte
da tela, e apontar o front local para o banco de produção. Porta é
configuração. Caminho de arquivo local não existe quando são duas instâncias.

## Graceful shutdown
Ao desligar, o processo para de receber, termina a request em curso e fecha o
pool. A pegadinha é matar no meio da transação sem prazo, ou esperar para
sempre uma request presa. O prazo do shutdown é menor que o do orquestrador.
Fila para de pegar trabalho novo e devolve o que não acabou. Sem isso, deploy
vira erro 502 aleatório.

## Limite de taxa
Limite protege a API de um cliente ou de um bug. Token bucket deixa rajada
curta. A chave é a identidade, não só o IP, porque um escritório inteiro sai
pelo mesmo endereço. 429 diz quando tentar de novo. A pegadinha é limitar só
no gateway e deixar o job interno sem limite derrubar o banco. Outra é contar
erro de validação como se fosse abuso e travar a pessoa que está corrigindo o
formulário.

## Segredos
Senha, chave e string de conexão não entram no git, no bundle nem no log. Se
vazou, gira. Apagar o commit não apaga o clone. Cofre entrega o segredo ao
processo. A pegadinha é segredo em variável NEXT_PUBLIC, que vai para o
navegador. Outra é imprimir a configuração inteira no boot. Rotação tem dois
valores válidos por um tempo, senão o deploy quebra no meio da troca.

## WebSocket e SSE
WebSocket é canal dos dois lados, para presença e colaboração. SSE é servidor
mandando evento para a tela, mais simples atrás de proxy. Os dois precisam de
autenticação na abertura e de reconexão. A pegadinha é guardar estado só na
conexão e perder quando o processo cai. Outra é broadcast para todo mundo de
um evento de uma pessoa. O evento carrega o tenant. Proxy sem timeout longo
mata a conexão em silêncio.

## Formulário e acessibilidade
Campo tem rótulo, não só placeholder. Erro liga no campo e não depende só da
cor. Teclado chega no controle. Foco vai para o erro depois do envio. Botão
tem nome. A pegadinha é div clicável no lugar de botão, e desabilitar o botão
para sempre quando a rede falha. Acessibilidade é parte do fluxo. Leitor de
tela é um cliente da mesma API.

## Design system
Design system é token, componente e regra de uso, não uma pasta de botões. O
sênior corta o que a tela pode inventar: espaçamento, cor de erro, foco. A
pegadinha é componente que só existe no Storybook e quebra com dado real
longo. Outra é estilo global que vaza para o terceiro pacote. Versão do
sistema acompanha o produto. Mudança visual incompatível é versão, como API.

## Monorepo
Monorepo junta tela, API e pacote de contrato para o tipo não divergir.
Turborepo, Nx ou o workspace da linguagem organizam o que rebuilda. A
pegadinha é todo mundo importar o interno de todo mundo e perder a fronteira.
O contrato público é o pacote. O resto é privado. CI que testa o repositório
inteiro a cada vírgula fica lento. Cache de build por pacote é parte do
desenho, não luxo.

## Edge e servidor
Edge aproxima a resposta da pessoa e restringe o runtime: menos API de nó,
mais limite de tempo. Cabe em redirect, autenticação leve e personalização.
Não cabe em transação e arquivo grande. A pegadinha é ler banco pesado no edge
e estourar o prazo, ou cachear personalização sem chave. O que é regra fica no
servidor com o banco. O edge não é o lugar de esconder segredo em variável
exposta.

## Arquivo estático e cache busting
Asset de build tem hash no nome e cache longo. HTML não tem, senão a pessoa
fica no JavaScript velho apontando para arquivo que não existe. A pegadinha é
cachear index.html por um dia. Outra é serviço de arquivo antigo no mesmo
domínio sem cabeçalho nosniff. CDN invalida pelo nome, não por desejo. Deploy
que não sobe os dois juntos quebra a tela na hora.

## Busca
Busca simples cabe em índice de banco com o filtro certo. Busca textual de
verdade pede índice próprio quando o LIKE deixa de caber. A pegadinha é chamar
o motor de busca de forma síncrona na request de escrita e perder o pedido se
o motor caiu. Indexar é assíncrono, a partir do outbox. A tela diz que a busca
pode atrasar um instante. Relevância se testa com consulta real, não com um
exemplo bonito.

## Feature flag
Flag separa deploy de exposição. Dá para soltar código desligado e ligar para
um tenant. A pegadinha é flag que vira configuração eterna e dobra os caminhos
de teste até ninguém saber o que está ligado. Flag tem dono e data para
morrer. Flag de regra de negócio não substitui versão de API. O teste cobre os
dois estados enquanto a flag existe.

## Internacionalização
Texto da tela não fica espalhado no componente. Data, número e moeda usam o
locale da pessoa, não do servidor. A tradução não corta a frase no meio,
porque a ordem das palavras muda. A pegadinha é concatenar string traduzida.
Outra é guardar a data já formatada no banco. O banco guarda instante e valor.
A tela formata. Idioma ausente cai num padrão explícito, não em chave crua.

## Logs que prestam
Um id de correlação nasce na borda e atravessa API, banco e fila. Log de erro
tem a causa interna. A resposta da pessoa tem o que ela corrige. Os textos são
diferentes. Não se loga senha, token, corpo com dado pessoal nem cartão. A
pegadinha é log em nível debug ligado em produção, ou info que só diz entrou e
saiu sem o id. Amostra de trace reduz custo sem perder o erro.

## Contrato de erro
Erro de API tem código estável, mensagem para a pessoa e detalhe de campo. O
código não muda de sentido entre versões. A pegadinha é devolver a mensagem do
banco, que vaza esquema e muda quando o índice muda. Outra é HTTP 200 com erro
dentro do JSON, que o cliente trata como sucesso. 500 é falha sua. 4xx é
pedido. O cliente não faz parse de texto livre para decidir o fluxo.

## Versionamento
Versão na URL ou no cabeçalho existe para mudança incompatível. A maioria das
mudanças não precisa: campo opcional, código novo que o cliente antigo ignora.
A pegadinha é versionar toda release e manter cinco servidores. Outra é versão
que aponta para o mesmo código. Política diz quanto tempo a antiga vive.
Cliente velho recebe aviso, não um 500 surpresa.

## Gateway
Gateway concentra TLS, limite, autenticação grosseira e roteamento. Não
concentra a regra do pedido. A pegadinha é autorizar só no gateway pelo papel
e o serviço confiar em qualquer um que chegou na rede interna. O serviço
confere o token ou a identidade assinada de novo. Timeout do gateway é menor
que o da request de baixo, senão a pessoa recebe erro e o trabalho continua.

## Rede interna
Serviço não fica aberto no público se só o gateway fala com ele. Mesmo assim,
a rede interna não é confiança cega. Identidade entre serviços é certificado
ou token de curto prazo, não uma chave eterna no arquivo. A pegadinha é um
serviço antigo sem autenticação porque está na VPC. Quem entra na VPC lê tudo.
Menor privilégio vale para serviço como vale para pessoa.

## Blue green e canário
Blue green sobe a versão nova ao lado e troca o tráfego. Canário manda uma
fatia. Os dois exigem migração compatível, porque as duas versões leem o mesmo
banco. A pegadinha é sessão presa na versão velha sem afinidade, ou job que só
existe numa cor e não roda. Rollback é trocar o tráfego de volta, se a
migração não apagou nada. Métrica de erro da pessoa decide, não só o health.

## Docker e ambiente
A imagem é o artefato. Ela não carrega segredo. O mesmo artefato sobe em teste
e produção. A pegadinha é latest, que muda sem commit. Outra é rodar como root
e montar o socket do host. Usuário sem privilégio, porta explícita, probe
configurado. Volume para dado que precisa sobreviver. Banco de produção não é
um container sem volume no mesmo compose do experimento.

## CI
CI roda teste, lint e build a cada mudança. O que não roda no CI não existe. A
pegadinha é CI verde que não sobe o serviço e não chama o contrato. Cache de
dependência acelera e às vezes esconde lockfile velho. Segredo de CI é escopo
mínimo. Pipeline que deploya da máquina de alguém não é pipeline. O artefato
do CI é o que sobe, não um build local parecido.

## Performance da tela
A tela fica lenta por JavaScript demais, imagem sem tamanho e request em
cascata. Medir no campo, não só no laptop. A pegadinha é biblioteca inteira
para uma função. Outra é estado global que renderiza a página a cada tecla.
Lista longa virtualiza. Imagem tem tamanho e formato moderno. Fonte não
bloqueia o texto. Performance é requisito, não uma sprint no fim.

## Performance da API
Latência vem de query, de chamada externa em série e de payload enorme. Medir
com trace. A pegadinha é otimizar o framework quando o tempo está no banco sem
índice. Chamada externa em paralelo quando não há dependência. Paginar. Não
montar PDF na request. Orçamento de tempo por dependência, com timeout, senão
uma lenta segura o pool. Cache só depois de saber o que se repete.

## Resiliência
Timeout, retry com limite, e circuit breaker. Retry só no que é idempotente e
transitório. A pegadinha é retry imediato de tudo, que derruba o vizinho que
já está mal. Fallback diz a verdade: não consegui, tente depois. Fallback que
inventa dado vazio parece sucesso. Bulkhead isola o pool de uma dependência
para ela não consumir todas as conexões. Sem timeout, a lentidão vira
indisponibilidade.

## Consistência para a pessoa
A pessoa leu o número, foi para outra tela e voltou. Se a projeção é atrasada,
a interface diz ou lê da fonte na hora. A pegadinha é eventual consistency
escondida num botão de salvar que mostra o valor antigo. Outra é cache do
navegador no POST. Depois de escrever, a tela usa a resposta da escrita, não
um GET paralelo que chegou antes.

## Documentação que o time usa
O contrato gerado é a documentação. Runbook diz como ver o erro, reprocessar a
fila e quem acordar. ADR registra a decisão e o que foi rejeitado. A pegadinha
é wiki que descreve o sistema de dois anos atrás. Se não está perto do código,
apodrece. Comentário explica por que, não o que a linha já diz. Onboarding é
subir o projeto com um comando, não uma tarde de instalação oral.

## O que o sênior recusa
Recusa microserviço para um time de quatro. Recusa cache antes de medir.
Recusa JWT opaco sem validar. Recusa transação aberta na chamada externa.
Recusa teste que não exerce o erro. Recusa framework novo no meio da entrega
sem critério. Recusa copiar o corpo do pedido para o log. Recusa dizer que
está pronto sem migração, sem contrato e sem um jeito de voltar atrás. O
critério cabe numa página. O resto é moda.

## Modelo de domínio
O domínio tem nome de negócio: pedido, reserva, fatura. Não tem nome de tabela
só. Invariante mora no tipo: não existe pedido sem item, não existe pagamento
acima do total. A pegadinha é entidade anêmica, um saco de campos, e a regra
espalhada em serviço que se contradiz. Serviço de aplicação orquestra. O
domínio decide se o estado novo é válido. DTO da API não é a entidade. Mapper
explícito evita vazar coluna para a tela.

## Repositório
Repositório fala a língua do domínio: buscar pedido por id, salvar. Não expõe
query genérica para a tela montar filtro. A pegadinha é repositório que
devolve a entidade do ORM e deixa a regra alterar coluna sem passar pela
invariante. Outra é um método que aceita SQL do chamador. Consulta de tela
pesada pode ser uma leitura à parte, sem fingir que é o mesmo objeto da
escrita.

## Unidade de trabalho
Unidade de trabalho agrupa as escritas de um caso de uso e confirma no fim. Se
o meio falha, nada fica pela metade. A pegadinha é abrir unidade no começo do
request e segurar até o fim, incluindo chamada externa. Outra é confirmar
dentro de um loop e achar que é uma transação. O limite é o caso de uso, não a
vida do processo. Dois casos de uso não compartilham a mesma unidade aberta.

## DTO e mapper
DTO é o formato da borda. Entidade é o formato da regra. Mapper traduz. A
pegadinha é usar a entidade como corpo JSON e assim obrigar a regra a ter
campo que só existe para a tela. Outra é mapper automático que copia tudo,
inclusive senha e papel. Lista branca no mapper. Campo que a tela não deve ver
não atravessa. Versão do DTO acompanha o contrato, não o refactor interno.

## Soft delete
Soft delete marca a linha em vez de apagar, para auditoria e desfazer. A query
padrão esconde o marcado. A pegadinha é unique constraint que continua ocupado
pelo apagado e impede recriar o e-mail. O índice único inclui a condição de
vivo, ou o apagado libera a chave. Outra pegadinha é join que traz o apagado
de volta no relatório. Job de expurgo tem prazo e não é um DELETE sem where.

## Chave natural e surrogate
Surrogate é o id interno, estável, sem significado. Natural é o código que o
negócio enxerga, e às vezes muda. A pegadinha é usar e-mail como chave
primária e não conseguir corrigir um typo. Outra é expor o surrogate
sequencial e permitir enumerar recursos. Id opaco ou aleatório na URL pública.
A chave natural continua com restrição única, porque é ela que impede o
duplicado de negócio.

## Enum e estado
Estado do pedido é um conjunto fechado: rascunho, confirmado, cancelado.
Transição inválida não existe, não é um if esquecido na tela. A pegadinha é
string livre no banco e um estado novo nascendo de typo. Outra é cancelar o
que já foi pago sem compensação. A máquina de estados cabe num teste pequeno.
O nome do estado é do negócio, não 'status 3'.

## Calendário de negócio
Dia útil, feriado e corte de expediente não são date truncada. O fuso da
empresa define o dia. A pegadinha é o servidor em UTC virar o dia às nove da
noite de Brasília e fechar o caixa cedo. Outra é feriado só na tela. A regra
do dia mora no servidor, testada com um relógio injetado. Sem relógio falso, o
teste quebra todo carnaval.

## Relógio injetado
A regra não chama o relógio do sistema direto. Recebe o instante. O teste fixa
a hora. A pegadinha é new Date no meio do domínio e um teste que passa de dia
e falha de noite. Outra é misturar horário da máquina do desenvolvedor com o
do CI. Um relógio só, injetado na borda. Job noturno usa o mesmo relógio,
senão a janela não fecha igual.

## Configuração tipada
Configuração sobe no boot, validada, e o processo nem liga se falta variável.
Falhar cedo é melhor do que falhar no primeiro pedido. A pegadinha é ler
process.env espalhado e descobrir o nome errado em produção. Outra é default
silencioso de banco de produção. Default só para o que é seguro em
desenvolvimento. Segredo não tem default. O schema da config é testado.

## Cabeçalho de segurança
HSTS obriga HTTPS. X-Content-Type-Options nosniff impede o navegador de
adivinhar tipo. Frame ancestors ou X-Frame-Options evitam clickjacking.
Referrer policy reduz vazamento de URL. A pegadinha é copiar uma lista de
cabeçalho sem entender e quebrar o login em iframe legítimo do próprio
produto. CSP se testa, porque política errada apaga a tela inteira. Cabeçalho
não substitui autorização.

## Clickjacking e download
Tela de ação sensível não pode ser enquadrada por outro site. Download força o
nome e o tipo, e não executa. A pegadinha é abrir HTML enviado pelo usuário no
mesmo domínio. Outra é Content-Disposition ausente e o navegador mostrar o
arquivo como página. Arquivo de usuário sai de um domínio separado quando o
risco é alto. O link de download expira.

## Paginação de escrita
Exportar CSV de um milhão de linhas não é uma request. É um job que gera
arquivo e avisa. A pegadinha é a tela pedir todos os ids e montar o arquivo no
navegador até travar. Outra é o endpoint de export sem autorização fina,
vazando coluna que a lista não mostra. O export usa a mesma regra de filtro da
tela. Senão a pessoa exporta o que não podia ver.

## Consistência de leitura sua
Depois do POST, um GET imediato em outra conexão pode não ver a linha se o
isolamento e a réplica atrasam. A resposta do POST já traz o recurso. A
pegadinha é a tela ignorar o corpo e buscar de novo numa réplica. Ler sua
escrita exige a primária nesse instante, ou usar o corpo. Réplica serve para
lista que aguenta atraso. Não serve para o recibo.

## Réplica de leitura
Réplica tira leitura pesada da primária. Atrasa. A pegadinha é mandar o login
e o saldo para a réplica e recusar a pessoa que acabou de mudar a senha.
Roteie o que precisa da última escrita para a primária. A réplica não recebe
migração antes da primária de um jeito que o código novo quebre. Lag tem
métrica. Lag alto deixa de ser otimização e vira incidente.

## Busca com permissão
O resultado da busca passa pela mesma autorização do GET. A pegadinha é
indexar o documento inteiro e a busca devolver trecho de outro tenant. O
filtro de tenant está na query do motor, não só depois, senão o destaque já
vazou. Apagar o registro apaga o índice, senão o resultado fantasma continua.
Reindexar é job idempotente.

## GraphQL complexidade
Query profunda pede limite de profundidade e de custo. Dataloader junta as
buscas de um nível. A pegadinha é um cliente pedir o grafo inteiro e derrubar
o banco. Outra é resolver campo privado porque ele está no schema. Schema não
é autorização. Persisted query impede query arbitrária em produção quando o
risco pede. Introspection aberta em produção entrega o mapa.

## REST sem verbo falso
Recurso é substantivo. Ação que não é CRUD vira recurso também:
/pedidos/1/cancelamentos, não /pedido/cancelar com verbo no meio. A pegadinha
é RPC disfarçado de REST, sem código HTTP útil. Outra é GET com efeito, que o
prefetch do navegador dispara. Se muda estado, não é GET. Se é seguro repetir,
documente a idempotência.

## Patch e merge
PATCH manda só o que muda. JSON Merge Patch trata ausência e nulo de um jeito.
JSON Patch é lista de operações. A pegadinha é o servidor interpretar campo
ausente como apagar. O contrato diz qual patch é. Outra é aceitar patch de
campo proibido, como papel e preço. A lista branca vale no patch ainda mais,
porque o cliente manda pouco e o servidor completa o resto com o que já
estava.

## Concorrência otimista no ORM
A coluna versão sobe a cada update. O where inclui a versão lida. Zero linhas
atualizadas é conflito, não sucesso. A pegadinha é o ORM dizer save() ok
quando o where não casou e o código não olha o contador. Outra é versão só na
tela, e o job atualizar por cima. Todo escritor passa pela versão, inclusive o
job. Senão o job é o último a escrever sempre, em silêncio.

## Transação e leitura suja
Read committed evita ler o que o outro ainda não confirmou. Não evita que a
linha mude entre o seu select e o seu update. A pegadinha é calcular o saldo
em memória e gravar, perdendo a soma concorrente. O update é atômico: update
saldo = saldo - valor where saldo >= valor. Se zero linhas, não havia saldo.
Repeatable read não substitui essa restrição. O banco segura o número. A
memória mente.

## Idempotência de consumidor
A fila entrega ao menos uma vez. O consumidor grava a chave do evento antes do
efeito, na mesma transação do efeito. Se a chave existe, ignora. A pegadinha é
checar a chave e gravar o efeito em transações diferentes. Outra é chave só em
memória, que o restart esquece. A chave tem prazo alinhado ao da fila. Chave
eterna enche a tabela. Chave curta demais deixa o retry tardio duplicar.

## Caixa de entrada
Inbox é a tabela da chave do consumidor. Outbox é a do produtor. Os dois
existem porque rede falha nos dois sentidos. A pegadinha é achar que o broker
exatamente-uma-vez dispensa os dois. O efeito no seu banco é que precisa ser
único. O broker não conhece a sua restrição única. Sem inbox, o e-mail sai
duas vezes. Sem outbox, o e-mail não sai e o pedido existe.

## Contrato de evento
Evento tem nome no passado, versão e schema. Consumidor velho lê evento novo
se a mudança é compatível. A pegadinha é mandar a entidade inteira e assim
acoplar todo consumidor a toda coluna. Mande o fato e os ids. O consumidor
busca o resto se precisar, sabendo que pode ter mudado. Ou mande o snapshot
mínimo do que era verdade naquele instante, se o fato é histórico.

## Ordem de eventos
Fila não promete ordem global. Promete, às vezes, ordem por chave. A pegadinha
é aplicar cancelamento antes da criação porque chegaram trocados. O consumidor
guarda a versão ou o instante do agregado e ignora o atrasado. Sem isso, um
update velho desfaz o novo. Partição por id do agregado mantém a ordem daquele
pedido. Ordem entre pedidos diferentes não importa.

## Timeout de ponta a ponta
Cada hop tem prazo menor que o anterior. A pessoa espera oito segundos, o
gateway seis, a API quatro, o banco dois. A pegadinha é todos com trinta e a
conexão do navegador morrer enquanto o banco continua. O cancelamento propaga.
Trabalho que passou do prazo não segue cobrando. Senão a pessoa tenta de novo
e são duas cobranças. O id da tentativa é o mesmo.

## Cancelamento
Request abortada pelo cliente libera o trabalho. A pegadinha é ignorar o abort
e segurar conexão. Outra é abortar a request e deixar o pagamento seguir sem
ninguém olhar. Se o efeito externo já foi disparado, o abort não desfaz. A
saga ou a chave de idempotência é quem desfaz ou evita o dobro. Abort não é
rollback mágico.

## Limite de payload
Corpo máximo na borda, antes de parsear memória. A pegadinha é aceitar JSON de
cinquenta megas e derrubar o processo. Lista de ids tem teto. Upload passa por
outro caminho, com tamanho próprio. Erro 413 é claro. Sem limite, um cliente
mal escrito é indistinguível de um ataque. O mesmo vale para resposta: não
serialize o grafo inteiro sem querer.

## Paginação e ordenação estável
Ordenar só por data deixa empate e a página repete item. O desempate é a chave
única. A pegadinha é order by coluna sem índice e ainda paginar offset grande,
que lê e descarta milhares de linhas. Keyset pagination usa o último valor
ordenado. Offset serve para página pequena e pouco dado. Relatório grande não
usa offset.

## Filtro e índice composto
O índice composto segue a ordem dos predicados de igualdade e depois a faixa.
A pegadinha é índice (status, created_at) e a query filtrar só created_at, sem
usar o índice como se espera. Outra é função na coluna, que impede o índice:
where lower(email) sem índice de expressão. O filtro da tela é o filtro do
índice. Senão a tela nova derruba o banco na sexta.

## Estatística do banco
O planejador usa estatística. Tabela que cresceu e não atualizou estatística
escolhe seq scan. A pegadinha é analyze nunca rodar e a query boa de ontem
ficar ruim. Outra é parâmetro sniffing, em alguns bancos, que planeja para o
primeiro valor e erra nos outros. Olhe o plano real, com o parâmetro real.
Tempo de CPU da API não explica espera de I/O.

## Conexão por request
Uma request, uma conexão, devolvida no fim. A pegadinha é abrir conexão no
início do processo e usar de várias requests, misturando transação. Outra é
vazar conexão quando o erro pula o finally. Pool esgotado parece banco fora, e
o banco está ocioso. Métrica de pool é tão importante quanto CPU. Timeout de
checkout do pool falha rápido, não fila infinita.

## Migração de dado
Mudar esquema é uma coisa. Copiar dado é outra. Backfill em lote, com limite,
idempotente. A pegadinha é update de dez milhões de linhas numa transação só,
que trava a tabela e estoura o log. Lote pequeno, commita, segue. Dá para
pausar. O código novo convive com linha ainda não migrada. Senão você espera o
backfill para subir, e o backfill espera a janela que não vem.

## Compatibilidade de cliente velho
O aplicativo na loja não atualiza no dia do deploy. O servidor convive com
cliente de meses. A pegadinha é mudança incompatível silenciosa. Campo novo o
cliente velho ignora. Campo removido ele quebra. Teste com o contrato da
versão anterior. Forçar atualização é produto, não desculpa para quebrar o
JSON. O servidor é quem sabe ser tolerante.

## Feature de escrita dupla
Na migração de coluna, escreve na antiga e na nova. Lê da nova quando estiver
cheia. Compara por um tempo. A pegadinha é escrever só na nova e o job velho
continuar na antiga. Os dois escritores conhecem os dois campos durante a
janela. Métrica conta divergência. Quando zera, contrai. Sem métrica, você
apaga a coluna antiga no chute.

## Teste de migração
A migração se testa do zero e também de uma base já populada. A pegadinha é só
rodar em banco vazio no CI e quebrar em produção onde a coluna tem nulo. Dado
sujo entra no teste: duplicata, órfão, string no lugar de número. A migração
que limpa dado é explícita e revisada. Down migration que perde dado não é
rede de segurança. Às vezes não existe down, e o caminho é expandir de novo.

## Observabilidade do front
Erro de JavaScript na pessoa volta com release, rota e usuário, sem o conteúdo
do formulário. A pegadinha é source map público eterno, que entrega o fonte,
ou source map ausente, que entrega minificado inútil. Source map vai para o
coletor, não para o CDN aberto. Performance real, LCP e erro de rede, completa
o que o teste local não vê. Sem release no evento, você não sabe qual deploy
quebrou.

## Acessibilidade de erro
O erro não é só cor vermelha. Texto, foco e anúncio para leitor de tela. A
pegadinha é aria-live ausente e o erro aparecer longe do campo. Outra é
desabilitar o campo em vez de explicar. Contraste do token do design system se
mede. Teclado percorre o modal e não foge para trás. Isso se testa com
teclado, não só com um print.

## Internacionalização do erro da API
A API pode devolver código de erro e a tela traduzir. Ou devolver a mensagem
já no idioma do cabeçalho Accept-Language. A pegadinha é traduzir no banco,
uma linha por idioma, e o cliente comparar texto. Compare código. A mensagem é
para humano. Plural e gênero quebram concatenação. Data relativa também. O
código é estável em todos os idiomas.

## Limite de sessão
Sessão expira. Sessões demais por pessoa têm teto, senão o roubo de cookie
convive com a sessão boa para sempre. A pegadinha é não ter como revogar todas
ao trocar a senha. Trocar senha invalida as outras sessões. Lembrar de mim é
prazo maior, não eternidade. Sessão no servidor dá para apagar. JWT puro só
expira, a menos que exista lista de revogação, que é estado, que é o que o JWT
queria evitar.

## Chave de API de serviço
Serviço que chama serviço usa credencial própria, com escopo, rotação e
auditoria. Não usa o token da pessoa para sempre. A pegadinha é uma chave
compartilhada no repositório de todos os serviços. Outra é a chave no query
string, que vaza em log de proxy. Cabeçalho. Escopo mínimo. A chave de leitura
não paga. A de escrita não lista todos os tenants.

## Produto e prazo
O sênior corta o escopo para o fluxo caber com contrato, teste e migração. A
pegadinha é prometer microsserviço e evento na primeira versão de um
formulário. A primeira versão grava, valida e mostra erro. A fila entra quando
a chamada externa é lenta de verdade. Arquitetura segue a dor medida, não o
diagrama do slide. O que não tem dono depois da entrega não entra.

## Revisão de código
Revisão olha regra, segurança, query e teste do erro. Não só estilo. A
pegadinha é aprovar porque o CI está verde e ninguém leu o where. Comentário
pede mudança ou pergunta, não gosto. Mudança grande se parte. A descrição diz
o porquê e como testar. Sem isso, o revisor chuta. O autor não é o único a
saber subir a migração.

## Incidente
Incidente tem linha do tempo, impacto e ação. O primeiro passo é estancar:
flag, rollback, limite. Depois a causa. A pegadinha é investigar uma hora com
o sistema caído sem estancar. Outra é pós-morte que culpa uma pessoa. Ação
vira teste ou alarme, senão repete. O id de correlação é o que liga o relato
da pessoa ao log. Sem id, o incidente é opinião.

## Capacidade
Capacidade se estima por request por segundo, tempo de banco e pool. A
pegadinha é testar com um usuário e multiplicar. Teste de carga olha o p95 e o
erro, não a média. Saturação do pool aparece antes da CPU. Cache que funciona
frio no teste mente. Rode com dado na ordem de produção. Sem isso, o
lançamento é o teste de carga.

## Custo de nuvem
Instância grande parada custa tanto quanto a lenta. A pegadinha é autoscaling
na CPU enquanto a espera é o banco, e assim subir dez APIs que só aumentam a
fila do banco. Escale o gargalo. Reserva o que é estável. Ambiente de teste
desliga. Log infinito custa mais que o bug. Retenção de trace e de arquivo é
decisão, não default eterno.

## Dependência
Dependência nova entra com licença, manutenção e tamanho. A pegadinha é pacote
de três linhas que puxa uma árvore, ou pacote abandonado no login. Lockfile é
commitado. Atualização de segurança tem caminho. Dependência que reimplementa
o que a plataforma já faz precisa de motivo. O motivo cabe no ADR. Sem motivo,
não entra.

## Frontend de formulário complexo
Formulário grande tem rascunho, validação por campo e envio único. A pegadinha
é guardar rascunho só na memória e perder no refresh, ou guardar rascunho com
dado sensível no localStorage para sempre. Rascunho no servidor tem dono e
prazo. O envio final revalida tudo. Passo a passo não dispensa a checagem do
servidor no fim, porque o cliente pula passo.

## Tabela e acessibilidade
Tabela de dado tem cabeçalho de verdade, não div. Ordenação diz o estado para
leitor de tela. A pegadinha é div com role improvisado e foco perdido.
Paginação é link ou botão com nome. Linha clicável inteira ainda tem um
controle explícito. Densidade visual não apaga o contraste. A mesma tabela no
mobile não pode depender de hover.

## Erro de terceiros
Pagamento, mapa e e-mail falham. O contrato com eles tem timeout e código. A
pegadinha é tratar qualquer erro deles como 500 seu, e também tratar recusa de
cartão como pane. Recusa é 422 para a pessoa, com mensagem. Pane é retry
idempotente. Guarde o id deles. Sem id, o suporte não concilia. O seu id vai
no pedido para eles, para os dois lados acharem a mesma operação.

## Conciliação
Todo dinheiro e todo estoque que atravessa sistema se concilia. Conta de manhã
compara o seu banco e o deles. A pegadinha é confiar no webhook e nunca olhar
o que ficou sem evento. Webhook perde. A conciliação acha. Diferença tem fila
de tratamento, não um e-mail que ninguém lê. O job é idempotente e tem dono.

## Privacidade na tela
Dado pessoal aparece para quem precisa e mascarado para quem só opera. Log de
tela não manda o valor do campo. A pegadinha é analytics capturar o texto do
input. Outra é preview de e-mail com token na URL, que vaza no referer.
Máscara é da API também, senão o front esconde e o JSON mostra. Export pede
permissão separada da lista.

## Ambiente de preview
Preview por pull request ajuda a ver a tela. A pegadinha é preview apontando
para o banco de produção ou para a chave de pagamento real. Preview tem dado
falso e segredo de teste. URL de preview não é indexada. Autenticação do
preview não é a sessão de produção. Quando o preview morre, o dado morre
junto.

## Padrão de branch e release
Trunk curto ou release branch, o time escolhe e cumpre. A pegadinha é branch
de um mês que não rebaseia e quebra na hora de juntar a migração. Migração
concorrente de duas branches é conflito de verdade, não de texto. Coordenar o
número da migração. Feature flag reduz a vida da branch. O que está em main
sobe. Main quebrada é incidente do time, não do CI.

## Código de saída e fila morta
Mensagem que falhou cinco vezes vai para a fila morta com o erro e o corpo
mínimo necessário para reprocessar. A pegadinha é fila morta sem alerta, ou
corpo com dado pessoal demais. Reprocessar é decisão, não automático eterno,
senão o veneno volta. A causa se corrige antes. Métrica de profundidade da
fila importa mais do que a quantidade de workers ociosos.

## Contrato entre times
Time de plataforma e time de produto combinam o que é estável: login, design
system, telemetria. A pegadinha é plataforma mudar o token no mesmo dia.
Versão e prazo. O produto não copia o cliente HTTP para dentro e esquece de
atualizar. Biblioteca compartilhada tem teste de consumo. Sem consumidor no
CI, a biblioteca quebra todo mundo junto.

## O que observar na entrevista prática
O sênior pergunta qual é o contrato, o que acontece no duplo clique, onde está
a transação, qual índice segura o filtro e como o erro chega na tela. Ele não
começa pelo framework. Ele desenha o estado do recurso e as transições. Ele
cita um teste do caminho triste. Se a pessoa só descreve componente e não
descreve o 409, ainda não fechou o fluxo. A profundidade aparece na falha, não
no tutorial.

## OpenAPI no CI
O spec é gerado do código ou o código é gerado do spec. Os dois fontes
divergem se ninguém compara. O CI quebra quando o JSON real não bate com o
spec. A pegadinha é spec escrito à mão e desatualizado, usado como
documentação falsa. Cliente gerado no commit evita a tela mandar campo que o
servidor já renomeou. Exemplo do spec inclui o erro, não só o 200.

## Logs de auditoria e LGPD
Dado pessoal tem base legal, prazo e um jeito de apagar ou anonimizar. A
pegadinha é backup eterno que desfaz o apagamento, ou log que guarda o CPF
depois da conta sumir. O apagamento percorre banco, cache, busca e fila morta.
Sem mapa de onde o dado mora, o pedido do titular não fecha. Máscara em
ambiente de teste não é opcional.

## Webhooks de saída
Quando você chama o cliente, o timeout é curto e o retry é idempotente do lado
dele. Você manda um id de evento. A pegadinha é retry imediato que derruba o
cliente, ou assinar com segredo que está no repositório. A fila de saída tem
dead-letter. O painel mostra o último status. Sem isso, o parceiro diz que não
recebeu e você não tem prova.

## Sessão e várias abas
Duas abas salvam o mesmo formulário. Sem versão, a segunda apaga a primeira. A
pegadinha é estado só no React e o refresh perder, ou estado no servidor sem
ETag. Avise o conflito. Não mostre sucesso silencioso. O id da sessão não vai
na URL, porque vaza em referer e em print de suporte.
