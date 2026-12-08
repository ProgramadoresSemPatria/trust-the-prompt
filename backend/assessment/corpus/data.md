# Data Engineer

## O que o sênior de data engineer entrega
Data engineer sênior constrói o caminho do dado, da origem até a tabela que
alguém consulta com confiança. O trabalho é contrato, carga que pode rodar de
novo, qualidade antes de publicar e um dono para cada tabela. Entregar arquivo
não é entregar número. O número precisa de grão, prazo e um jeito de explicar
de onde veio. Ele recusa notebook como produção.

## Tipos de data engineer
O de analytics modela o warehouse e a métrica que o negócio lê. O de
plataforma cuida de orquestração, permissão, custo e o caminho padrão dos
times. O de streaming mantém evento, ordem e atraso. O analytics engineer,
muitas vezes com dbt, fica na transformação e no teste da tabela publicada. Os
quatro falham do mesmo jeito quando ninguém define o grão.

## Medalhão
Bronze guarda o bruto, perto da origem, sem regra de negócio. Prata limpa
tipo, deduplica e dá nome estável. Ouro publica o grão e a métrica. Pular para
o ouro esconde a origem e impede reprocessar quando a regra muda. Corrigir
número só no painel deixa a próxima pessoa lendo o ouro errado. A correção
volta para a transformação versionada.

## ETL e ELT
ETL transforma antes de gravar no destino. Cabe quando o destino não deve ver
dado sujo ou sensível. ELT grava o bruto e transforma no armazém. Cabe quando
a regra muda seguido e o armazém aguenta o processamento. Os dois precisam de
carga que rode de novo sem duplicar. A moda do ELT não dispensa a camada bruta
imutável.

## Lote e fluxo
Lote processa uma janela, como o dia fechado, e é mais simples de recomputar.
Fluxo processa o evento conforme chega. Kafka é a fila durável típica. Flink
ou um consumidor com estado processa o fluxo. Misturar lote e fluxo sem marcar
o que já foi aplicado gera conta duplicada. A chave de deduplicação é a mesma
nos dois.

## Lake, warehouse e lakehouse
Lake guarda o dado no formato de chegada, barato e flexível, com menos
garantia. Warehouse guarda tabela modelada para consulta. Lakehouse tenta os
dois no mesmo armazenamento, com transação e esquema por cima do arquivo. O
lake não substitui o relatório. Snowflake, BigQuery, Redshift e Databricks são
destinos comuns. A escolha não corrige métrica sem dono.

## Grão
O grão é o que uma linha representa: um pedido, um item, um dia por cliente.
Somar depois de um join que multiplica linha infla a métrica. A pegadinha é
juntar fato de venda com dimensão que tem várias versões e contar a venda duas
vezes. A soma acontece no grão certo, antes do join que abre atributo. Teste
de grão conta a chave e compara com a origem.

## Fato e dimensão
Fato é o evento medido: venda, clique, falha de job. Dimensão é o contexto:
cliente, produto, data. A métrica sai do fato. O filtro sai da dimensão.
Misturar os dois numa tabela só repete texto e dificulta a soma. Kimball
continua mais legível para a métrica de negócio. Data vault separa hub, link e
satellite quando a integração é o problema e a origem muda muito.

## Chave substituta e natural
Chave natural é o código que o negócio já usa. Ela muda de formato e às vezes
se reaproveita. Chave substituta é o inteiro do armazém e não sai na conversa
com o cliente. Usar só a substituta impede reconciliar com a origem. Usar só a
natural quebra quando o código é reutilizado. A ponte entre elas fica na
dimensão.

## Carga incremental
Incremental traz o que mudou desde o marco. Sem marco, o job reprocessa tudo
ou perde linha nova. O marco anda para a frente. Relógio que volta atrás
reprocessa ou pula. Reprocessar um dia apaga a partição do evento antes de
gravar de novo. Marca de carga, a hora em que o job rodou, não substitui a
hora do evento.

