"""Fallbacks pré-validados quando o LLM esgota tentativas por slot."""


def quiz_fallback_question(quiz_id: str, slot: int) -> dict:
    """Pergunta de quiz pré-validada (mesmo tema do plano da sessão)."""
    import main as eng

    sessions = eng.load_sessions()
    meta = sessions.get(f"{quiz_id}:meta") or {}
    plan = meta.get("quiz_plan") or {}
    area = str(plan.get("area") or meta.get("area") or "ai-engineer")
    spec = eng.AREAS.get(area) or eng.AREAS["ai-engineer"]
    topics = spec["topics"]
    index = int(slot) % len(topics)
    topic, _query = topics[index]
    stems = [
        (
            f"Considerando {topic}, qual atitude o sistema deve tomar ao detectar entrada inválida "
            "antes de persistir ou responder ao cliente?"
        ),
        (
            f"No contexto de {topic}, o que acontece se duas requisições concorrentes alteram o mesmo "
            "registro sem controle de versão?"
        ),
        (
            f"Em {topic}, qual prática reduz regressões ao alterar comportamento já em produção?"
        ),
        (
            f"Sobre {topic}, qual sinal indica que o contrato entre componentes deixou de ser compatível?"
        ),
        (
            f"Em {topic}, qual trade-off é mais aceitável quando a latência sobe mas a consistência é crítica?"
        ),
    ]
    choices_bank = [
        [
            "Validar na borda, rejeitar com erro explícito e não commitar estado parcial.",
            "Aceitar qualquer entrada e corrigir depois em job noturno.",
            "Repetir a operação em loop até o timeout estourar.",
            "Desligar validação para manter throughput.",
        ],
        [
            "Última escrita vence sem aviso, mesmo perdendo atualizações.",
            "Concorrência otimista com versão ou ETag e conflito tratado.",
            "Bloquear todo o serviço até uma das requisições desistir.",
            "Duplicar o registro para cada requisição.",
        ],
        [
            "Testes de regressão e contrato antes do deploy.",
            "Deploy direto em produção sem observabilidade.",
            "Remover testes para acelerar o release.",
            "Mudar API sem versionamento.",
        ],
        [
            "Clientes antigos passam a receber erros estruturados de compatibilidade.",
            "Nada muda até alguém reclamar manualmente.",
            "Logs são apagados para economizar disco.",
            "Campos obrigatórios viram opcionais silenciosamente.",
        ],
        [
            "Sacrificar um pouco de latência para manter consistência forte.",
            "Retornar sempre HTTP 200 mesmo em falha.",
            "Ignorar filas e processar tudo de forma síncrona.",
            "Remover autenticação para ganhar velocidade.",
        ],
    ]
    question = stems[index]
    choices = choices_bank[index]
    return {
        "id": str(slot + 1),
        "characteristic": topic,
        "question": question,
        "choices": choices,
        "correct": 0,
    }


