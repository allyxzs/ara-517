<div align="center">
  <img src="assets/logo.png" alt="ARA 517" width="520">

  # Analise seus dados. Encontre respostas.
  **Um agente analista de dados para transformar planilhas em decisões claras.**

  ![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)
  ![React](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=111)
  ![DuckDB](https://img.shields.io/badge/DuckDB-analytical-FFF000?logo=duckdb&logoColor=111)
  ![Status](https://img.shields.io/badge/status-MVP-ef4444)
</div>

---

## O que é

Pequenas empresas acumulam dados em planilhas, mas nem sempre têm alguém para interpretá-los. O **ARA 517** recebe arquivos CSV ou Excel e responde perguntas em linguagem natural: identifica campos, consulta os dados, compara períodos e apresenta conclusões com gráficos.

## Visão do produto

![Prévia do painel ARA 517](assets/dashboard-preview.svg)

<details>
<summary>▶ Ver demonstração animada</summary>

![Demonstração do painel ARA 517](assets/ara517-demo.gif)

</details>

> A prévia ilustra a experiência do produto. O painel funcional está em `frontend/` e a API de análise em `backend/`.

## Funcionalidades do MVP

- Importação de CSV e Excel (.xlsx / .xls)
- Perfil automático das colunas e tipos
- Perguntas em linguagem natural com comparação de períodos
- Consultas SQL somente leitura executadas localmente no DuckDB
- Estatísticas descritivas e detecção de anomalias por escore-z
- Gráficos recomendados automaticamente
- Relatório PDF com resumo, indicadores e dados da análise
- Dataset de demonstração de vendas incluído

## Como funciona

1. Envie uma planilha ou carregue o exemplo de vendas.
2. Pergunte algo como **“Quais produtos tiveram queda nas vendas nos últimos três meses?”**
3. O agente identifica colunas de data, produto e valor, calcula as vendas por período e compara o intervalo atual com o anterior.
4. Veja a resposta, a consulta SQL, o gráfico e exporte o relatório.

## Estrutura

```text
ara517/
├── backend/          # API FastAPI, Pandas, DuckDB e relatórios PDF
├── frontend/         # Aplicação React + Vite
├── examples/         # Dados de vendas para demonstração
└── assets/           # Logo e prévia visual do projeto
```

## Executar localmente

Com Docker instalado, inicie a API e o painel com:

```bash
docker compose up --build
```

Abra `http://localhost:5173`. A API documentada fica em `http://localhost:8000/docs`. Também é possível iniciar frontend e backend separadamente usando Python 3.11+ e Node.js 20+.

## Testes

```bash
python3 -m unittest discover -s backend/tests -v
node --test frontend/tests/*.test.mjs
```

O backend (`backend/tests/test_limits.py`) confere escape de identificadores e literais SQL, normalização de colunas, teto de upload de 20 MB, formatos aceitos (CSV/Excel), CORS restrito ao frontend local e consultas somente leitura com limites. O frontend (`frontend/tests/smoke.test.mjs`) confere que todas as chamadas usam o proxy `/api` da mesma origem e que o modo demonstração é explícito quando a API está indisponível. CI: o workflow ainda precisa ser adicionado manualmente pela interface do GitHub.

## Tecnologias

**Frontend:** React, TypeScript, Vite, Recharts, Lucide  
**Backend:** Python, FastAPI, Pandas, DuckDB, LangGraph (grafo opcional), ReportLab

## Privacidade

Os arquivos são processados na API local e mantidos em memória durante a sessão. O MVP não envia dados para serviços externos nem requer chave de API. Revise os resultados antes de tomar decisões de negócio: conclusões automáticas podem depender da qualidade e do formato da planilha.

## Estado do projeto

MVP funcional para análise exploratória. A interpretação de perguntas é baseada em regras transparentes e heurísticas; integração com LLM e LangGraph está preparada como evolução opcional, sem exigir credenciais para experimentar.

---

<div align="center">
  <sub>ARA 517 · Inteligência acessível para quem empreende</sub>
</div>
