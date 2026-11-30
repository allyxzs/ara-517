from __future__ import annotations
import io, re, uuid, math
from pathlib import Path
from datetime import datetime
from typing import Any
import duckdb
import pandas as pd
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle

app=FastAPI(title="ARA 517 API", version="0.1.0", description="Agente analista de dados")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173"], allow_methods=["*"], allow_headers=["*"])
SESSIONS: dict[str,pd.DataFrame]={}

class AskRequest(BaseModel):
    session_id:str
    question:str

def json_safe(value: Any):
    if pd.isna(value): return None
    if hasattr(value,"item"): return value.item()
    if isinstance(value,(datetime,pd.Timestamp)): return value.isoformat()
    return value

def describe(df:pd.DataFrame):
    columns=[]
    for c in df.columns:
        s=df[c]
        columns.append({"name":str(c),"type":str(s.dtype),"nulls":int(s.isna().sum()),"unique":int(s.nunique(dropna=True)),"sample":[json_safe(v) for v in s.dropna().head(3).tolist()]})
    return {"rows":len(df),"columns":columns,"preview":[{str(k):json_safe(v) for k,v in r.items()} for r in df.head(8).to_dict(orient="records")]}

def clean_frame(df):
    df=df.copy(); df.columns=[str(c).strip() or f"col_{i}" for i,c in enumerate(df.columns)]
    if len(set(df.columns)) != len(df.columns): df.columns=[f"{c}_{i}" for i,c in enumerate(df.columns)]
    for c in df.columns:
        if df[c].dtype==object:
            parsed=pd.to_datetime(df[c],errors="coerce")
            if len(df) and parsed.notna().mean()>.8: df[c]=parsed
    return df

@app.get("/api/health")
def health(): return {"status":"ok","engine":"duckdb","sessions":len(SESSIONS)}

@app.get("/api/demo")
def demo():
    df=clean_frame(pd.read_csv(Path(__file__).parent / "data" / "vendas_demo.csv", parse_dates=["data"]))
    sid=str(uuid.uuid4()); SESSIONS[sid]=df
    return {"session_id":sid,"filename":"vendas_demo.csv · exemplo","schema":describe(df)}

@app.post("/api/upload")
async def upload(file:UploadFile=File(...)):
    name=(file.filename or "dados.csv").lower()
    raw=await file.read()
    if len(raw)>20*1024*1024: raise HTTPException(413,"O arquivo deve ter no máximo 20 MB.")
    try:
        if name.endswith(".csv"):
            try: df=pd.read_csv(io.BytesIO(raw))
            except UnicodeDecodeError: df=pd.read_csv(io.BytesIO(raw),encoding="latin-1")
        elif name.endswith((".xlsx",".xls")): df=pd.read_excel(io.BytesIO(raw))
        else: raise HTTPException(415,"Formato não suportado. Envie CSV ou Excel.")
        df=clean_frame(df)
        if df.empty or len(df.columns)==0: raise ValueError("A planilha não possui linhas de dados.")
    except HTTPException: raise
    except Exception as e: raise HTTPException(400,f"Não foi possível ler o arquivo: {e}")
    sid=str(uuid.uuid4()); SESSIONS[sid]=df
    return {"session_id":sid,"filename":file.filename,"schema":describe(df)}

def find_column(df,terms, dtype=None):
    for term in terms:
        for c in df.columns:
            if term in str(c).lower() and (dtype is None or dtype(df[c])): return c
    return None
def qident(c): return '"'+str(c).replace('"','""')+'"'
def sql_literal(s): return "'"+str(s).replace("'","''")+"'"

