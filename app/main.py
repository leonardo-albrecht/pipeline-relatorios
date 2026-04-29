from fastapi import FastAPI, UploadFile, File, HTTPException
from app.pipeline import carregar_dados, resumir_dados
from app.analyzer import analisar_dados
from app.reporter import salvar_relatorio
import pandas as pd
import io

app = FastAPI(
    title="Pipeline de Relatórios com IA",
    description="Ingere dados CSV e gera relatórios executivos automaticamente",
    version="1.0.0"
)

@app.get("/health")
def health():
    return {"status": "ok"}

@app.post("/analisar")
async def analisar(file: UploadFile = File(...)):
    if not file.filename.endswith(".csv"):
        raise HTTPException(status_code=400, detail="Apenas arquivos CSV são aceitos")
    
    try:
        conteudo = await file.read()
        df = pd.read_csv(io.StringIO(conteudo.decode("utf-8")))
        df['data'] = pd.to_datetime(df['data'])
        df['total'] = df['quantidade'] * df['preco_unitario']
        
        resumo = resumir_dados(df)
        analise = analisar_dados(resumo)
        arquivo = salvar_relatorio(analise)
        
        return {
            "status": "sucesso",
            "arquivo_gerado": arquivo,
            "resumo": resumo,
            "analise": analise
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))