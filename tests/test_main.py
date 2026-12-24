import io
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Event

import pytest
from fastapi.testclient import TestClient
from openpyxl import Workbook

from app import main
from app.analyzer import AnaliseIndisponivelError

CABECALHO = "data,produto,categoria,vendedor,regiao,quantidade,preco_unitario\n"
CSV_VALIDO = (CABECALHO + "2024-01-10,A,X,Ana,Sul,2,10.5\n").encode()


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


def test_aceita_extensao_maiuscula(cliente: TestClient):
    resposta = cliente.post("/analisar", files={"file": ("VENDAS.CSV", CSV_VALIDO)})

    assert resposta.status_code == 200


def test_analisa_planilha_excel(cliente: TestClient):
    planilha = Workbook()
    planilha.active.append(CABECALHO.strip().split(","))
    planilha.active.append(["05/03/2024", "A", "X", "Ana", "Sul", 2, 10.5])
    arquivo = io.BytesIO()
    planilha.save(arquivo)

    resposta = cliente.post("/analisar", files={"file": ("Vendas.XLSX", arquivo.getvalue())})

    assert resposta.status_code == 200
    assert resposta.json()["resumo"]["total_por_mes"] == {"2024-03": 21.0}


def test_planilha_corrompida_retorna_400(cliente: TestClient):
    resposta = cliente.post("/analisar", files={"file": ("vendas.xlsx", CSV_VALIDO)})

    assert resposta.status_code == 400
    assert "planilha" in resposta.json()["detail"]


def test_rejeita_outra_extensao(cliente: TestClient):
    resposta = cliente.post("/analisar", files={"file": ("vendas.xls", CSV_VALIDO)})

    assert resposta.status_code == 400


@pytest.mark.parametrize(("excedente", "status"), [(0, 200), (1, 413)])
def test_limita_tamanho_do_arquivo(
    cliente: TestClient, monkeypatch: pytest.MonkeyPatch, excedente: int, status: int
):
    monkeypatch.setattr(main, "TAMANHO_MAXIMO_BYTES", len(CSV_VALIDO) - excedente)

    resposta = cliente.post("/analisar", files={"file": ("vendas.csv", CSV_VALIDO)})

    assert resposta.status_code == status


def test_envios_seguidos_geram_arquivos_diferentes(cliente: TestClient):
    respostas = [cliente.post("/analisar", files={"file": ("vendas.csv", CSV_VALIDO)}) for _ in range(3)]

    assert len({resposta.json()["arquivo_gerado"] for resposta in respostas}) == 3


def falhar_com(erro: Exception) -> Callable[[dict], str]:
    def analisar(resumo: dict) -> str:
        raise erro

    return analisar


@pytest.mark.parametrize(
    ("erro", "status", "detalhe"),
    [
        (AnaliseIndisponivelError("Groq fora do ar"), 502, "Groq fora do ar"),
        (RuntimeError("/caminho/interno"), 500, "Erro interno ao gerar o relatório"),
    ],
)
def test_separa_erros_da_ia_e_internos(
    cliente: TestClient, monkeypatch: pytest.MonkeyPatch, erro: Exception, status: int, detalhe: str
):
    monkeypatch.setattr(main, "analisar_dados", falhar_com(erro))

    resposta = cliente.post("/analisar", files={"file": ("vendas.csv", CSV_VALIDO)})

    assert resposta.status_code == status
    assert resposta.json() == {"detail": detalhe}
    assert not Path("relatorios").exists()


def test_health_responde_durante_a_analise(cliente: TestClient, monkeypatch: pytest.MonkeyPatch):
    iniciou, liberar = Event(), Event()

    def analise_lenta(resumo: dict) -> str:
        iniciou.set()
        # O tempo limite evita que o teste trave se a análise bloquear a API
        return "liberada" if liberar.wait(timeout=5) else "bloqueou a API"

    monkeypatch.setattr(main, "analisar_dados", analise_lenta)

    with cliente, ThreadPoolExecutor() as executor:
        analise = executor.submit(cliente.post, "/analisar", files={"file": ("vendas.csv", CSV_VALIDO)})
        assert iniciou.wait(timeout=5)
        assert cliente.get("/health").status_code == 200
        liberar.set()

        assert analise.result().json()["analise"] == "liberada"
