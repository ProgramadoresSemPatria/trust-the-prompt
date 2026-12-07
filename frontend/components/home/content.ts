export const tracks = [
  {
    mark: "</>",
    name: "FullStack",
    slug: "fullstack",
    text: "Do front ao back. Da ideia à aplicação.",
    topics: "APIs · Interfaces · Arquitetura",
    stack: "React / Node.js / TypeScript",
    meta: "45 min · 8 desafios",
    asks: "O que a tela promete e o que a API cumpre.",
    concepts: ["Contrato da API e códigos HTTP", "Validação nos dois lados", "Autenticação e o que o navegador pode guardar", "Estado da tela contra o que já foi salvo"],
    code: "Cinco códigos nas linguagens que você escolher: pedido, resposta, erro e o que não pode quebrar no meio.",
  },
  {
    mark: "AI_",
    name: "AI",
    slug: "ai-engineer",
    text: "Transforme modelos em soluções reais.",
    topics: "LLMs · Machine Learning · Avaliação",
    stack: "Python / RAG / Modelos",
    meta: "40 min · 6 desafios",
    asks: "Quando o modelo responde e quando o sistema é que decide.",
    concepts: ["Prompt, RAG e fine-tune", "Alucinação e o que fazer sem fonte", "Embedding e busca híbrida", "Ferramenta, agente e guardrail"],
    code: "Cinco códigos nas linguagens que você escolher, no cenário da área: contexto, chamada e o caso em que a saída não pode passar.",
  },
  {
    mark: "[db]",
    name: "Data Engineer",
    slug: "data",
    text: "Dados bem construídos. Decisões melhores.",
    topics: "Pipelines · Modelagem · Qualidade",
    stack: "SQL / Python / Orquestração",
    meta: "50 min · 7 desafios",
    asks: "O que entra no pipeline e o que já é mentira no relatório.",
    concepts: ["ETL, lote e fluxo", "Qualidade, esquema e partição", "Carga incremental e idempotência", "Métrica, atraso e deduplicação"],
    code: "Cinco códigos nas linguagens que você escolher: carga, checagem e o caso que não pode publicar.",
  },
];

export const faqs = [
  {
    q: "Qual trilha devo escolher?",
    a: "Escolha FullStack para desenvolvimento de aplicações, AI para soluções com inteligência artificial ou Data Engineer para construção de plataformas e fluxos de dados.",
  },
  {
    q: "O que devo considerar antes da avaliação?",
    a: "Revise os fundamentos da sua especialidade e prepare-se para explicar seu raciocínio. O foco está na aplicação do conhecimento.",
  },
  {
    q: "Qual é a diferença entre AI e Data Engineer?",
    a: "AI se concentra em modelos e aplicações inteligentes. Data Engineer foca na infraestrutura, transformação e qualidade dos dados que sustentam as soluções.",
  },
];

export const slides = ["topo", "trilhas", "resultado", "comecar"] as const;