## dbt
dbt organiza SQL, teste e documentação junto do modelo. Incremental de append
duplica quando o job repete o dia. Merge pela chave do evento substitui. A
pegadinha é filtrar pela data de execução: o atraso de ontem nunca entra. O
predicado usa a data do evento e uma folga. Full refresh escondido num modelo
grande estoura custo. Produção não é o notebook que originou o SQL.

## Idempotência
Um job idempotente, rodado duas vezes com a mesma entrada, deixa o destino
igual. O orquestrador repete depois de falha. Inserir sem chave de negócio
duplica. A escrita usa a chave do evento ou substitui a partição daquele
intervalo. Merge sem chave é append com outro nome. A pessoa que opera de
madrugada vai rodar de novo. O job tem de aguentar.

## Qualidade
Nulo, duplicado, tipo errado e valor fora do intervalo mentem no relatório. A
checagem roda antes de publicar. Publicar e avisar depois já entregou número
errado. Uma regra tem coluna, limite e a ação: segurar a tabela. Teste de
volume pega a carga vazia. Teste de referência pega a chave que não existe na
dimensão. Great Expectations, Soda ou teste do dbt só valem se a falha
bloqueia.

## Quarentena
Linha que falha a regra não entra na tabela publicada e não derruba o lote
inteiro, se o negócio aceita parcial. Ela vai para quarentena com o motivo.
Reprocessar quando a origem corrige faz parte do desenho. Sem dono, a
quarentena vira cemitério. A pegadinha é engolir a linha ruim para o painel
não atrasar e descobrir o furo no fechamento do mês.

## Esquema e contrato
Esquema é nome, tipo e obrigatoriedade. Mudar tipo ou apagar coluna quebra
quem lê. Evolução compatível adiciona coluna opcional. Evolução incompatível
pede versão nova e prazo. Avro, Protobuf e o registry decidem se o produtor
novo fala com o consumidor velho. Compatibilidade para trás deixa o consumidor
antigo ler o evento novo. Schema combinado no chat não é contrato.

## Partição e arquivo pequeno
Partição corta a tabela pelo eixo do filtro, em geral a data do evento.
Particionar por identificador de alta cardinalidade espalha arquivo demais.
Muita partição e muito arquivo pequeno fazem a consulta gastar mais tempo
abrindo arquivo do que lendo. Compactar e clusterizar pela coluna do filtro
devolve a leitura. Vacuum e optimize são parte do job, não faxina opcional.

## Dimensão que muda
Atributo de dimensão muda: plano, endereço, nome. Sobrescrever perde o que era
verdade na data do fato. Versão com início e fim deixa a venda apontar para o
plano daquele dia. Tipo 1 sobrescreve de propósito quando o histórico não
importa. Tipo 2 guarda a história. A escolha é do negócio. Juntar pela chave
atual cola o plano de hoje na venda antiga.

## CDC
CDC lê a mudança na origem, não a tabela inteira. Debezium é o conector comum
em banco relacional. A ordem importa. Aplicar um update antigo depois de um
novo desfaz a verdade. O consumidor guarda a posição lida para continuar
depois da queda. Snapshot inicial e o fluxo de mudanças têm de se encontrar
sem buraco e sem sobrepor em dobro.

## Marca d'água
No fluxo, a marca d'água diz até onde o evento está completo. Fechar a janela
cedo perde atraso. Kafka guarda offset. Consumir e commitar antes de gravar
perde o evento na queda. Gravar e não commitar reprocessa. Os dois juntos, com
chave idempotente, sobrevivem. Offset não é a hora do negócio. A hora do
negócio é a do evento.

## Orquestração
Airflow dispara tarefa no horário. Dagster modela o ativo: a tabela é o
produto, não o cron. O orquestrador não transforma o dado. A transformação
fica no job. Sensor que espera arquivo sem timeout segura a fila. Um job que
escreve a mesma tabela que outro é incidente. Backfill marca o intervalo.
Falha no meio recomeça do ponto idempotente, não do zero silencioso.

