# Full Stack

## O que é full stack
Full stack é a pessoa que atravessa a tela, a API e o dado gravado. O valor não é saber um pouco de tudo. É fechar um fluxo: a pessoa clica, o servidor valida, o banco grava e a tela mostra o resultado ou o erro certo. Quem só desenha a interface ou só modela a tabela deixa o contrato no meio sem dono.

## Tipos de full stack
Há o full stack de produto, que entrega uma funcionalidade de ponta a ponta num time pequeno. Há o de plataforma, que cuida de autenticação, design system e o caminho de deploy para os outros times. Há o especializado em borda, mais forte em interface e consumo de API. Há o especializado em núcleo, mais forte em regra de negócio, transação e banco. Os quatro usam o mesmo contrato. Muda a profundidade de cada lado.

## Qualidades que se esperam
A pessoa lê um pedido e separa o que a tela mostra, o que a API promete e o que o banco precisa guardar. Ela nomeia o erro antes de escrever a tela. Ela pensa no pedido repetido, na lista vazia e no campo faltando. Ela entrega um fluxo que outra pessoa consegue rodar sem perguntar onde está a URL. Clareza do contrato vale mais do que quantidade de framework.

## O que quase todo mundo esquece
Esquece que o botão pode ser clicado duas vezes. Esquece a ordem entre migração e código novo. Esquece que a tela e a API validam coisas diferentes e que a API é a checagem que vale. Esquece estado vazio, erro de rede e erro de campo como três telas. Esquece que cache sem chave de identidade vaza dado de uma pessoa para outra. Esquece que CORS não é login.

## Contrato da API
O contrato é caminho, método, campos e códigos de erro combinados entre tela e servidor. Campo novo e opcional é compatível. Renomear ou mudar o tipo quebra quem já lê. Versão nova entra quando a mudança é incompatível, com prazo para a versão antiga. O contrato escrito evita a reunião em que cada lado jura que o JSON estava certo.

## HTTP e códigos
GET lê e não grava. POST cria. PUT substitui o recurso. PATCH muda uma parte. DELETE remove. 200 devolve corpo. 201 confirma criação. 204 termina sem corpo. 400 é pedido inválido. 401 é identidade ausente. 403 é identidade certa sem permissão. 404 é recurso que não existe. 409 é conflito, como versão ou chave repetida. 422 é campo que não passa na regra. 500 é falha interna e não leva stack para o navegador.

## REST, GraphQL e RPC
REST organiza o sistema em recursos e verbos HTTP. Cabe em CRUD claro e cache de GET. GraphQL entrega um grafo sob medida para a tela e cobra complexidade de autorização por campo. RPC, como tRPC ou rotas de função, encaixa quando tela e servidor são o mesmo time e o contrato é um tipo compartilhado. Nenhum dos três dispensa validação no servidor.

## Interface
React e Next.js dominam produto web com servidor e tela no mesmo repositório. Vue e Angular continuam fortes em bases já existentes. Svelte reduz boilerplate quando o time quer menos indireção. O framework não escolhe o estado. A regra é a mesma: o que está na tela só vira verdade depois que o servidor confirma. Biblioteca de componente sem acessibilidade empurra o erro para depois.

## Servidor
Node com Nest ou Fastify serve time de JavaScript nas duas pontas. Python com FastAPI ou Django serve regra e integração rápida. Java com Spring e C# com ASP.NET servem domínio grande e transação longa. Go serve API pequena e estável. A escolha pesa no time que vai manter, não na moda. A regra de negócio não mora no controlador. Mora num lugar testável sem subir a rede.

## Banco relacional
PostgreSQL é o padrão quando o dado tem relação, restrição e transação. A chave de negócio impede duplicata que o identificador interno esconde. Índice existe para o filtro real, não para toda coluna. Transação curta agrupa escritas que têm de valer juntas. Chamar serviço externo com transação aberta segura linha. A chamada externa fica fora. A escrita entra com o resultado.

## Banco em memória e busca
Redis guarda sessão, trava e fila curta. Não é a fonte da verdade do pedido. Um dado que só existe no Redis se perde no restart se não houver persistência e dono. Busca textual pede índice próprio quando o LIKE deixa de caber. Cache de leitura precisa de prazo ou de versão. Sem isso, a tela mostra número velho com cara de atual.

