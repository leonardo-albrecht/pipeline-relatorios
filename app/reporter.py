from datetime import datetime
import os

def salvar_relatorio(analise: str, output_dir: str = "relatorios") -> str:
    os.makedirs(output_dir, exist_ok=True)
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"{output_dir}/relatorio_{timestamp}.txt"
    
    header = f"""RELATÓRIO DE VENDAS
Gerado em: {datetime.now().strftime("%d/%m/%Y às %H:%M")}
{"="*50}

"""
    with open(filename, "w", encoding="utf-8") as f:
        f.write(header + analise)
    
    return filename