def analyze(df:pd.DataFrame,question:str):
    q=question.lower();
    date_col=find_column(df,["data","date","dia","month","mes"],lambda s:pd.api.types.is_datetime64_any_dtype(s))
    if date_col is None:
        for c in df.columns:
            parsed=pd.to_datetime(df[c],errors="coerce")
            if len(df) and parsed.notna().mean()>.8: date_col=c; df[c]=parsed; break
    value_col=find_column(df,["venda","revenue","receita","valor","total","amount","sales","faturamento"],pd.api.types.is_numeric_dtype)
    if value_col is None: value_col=next((c for c in df.columns if pd.api.types.is_numeric_dtype(df[c])),None)
    category_col=find_column(df,["produto","product","item","categoria","category","nome"],lambda s:not pd.api.types.is_numeric_dtype(s))
    if category_col is None: category_col=next((c for c in df.columns if not pd.api.types.is_numeric_dtype(df[c]) and c!=date_col),None)
    conn=duckdb.connect(database=":memory:"); conn.register("dados",df)
    if date_col and value_col and any(w in q for w in ["queda","cai","declin","últimos","ultimos","meses","month"]):
        dt=qident(date_col); val=qident(value_col); cat=qident(category_col) if category_col else "'Total'"
        monthly=f"SELECT date_trunc('month', {dt}) AS periodo, {cat} AS grupo, SUM({val}) AS total FROM dados WHERE {dt} IS NOT NULL GROUP BY 1,2 ORDER BY 1,2"
        result=conn.execute(monthly).df()
        periods=sorted(result.periodo.dropna().unique())
        if len(periods)>=2:
            latest,previous=pd.Timestamp(periods[-1]),pd.Timestamp(periods[0])
            curr=result[result.periodo==latest].set_index("grupo").total; prev=result[result.periodo==previous].set_index("grupo").total
            joined=pd.concat([prev.rename("anterior"),curr.rename("atual")],axis=1).fillna(0)
            joined["variacao_pct"]=joined.apply(lambda r: ((r.atual-r.anterior)/abs(r.anterior)*100) if r.anterior else (100 if r.atual else 0),axis=1)
            drops=joined[joined.variacao_pct<0].sort_values("variacao_pct")
            winners=[{"name":str(idx),"previous":round(float(row.anterior),2),"current":round(float(row.atual),2),"change_pct":round(float(row.variacao_pct),1)} for idx,row in drops.head(8).iterrows()]
            answer=(f"Comparei {latest:%B %Y} com {previous:%B %Y} no intervalo selecionado. " + (f"{len(drops)} grupo(s) tiveram queda. Maior redução: {winners[0]['name']} ({winners[0]['change_pct']}%)." if winners else "Não encontrei grupos com queda nesse intervalo."))
        else:
            winners=[]; answer="Encontrei a coluna de data, mas preciso de pelo menos dois meses diferentes para comparar períodos."
        trend=result.groupby("periodo",as_index=False).total.sum().sort_values("periodo")
        data=[{"period":pd.Timestamp(r.periodo).strftime("%b/%y"),"value":round(float(r.total),2)} for r in trend.itertuples()]
        sql=monthly
        chart={"type":"line","title":"Vendas mensais totais","data":data}
        metrics=[{"label":"Grupos em queda","value":str(len(winners))},{"label":"Períodos comparados","value":f"{len(periods)} meses"},{"label":"Maior queda","value":f"{winners[0]['change_pct']}%" if winners else "—"}]
    elif value_col:
        col=qident(value_col); stats=conn.execute(f"SELECT COUNT(*) n, SUM({col}) total, AVG({col}) media, MIN({col}) minimo, MAX({col}) maximo FROM dados").fetchone()
        answer=f"Analisei {stats[0]:,} registros. O total de {value_col} é {stats[1]:,.2f}, com média de {stats[2]:,.2f} por registro."
        if category_col:
            cat=qident(category_col); rows=conn.execute(f"SELECT {cat} grupo, SUM({col}) total FROM dados GROUP BY 1 ORDER BY 2 DESC LIMIT 10").fetchall()
            data=[{"name":str(r[0]),"value":round(float(r[1]),2)} for r in rows]
            sql=f"SELECT {cat} AS grupo, SUM({col}) AS total FROM dados GROUP BY 1 ORDER BY 2 DESC LIMIT 10"
            chart={"type":"bar","title":f"{value_col} por {category_col}","data":data}
        else:
            data=[]; sql=f"SELECT COUNT(*) AS registros, SUM({col}) AS total, AVG({col}) AS media FROM dados"; chart={"type":"bar","title":"Resumo numérico","data":[{"name":"Total","value":round(float(stats[1] or 0),2)},{"name":"Média","value":round(float(stats[2] or 0),2)}]}
        metrics=[{"label":"Registros","value":f"{stats[0]:,}"},{"label":"Total","value":f"{stats[1]:,.2f}"},{"label":"Média","value":f"{stats[2]:,.2f}"}]
        anomalies=[]
        series=pd.to_numeric(df[value_col],errors="coerce").dropna(); sd=series.std()
        if sd and not math.isnan(sd):
            mask=((series-series.mean()).abs()/sd)>2.5
            anomalies=[{"row":int(i)+2,"value":round(float(series.loc[i]),2),"z_score":round(float((series.loc[i]-series.mean())/sd),2)} for i in series[mask].index[:10]]
    else:
        sql="SELECT * FROM dados LIMIT 100"; data=[]; chart={"type":"bar","title":"Prévia dos dados","data":[]}; metrics=[{"label":"Registros","value":f"{len(df):,}"},{"label":"Colunas","value":str(len(df.columns))}]
        answer="Não identifiquei uma coluna numérica para calcular métricas. Revise os nomes e tipos das colunas; você ainda pode explorar a estrutura no painel."; anomalies=[]
    if 'anomalies' not in locals(): anomalies=[]
    conn.close()
    return {"answer":answer,"sql":sql,"chart":chart,"metrics":metrics,"anomalies":anomalies,"declines":winners if 'winners' in locals() else [],"insights":[answer],"schema":describe(df)}

