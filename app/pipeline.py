import pandas as pd

def carregar_dados(file_path: str) -> pd.DataFrame:
    df = pd.read_csv(file_path)
    df['data'] = pd.to_datetime(df['data'])
    df['total'] = df['quantidade'] * df['preco_unitario']
    return df

def resumir_dados(df: pd.DataFrame) -> dict:
    return {
        "total_vendas": float(df['total'].sum()),
        "ticket_medio": float(df['total'].mean()),
        "produto_mais_vendido": df.groupby('produto')['quantidade'].sum().idxmax(),
        "vendedor_destaque": df.groupby('vendedor')['total'].sum().idxmax(),
        "regiao_lider": df.groupby('regiao')['total'].sum().idxmax(),
        "total_por_categoria": df.groupby('categoria')['total'].sum().to_dict(),
        "total_por_mes": {
            str(k): float(v) 
            for k, v in df.groupby(df['data'].dt.to_period('M'))['total'].sum().items()
        }
    }