def lab_fallback_brief(quiz_id: str, _slot: int = 0) -> dict:
    """Mini laboratório mínimo quando o prazo da fase estoura."""
    import main as eng

    sessions = eng.load_sessions()
    meta = sessions.get(f"{quiz_id}:meta") or {}
    area = str(meta.get("area") or "fullstack")
    label = eng.AREAS.get(area, eng.AREAS["fullstack"])["label"]
    selected = [str(value).strip() for value in (meta.get("languages") or []) if str(value).strip()]
    language = selected[0] if selected else "Python"
    extension = {
        "javascript": "js", "typescript": "ts", "java": "java", "go": "go",
        "c#": "cs", "rust": "rs", "sql": "sql",
    }.get(language.lower(), "py")
    return {
        "title": "Total do carrinho e taxa de entrega",
        "language": language,
        "scenario": f"Uma loja online da trilha {label} precisa calcular o valor dos pedidos antes de cobrar o cliente.",
        "brief": "Implemente calcular_subtotal(itens). Cada item tem preco_centavos e quantidade. Retorne a soma de preco_centavos × quantidade para todos os itens. Comece com o arquivo vazio.",
        "client": {
            "sistema": "Checkout de uma loja online",
            "o_que_o_cliente_quer": "Calcular corretamente o subtotal do carrinho antes do pagamento.",
            "desafio": "Somar o preço de cada produto multiplicado pela quantidade, sem erros de arredondamento.",
            "uso_no_mundo_real": "Exibir o valor dos itens no checkout antes de frete e pagamento.",
        },
        "examples": [
            {"input": "[{preco_centavos: 1250, quantidade: 2}, {preco_centavos: 500, quantidade: 1}]", "output": "3000", "reasoning": "1250 × 2 + 500 × 1 = 3000 centavos."},
            {"input": "[]", "output": "0", "reasoning": "Um carrinho sem itens tem subtotal zero."},
        ],
        "change": "A loja agora cobra delivery_fee_centavos apenas quando o subtotal fica abaixo de 5000 centavos. Adapte calcular_subtotal(itens, delivery_fee_centavos) para retornar subtotal mais a taxa quando ela se aplica.",
        "change_acceptance": ["A taxa é somada quando o subtotal é menor que 5000 centavos.", "A taxa não é somada a partir de 5000 centavos."],
        "change_revealed": False,
        "change_completed": False,
        "pieces": [{"name": "Subtotal do carrinho", "file": f"main.{extension}", "function": "calcular_subtotal", "variables": ["itens"], "must": "retorna a soma de preço em centavos multiplicado pela quantidade"}],
        "acceptance": ["Cada preço é expresso em centavos.", "O subtotal é a soma de preço × quantidade."],
        "tests": [
            {"file": f"main.{extension}", "function": "calcular_subtotal", "args": [[{"preco_centavos": 1250, "quantidade": 2}, {"preco_centavos": 500, "quantidade": 1}]], "expected": 3000},
            {"file": f"main.{extension}", "function": "calcular_subtotal", "args": [[]], "expected": 0},
            {"file": f"main.{extension}", "function": "calcular_subtotal", "args": [[{"preco_centavos": 299, "quantidade": 3}]], "expected": 897},
        ],
        "change_tests": [
            {"file": f"main.{extension}", "function": "calcular_subtotal", "args": [[{"preco_centavos": 1000, "quantidade": 3}], 500], "expected": 3500},
            {"file": f"main.{extension}", "function": "calcular_subtotal", "args": [[{"preco_centavos": 3000, "quantidade": 2}], 500], "expected": 6000},
            {"file": f"main.{extension}", "function": "calcular_subtotal", "args": [[], 500], "expected": 500},
        ],
        "chat": [],
        "files": [],
    }


def debug_fallback_task(slot: int, language: str = "python") -> dict:
    lang = language or "python"
    return {
        "id": f"d{slot + 1}",
        "language": lang,
        "filename": f"desafio_{slot + 1}.{ 'py' if lang == 'python' else 'txt'}",
        "topic": "depuração lógica",
        "client": {
            "pedido_do_cliente": "O cliente precisa que a função devolva o dobro do valor recebido em todos os casos válidos.",
            "contexto_do_sistema": "Função usada no checkout para calcular quantidade final após ajuste promocional.",
        },
        "examples": [
            {"input": "2", "output": "4", "reasoning": "2 * 2 = 4"},
            {"input": "0", "output": "0", "reasoning": "0 * 2 = 0"},
        ],
        "edge_cases": [
            {"situacao": "entrada vazia", "input": "", "output": "0"},
            {"situacao": "nulo", "input": "None", "output": "0"},
            {"situacao": "negativo", "input": "-3", "output": "-6"},
        ],
        "code": "def dobrar(x):\n    return x\n",
        "tests": [
            {"function": "dobrar", "args": [2], "expected": 4},
            {"function": "dobrar", "args": [0], "expected": 0},
            {"function": "dobrar", "args": [-3], "expected": -6},
        ],
        "function": "dobrar",
    }
