import json
from collections.abc import Callable

import httpx
import pytest
from groq import Groq

from app import analyzer
from app.analyzer import AnaliseIndisponivelError, analisar_dados

RESUMO = {
    "periodo": {"inicio": "2024-01-10", "fim": "2024-02-11"},
    "total_vendas": 51.0,
    "ticket_medio": 25.5,
    "produto_mais_vendido": "Mouse",
    "vendedor_destaque": "Bia",
    "regiao_lider": "Norte",
    "total_por_categoria": {"Periféricos": 51.0},
    "total_por_mes": {"2024-01": 21.0, "2024-02": 30.0},
    "variacao_mensal": {"2024-02": 42.9},
    "participacao_percentual": {"produto": {"Teclado": 58.8, "Mouse": 41.2}},
}


def simular_groq(monkeypatch: pytest.MonkeyPatch, responder: Callable[[httpx.Request], httpx.Response]) -> None:
    http_client = httpx.Client(transport=httpx.MockTransport(responder))
    cliente = Groq(api_key="teste", max_retries=0, http_client=http_client)
    monkeypatch.setattr(analyzer, "obter_cliente", lambda: cliente)


def resposta_da_groq(conteudo: str) -> httpx.Response:
    mensagem = {"role": "assistant", "content": conteudo}
    return httpx.Response(200, json={
        "id": "1",
        "object": "chat.completion",
        "created": 1,
        "model": "modelo",
        "choices": [{"index": 0, "finish_reason": "stop", "message": mensagem}],
    })


def test_envia_resumo_ao_modelo_configurado(monkeypatch: pytest.MonkeyPatch):
    requisicoes: list[dict] = []

    def responder(requisicao: httpx.Request) -> httpx.Response:
        requisicoes.append(json.loads(requisicao.content))
        return resposta_da_groq("Análise")

    simular_groq(monkeypatch, responder)
    monkeypatch.setenv("GROQ_MODEL", "modelo-configurado")

    assert analisar_dados(RESUMO) == "Análise"
    assert requisicoes[0]["model"] == "modelo-configurado"
    prompt = requisicoes[0]["messages"][0]["content"]
    assert "2024-01-10 a 2024-02-11" in prompt
    assert "Produto mais vendido (em unidades): Mouse" in prompt
    assert "{'2024-02': 42.9}" in prompt
    assert "{'Teclado': 58.8, 'Mouse': 41.2}" in prompt


def test_informa_status_quando_a_groq_recusa(monkeypatch: pytest.MonkeyPatch):
    simular_groq(monkeypatch, lambda requisicao: httpx.Response(429, json={"error": {"message": "limite"}}))

    with pytest.raises(AnaliseIndisponivelError, match="status 429"):
        analisar_dados(RESUMO)


def test_informa_falha_de_conexao(monkeypatch: pytest.MonkeyPatch):
    def responder(requisicao: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("sem rede", request=requisicao)

    simular_groq(monkeypatch, responder)

    with pytest.raises(AnaliseIndisponivelError, match="comunicar"):
        analisar_dados(RESUMO)


def test_rejeita_analise_vazia(monkeypatch: pytest.MonkeyPatch):
    simular_groq(monkeypatch, lambda requisicao: resposta_da_groq(""))

    with pytest.raises(AnaliseIndisponivelError, match="vazia"):
        analisar_dados(RESUMO)


@pytest.mark.parametrize("chave", [None, ""])
def test_exige_chave_da_groq(monkeypatch: pytest.MonkeyPatch, chave: str | None):
    analyzer.obter_cliente.cache_clear()
    if chave is None:
        monkeypatch.delenv("GROQ_API_KEY", raising=False)
    else:
        monkeypatch.setenv("GROQ_API_KEY", chave)

    with pytest.raises(AnaliseIndisponivelError, match="GROQ_API_KEY não configurada"):
        analisar_dados(RESUMO)
