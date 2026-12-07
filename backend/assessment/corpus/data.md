# Data Engineer

## O que é data engineer
Data engineer constrói o caminho do dado, da origem até a tabela que alguém consulta com confiança. O trabalho é contrato, carga que pode rodar de novo, qualidade antes de publicar e um dono para cada tabela. Entregar arquivo não é entregar número. O número precisa de grão, prazo e um jeito de explicar de onde veio.

## Tipos de data engineer
O de analytics modela o warehouse e a métrica que o negócio lê. O de plataforma cuida de orquestração, permissão, custo e o caminho padrão dos times. O de streaming mantém evento, ordem e atraso curto. O analytics engineer, muitas vezes com dbt, fica mais perto da transformação e do teste da tabela publicada. Os quatro falham do mesmo jeito quando ninguém define o grão.

## Qualidades que se esperam
A pessoa nomeia a chave do evento, o que conta como duplicata e o que acontece se o job rodar duas vezes. Ela separa bruto, limpo e publicado. Ela escreve a regra de qualidade que segura a publicação. Ela sabe qual coluna a consulta filtra e particiona por esse eixo. Ela explica uma métrica em uma frase: o que entra, o que sai e o grão.

## O que quase todo mundo esquece
Esquece o dado atrasado que chega depois do fechamento. Esquece que retry duplica soma. Esquece a definição da métrica e deixa dois times com o mesmo nome e contas diferentes. Esquece evolução de esquema. Esquece que teste com dado limpo não protege a carga real. Esquece dado pessoal copiado para um notebook fora do controle. Esquece o backfill, que reescreve o passado se a fórmula muda em silêncio.

## ETL e ELT
ETL transforma antes de gravar no destino. Cabe quando o destino não deve ver dado sujo ou sensível. ELT grava o bruto e transforma dentro do armazém. Cabe quando a regra muda seguido e o armazém aguenta o processamento. Os dois precisam de carga que rode de novo sem duplicar. A moda do ELT não dispensa a camada bruta imutável.

## Lote e fluxo
Lote processa uma janela, como o dia fechado. É mais simples de recomputar. Fluxo processa o evento conforme chega e serve quando a decisão não espera o fechamento. Kafka é a fila durável típica. Flink ou consumidores com estado processam o fluxo. Misturar lote e fluxo sem marcar o que já foi aplicado gera conta duplicada. A chave de deduplicação é a mesma nos dois.

## Lake, warehouse e lakehouse
Data lake guarda o dado no formato de chegada, barato e flexível, com menos garantia. Warehouse guarda tabela modelada para consulta e métrica. Lakehouse tenta os dois no mesmo armazenamento, com transação e esquema por cima do arquivo. O lake não substitui o relatório. Relatório de negócio lê o modelo, não o arquivo cru. Snowflake, BigQuery, Redshift e Databricks são destinos comuns. A escolha não corrige métrica sem dono.

## Modelagem dimensional
Fato é o evento medido: venda, clique, falha de job. Dimensão é o contexto: cliente, produto, data. A métrica sai do fato. O filtro sai da dimensão. Misturar os dois numa tabela só repete texto e dificulta a soma. O grão do fato é a primeira decisão. Grão errado não se conserta na ferramenta de visualização. Data vault separa hub, link e satellite quando a origem muda muito e a integração é o problema. Kimball continua mais legível para a métrica de negócio.

## Tabela larga
Uma tabela larga junta fato e atributo para uma ferramenta ler mais fácil. Ela acelera um painel e esconde a definição. Serve como produto final, não como única cópia. Sem o fato por baixo, mudar o grão obriga reescrever o painel inteiro. A tabela larga também duplica número se o join multiplica linha antes da soma.

## Carga incremental
Carga incremental traz o que mudou desde o último marco. Sem marco, o job reprocessa tudo ou perde linha nova. O marco tem de andar para a frente. Relógio que volta atrás reprocessa ou pula. Reprocessar um dia apaga aquela partição antes de gravar de novo. Marca de carga, a hora em que o job rodou, não substitui a hora do evento.

## Idempotência
Um job idempotente, rodado duas vezes com a mesma entrada, deixa o destino igual. O orquestrador repete depois de falha. Inserir sem chave de negócio duplica. A escrita usa a chave do evento ou substitui a partição daquele intervalo. Merge sem chave é append com outro nome. A pessoa que opera de madrugada vai rodar de novo. O job tem de aguentar.

## Qualidade
Nulo, duplicado, tipo errado e valor fora do intervalo mentem no relatório. A checagem roda antes de publicar. Publicar e avisar depois já entregou número errado. Uma regra tem coluna, limite e a ação: segurar a tabela. Teste de volume pega a carga que veio vazia. Teste de referência pega a chave que não existe na dimensão. Ferramenta não substitui a regra. Great Expectations, Soda ou testes do dbt só valem se a falha bloqueia.

