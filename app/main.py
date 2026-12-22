from fastapi import FastAPI, UploadFile, File, HTTPException
from app.pipeline import DadosInvalidosError, carregar_dados, resumir_dados
from app.analyzer import AnaliseIndisponivelError, analisar_dados
from app.reporter import salvar_relatorio
import logging

log = logging.getLogger(__name__)

TAMANHO_MAXIMO_MB = 10
TAMANHO_MAXIMO_BYTES = TAMANHO_MAXIMO_MB * 1024 * 1024

app = FastAPI(
    title="Pipeline de Relatórios com IA",
    description="Ingere dados CSV e gera relatórios executivos automaticamente",
    version="1.0.0"
)

@app.get("/health")
def health():
    return {"status": "ok"}

# Síncrono para rodar em outra thread e não bloquear as demais requisições durante a análise
@app.post("/analisar")
def analisar(file: UploadFile = File(...)):
    if not (file.filename or "").lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Apenas arquivos CSV são aceitos")
    
    conteudo = file.file.read(TAMANHO_MAXIMO_BYTES + 1)
    if len(conteudo) > TAMANHO_MAXIMO_BYTES:
        raise HTTPException(status_code=413, detail=f"O arquivo excede o limite de {TAMANHO_MAXIMO_MB} MB")

    try:
        df = carregar_dados(conteudo)
        resumo = resumir_dados(df)
        analise = analisar_dados(resumo)
        arquivo = salvar_relatorio(analise)
        
        return {
            "status": "sucesso",
            "arquivo_gerado": arquivo,
            "resumo": resumo,
            "analise": analise
        }
    except DadosInvalidosError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    except AnaliseIndisponivelError as e:
        log.exception("Falha ao gerar a análise")
        raise HTTPException(status_code=502, detail=str(e)) from e
    except Exception as e:
        log.exception("Erro inesperado ao processar o arquivo")
        raise HTTPException(status_code=500, detail="Erro interno ao gerar o relatório") from e
