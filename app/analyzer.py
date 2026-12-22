from functools import lru_cache
from groq import Groq
from dotenv import load_dotenv
import logging
import os

load_dotenv()

logging.basicConfig(level=logging.INFO)
log = logging.getLogger(__name__)

MODELO_PADRAO = "openai/gpt-oss-120b"

# Criado no primeiro uso para que a API suba mesmo sem GROQ_API_KEY
@lru_cache
def obter_cliente() -> Groq:
    return Groq(api_key=os.getenv("GROQ_API_KEY"))

def analisar_dados(resumo: dict) -> str:
    prompt = f"""Você é um analista de dados sênior.
Com base nos dados de vendas abaixo, gere uma análise executiva profissional.

DADOS:
- Total de vendas: R$ {resumo['total_vendas']:,.2f}
- Ticket médio por transação: R$ {resumo['ticket_medio']:,.2f}
- Produto mais vendido: {resumo['produto_mais_vendido']}
- Vendedor destaque: {resumo['vendedor_destaque']}
- Região líder: {resumo['regiao_lider']}
- Vendas por categoria: {resumo['total_por_categoria']}
- Vendas por mês: {resumo['total_por_mes']}

Sua análise deve conter:
1. Resumo executivo (2-3 linhas)
2. Pontos de atenção (o que preocupa nos dados)
3. Oportunidades identificadas
4. Recomendações concretas (3 ações específicas)

Seja direto e profissional. Sem introduções genéricas."""

    response = obter_cliente().chat.completions.create(
        model=os.getenv("GROQ_MODEL", MODELO_PADRAO),
        messages=[{"role": "user", "content": prompt}],
        temperature=0.3
    )

    log.info(f"Tokens usados na análise: {response.usage.total_tokens}")
    return response.choices[0].message.content