from datetime import date
import io
import pandas as pd

COLUNAS_TEXTO = ["produto", "categoria", "vendedor", "regiao"]
COLUNAS_NUMERICAS = ["quantidade", "preco_unitario"]
COLUNAS_OBRIGATORIAS = ["data", *COLUNAS_TEXTO, *COLUNAS_NUMERICAS]
MAX_LINHAS_NO_ERRO = 10
MAX_ITENS_PARTICIPACAO = 5

NUMERO_COM_PONTO = r"[0-9]+(?:\.[0-9]+)?"
NUMERO_COM_VIRGULA = r"(?:[0-9]+|[1-9][0-9]{0,2}(?:\.[0-9]{3})+)(?:,[0-9]+)?"
MILHAR_COM_PONTO = r"[1-9][0-9]{0,2}(?:\.[0-9]{3})+"
MILHAR_COM_VIRGULA = r"[1-9][0-9]{0,2}(?:,[0-9]{3})+"

class DadosInvalidosError(ValueError):
    """Arquivo enviado pelo usuário não pode ser analisado."""

def carregar_dados(conteudo: bytes, extensao: str = ".csv") -> pd.DataFrame:
    df = _carregar_excel(conteudo) if extensao == ".xlsx" else _carregar_csv(conteudo)

    invalidos = df[COLUNAS_OBRIGATORIAS].isna()
    invalidos[COLUNAS_TEXTO] = df[COLUNAS_TEXTO].apply(lambda coluna: coluna.str.strip() == "")
    _rejeitar_linhas_invalidas(invalidos)

    df['total'] = df['quantidade'] * df['preco_unitario']
    return df

def _carregar_csv(conteudo: bytes) -> pd.DataFrame:
    texto = _decodificar(conteudo)
    separador = ";" if ";" in texto.partition("\n")[0] else ","
    df = _ler_csv(texto, separador)
    df['data'] = _converter_datas(df['data'])
    for coluna in COLUNAS_NUMERICAS:
        df[coluna] = _converter_numeros(df[coluna], separador)
    return df

def _carregar_excel(conteudo: bytes) -> pd.DataFrame:
    df = _ler_excel(conteudo)
    df['data'] = _converter_datas_excel(df['data'])
    for coluna in COLUNAS_NUMERICAS:
        df[coluna] = _converter_numeros_excel(df[coluna])
    df[COLUNAS_TEXTO] = df[COLUNAS_TEXTO].astype(str)
    return df

def _decodificar(conteudo: bytes) -> str:
    try:
        return conteudo.decode("utf-8-sig")
    except UnicodeDecodeError:
        # Codificação usada pelo Excel em português ao salvar como CSV
        try:
            return conteudo.decode("cp1252")
        except UnicodeDecodeError as erro:
            raise DadosInvalidosError("A codificação do arquivo não é suportada; salve como UTF-8") from erro

def _ler_csv(texto: str, separador: str) -> pd.DataFrame:
    try:
        # Linhas em branco são mantidas na leitura para preservar a numeração usada nos erros
        df = pd.read_csv(
            io.StringIO(texto), sep=separador, dtype=str, keep_default_na=False, skip_blank_lines=False
        )
    except pd.errors.EmptyDataError as erro:
        raise DadosInvalidosError("O arquivo está vazio") from erro
    except pd.errors.ParserError as erro:
        raise DadosInvalidosError(f"Não foi possível ler o CSV: {erro}") from erro

    # O pandas usa a primeira coluna como índice quando as linhas têm mais valores que o cabeçalho
    if not isinstance(df.index, pd.RangeIndex):
        _exigir_colunas(df)
        raise DadosInvalidosError("As linhas têm mais valores do que o cabeçalho")
    return _remover_linhas_vazias(df)

def _ler_excel(conteudo: bytes) -> pd.DataFrame:
    try:
        # dtype=object preserva os números e as datas nativos do Excel; só a primeira aba é lida
        df = pd.read_excel(
            io.BytesIO(conteudo), sheet_name=0, dtype=object, keep_default_na=False, engine="openpyxl"
        )
    except ImportError:
        raise
    except Exception as erro:
        # O openpyxl lança exceções de tipos variados (TypeError, OSError...) para arquivos corrompidos
        raise DadosInvalidosError("Não foi possível ler a planilha; verifique se é um .xlsx válido") from erro
    return _remover_linhas_vazias(df)

def _exigir_colunas(df: pd.DataFrame) -> None:
    ausentes = [coluna for coluna in COLUNAS_OBRIGATORIAS if coluna not in df.columns]
    if ausentes:
        raise DadosInvalidosError(f"Colunas ausentes: {', '.join(ausentes)}")

def _remover_linhas_vazias(df: pd.DataFrame) -> pd.DataFrame:
    _exigir_colunas(df)
    df = df.fillna("")
    df = df[(df != "").any(axis=1)].copy()
    if df.empty:
        raise DadosInvalidosError("O arquivo não contém vendas")
    return df

