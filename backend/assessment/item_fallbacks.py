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


def debug_fallback_task(quiz_id: str, slot: int, language: str = "python") -> dict:
    """Varia desafios de contingência por avaliação; os slots recebem problemas distintos."""
    import random

    challenges = [
        {
            "topic": "mesclagem de intervalos",
            "name": "mesclar_intervalos",
            "request": "Combine intervalos sobrepostos e devolva os intervalos resultantes ordenados pelo início.",
            "context": "Um calendário consolida janelas de indisponibilidade que podem se sobrepor.",
            "example": {"input": "[[1, 3], [2, 6], [8, 10]]", "output": "[[1, 6], [8, 10]]", "reasoning": "Os dois primeiros intervalos se sobrepõem e viram um só."},
            "edge": {"situacao": "nenhum intervalo", "input": "[]", "output": "[]"},
            "py": "def mesclar_intervalos(intervalos):\n    return sorted(intervalos, key=lambda item: item[0])\n",
            "js": "function mesclar_intervalos(intervalos) {\n  return [...intervalos].sort((a, b) => a[0] - b[0]);\n}\n",
            "tests": [
                {"args": [[[1, 3], [2, 6], [8, 10]]], "expected": [[1, 6], [8, 10]]},
                {"args": [[[4, 5], [1, 2]]], "expected": [[1, 2], [4, 5]]},
                {"args": [[[1, 4], [2, 5], [3, 6]]], "expected": [[1, 6]]},
            ],
        },
        {
            "topic": "maior substring sem repetição",
            "name": "maior_substring_unica",
            "request": "Encontre o comprimento da maior substring contígua sem caracteres repetidos.",
            "context": "Um analisador resume o trecho contínuo mais longo de um identificador sem repetição.",
            "example": {"input": "pwwkew", "output": "3", "reasoning": "A substring sem repetição mais longa tem três caracteres, como wke."},
            "edge": {"situacao": "texto vazio", "input": "\"\"", "output": "0"},
            "py": "def maior_substring_unica(texto):\n    return max((texto.count(char) for char in set(texto)), default=0)\n",
            "js": "function maior_substring_unica(texto) {\n  return Math.max(0, ...[...new Set(texto)].map(char => [...texto].filter(item => item === char).length));\n}\n",
            "tests": [
                {"args": ["abcabcbb"], "expected": 3},
                {"args": ["bbbbb"], "expected": 1},
                {"args": ["a"], "expected": 1},
            ],
        },
        {
            "topic": "validação de delimitadores",
            "name": "sequencia_balanceada",
            "request": "Verifique se parênteses, colchetes e chaves estão balanceados e corretamente aninhados.",
            "context": "Um editor valida a estrutura de expressões antes de salvá-las.",
            "example": {"input": "([{}])", "output": "true", "reasoning": "Cada abertura é fechada na ordem inversa correta."},
            "edge": {"situacao": "fechamento fora de ordem", "input": "([)]", "output": "false"},
            "py": "def sequencia_balanceada(texto):\n    abertos = sum(char in '([{' for char in texto)\n    fechados = sum(char in ')]}' for char in texto)\n    return abertos >= fechados\n",
            "js": "function sequencia_balanceada(texto) {\n  const abertos = [...texto].filter(char => '([{'.includes(char)).length;\n  const fechados = [...texto].filter(char => ')]}'.includes(char)).length;\n  return abertos >= fechados;\n}\n",
            "tests": [
                {"args": ["([{}])"], "expected": True},
                {"args": ["([)]"], "expected": False},
                {"args": ["((("], "expected": False},
            ],
        },
        {
            "topic": "menor janela com soma alvo",
            "name": "menor_janela_soma",
            "request": "Para uma lista de inteiros positivos, devolva o menor tamanho de trecho contíguo cuja soma seja pelo menos o alvo; devolva zero se não existir.",
            "context": "Um monitor procura a menor sequência de leituras que acumula o limite definido.",
            "example": {"input": "([2, 3, 1, 2, 4, 3], 7)", "output": "2", "reasoning": "O trecho [4, 3] alcança o alvo com dois valores."},
            "edge": {"situacao": "nenhum trecho alcança o alvo", "input": "([1, 1, 1], 5)", "output": "0"},
            "py": "def menor_janela_soma(valores, alvo):\n    if len(valores) >= 2 and valores[0] + valores[1] >= alvo:\n        return 2\n    return 0\n",
            "js": "function menor_janela_soma(valores, alvo) {\n  return valores.length >= 2 && valores[0] + valores[1] >= alvo ? 2 : 0;\n}\n",
            "tests": [
                {"args": [[2, 3, 1, 2, 4, 3], 7], "expected": 2},
                {"args": [[1, 4, 4], 4], "expected": 1},
                {"args": [[1, 1, 1], 5], "expected": 0},
            ],
        },
    ]
    selected = random.Random(str(quiz_id)).sample(range(len(challenges)), k=2)
    challenge = challenges[selected[slot % len(selected)]]
    lang = (language or "python").strip().lower()
    is_js = lang in {"javascript", "js", "typescript", "ts"}
    extension = "ts" if lang in {"typescript", "ts"} else "js" if is_js else "py"
    code = challenge["js"] if is_js else challenge["py"]
    task = {
        "id": f"d{slot + 1}",
        "language": language or "Python",
        "filename": f"desafio_{slot + 1}.{extension}",
        "topic": challenge["topic"],
        "client": {
            "pedido_do_cliente": challenge["request"],
            "contexto_do_sistema": challenge["context"],
        },
        "examples": [challenge["example"]],
        "edge_cases": [challenge["edge"]],
        "code": code,
        "tests": [{"function": challenge["name"], **test} for test in challenge["tests"]],
        "function": challenge["name"],
    }
    return task