## Spark
Spark entra quando o volume não cabe em SQL no warehouse. Shuffle é o custo
escondido: join e group by movem dado entre nós. A pegadinha é subir Spark
para um milhão de linhas que o warehouse resolveria, e pagar cluster ocioso.
Outra é partição errada que vira um único task gigante. O plano se lê.
Produção não é o notebook que ficou aberto.

## Linhagem
Linhagem diz de onde a coluna veio e quais jobs a tocaram. Sem isso, um número
estranho não volta até a origem. Linhagem não corrige o dado. Ela mostra onde
investigar. Documento que não sai do código fica velho no primeiro ajuste.
Catálogo sem ligação com o job é uma lista de nomes.

## Métrica
Métrica é a conta com nome, grão e filtros. Receita é o que entra, o que se
estorna e em que momento conta. Duas equipes com o mesmo nome e fórmulas
diferentes geram reunião. A definição fica junto da tabela publicada. Camada
semântica só ajuda se existir uma definição, não uma por painel. Mudar a
fórmula sem versão reescreve o passado em silêncio.

## Backfill
Backfill reaplica a regra no passado. Janela longa segura o relatório. Janela
curta publica cedo e corrige tarde. Backfill grande precisa de limite de
intervalo para não derrubar o armazém. A pegadinha é clicar backfill sem
intervalo e reprocessar o ano. Outra é mudar a fórmula e o backfill reescrever
a história que o financeiro já fechou. Versão da métrica existe para isso.

## Reconciliação
Reconciliação conta a origem e o destino no mesmo grão e no mesmo intervalo.
Diferença de uma linha é melhor do que confiança. A comparação usa a chave de
negócio, não a quantidade solta, porque duas duplicatas e uma falta fecham a
conta. Sem reconciliação, o incremental mente por meses. O número fica ao lado
da métrica, não num caderno.

## Exclusão na origem
Origem que apaga a linha some do incremental se a carga só olha o que chegou.
Soft delete com data de exclusão permite tirar do ouro. Hard delete exige CDC
ou uma varredura que compare chaves. Ignorar a exclusão deixa o cliente
cancelado ainda na receita. A regra diz se o histórico permanece ou se a linha
sai da métrica corrente.

## Custo
Warehouse cobra pelo que se lê. SELECT estrela no ouro, todo dia, no painel
que ninguém abre, é custo invisível. Materializar a métrica do dia evita
repetir o scan. Partição que a consulta não poda, porque o filtro está na
coluna errada, lê o ano inteiro. Ambiente de desenvolvimento não compete com o
relatório das nove. Autoscaling da API não cura consulta ruim.

## Acesso e dado pessoal
Dado pessoal não fica em tabela aberta. Máscara ou agregação serve o
relatório. A linha identificável fica em conjunto restrito. Copiar a tabela
para um arquivo local quebra a regra mesmo com o warehouse certo. Ambiente de
teste não usa cópia integral de produção sem anonimizar. Permissão por tabela
publicada é parte do caminho, não um ajuste final.

## Tabela larga
Uma tabela larga junta fato e atributo para a ferramenta ler fácil. Ela
acelera um painel e esconde a definição. Serve como produto final, não como
única cópia. Sem o fato por baixo, mudar o grão obriga reescrever o painel
inteiro. A tabela larga também duplica número se o join multiplica linha antes
da soma.

## O que o sênior recusa
Recusa métrica sem grão. Recusa job que não pode rodar duas vezes. Recusa
publicar antes do teste. Recusa notebook como agenda de produção. Recusa
partição por id de usuário. Recusa backfill sem intervalo. Recusa dois jobs
escrevendo a mesma tabela. Recusa cópia de produção no laptop. O critério cabe
numa página. O resto é ferramenta nova.
