import pandas as pd
import pytest

from app.pipeline import DadosInvalidosError, carregar_dados, resumir_dados

COLUNAS = ["data", "produto", "categoria", "vendedor", "regiao", "quantidade", "preco_unitario"]


def montar_csv(*linhas: str, separador: str = ",") -> str:
    return "\n".join([separador.join(COLUNAS), *linhas]) + "\n"


def test_calcula_resumo():
    csv = montar_csv(
        "2024-01-10,Mouse,Periféricos,Ana,Sul,2,10.5",
        "2024-02-11,Teclado,Periféricos,Bia,Norte,1,30",
    )

    assert resumir_dados(carregar_dados(csv.encode())) == {
        "total_vendas": 51.0,
        "ticket_medio": 25.5,
        "produto_mais_vendido": "Mouse",
        "vendedor_destaque": "Bia",
        "regiao_lider": "Norte",
        "total_por_categoria": {"Periféricos": 51.0},
        "total_por_mes": {"2024-01": 21.0, "2024-02": 30.0},
    }


@pytest.mark.parametrize("codificacao", ["utf-8", "utf-8-sig", "cp1252"])
def test_aceita_csv_do_excel_em_portugues(codificacao: str):
    csv = montar_csv("05/03/2024;Café;Alimentos;João;Sul;2;1.234,50", separador=";")

    df = carregar_dados(csv.encode(codificacao))

    assert df["produto"].tolist() == ["Café"]
    assert df["data"].tolist() == [pd.Timestamp(2024, 3, 5)]
    assert df["total"].tolist() == [2469.0]


@pytest.mark.parametrize(
    ("separador", "precos", "esperado"),
    [
        (",", ["10.5", "1.234"], [10.5, 1.234]),
        (",", ['"1.234,50"', '"10,00"'], [1234.5, 10.0]),
        (";", ["10.50", "7"], [10.5, 7.0]),
        (";", ["1.234", "10,50"], [1234.0, 10.5]),
        (";", ["1.234.567,89", "0"], [1234567.89, 0.0]),
    ],
)
def test_converte_precos(separador: str, precos: list[str], esperado: list[float]):
    linhas = [separador.join(["2024-01-10", "A", "X", "Ana", "Sul", "1", p]) for p in precos]

    df = carregar_dados(montar_csv(*linhas, separador=separador).encode())

    assert df["preco_unitario"].tolist() == esperado


@pytest.mark.parametrize(
    ("linha", "separador", "coluna"),
    [
        ("2024-01-10,A,X,Ana,Sul,-5,10", ",", "quantidade"),
        ("2024-01-10,A,X,Ana,Sul,5,", ",", "preco_unitario"),
        ("2024-01-10,A,X,Ana,Sul,5", ",", "preco_unitario"),
        ("2024-01-10,A,X,Ana,Sul,5,abc", ",", "preco_unitario"),
        ("2024-01-10,A,X, ,Sul,5,10", ",", "vendedor"),
        ("31/02/2024,A,X,Ana,Sul,5,10", ",", "data"),
        ("03/25/2024,A,X,Ana,Sul,5,10", ",", "data"),
        # Milhar ou decimal? Sem outra pista no arquivo, não dá para saber
        ("2024-01-10;A;X;Ana;Sul;5;1.234", ";", "preco_unitario"),
        ('2024-01-10,A,X,Ana,Sul,5,"1,234"', ",", "preco_unitario"),
    ],
)
def test_rejeita_linha_invalida(linha: str, separador: str, coluna: str):
    with pytest.raises(DadosInvalidosError, match=rf"linha 2 \({coluna}\)"):
        carregar_dados(montar_csv(linha, separador=separador).encode())


def test_informa_o_numero_da_linha_do_arquivo():
    valida = "2024-01-10,A,X,Ana,Sul,1,10"
    csv = montar_csv(valida, "", ",,,,,,", "ontem,A,X,Ana,Sul,-1,10")

    with pytest.raises(DadosInvalidosError, match=r"linha 5 \(data, quantidade\)"):
        carregar_dados(csv.encode())


def test_limita_a_lista_de_linhas_invalidas():
    csv = montar_csv(*["2024-01-10,A,X,Ana,Sul,-1,10"] * 12)

    with pytest.raises(DadosInvalidosError) as erro:
        carregar_dados(csv.encode())

    assert "linha 11 " in str(erro.value)
    assert "linha 12 " not in str(erro.value)
    assert "e mais 2" in str(erro.value)


@pytest.mark.parametrize(
    ("conteudo", "mensagem"),
    [
        (b"", "vazio"),
        (montar_csv().encode(), "não contém vendas"),
        (b"data,produto\n2024-01-01,A\n", "Colunas ausentes: categoria, vendedor"),
        (montar_csv("2024-01-10,A,X,Ana,Sul,2,10,50").encode(), "mais valores"),
        (montar_csv("2024-01-10,A,X,Ana,Sul,2,10", "2024-01-10,A,X,Ana,Sul,2,10,50").encode(), "ler o CSV"),
        (b"\x81\x8d", "codificação"),
    ],
)
def test_rejeita_arquivo_invalido(conteudo: bytes, mensagem: str):
    with pytest.raises(DadosInvalidosError, match=mensagem):
        carregar_dados(conteudo)