## Autenticação e autorização
Autenticação diz quem é. Autorização diz o que pode. Senha não volta na resposta e não entra no log. Token de pessoa e chave de serviço são coisas diferentes. A chave fica no servidor. O navegador chama a própria API. Sessão em cookie HttpOnly evita copiar token no JavaScript. Checar papel só na tela deixa a rota aberta para quem monta o pedido à mão.

## Validação
A tela avisa cedo. A API recusa de novo, porque existe outro cliente. O erro aponta o campo e a regra, não um texto genérico. Tipo, tamanho, formato e vínculo com registro existente são checagens diferentes. Confiar no tipo do TypeScript não valida o JSON que chegou pela rede. O schema da API é a barreira.

## Estado da tela
Estado local é rascunho. Estado do servidor é o que foi salvo. Otimismo na tela antes da resposta confirma uma gravação que pode falhar. O fluxo seguro espera, mostra o erro se vier e só então fecha. Lista, detalhe e formulário que leem a mesma entidade precisam da mesma fonte. Senão a pessoa salva num lugar e vê o valor velho no outro.

## Erros na interface
Falha de rede pede tentar de novo. Validação pede corrigir o campo. Lista vazia não é falha. Permissão negada não é bug. Juntar os quatro na mesma frase faz a pessoa reenviar um pedido que o servidor já recusou. Cada estado tem texto e próxima ação próprios.

## Migração
Migração muda o esquema em passos que rodam de novo sem estragar. Código que lê coluna nova só sobe depois da migração compatível. Apagar coluna só depois que ninguém lê. Editar migração já aplicada em ambiente compartilhado mente o histórico. O banco de desenvolvimento, o de teste e o de produção não compartilham dado nem essa história.

## Paginação e filtro
Lista grande não volta inteira. Página com número é simples e mente quando entram linhas no meio. Cursor usa o último item visto e aguenta inserção melhor. Todo filtro que a tela oferece precisa de índice ou de limite. Sem limite, uma busca larga derruba a API e o navegador.

## Idempotência
Timeout na criação faz a pessoa clicar de novo. Sem chave de idempotência, nascem dois pedidos. A segunda chamada com a mesma chave devolve o resultado da primeira. A chave é do envio, não do relógio. PUT no mesmo recurso já é mais fácil de repetir do que POST sem chave.

## Segurança de aplicação
Segredo não entra no repositório, no bundle da página nem no log. Consulta montada com texto do usuário abre injeção. Autorização checa o dono do recurso, não só o papel genérico. CORS libera a origem da aplicação, não qualquer site, quando a API usa credencial. Cabeçalho de segurança e cookie marcado fecham o que o framework deixa aberto por padrão.

## Teste
Teste de unidade cobre a regra com caso feliz, vazio e inválido. Teste de contrato chama a API com pedido válido, pedido inválido e não autorizado. Teste de ponta cobre o fluxo que a pessoa vê, em poucos casos. Teste que só olha a tela verde não vê o servidor aceitar campo a mais. Falha de teste segura a entrega.

## Entrega
Build gera o artefato. A entrega sobe esse artefato, não um arquivo editado no servidor. Desenvolvimento, teste e produção mudam configuração, não código. A URL da API é configuração. Log de produção tem identificador da chamada e não tem senha. O que está no ar tem de ser um build que se consegue apontar no repositório.

## Observabilidade
Log, métrica e rastreio respondem perguntas diferentes. Log conta o que uma chamada fez. Métrica conta volume, latência e erro. Rastreio liga a tela à API e ao banco na mesma requisição. Sem identificador atravessando as camadas, o erro na tela não acha a query. Alerta em cima de sintoma da pessoa vale mais do que alerta em cima de CPU sozinha.

## Acessibilidade mínima
Campo tem rótulo. Botão tem nome. Erro não depende só da cor. Teclado chega no controle. Foco não some depois de um envio. Isso é parte do fluxo, não um enfeite final. Um formulário que só funciona com mouse falha com quem navega de outro jeito e esconde o erro de quem não vê o destaque.