def _converter_datas(valores: pd.Series) -> pd.Series:
    valores = valores.str.strip()
    datas_br = pd.to_datetime(valores, format="%d/%m/%Y", errors="coerce")
    datas_iso = pd.to_datetime(valores, format="%Y-%m-%d", errors="coerce")
    return datas_br.fillna(datas_iso)

def _converter_numeros(valores: pd.Series, separador: str) -> pd.Series:
    """Converte números não negativos; valores inválidos ou ambíguos viram NaN."""
    valores = valores.str.strip()
    if valores.str.contains(",", regex=False).any():
        validos = valores.str.fullmatch(NUMERO_COM_VIRGULA)
        # "1,234" em CSV separado por vírgula pode ser milhar no formato americano
        if separador == ",":
            validos &= ~valores.str.fullmatch(MILHAR_COM_VIRGULA)
        valores = valores.str.replace(".", "", regex=False).str.replace(",", ".", regex=False)
    else:
        validos = valores.str.fullmatch(NUMERO_COM_PONTO)
        # "1.234" em CSV separado por ponto e vírgula pode ser milhar no formato brasileiro
        if separador == ";":
            validos &= ~valores.str.fullmatch(MILHAR_COM_PONTO)
    return pd.to_numeric(valores.where(validos), errors="coerce")

def _converter_datas_excel(valores: pd.Series) -> pd.Series:
    nativas = valores.map(lambda valor: isinstance(valor, date))
    datas = pd.to_datetime(valores.where(nativas), errors="coerce").dt.normalize()
    return datas.fillna(_converter_datas(valores.mask(nativas, "").astype(str)))

def _converter_numeros_excel(valores: pd.Series) -> pd.Series:
    # Número nativo já tem valor exato: interpretá-lo como texto confundiria 1.234 com milhar
    nativos = valores.map(lambda valor: isinstance(valor, (int, float)) and not isinstance(valor, bool))
    numeros = pd.to_numeric(valores.where(nativos), errors="coerce")
    textos = _converter_numeros(valores.mask(nativos, "").astype(str), ";")
    return numeros.where(numeros >= 0).fillna(textos)

def _rejeitar_linhas_invalidas(invalidos: pd.DataFrame) -> None:
    linhas = invalidos[invalidos.any(axis=1)]
    if linhas.empty:
        return

    # +2: o índice começa em zero e a primeira linha do arquivo é o cabeçalho
    detalhes = [
        f"linha {indice + 2} ({', '.join(linhas.columns[linha])})"
        for indice, linha in zip(linhas.index[:MAX_LINHAS_NO_ERRO], linhas.to_numpy())
    ]
    restantes = len(linhas) - len(detalhes)
    sufixo = f" e mais {restantes}" if restantes else ""
    raise DadosInvalidosError(
        f"Valores ausentes, inválidos, negativos ou ambíguos: {'; '.join(detalhes)}{sufixo}"
    )

def _calcular_variacao_mensal(total_por_mes: pd.Series) -> dict[str, float]:
    """Variação percentual sobre o mês anterior; omite meses sem base de comparação."""
    variacao = {}
    for mes, total in total_por_mes.items():
        # Mês ausente pode ser falta de dados, por isso não é tratado como venda zero
        anterior = total_por_mes.get(mes - 1, 0)
        if anterior > 0:
            variacao[str(mes)] = round(float((total / anterior - 1) * 100), 1)
    return variacao

def _calcular_participacao(df: pd.DataFrame, coluna: str) -> dict[str, float]:
    """Participação percentual dos maiores itens no total de vendas."""
    total = df['total'].sum()
    if total == 0:
        return {}
    maiores = df.groupby(coluna)['total'].sum().nlargest(MAX_ITENS_PARTICIPACAO)
    return {item: round(float(valor / total * 100), 1) for item, valor in maiores.items()}

def resumir_dados(df: pd.DataFrame) -> dict:
    total_por_mes = df.groupby(df['data'].dt.to_period('M'))['total'].sum()
    return {
        "periodo": {
            "inicio": df['data'].min().date().isoformat(),
            "fim": df['data'].max().date().isoformat()
        },
        "total_vendas": float(df['total'].sum()),
        "ticket_medio": float(df['total'].mean()),
        "produto_mais_vendido": df.groupby('produto')['quantidade'].sum().idxmax(),
        "vendedor_destaque": df.groupby('vendedor')['total'].sum().idxmax(),
        "regiao_lider": df.groupby('regiao')['total'].sum().idxmax(),
        "total_por_categoria": df.groupby('categoria')['total'].sum().to_dict(),
        "total_por_mes": {
            str(k): float(v) 
            for k, v in total_por_mes.items()
        },
        "variacao_mensal": _calcular_variacao_mensal(total_por_mes),
        "participacao_percentual": {
            coluna: _calcular_participacao(df, coluna) for coluna in COLUNAS_TEXTO
        }
    }