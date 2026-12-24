import io
import zipfile
from datetime import datetime

import pandas as pd
import pytest
from openpyxl import Workbook
from openpyxl.xml.constants import CONTYPES_NS

from app.pipeline import DadosInvalidosError, carregar_dados, resumir_dados

COLUNAS = ["data", "produto", "categoria", "vendedor", "regiao", "quantidade", "preco_unitario"]
Celula = str | int | float | datetime | None


def montar_planilha(*linhas: list[Celula], cabecalho: list[Celula] = COLUNAS) -> Workbook:
    planilha = Workbook()
    planilha.active.append(cabecalho)
    for linha in linhas:
        planilha.active.append(linha)
    return planilha


def carregar(planilha: Workbook) -> pd.DataFrame:
    arquivo = io.BytesIO()
    planilha.save(arquivo)
    return carregar_dados(arquivo.getvalue(), ".xlsx")


def venda(data: Celula = "2024-01-10", quantidade: Celula = 1, preco: Celula = 10) -> list[Celula]:
    return [data, "A", "X", "Ana", "Sul", quantidade, preco]


def test_gera_o_mesmo_resumo_do_csv():
    csv = ",".join(COLUNAS) + "\n2024-01-10,Café,X,Ana,Sul,2,10.5\n2024-02-11,Chá,Y,Bia,Norte,1,30\n"
    planilha = montar_planilha(
        [datetime(2024, 1, 10), "Café", "X", "Ana", "Sul", 2, 10.5],
        [datetime(2024, 2, 11), "Chá", "Y", "Bia", "Norte", 1, 30],
    )

    assert resumir_dados(carregar(planilha)) == resumir_dados(carregar_dados(csv.encode()))


def test_numero_nativo_nao_e_confundido_com_milhar():
    df = carregar(montar_planilha(venda(preco=1.234), venda(preco="1.234,50"), venda(preco=0)))

    assert df["preco_unitario"].tolist() == [1.234, 1234.5, 0]


def test_aceita_datas_nativas_e_textuais_sem_horario():
    datas = [datetime(2024, 3, 5, 14, 30), "05/03/2024", "2024-03-05"]

    df = carregar(montar_planilha(*[venda(data=data) for data in datas]))

    assert df["data"].tolist() == [pd.Timestamp(2024, 3, 5)] * 3


def test_converte_codigos_numericos_em_texto():
    df = carregar(montar_planilha(["2024-01-10", 123, "N/A", "Ana", "Sul", 1, 10]))

    assert df[["produto", "categoria"]].values.tolist() == [["123", "N/A"]]


def test_usa_somente_a_primeira_aba():
    planilha = montar_planilha(venda())
    planilha.create_sheet("Outra").append(["não", "é", "venda"])

    assert len(carregar(planilha)) == 1


@pytest.mark.parametrize(
    ("linha", "coluna"),
    [
        (venda(quantidade=-1), "quantidade"),
        (venda(quantidade=True), "quantidade"),
        (venda(preco=None), "preco_unitario"),
        (venda(preco="1.234"), "preco_unitario"),
        (venda(preco="=2*5"), "preco_unitario"),
        (venda(preco=datetime(2024, 1, 1)), "preco_unitario"),
        (venda(data=45356), "data"),
        (["2024-01-10", "A", "X", None, "Sul", 1, 10], "vendedor"),
        (["2024-01-10", "#N/A", "X", "Ana", "Sul", 1, 10], "produto"),
    ],
)
def test_informa_a_linha_invalida_da_planilha(linha: list[Celula], coluna: str):
    planilha = montar_planilha(venda(), [None] * 7, linha)

    with pytest.raises(DadosInvalidosError, match=rf": linha 4 \({coluna}\)$"):
        carregar(planilha)


@pytest.mark.parametrize(
    ("planilha", "mensagem"),
    [
        (Workbook(), "Colunas ausentes"),
        (montar_planilha(), "não contém vendas"),
        (montar_planilha(COLUNAS, venda(), cabecalho=["Relatório de vendas"]), "Colunas ausentes"),
    ],
)
def test_rejeita_planilha_sem_dados_ou_cabecalho(planilha: Workbook, mensagem: str):
    with pytest.raises(DadosInvalidosError, match=mensagem):
        carregar(planilha)


def test_rejeita_arquivo_que_nao_e_planilha():
    sem_planilha = io.BytesIO()
    with zipfile.ZipFile(sem_planilha, "w") as arquivo:
        arquivo.writestr("[Content_Types].xml", f'<Types xmlns="{CONTYPES_NS}"/>')

    for conteudo in (b"", b"data,produto\n", sem_planilha.getvalue()):
        with pytest.raises(DadosInvalidosError, match="ler a planilha"):
            carregar_dados(conteudo, ".xlsx")
