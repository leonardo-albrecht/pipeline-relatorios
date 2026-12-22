from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import main

CABECALHO = "data,produto,categoria,vendedor,regiao,quantidade,preco_unitario\n"


@pytest.fixture
def cliente(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> TestClient:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(main, "analisar_dados", lambda resumo: "Análise simulada")
    return TestClient(main.app)


def test_analisa_csv_valido(cliente: TestClient):
    csv = CABECALHO + "05/03/2024,A,X,Ana,Sul,2,10.5\n"

    resposta = cliente.post("/analisar", files={"file": ("vendas.csv", csv.encode())})

    assert resposta.status_code == 200
    corpo = resposta.json()
    assert corpo["analise"] == "Análise simulada"
    assert corpo["resumo"]["total_por_mes"] == {"2024-03": 21.0}
    assert "Análise simulada" in Path(corpo["arquivo_gerado"]).read_text(encoding="utf-8")


def test_csv_invalido_retorna_400_e_nao_gera_relatorio(cliente: TestClient):
    csv = CABECALHO + "2024-01-10,A,X,Ana,Sul,-5,10\n"

    resposta = cliente.post("/analisar", files={"file": ("vendas.csv", csv.encode())})

    assert resposta.status_code == 400
    assert "linha 2 (quantidade)" in resposta.json()["detail"]
    assert not Path("relatorios").exists()
