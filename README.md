# Pipeline de Relatórios com IA

Pipeline que ingere dados CSV brutos e gera relatórios executivos automaticamente usando LLM.

## O problema que resolve
Analistas perdem horas gerando relatórios manualmente.
Este pipeline processa qualquer CSV de vendas e entrega
uma análise executiva profissional em segundos.

## Decisões de engenharia

**Pandas para processamento**
Dados estruturados são processados antes de chegar ao LLM.
O modelo recebe métricas calculadas, não dados brutos —
reduz tokens e aumenta qualidade da análise.

**Temperature 0.3**
Relatórios precisam de linguagem profissional e fluida,
não robótica (0.1) nem criativa demais (0.7+).

**Upload multipart**
Endpoint aceita arquivo diretamente — sem necessidade
de pré-processar ou converter antes de enviar.

## Stack
- FastAPI
- Groq (GPT-OSS 120B, configurável via `GROQ_MODEL`)
- Pandas
- Python

## Como rodar

```bash
pip install -r requirements.txt
cp .env.example .env  # preencha a GROQ_API_KEY
uvicorn app.main:app --reload
```

Acesse: http://localhost:8000/docs

## Endpoints

| Método | Rota | Descrição |
|--------|------|-----------|
| GET | /health | Status da API |
| POST | /analisar | Upload CSV e gera relatório |

## Próximos passos
- [ ] Suporte a múltiplos formatos (Excel, JSON)
- [ ] Relatório em PDF formatado
- [ ] Agendamento automático (cron)
- [ ] Dashboard com histórico de relatórios