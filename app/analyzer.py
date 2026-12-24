from functools import lru_cache
from groq import APIStatusError, Groq, GroqError
from dotenv import load_dotenv
import logging
import os

load_dotenv()

logging.basicConfig(level=logging.INFO)
log = logging.getLogger(__name__)

MODELO_PADRAO = "openai/gpt-oss-120b"

class AnaliseIndisponivelError(RuntimeError):
    """A IA não conseguiu gerar a análise."""

# Criado no primeiro uso para que a API suba mesmo sem GROQ_API_KEY
@lru_cache
def obter_cliente() -> Groq:
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise AnaliseIndisponivelError("GROQ_API_KEY não configurada")
    return Groq(api_key=api_key)

def analisar_dados(resumo: dict) -> str:
    prompt = f"""Você é um analista de dados sênior.
Com base nos dados de vendas abaixo, gere uma análise executiva profissional.

DADOS:
- Período coberto: {resumo['periodo']['inicio']} a {resumo['periodo']['fim']}
- Total de vendas: R$ {resumo['total_vendas']:,.2f}
- Ticket médio por transação: R$ {resumo['ticket_medio']:,.2f}
- Produto mais vendido (em unidades): {resumo['produto_mais_vendido']}
- Vendedor destaque: {resumo['vendedor_destaque']}
- Região líder: {resumo['regiao_lider']}
- Vendas por categoria: {resumo['total_por_categoria']}
- Vendas por mês: {resumo['total_por_mes']}
- Variação sobre o mês anterior (%): {resumo['variacao_mensal']}
- Participação no total de vendas, até 5 maiores de cada (%): {resumo['participacao_percentual']}

O primeiro e o último mês podem estar incompletos: confira o período coberto e não trate
um mês parcial como queda ou crescimento. Mês sem variação não tem base de comparação.
Use os percentuais informados, sem calcular outros.

Sua análise deve conter:
1. Resumo executivo (2-3 linhas)
2. Pontos de atenção (o que preocupa nos dados)
3. Oportunidades identificadas
4. Recomendações concretas (3 ações específicas)

Seja direto e profissional. Sem introduções genéricas."""

    cliente = obter_cliente()
    try:
        response = cliente.chat.completions.create(
            model=os.getenv("GROQ_MODEL", MODELO_PADRAO),
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3
        )
    except APIStatusError as erro:
        raise AnaliseIndisponivelError(f"A Groq recusou a análise (status {erro.status_code})") from erro
    except GroqError as erro:
        raise AnaliseIndisponivelError("Não foi possível se comunicar com a Groq") from erro

    if response.usage:
        log.info(f"Tokens usados na análise: {response.usage.total_tokens}")

    analise = response.choices[0].message.content
    if not analise:
        raise AnaliseIndisponivelError("A Groq retornou uma análise vazia")
    return analise