## Esquema e contrato
Esquema é nome, tipo e obrigatoriedade. Mudar tipo ou apagar coluna quebra quem lê. Evolução compatível adiciona coluna opcional. Evolução incompatível pede versão nova e prazo. Contrato de dado avisa o produtor antes de quebrar o consumidor. Schema registry no evento faz o mesmo para fluxo. Combinar no chat não é contrato.

## Partição
Partição corta a tabela por um eixo, em geral a data do evento. A consulta que filtra esse eixo lê menos arquivo. Particionar por identificador de alta cardinalidade espalha arquivo demais. O eixo da partição é o eixo do filtro mais comum. Partição sem poda, porque o filtro usa outra coluna, só aumenta arquivo. Clustering ou ordenação ajuda o filtro secundário.

## Dimensão que muda
Atributo de dimensão muda: plano, endereço, nome. Sobrescrever perde o que era verdade na data do fato. Versão com início e fim deixa a venda apontar para o plano daquele dia. Sem intervalo, o relatório mistura o plano atual com a venda antiga. Tipo 1 sobrescreve de propósito quando o histórico não importa. Tipo 2 guarda a história. A escolha é do negócio, não do framework.

## CDC
CDC lê a mudança na origem, não a tabela inteira. Serve para réplica perto do tempo real. A ordem importa. Aplicar um update antigo depois de um novo desfaz a verdade. O consumidor guarda a posição lida para continuar depois da queda. Snapshot inicial e o fluxo de mudanças têm de se encontrar sem buraco e sem sobrepor em dobro. Debezium é o conector comum em banco relacional.

## Orquestração
Airflow, Dagster e Prefect disparam jobs na ordem das dependências e repetem o que falhou. O orquestrador não transforma o dado. A transformação fica no job, muitas vezes em SQL com dbt ou em Spark. Um grafo sem dono faz dois jobs escreverem o mesmo lugar. Cada tabela publicada tem um job responsável. Horário sem dependência publica tabela vazia quando a origem atrasa.

## Transformação
dbt organiza SQL, teste e documentação junto do modelo. Spark entra quando o volume não cabe num warehouse só com SQL. A transformação declarada em versão vale mais do que notebook editado à mão. Notebook explora. Produção roda código revisado. A mesma lógica em dois lugares, no notebook e no job, diverge na primeira correção.

## Linhagem
Linhagem diz de onde a coluna veio e quais jobs a tocaram. Sem isso, um número estranho não volta até a origem. Linhagem não corrige o dado. Ela mostra onde investigar. Documento que não sai do código fica velho no primeiro ajuste. Catálogo sem ligação com o job é uma lista de nomes.

## Dado atrasado e backfill
Evento atrasado chega depois do fechamento. Ignorar mente. Reabrir a partição daquele dia e recalcular é o caminho. Janela longa segura o relatório. Janela curta publica cedo e corrige tarde. Backfill reaplica a regra no passado. Mudar a fórmula sem versão nova reescreve a história em silêncio. Backfill grande precisa de limite de intervalo para não derrubar o armazém.

## Deduplicação
A mesma linha chega duas vezes por retry. A chave é a do evento, não a hora de carga. Ficar com a cópia mais nova exige relógio do evento. Ficar com as duas infla soma. A regra é a mesma em lote e em fluxo. Deduplicar só na ferramenta de painel esconde o erro e deixa a tabela publicada errada para o próximo consumidor.

## Métrica
Métrica é a conta com nome, grão e filtros. Receita não é um sentimento. É o que entra, o que se estorna e em que momento conta. Duas equipes com o mesmo nome e fórmulas diferentes geram reunião. A definição fica junto da tabela publicada. Camada semântica, como MetricFlow ou o modelo da ferramenta de BI, só ajuda se existir uma definição, não uma por painel.

## Acesso e dado pessoal
Dado pessoal não fica em tabela aberta. Máscara ou agregação serve o relatório. A linha identificável fica em conjunto restrito. Copiar a tabela para um arquivo local quebra a regra mesmo com o warehouse certo. Ambiente de teste não usa cópia integral de produção sem anonimizar. Permissão por tabela publicada é parte do caminho do dado, não um ajuste final.

## Medalhão
Bronze guarda o bruto, o mais perto da origem, sem regra de negócio. Prata limpa tipo, deduplica e dá nome estável. Ouro publica o grão e a métrica que o negócio lê. Pular para o ouro direto esconde a origem e impede reprocessar quando a regra muda. Corrigir número só no painel deixa a próxima pessoa lendo o ouro errado. A correção volta para a transformação versionada.

