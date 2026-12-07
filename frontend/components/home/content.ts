export const tracks = [
  {
    mark: "</>",
    name: "FullStack",
    slug: "fullstack",
    text: "Interface, API e o contrato entre os dois. Do clique ao dado, com critério.",
    meta: "45 min · 8 desafios",
    asks: "O que a tela promete e o que a API cumpre.",
    concepts: ["Contrato da API e códigos HTTP", "Validação nos dois lados", "Autenticação e o que o navegador pode guardar", "Estado da tela contra o que já foi salvo"],
    code: "Cinco códigos nas linguagens que você escolher: pedido, resposta, erro e o que não pode quebrar no meio.",
  },
  {
    mark: "{λ}",
    name: "AI",
    slug: "ai-engineer",
    text: "Contexto, modelo e a decisão que sai disso. Sem mágica, com responsabilidade.",
    meta: "40 min · 6 desafios",
    asks: "Quando o modelo responde e quando o sistema é que decide.",
    concepts: ["Prompt, RAG e fine-tune", "Alucinação e o que fazer sem fonte", "Embedding e busca híbrida", "Ferramenta, agente e guardrail"],
    code: "Cinco códigos nas linguagens que você escolher, no cenário da área: contexto, chamada e o caso em que a saída não pode passar.",
  },
  {
    mark: "[db]",
    name: "Data Engineer",
    slug: "data",
    text: "Pipeline, modelo e qualidade do dado. O que chega, o que fica, o que mente.",
    meta: "50 min · 7 desafios",
    asks: "O que entra no pipeline e o que já é mentira no relatório.",
    concepts: ["ETL, lote e fluxo", "Qualidade, esquema e partição", "Carga incremental e idempotência", "Métrica, atraso e deduplicação"],
    code: "Cinco códigos nas linguagens que você escolher: carga, checagem e o caso que não pode publicar.",
  },
];

export const faqs = [
  {
    q: "Preciso dominar a trilha inteira?",
    a: "Não. A avaliação olha como você enfrenta o que não está decorado: o critério, o teste e o próximo passo.",
  },
  {
    q: "O que entra na nota?",
    a: "Raciocínio, qualidade da entrega e contexto da decisão. Não é um quiz de sintaxe nem um ranking de currículo.",
  },
  {
    q: "Quanto tempo leva?",
    a: "Entre 40 e 50 minutos, no seu ritmo. O desafio inteiro fica visível desde o começo.",
  },
  {
    q: "Posso refazer?",
    a: "Sim. Cada tentativa fica registrada para você comparar a evolução, não para te punir por tentar de novo.",
  },
];

export const slides = ["topo", "trilhas", "como", "resultado", "principios", "comecar"] as const;
