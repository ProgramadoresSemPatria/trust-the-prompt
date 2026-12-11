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
    return {
        "title": f"Laboratório {label}",
        "scenario": "Serviço interno com validação de entrada e resposta JSON.",
        "brief": "Implemente uma função que valida um pedido e devolve status coerente com o contrato da API.",
        "client": {
            "sistema": "Checkout",
            "o_que_o_cliente_quer": "Rejeitar pedidos inválidos sem efeitos colaterais.",
            "desafio": "Manter idempotência em retentativas.",
            "uso_no_mundo_real": "Pagamentos e filas de pedidos.",
        },
        "examples": [
            {"input": "{}", "output": '{"ok": false}', "reasoning": "Entrada vazia falha na validação."},
            {"input": '{"sku": "A1"}', "output": '{"ok": true}', "reasoning": "SKU válido aceito."},
        ],
        "change": "Passar a exigir campo quantidade positivo.",
        "change_acceptance": ["Rejeita quantidade zero ou negativa."],
        "change_revealed": False,
        "pieces": [{"name": "validar", "file": "main.py", "function": "validar_pedido", "must": "retorna dict com chave ok"}],
        "acceptance": ["Função retorna dict com boolean ok."],
        "tests": [{"function": "validar_pedido", "args": [{}], "expected": {"ok": False}}],
        "chat": [],
        "files": [{"name": "main.py", "code": "def validar_pedido(pedido):\n    return {'ok': bool(pedido)}\n"}],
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