@app.post("/api/analyze")
def ask(body:AskRequest):
    if body.session_id not in SESSIONS: raise HTTPException(404,"Sessão não encontrada. Envie o arquivo novamente.")
    if not body.question.strip(): raise HTTPException(400,"Escreva uma pergunta para iniciar a análise.")
    try: return analyze(SESSIONS[body.session_id],body.question.strip())
    except Exception as e: raise HTTPException(400,f"Falha ao analisar os dados: {e}")

@app.post("/api/report")
def report(body:AskRequest):
    if body.session_id not in SESSIONS: raise HTTPException(404,"Sessão não encontrada.")
    result=analyze(SESSIONS[body.session_id],body.question.strip() or "Resumo dos dados")
    buf=io.BytesIO(); doc=SimpleDocTemplate(buf,pagesize=A4,rightMargin=48,leftMargin=48,topMargin=48,bottomMargin=48)
    styles=getSampleStyleSheet(); story=[Paragraph("ARA 517 | Relatório de análise",styles["Title"]),Spacer(1,12),Paragraph(f"Pergunta: {body.question.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')}",styles["Heading2"]),Spacer(1,8),Paragraph(result["answer"],styles["BodyText"]),Spacer(1,16),Paragraph("Indicadores",styles["Heading2"])]
    rows=[["Indicador","Resultado"]]+[[m["label"],m["value"]] for m in result["metrics"]]
    table=Table(rows,colWidths=[220,230]); table.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),colors.HexColor("#25181d")),("TEXTCOLOR",(0,0),(-1,0),colors.white),("GRID",(0,0),(-1,-1),.3,colors.HexColor("#dddddd")),("PADDING",(0,0),(-1,-1),8)])); story.extend([table,Spacer(1,16),Paragraph("Consulta SQL",styles["Heading2"]),Paragraph(result["sql"].replace("&","&amp;").replace("<","&lt;"),styles["Code"]),Spacer(1,12),Paragraph("Gerado localmente pelo ARA 517",styles["Italic"])])
    doc.build(story); buf.seek(0)
    return StreamingResponse(buf,media_type="application/pdf",headers={"Content-Disposition":"attachment; filename=ara517-relatorio.pdf"})