## Grão e junção que multiplica
O grão é o que uma linha representa: um pedido, um item, um dia por cliente. Somar depois de um join que multiplica linha infla a métrica. A pegadinha clássica é juntar fato de venda com uma dimensão que tem várias versões e contar a venda duas vezes. A soma acontece no grão certo, antes do join que abre atributo. Teste de grão conta a chave e compara com a origem.

## Chave substituta e chave natural
Chave natural é o código que o negócio já usa, como o pedido. Ela muda de formato e às vezes se reaproveita. Chave substituta é o inteiro do armazém e não sai na conversa com o cliente. As duas têm papel. Usar só a substituta impede reconciliar com a origem. Usar só a natural quebra quando o código é reutilizado. A ponte entre elas fica na dimensão.

## Marca d'água e atraso
No fluxo, a marca d'água diz até onde o evento está completo. Fechar a janela antes da marca publica cedo. Evento atrasado cai fora e some se não houver política de atraso. Kafka guarda offset. Consumir e commitar antes de gravar perde o evento na queda. Gravar e não commitar reprocessa. Os dois juntos, com chave idempotente, sobrevivem. Offset não é a hora do negócio.

## Compatibilidade de esquema
Avro, Protobuf e o registry decidem se um produtor novo pode falar com um consumidor velho. Compatibilidade para trás deixa o consumidor antigo ler o evento novo. Apagar campo ou mudar tipo quebra. Coluna nova no warehouse segue a mesma regra: adicionar é compatível, renomear não é. Schema combinado no chat diverge do que o job lê na sexta à noite.

## Incremental no dbt
Incremental de append duplica quando o job repete o dia. Merge pela chave do evento substitui. Delete e insert da partição também, se a partição for o dia do evento e não o dia da carga. A pegadinha é filtrar pela data de execução: o atraso de ontem nunca entra. O predicado usa a data do evento e uma folga para o atraso. Full refresh escondido num modelo grande estoura custo sem ninguém perceber.

## Arquivo pequeno
Muita partição e muito arquivo pequeno fazem a consulta gastar mais tempo abrindo arquivo do que lendo dado. Isso nasce de micro-lote sem compactação. Compactar e agrupar por dia, ou clusterizar pela coluna do filtro, devolve a leitura. Particionar por usuário, que tem cardinalidade alta, é a forma mais comum de chegar nesse estado. Vacuum e optimize fazem parte do job, não são faxina opcional.

## Junção no tempo
Fato antigo tem de ver a dimensão como ela era naquele dia. Juntar pela chave atual cola o plano de hoje na venda de dois anos atrás. O intervalo de início e fim da versão precisa conter a data do fato. Versão sem fim para a linha corrente exige cuidado para não casar com tudo. Tipo 1, que sobrescreve, é escolha consciente quando o histórico não importa. Não é o padrão para atributo que explica o número.

## Quarentena
Linha que falha a regra não entra na tabela publicada e não derruba o lote inteiro, se o negócio aceita parcial. Ela vai para quarentena com o motivo: nulo, tipo, chave órfã. Publicar e avisar depois já contaminou o painel. Reprocessar a quarentena quando a origem corrige faz parte do desenho. Sem dono da quarentena, ela vira cemitério.

## Custo da consulta
Warehouse cobra pelo que se lê. SELECT estrela no ouro, todo dia, no painel que ninguém abre, é o custo invisível. Materializar a métrica do dia evita repetir o scan. Limite de desenvolvimento e warehouse separado de produção impedem o notebook de competir com o relatório das nove. Partição que a consulta não poda, porque o filtro está na coluna errada, lê o ano inteiro.

## Orquestração de verdade
Airflow dispara tarefa no horário. Dagster e equivalentes modelam o ativo: a tabela é o produto, não o cron. Sensor que espera arquivo sem timeout segura a fila. Um job que escreve a mesma tabela que outro é incidente. Backfill marca o intervalo e não reprocessa o ano quando alguém clica sem querer. Falha no meio recomeça do ponto idempotente, não do zero silencioso.

## Reconciliação
Reconciliação conta a origem e o destino no mesmo grão e no mesmo intervalo. Diferença de uma linha é melhor do que confiança. A comparação usa a chave de negócio, não a quantidade solta, porque duas duplicatas e uma falta fecham a conta. Sem reconciliação, o incremental mente por meses. O número da reconciliação fica ao lado da métrica, não num caderno.

## Exclusão na origem
Origem que apaga a linha some do incremental se a carga só olha o que chegou. Soft delete com data de exclusão permite tirar do ouro. Hard delete exige CDC ou uma varredura que compare chaves. Ignorar a exclusão deixa o cliente cancelado ainda na receita. A regra de negócio diz se o histórico permanece ou se a linha sai da métrica corrente.
