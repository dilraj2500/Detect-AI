from datetime import datetime,timedelta
import os
import json
import hashlib
from pathlib import Path
import streamlit as st
import pandas as pd
import plotly.express as px
from sqlalchemy import select,func
from workpulse.db import init_db,SessionLocal,reset_db
from workpulse.demo import seed_demo
from workpulse.models import Employee,Project,RawActivity,NormalizedActivity,Task,Evidence,Blocker,ConnectedSource,AgentRun,ActionDraft
from workpulse.assistant import answer
from workpulse.reports import task_dataframe,report_text,report_pdf
from workpulse.connectors.documents import extract_document
from workpulse.connectors.gmail import fetch_messages, gmail_service
from workpulse.connectors.github import github_records
from workpulse.connectors.slack import slack_records
from workpulse.sync import ingest_records
from workpulse.agents.workflow import build_workflow
from workpulse.agents.manager import approve_action_draft,run_manager_agent
from workpulse.agents.registry import AGENT_CATALOG
from workpulse.local_ai import available,MODEL
from workpulse.auto_sync import auto_sync_configured_sources,auto_sync_is_due

st.set_page_config(page_title="Detect AI", page_icon="✦", layout="wide", initial_sidebar_state="expanded")
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Mono:wght@400;500&family=Inter:wght@400;500;600;700;800&display=swap');
:root{--ink:#0F172A;--muted:#64748B;--line:#E2E8F0;--primary:#4F46E5;--primary-dark:#4338CA;--primary-soft:#EEF2FF;--page:#F8FAFC;--card:#FFFFFF}*{font-family:'Inter',sans-serif}.stApp{background:var(--page);color:var(--ink)}.block-container{max-width:1480px;padding:2.25rem 2.5rem 4rem}
[data-testid="stSidebar"]{background:#FFFFFF;border-right:1px solid var(--line)}[data-testid="stSidebar"] [data-testid="stMarkdownContainer"]{color:var(--ink)}[data-testid="stSidebar"] .stCaption{color:var(--muted)!important}[data-testid="stSidebar"] .stRadio label{color:#475569!important;border-radius:10px;padding:9px 10px;margin:2px 0;transition:all .18s ease}[data-testid="stSidebar"] .stRadio label:hover{background:#F8FAFC;color:var(--primary)!important}[data-testid="stSidebar"] .stRadio label:has(input:checked){background:var(--primary-soft);color:var(--primary)!important;font-weight:700}[data-testid="stSidebar"] hr{border-color:var(--line)}
.brand{display:flex;gap:10px;align-items:center;padding:3px 2px 4px}.brand-mark{display:grid;place-items:center;width:30px;height:30px;border-radius:9px;background:linear-gradient(135deg,#4F46E5,#7C3AED);color:#fff;font-size:.72rem;font-weight:800;box-shadow:0 5px 12px rgba(79,70,229,.22)}.brand-title{font-size:1rem;font-weight:800;letter-spacing:-.04em;color:var(--ink)}.brand-sub{font-size:.68rem;color:var(--muted);margin-top:1px}
h1,h2,h3{letter-spacing:-.04em;color:var(--ink)}h1{font-size:2.15rem!important;font-weight:800!important;margin-bottom:.25rem!important}h2{font-weight:800!important}[data-testid="stMetric"]{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:18px 19px;box-shadow:0 1px 2px rgba(15,23,42,.03);transition:transform .18s ease,box-shadow .18s ease}[data-testid="stMetric"]:hover{transform:translateY(-2px);box-shadow:0 12px 24px rgba(15,23,42,.07)}[data-testid="stMetricLabel"]{color:var(--muted);font-size:.69rem;font-weight:700;text-transform:uppercase;letter-spacing:.08em}[data-testid="stMetricValue"]{color:var(--ink);font-size:1.65rem;font-weight:800}[data-testid="stDataFrame"]{border:1px solid var(--line);border-radius:14px;overflow:hidden;background:var(--card);box-shadow:0 1px 2px rgba(15,23,42,.02)}
.stButton>button,.stDownloadButton>button{background:var(--primary);color:#FFFFFF;border:1px solid var(--primary);border-radius:10px;font-weight:700;padding:.58rem 1rem;box-shadow:0 1px 2px rgba(79,70,229,.18);transition:transform .16s ease,background .16s ease,box-shadow .16s ease}.stButton>button:hover,.stDownloadButton>button:hover{background:var(--primary-dark);border-color:var(--primary-dark);color:#FFFFFF;transform:translateY(-1px) scale(1.01);box-shadow:0 8px 16px rgba(79,70,229,.20)}.stButton>button:focus-visible,.stDownloadButton>button:focus-visible{box-shadow:0 0 0 3px rgba(79,70,229,.22)!important}[data-testid="stWidgetLabel"],[data-testid="stWidgetLabel"] p,.stSelectbox label,.stTextInput label,.stTextArea label,.stDateInput label,.stCheckbox label{color:#334155!important;opacity:1!important;font-size:.78rem!important;font-weight:700!important;letter-spacing:0!important}.stTextInput input,.stTextArea textarea,[data-baseweb="select"]>div{border-radius:10px!important;border-color:var(--line)!important;background:#FFFFFF!important}[data-baseweb="select"] *{color:var(--ink)!important;-webkit-text-fill-color:var(--ink)!important}.stTextInput input,.stTextArea textarea{color:var(--ink)!important;-webkit-text-fill-color:var(--ink)!important;caret-color:var(--primary)!important;font-weight:500!important}.stTextInput input::placeholder,.stTextArea textarea::placeholder{color:#94A3B8!important;-webkit-text-fill-color:#94A3B8!important;opacity:1!important}.stTextArea textarea:focus,.stTextInput input:focus{border-color:var(--primary)!important;box-shadow:0 0 0 3px rgba(79,70,229,.12)!important}
.hero{background:linear-gradient(125deg,#FFFFFF 0%,#FFFFFF 62%,#EEF2FF 100%);border:1px solid var(--line);border-radius:18px;color:var(--ink);padding:30px 32px;margin:0 0 24px;box-shadow:0 1px 2px rgba(15,23,42,.03)}.hero h1,.hero p{color:var(--ink)!important;margin:0}.hero h1{font-size:2.08rem!important}.hero p{color:var(--muted)!important;margin-top:7px;font-size:.93rem;max-width:760px}.eyebrow{font-family:'DM Mono',monospace;font-size:.67rem;letter-spacing:.11em;text-transform:uppercase;color:var(--primary);font-weight:700;margin-bottom:9px}.hero-chip{display:inline-block;margin-top:18px;padding:5px 9px;border:1px solid #C7D2FE;background:var(--primary-soft);color:#4338CA;border-radius:999px;font-size:.66rem;font-weight:800;letter-spacing:.025em}.section-heading{font-size:1.08rem;font-weight:800;color:var(--ink);margin:10px 0 6px}.section-sub{color:var(--muted);font-size:.82rem;margin:0 0 13px}.blocker{border:1px solid #FECACA;border-left:3px solid #EF4444;background:#FFF7F7;border-radius:11px;padding:10px 12px;margin-bottom:8px;font-size:.79rem;color:#7F1D1D;line-height:1.42;overflow-wrap:anywhere}.blocker b{display:block;margin-bottom:2px;color:#991B1B;font-size:.82rem}.blocker-meta{font-family:'DM Mono',monospace;color:#B45309;font-size:.59rem;letter-spacing:.06em;text-transform:uppercase;margin-top:4px}.pill{display:inline-block;font-family:'DM Mono',monospace;font-size:.62rem;letter-spacing:.04em;padding:4px 8px;border-radius:999px;font-weight:700}.pill-DEMO{background:#FEF3C7;color:#92400E}.pill-muted{background:#F1F5F9;color:#475569}.source-card{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:17px;min-height:142px;box-shadow:0 1px 2px rgba(15,23,42,.02);transition:transform .18s ease,box-shadow .18s ease}.source-card:hover{transform:translateY(-2px);box-shadow:0 12px 22px rgba(15,23,42,.06)}.source-card h3{font-size:.96rem;margin:10px 0 6px}.source-card p{color:var(--muted);font-size:.78rem;line-height:1.5;margin:0 0 14px}.evidence-note{background:#EEF2FF;border:1px solid #C7D2FE;border-radius:11px;padding:12px 14px;color:#3730A3;font-size:.82rem}.assistant-answer{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:19px 20px;box-shadow:0 1px 2px rgba(15,23,42,.03);line-height:1.7}.agent-card{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:14px 16px;margin:0 0 12px;min-height:102px;box-shadow:0 1px 2px rgba(15,23,42,.02)}.agent-card h3{font-size:.9rem;margin:0 0 7px}.agent-card p{color:var(--muted);font-size:.78rem;margin:0 0 10px}.agent-graph{font-family:'DM Mono',monospace;font-size:.62rem;color:#4338CA;background:var(--primary-soft);border-radius:999px;padding:4px 7px;display:inline-block;font-weight:700}.stTabs [data-baseweb="tab"]{font-weight:700;color:var(--muted)}.stTabs [aria-selected="true"]{color:var(--primary)!important}.streamlit-expanderHeader{border:1px solid var(--line);border-radius:12px;background:var(--card)}
.bento-grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:14px;margin:0 0 26px}.bento-card{background:#fff;border:1px solid var(--line);border-radius:16px;padding:17px 18px;box-shadow:0 1px 2px rgba(15,23,42,.025);transition:transform .18s ease,box-shadow .18s ease}.bento-card:hover{transform:translateY(-2px);box-shadow:0 14px 24px rgba(15,23,42,.06)}.bento-top{display:flex;align-items:center;gap:8px;color:var(--muted);font-size:.7rem;font-weight:700;text-transform:uppercase;letter-spacing:.06em}.bento-icon{display:grid;place-items:center;width:24px;height:24px;border-radius:7px;background:var(--primary-soft);color:var(--primary);font-family:'DM Mono',monospace;font-size:.6rem}.bento-card strong{display:block;margin-top:14px;color:var(--ink);font-size:1.75rem;letter-spacing:-.05em;line-height:1}.bento-card p{margin:7px 0 0;color:var(--muted);font-size:.72rem}.risk-panel{height:100%;box-sizing:border-box;background:#fff;border:1px solid var(--line);border-radius:16px;padding:18px;box-shadow:0 1px 2px rgba(15,23,42,.025)}.risk-title{font-size:1.05rem;font-weight:800;color:var(--ink);letter-spacing:-.03em}.risk-copy{margin:4px 0 14px;color:var(--muted);font-size:.77rem}[data-testid="stPlotlyChart"]{background:#fff;border:1px solid var(--line);border-radius:16px;padding:8px;box-shadow:0 1px 2px rgba(15,23,42,.025)}.assistant-hint{background:#fff;border:1px solid var(--line);border-radius:14px;padding:13px 15px;margin:0 0 16px;color:var(--muted);font-size:.79rem}.assistant-hint b{color:var(--ink)}
</style>
""", unsafe_allow_html=True)
st.markdown("""
<style>
.stForm{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:20px 22px 10px;box-shadow:0 1px 2px rgba(15,23,42,.03)}
.stFormSubmitButton>button{width:100%;background:var(--primary);color:#fff;border:1px solid var(--primary);border-radius:10px;font-weight:800;padding:.7rem 1rem}.stFormSubmitButton>button:hover{background:var(--primary-dark);border-color:var(--primary-dark);color:#fff}
.agent-console{border-radius:18px;padding:24px 25px;margin:7px 0 20px;background:radial-gradient(circle at 92% 8%,rgba(129,140,248,.35),transparent 28%),linear-gradient(125deg,#172554,#312E81);color:#F8FAFC;box-shadow:0 16px 32px rgba(49,46,129,.18)}
.agent-console-top{display:flex;justify-content:space-between;gap:18px;align-items:flex-start}.agent-console h2{color:#fff!important;font-size:1.24rem!important;margin:3px 0 6px!important}.agent-console p{margin:0;color:#C7D2FE;font-size:.82rem}.agent-stat{min-width:106px;text-align:right}.agent-stat strong{display:block;color:#C7D2FE;font-size:1.8rem;line-height:1}.agent-stat span{font-family:'DM Mono',monospace;color:#E0E7FF;font-size:.61rem;letter-spacing:.08em}
.agent-flow{display:flex;gap:8px;margin-top:21px;overflow-x:auto;padding-bottom:3px}.agent-node{flex:1;min-width:126px;border:1px solid rgba(255,255,255,.16);border-radius:11px;padding:10px 11px;background:rgba(255,255,255,.08)}.agent-node b{display:block;font-size:.72rem;color:#fff}.agent-node span{display:block;margin-top:5px;color:#C7D2FE;font-family:'DM Mono',monospace;font-size:.58rem;letter-spacing:.05em}.agent-roster{display:flex;flex-wrap:wrap;gap:7px;margin-top:16px}.agent-roster span{font-size:.67rem;padding:5px 8px;border-radius:999px;background:rgba(255,255,255,.11);border:1px solid rgba(255,255,255,.12);color:#EEF2FF}
.command-kicker{font-family:'DM Mono',monospace;color:#4F46E5;font-size:.65rem;font-weight:800;letter-spacing:.09em}.result-label{font-family:'DM Mono',monospace;color:var(--muted);font-size:.64rem;letter-spacing:.08em;text-transform:uppercase}
@media(max-width:900px){.bento-grid{grid-template-columns:repeat(2,minmax(0,1fr))}}@media(max-width:780px){.block-container{padding:1.25rem 1rem 3rem}.hero{padding:22px 20px}.hero h1{font-size:1.7rem!important}.bento-grid{grid-template-columns:1fr;gap:10px}.agent-console{padding:20px}.agent-console-top{display:block}.agent-stat{text-align:left;margin-top:15px}.agent-flow{padding-bottom:8px}}
</style>
""",unsafe_allow_html=True)
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Mono:wght@400;500&family=Inter:wght@400;500;600;700&family=Space+Grotesk:wght@400;500;600;700&display=swap');
:root{--ink:#F5F7FA;--muted:#98A2B3;--line:rgba(255,255,255,.12);--primary:#C8FF63;--primary-dark:#AEE34B;--primary-soft:rgba(200,255,99,.12);--page:#07090D;--card:#10141B}*{font-family:'Inter',sans-serif}.stApp{background:var(--page);color:var(--ink)}.block-container{max-width:1540px;padding:2.15rem 3rem 4.5rem;background:radial-gradient(circle at 72% -20%,rgba(136,255,105,.11),transparent 26%),radial-gradient(circle at 96% 18%,rgba(108,92,231,.14),transparent 20%)}
[data-testid="stSidebar"]{background:#090C11!important;border-right:1px solid var(--line)!important}[data-testid="stSidebar"] *{color:#E7EBF1!important}[data-testid="stSidebar"] .brand-title{color:#F8FAFC!important}[data-testid="stSidebar"] .brand-sub,[data-testid="stSidebar"] .stCaption{color:#8C96A5!important}[data-testid="stSidebar"] .brand-mark{background:var(--primary)!important;color:#0A0D10!important;box-shadow:0 6px 16px rgba(200,255,99,.15)}[data-testid="stSidebar"] .stRadio label{color:#AAB3C0!important;border-radius:0!important;border-left:1px solid transparent;padding:10px 10px!important;margin:1px 0!important}[data-testid="stSidebar"] .stRadio label:hover{background:rgba(255,255,255,.04)!important;color:#F7FAFC!important}[data-testid="stSidebar"] .stRadio label:has(input:checked){background:rgba(200,255,99,.08)!important;border-left-color:var(--primary)!important;color:var(--primary)!important}[data-testid="stSidebar"] hr{border-color:var(--line)!important}
h1,h2,h3,.hero h1{font-family:'Space Grotesk',sans-serif!important;color:var(--ink)!important;letter-spacing:-.065em!important}h1{font-size:3.4rem!important;line-height:.98!important;font-weight:600!important}h2{font-weight:600!important}[data-testid="stMetric"]{background:var(--card)!important;border:1px solid var(--line)!important;border-radius:0!important;box-shadow:none!important}[data-testid="stMetricLabel"]{color:var(--muted)!important}[data-testid="stMetricValue"]{color:var(--ink)!important}
.hero{position:relative;overflow:hidden;background:transparent!important;border:0!important;border-radius:0!important;box-shadow:none!important;padding:26px 0 38px!important;margin:0 0 18px!important;border-bottom:1px solid var(--line)!important}.hero:after{content:'DETECT AI / 01';position:absolute;right:0;top:18px;font-family:'DM Mono',monospace;font-size:.62rem;letter-spacing:.12em;color:#6E7885}.hero h1{max-width:900px;font-size:clamp(2.5rem,5vw,5.4rem)!important}.hero p{color:var(--muted)!important;font-size:1rem!important;max-width:610px!important;line-height:1.65;margin-top:16px!important}.eyebrow{color:var(--primary)!important;font-size:.65rem!important;letter-spacing:.16em!important}.hero-chip{border:1px solid rgba(200,255,99,.3)!important;background:rgba(200,255,99,.08)!important;color:var(--primary)!important;border-radius:0!important;font-family:'DM Mono',monospace!important}
.section-heading{font-family:'Space Grotesk',sans-serif!important;color:#F6F8FA!important;font-size:1.18rem!important;font-weight:600!important;letter-spacing:-.04em!important;margin-top:24px!important}.section-sub{color:var(--muted)!important}.stButton>button,.stDownloadButton>button,.stFormSubmitButton>button{background:var(--primary)!important;color:#090C11!important;border:1px solid var(--primary)!important;border-radius:0!important;box-shadow:none!important;font-weight:800!important}.stButton>button:hover,.stDownloadButton>button:hover,.stFormSubmitButton>button:hover{background:#E0FF9C!important;border-color:#E0FF9C!important;color:#090C11!important;transform:translateY(-2px)!important;box-shadow:0 8px 26px rgba(200,255,99,.18)!important}.stButton>button:focus-visible{box-shadow:0 0 0 3px rgba(200,255,99,.3)!important}
[data-testid="stWidgetLabel"],[data-testid="stWidgetLabel"] p,.stSelectbox label,.stTextInput label,.stTextArea label,.stDateInput label,.stCheckbox label{color:#C7CFDA!important}.stTextInput input,.stTextArea textarea,[data-baseweb="select"]>div{background:#0E1218!important;border-color:var(--line)!important;color:#F5F7FA!important;border-radius:0!important}[data-baseweb="select"] *{color:#F5F7FA!important}.stTextInput input,.stTextArea textarea{color:#F5F7FA!important;-webkit-text-fill-color:#F5F7FA!important}.stTextArea textarea:focus,.stTextInput input:focus{border-color:var(--primary)!important;box-shadow:0 0 0 2px rgba(200,255,99,.14)!important}
.bento-grid{gap:1px!important;background:var(--line);border:1px solid var(--line);margin-top:10px!important}.bento-card{border:0!important;border-radius:0!important;background:#0E1218!important;padding:22px!important;min-height:130px}.bento-card:hover{background:#141A22!important;transform:none!important;box-shadow:none!important}.bento-top{color:#8F99A8!important}.bento-icon{border-radius:0!important;background:rgba(200,255,99,.1)!important;color:var(--primary)!important}.bento-card strong{color:#F9FAFB!important;font-family:'Space Grotesk',sans-serif!important;font-size:2.4rem!important}.bento-card p{color:var(--muted)!important}.risk-panel{background:#0E1218!important;border:1px solid var(--line)!important;border-radius:0!important;box-shadow:none!important}.risk-title{color:#F5F7FA!important}.risk-copy{color:var(--muted)!important}.blocker{background:rgba(255,255,255,.025)!important;border:1px solid rgba(255,255,255,.1)!important;border-left:2px solid #FF6B6B!important;border-radius:0!important;color:#D7DEE7!important}.blocker b{color:#F6F7F9!important}.blocker-meta{color:#FF9E9E!important}.evidence-note{background:rgba(200,255,99,.07)!important;border-color:rgba(200,255,99,.22)!important;border-radius:0!important;color:#D8FF9A!important}.assistant-answer,.stForm,.source-card,.agent-card{background:#0E1218!important;border-color:var(--line)!important;border-radius:0!important;box-shadow:none!important;color:#E9EDF3!important}.assistant-answer{border-left:2px solid var(--primary)!important}.source-card:hover{background:#141A22!important;transform:none!important;box-shadow:none!important}.source-card h3{color:#F5F7FA!important}.source-card p{color:var(--muted)!important}.pill-DEMO{background:rgba(255,187,82,.12)!important;color:#FFC46C!important}.pill-muted{background:rgba(255,255,255,.08)!important;color:#BBC4D0!important}.command-kicker,.result-label{color:var(--primary)!important}.stTabs [data-baseweb="tab"]{color:#8F99A8!important}.stTabs [aria-selected="true"]{color:var(--primary)!important}.streamlit-expanderHeader,[data-testid="stDataFrame"],[data-testid="stPlotlyChart"]{background:#0E1218!important;border-color:var(--line)!important;border-radius:0!important;box-shadow:none!important}@media(max-width:780px){.block-container{padding:1.4rem 1rem 3rem}.hero h1{font-size:2.5rem!important}.hero:after{display:none}.bento-grid{gap:1px!important}}
</style>
""",unsafe_allow_html=True)
st.markdown("""
<style>
.live-status{display:flex;align-items:center;gap:8px;margin:0 0 10px;color:#8F99A8;font-family:'DM Mono',monospace;font-size:.65rem;letter-spacing:.035em}.live-status span{display:inline-block;padding:3px 6px;background:rgba(200,255,99,.12);border:1px solid rgba(200,255,99,.3);color:#C8FF63;font-size:.58rem;font-weight:800;letter-spacing:.11em}
</style>
""",unsafe_allow_html=True)
init_db()
def session():return SessionLocal()

def auto_sync_enabled():
    return os.getenv("WORKPULSE_AUTO_SYNC_ENABLED","true").strip().lower() in {"1","true","yes","on"}

def auto_sync_interval_minutes():
    try:return max(5,int(os.getenv("WORKPULSE_AUTO_SYNC_MINUTES","15")))
    except ValueError:return 15

AUTO_SYNC_MINUTES=auto_sync_interval_minutes()

@st.fragment(run_every=AUTO_SYNC_MINUTES*60)
def auto_sync_status():
    """Poll existing read-only connections on a bounded schedule while the app is open."""
    if not auto_sync_enabled():
        st.caption("Auto-sync is paused in local configuration.")
        return
    with session() as sync_session:
        due=auto_sync_is_due(sync_session,AUTO_SYNC_MINUTES)
    if due:
        outcomes=auto_sync_configured_sources()
        errors=[name for name,result in outcomes.items() if "error" in result]
        synced=[name for name,result in outcomes.items() if "error" not in result]
        if errors:
            st.caption(f"Auto-sync needs attention: {', '.join(errors).title()}. Open Integrations to review the local connection.")
        elif synced:
            st.caption(f"Auto-sync active · {', '.join(synced).title()} checked just now · every {AUTO_SYNC_MINUTES} min")
            return
    with session() as sync_session:
        active=[source for source in sync_session.scalars(select(ConnectedSource)).all() if source.connection_status=="CONNECTED"]
        latest=max((source.last_sync_at for source in active if source.last_sync_at),default=None)
    if active:
        last=latest.strftime("%d %b · %I:%M %p") if latest else "waiting for first sync"
        st.caption(f"Auto-sync active · every {AUTO_SYNC_MINUTES} min · last sync {last}")
    else:
        st.caption("Auto-sync ready · connect a source to begin read-only updates.")

def evidence_snapshot():
    """A cheap local-data version key that invalidates answer cache after a sync."""
    with session() as s:
        raw_count=s.scalar(select(func.count(RawActivity.id))) or 0
        activity_count=s.scalar(select(func.count(NormalizedActivity.id))) or 0
        latest_raw=s.scalar(select(func.max(RawActivity.timestamp)))
        latest_task=s.scalar(select(func.max(Task.updated_at)))
    return f"{raw_count}:{activity_count}:{latest_raw}:{latest_task}"

def cached_local_answer(question):
    """Per-browser-session cache: keeps local evidence answers fast without sharing data."""
    cache=st.session_state.setdefault("workpulse_answer_cache",{})
    key=f"{evidence_snapshot()}::{question.strip().casefold()}"
    if key in cache:return cache[key],True
    with session() as s:result=answer(s,question)
    cache[key]=result
    while len(cache)>20:cache.pop(next(iter(cache)))
    return result,False

def requires_manager_review(question, force_review=False):
    intent=question.casefold()
    manager_terms=("verify","check whether","confirm","evidence check","proof","follow-up","follow up","draft","audit","verify karo","check karo","proof weak","प्रमाण","सत्यापित","जांच","जाँच")
    return force_review or any(term in intent for term in manager_terms)

def seed_if_empty():
    with session() as s:
        seed_enabled=os.getenv("WORKPULSE_SEED_DEMO","false").strip().lower() in {"1","true","yes","on"}
        if seed_enabled and not s.scalar(select(Employee.id).limit(1)):seed_demo(s)
seed_if_empty()

def hero(title, subtitle, eyebrow="WORK INTELLIGENCE"):
    st.markdown(f'''<div class="hero"><div class="eyebrow">{eyebrow}</div><h1>{title}</h1><p>{subtitle}</p><span class="hero-chip">LOCAL · PRIVATE · EVIDENCE-BACKED</span></div>''', unsafe_allow_html=True)

def section(title, subtitle=None):
    st.markdown(f'<div class="section-heading">{title}</div>', unsafe_allow_html=True)
    if subtitle: st.markdown(f'<div class="section-sub">{subtitle}</div>', unsafe_allow_html=True)

def bento_metrics(items):
    cards="".join(f'<div class="bento-card"><div class="bento-top"><span class="bento-icon">{icon}</span>{label}</div><strong>{value}</strong><p>{detail}</p></div>' for label,value,detail,icon in items)
    st.markdown(f'<div class="bento-grid">{cards}</div>',unsafe_allow_html=True)

NAVIGATION_PAGES=["Dashboard","Detect AI Assistant","Projects","Activity Timeline","Reports","Integrations","Settings"]
if "active_page" not in st.session_state:st.session_state["active_page"]="Dashboard"
if "workspace_nav" not in st.session_state:st.session_state["workspace_nav"]="Dashboard"

def sync_active_page():
    """Keep sidebar navigation and the in-dashboard People route in sync."""
    st.session_state["active_page"]=st.session_state["workspace_nav"]

def open_people_directory():
    st.session_state["active_page"]="Employees"
    # Employees intentionally has no sidebar item; Dashboard remains its parent.
    st.session_state["workspace_nav"]="Dashboard"

def open_dashboard():
    st.session_state["active_page"]="Dashboard"
    st.session_state["workspace_nav"]="Dashboard"

with st.sidebar:
    st.markdown('<div class="brand"><div class="brand-mark">DA</div><div><div class="brand-title">Detect AI</div><div class="brand-sub">Manager intelligence</div></div></div>',unsafe_allow_html=True)
    st.divider()
    st.radio("WORKSPACE",NAVIGATION_PAGES,key="workspace_nav",on_change=sync_active_page)
    st.divider()
    st.markdown('<span class="pill pill-DEMO">DEMO DATA</span>',unsafe_allow_html=True)
    st.caption("Synthetic company data only")
    st.markdown("<br><span class='eyebrow'>AI ENGINE</span>",unsafe_allow_html=True)
    st.caption(f"Ollama · {MODEL}" if available() and MODEL else "Deterministic local fallback")

    auto_sync_status()

page=st.session_state["active_page"]

def status_color(x):return {"COMPLETED":"green","IN_PROGRESS":"blue","STARTED":"blue","BLOCKED":"red","PENDING":"orange","UNKNOWN":"gray"}.get(x,"gray")

@st.fragment(run_every=30)
def live_project_pulse():
    """Refresh only the operational chart, without interrupting the rest of the dashboard."""
    with session() as live_session:
        df=task_dataframe(live_session)
        latest_signal=live_session.scalar(select(func.max(NormalizedActivity.timestamp)))
    section("Project pulse","Live task distribution from the latest work evidence")
    refreshed_at=datetime.now().strftime("%I:%M:%S %p")
    latest_label=latest_signal.strftime("%d %b · %I:%M %p") if latest_signal else "No activity yet"
    st.markdown(f'<div class="live-status"><span>LIVE</span> Auto-refreshes every 30 seconds · Refreshed {refreshed_at} · Latest signal {latest_label}</div>',unsafe_allow_html=True)
    if df.empty:
        st.info("No task data is available yet. Connect a source or add a project update to populate the live chart.")
        return
    chart=px.bar(
        df.groupby(["Project","Status"]).size().reset_index(name="Tasks"),
        x="Project",y="Tasks",color="Status",barmode="stack",
        color_discrete_map={"COMPLETED":"#C8FF63","IN_PROGRESS":"#8782FF","BLOCKED":"#FF6B6B","PENDING":"#FFB957","STARTED":"#5CB8FF","UNKNOWN":"#667085"},
    )
    chart.update_layout(height=330,margin=dict(l=0,r=0,t=8,b=0),plot_bgcolor="#0E1218",paper_bgcolor="#0E1218",legend_title_text="",font=dict(family="Inter",color="#DCE3EC"),xaxis=dict(title="",showgrid=False),yaxis=dict(title="Tasks",gridcolor="rgba(255,255,255,.09)"))
    st.plotly_chart(chart,use_container_width=True,config={"displayModeBar":False})

if page=="Dashboard":
    with session() as s:
        employees=s.scalar(select(func.count(Employee.id))) or 0;projects=s.scalar(select(func.count(Project.id))) or 0;activities=s.scalar(select(func.count(NormalizedActivity.id))) or 0
        counts=dict(s.execute(select(Task.status,func.count(Task.id)).group_by(Task.status)).all())
        hero("Work intelligence\nwithout the noise.","Live operational signals, verified evidence, and a clear view of what needs a manager's attention.","DETECT AI / COMMAND CENTER")
        bento_metrics([
            ("People",employees,"Contributors in scope","01"),
            ("Projects",projects,"Active initiatives","02"),
            ("Verified work",counts.get("COMPLETED",0),"Completed with evidence","03"),
            ("Needs attention",counts.get("BLOCKED",0),"Current blocked signals","04"),
        ])
        st.button("People directory →",key="open_people_directory",on_click=open_people_directory)
        left,right=st.columns([1.35,.85],gap="large")
        with left:
            live_project_pulse()
        with right:
            all_blockers=s.scalars(select(Blocker).order_by(Blocker.detected_at.desc()).limit(30)).all()
            blockers=[];seen_projects=set()
            for blocker in all_blockers:
                project_name=blocker.task.project.name if blocker.task and blocker.task.project else "Unmapped"
                if project_name not in seen_projects:
                    seen_projects.add(project_name);blockers.append(blocker)
                if len(blockers)==3: break
            risk_cards="".join(f'<div class="blocker"><b>{b.task.project.name if b.task and b.task.project else "Unmapped"}</b>{b.description}<div class="blocker-meta">Latest project blocker</div></div>' for b in blockers) or '<div class="evidence-note">No confirmed blockers right now.</div>'
            st.markdown(f'<div class="risk-panel"><div class="risk-title">Risk radar</div><div class="risk-copy">Latest confirmed blocker per project</div>{risk_cards}</div>',unsafe_allow_html=True)
        section("Recent evidence","The most recent normalized work signals")
        rows=s.scalars(select(NormalizedActivity).order_by(NormalizedActivity.timestamp.desc()).limit(10)).all()
        st.dataframe(pd.DataFrame([{"When":x.timestamp.strftime("%d %b · %I:%M %p"),"Employee":x.employee.name if x.employee else "Unknown","Project":x.project.name if x.project else "Review","Status":x.activity_type,"Activity":x.description} for x in rows]),use_container_width=True,hide_index=True)
elif page=="Detect AI Assistant":
    hero("One assistant for every work question.","Ask normally for a fast evidence-backed answer. Ask to verify, confirm, or draft a follow-up and the formal manager workflow runs automatically.","DETECT AI ASSISTANT")
    st.markdown('<div class="evidence-note">Answers use local evidence only. Repeated normal questions are cached in this browser session and refresh automatically after new data is synced.</div>',unsafe_allow_html=True)
    st.caption("Language-aware replies: ask in English, Roman Hinglish, or Hindi (देवनागरी) and Detect AI will reply in the same style.")
    prompts=st.columns(3)
    for col,text in zip(prompts,["What work was completed recently?","Which tasks are blocked?","Verify whether Rahul completed Payment Platform API validation and draft a follow-up if proof is weak."]):
        if col.button(text,use_container_width=True,key=f"assistant_prompt_{text[:12]}"):
            st.session_state["workpulse_question"]=text
    with session() as s:
        people=s.scalars(select(Employee).order_by(Employee.name)).all()
    with st.form("workpulse_assistant_form",clear_on_submit=False):
        left,right=st.columns([1.45,.55],gap="large")
        with left:
            st.markdown('<div class="command-kicker">ASK DETECT AI</div>',unsafe_allow_html=True)
            question=st.text_area("What do you want to know?",key="workpulse_question",placeholder="Example: Kya Payment Platform API validation complete hui? Proof weak ho to follow-up draft karo.",height=120)
        with right:
            st.markdown('<div class="command-kicker">OPTIONAL REVIEW</div>',unsafe_allow_html=True)
            force_review=st.checkbox("Run formal manager review",value=False,key="workpulse_force_review")
            employee=st.selectbox("Employee scope",[None]+people,format_func=lambda person:"Auto-detect from question" if person is None else person.name,key="workpulse_employee")
            draft_follow_up=st.checkbox("Draft follow-up if proof is weak",value=True,key="workpulse_followup")
            execute=st.form_submit_button("Ask Detect AI",type="primary",use_container_width=True)
    if execute:
        if not question.strip():
            st.warning("Ask a work question first.")
        elif requires_manager_review(question,force_review):
            with st.status("Checking evidence and preparing a manager decision…",expanded=True) as agent_status:
                with session() as s:
                    manager_result=run_manager_agent(s,question,employee.id if employee else None,draft_follow_up)
                for item in manager_result["trace"]:
                    st.write(f"**{item['step']}** · {item['status']} — {item['detail']}")
                agent_status.update(label=f"Manager review complete · {manager_result['decision']}",state="complete")
            st.session_state["manager_last_run_id"]=manager_result["run_id"]
            st.session_state.pop("workpulse_last_answer",None)
        else:
            with st.spinner("Reading local evidence…"):
                response,cache_hit=cached_local_answer(question)
            st.session_state["workpulse_last_answer"]={"question":question,"response":response,"cache_hit":cache_hit}
            st.session_state.pop("manager_last_run_id",None)
    direct_answer=st.session_state.get("workpulse_last_answer")
    if direct_answer:
        st.write("")
        st.markdown('<div class="result-label">Evidence-backed answer</div>',unsafe_allow_html=True)
        if direct_answer["cache_hit"]: st.caption("Fast response from your local session cache. It will refresh automatically after the next sync.")
        st.markdown(f'<div class="assistant-answer">{direct_answer["response"].replace(chr(10),"<br>")}</div>',unsafe_allow_html=True)
    run_id=st.session_state.get("manager_last_run_id")
    if run_id:
        with session() as s:
            run=s.get(AgentRun,run_id)
            draft=s.scalar(select(ActionDraft).where(ActionDraft.agent_run_id==run_id))
            if run:
                plan=json.loads(run.plan_json);trace=json.loads(run.tool_trace_json);manager_data=json.loads(run.result_json)
        if run:
            st.write("")
            a,b,c=st.columns(3)
            a.metric("Decision",run.decision.replace("_"," "))
            b.metric("Evidence checked",len(manager_data.get("evidence",[])))
            c.metric("Action",draft.status.replace("_"," ") if draft else "NONE")
            st.markdown('<div class="result-label">Formal manager review</div>',unsafe_allow_html=True)
            st.markdown(f'<div class="assistant-answer"><b>Detect AI brief</b><br>{manager_data["summary"]}</div>',unsafe_allow_html=True)
            tab_plan,tab_evidence,tab_action=st.tabs(["Plan & trace","Evidence","Action draft"])
            with tab_plan:
                st.dataframe(pd.DataFrame(plan),use_container_width=True,hide_index=True)
                st.dataframe(pd.DataFrame(trace),use_container_width=True,hide_index=True)
            with tab_evidence:
                evidence_rows=manager_data.get("evidence",[])
                if evidence_rows: st.dataframe(pd.DataFrame(evidence_rows),use_container_width=True,hide_index=True)
                else: st.info("No evidence was found for this question.")
            with tab_action:
                if not draft:
                    st.info("No follow-up was drafted because evidence was sufficient, or drafting was disabled.")
                else:
                    st.caption("Draft only. It cannot send Gmail or Slack messages.")
                    st.text_area("Proposed follow-up",draft.content,height=180,disabled=True,key=f"draft_preview_{draft.id}")
                    if draft.status=="PENDING_APPROVAL":
                        if st.button("Approve draft for manager review",type="primary",key=f"approve_draft_{draft.id}"):
                            with session() as s: approve_action_draft(s,draft.id)
                            st.success("Draft approved and stored. External sending remains disabled.")
                    else: st.success("This draft was approved and stored. It has not been sent externally.")
    with st.expander("How Detect AI works"):
        st.caption("One assistant on screen; seven specialist agents work behind it.")
        st.dataframe(pd.DataFrame(AGENT_CATALOG),use_container_width=True,hide_index=True)
    with st.expander("Manager review history"):
        with session() as s:
            runs=s.scalars(select(AgentRun).order_by(AgentRun.created_at.desc()).limit(8)).all()
            if runs: st.dataframe(pd.DataFrame([{"Run":f"#{item.id}","When":item.created_at.strftime("%d %b · %I:%M %p"),"Decision":item.decision,"Question":item.objective} for item in runs]),use_container_width=True,hide_index=True)
            else: st.info("No formal reviews yet.")
elif page=="Employees":
    st.button("← Back to dashboard",key="back_to_dashboard",on_click=open_dashboard)
    hero("Your team, in context.","Inspect projects, timelines, tasks, and the evidence behind every status.","PEOPLE DIRECTORY")
    with session() as s:
        people=s.scalars(select(Employee)).all();section("Team directory",f"{len(people)} people in the synthetic demo workspace");st.dataframe(pd.DataFrame([{"Name":x.name,"Email":x.email,"Role":x.role,"Projects":" · ".join(p.name for p in x.projects)} for x in people]),use_container_width=True,hide_index=True)
        with st.expander("Add employee"):
            with st.form("add_emp"):
                n=st.text_input("Name");e=st.text_input("Email");r=st.text_input("Role",value="Employee")
                if st.form_submit_button("Add") and n and e:
                    s.add(Employee(name=n,email=e,role=r));s.commit();st.rerun()
        chosen=st.selectbox("Individual timeline",people,format_func=lambda x:x.name)
        ts=s.scalars(select(Task).where(Task.employee_id==chosen.id).order_by(Task.updated_at.desc())).all()
        st.dataframe(pd.DataFrame([{"Task":t.title,"Status":t.status,"Project":t.project.name if t.project else "Review","Updated":t.updated_at} for t in ts]),use_container_width=True,hide_index=True)
elif page=="Projects":
    hero("Projects at a glance.","See ownership, current state, and work signals attached to every initiative.","PORTFOLIO VIEW")
    with session() as s:
        ps=s.scalars(select(Project)).all()
        for p in ps:
            tasks=s.scalars(select(Task).where(Task.project_id==p.id)).all()
            completed=sum(t.status=="COMPLETED" for t in tasks)
            with st.expander(f"{p.name}  ·  {completed}/{len(tasks)} completed"):
                st.write(p.description);st.caption("Team · "+", ".join(e.name for e in p.employees));st.dataframe(pd.DataFrame([{"Task":t.title,"Status":t.status,"Employee":t.employee.name if t.employee else "Unassigned"} for t in tasks]),hide_index=True,use_container_width=True)
        with st.expander("Create project"):
            with st.form("project"):
                n=st.text_input("Project name");d=st.text_area("Description")
                if st.form_submit_button("Create") and n:s.add(Project(name=n,description=d));s.commit();st.rerun()
elif page=="Activity Timeline":
    hero("Every signal, traceable.","Filter work activity across people, projects, and sources — every record retains its evidence reference.","ACTIVITY TIMELINE")
    with session() as s:
        emps=s.scalars(select(Employee)).all();projs=s.scalars(select(Project)).all()
        a,b,c,d=st.columns(4);e=a.selectbox("Employee",[None]+emps,format_func=lambda x:"All" if x is None else x.name);p=b.selectbox("Project",[None]+projs,format_func=lambda x:"All" if x is None else x.name);source=c.selectbox("Source",["All","gmail","github","document"]);data_scope=d.selectbox("Data set",["All records","Live connected data","Demo data"])
        if data_scope=="Live connected data": st.caption("Showing only records imported from real authorized connections. Demo records are hidden.")
        q=select(NormalizedActivity).order_by(NormalizedActivity.timestamp.desc())
        if e:q=q.where(NormalizedActivity.employee_id==e.id)
        if p:q=q.where(NormalizedActivity.project_id==p.id)
        rows=s.scalars(q).all();data=[]
        for x in rows:
            raw=s.get(RawActivity,x.raw_id)
            if not raw: continue
            if source!="All" and raw.source_type!=source:continue
            is_demo=raw.source_url.startswith("demo://")
            if data_scope=="Live connected data" and is_demo:continue
            if data_scope=="Demo data" and not is_demo:continue
            ev=s.scalar(select(Evidence).where(Evidence.activity_id==x.id));data.append({"Timestamp":x.timestamp,"Employee":x.employee.name if x.employee else "Unknown","Project":x.project.name if x.project else "Review","Source":raw.source_type,"Description":x.description,"Evidence":ev.source_url if ev else "—","Verification":ev.verification_status if ev else "—"})
        st.dataframe(pd.DataFrame(data),use_container_width=True,hide_index=True)
elif page=="Reports":
    hero("Share clear project reality.","Generate manager-friendly reports directly from the local evidence store.","REPORTS CENTER")
    with session() as s:
        left,right=st.columns([.7,1.3],gap="large")
        with left:kind=st.selectbox("Report type",["Daily employee activity","Weekly employee","Project progress","Pending task","Blocker","Evidence verification"])
        text=report_text(s,kind);df=task_dataframe(s)
        tasks=s.scalars(select(Task).order_by(Task.updated_at.desc())).all()
        evidences=s.scalars(select(Evidence).order_by(Evidence.id.desc())).all()
        blockers=s.scalars(select(Blocker).order_by(Blocker.detected_at.desc())).all()
        with right:section(kind,"Generated from current local records");st.markdown(f'<div class="assistant-answer">{text}</div>',unsafe_allow_html=True)
        c1,c2=st.columns(2);c1.download_button("Download CSV",df.to_csv(index=False),"workpulse_report.csv","text/csv",use_container_width=True);c2.download_button("Download PDF",report_pdf(kind,text,tasks,evidences,blockers),"workpulse_report.pdf","application/pdf",use_container_width=True)
        st.dataframe(df,use_container_width=True,hide_index=True)
elif page=="Integrations":
    hero("Connect only what is authorized.","Detect AI uses read-only, manager-approved sources and keeps the demo separate from real company data.","INTEGRATIONS")
    st.markdown('<div class="evidence-note">All integrations are read-only. Credentials stay local to this machine.</div>',unsafe_allow_html=True)
    with session() as s:
        source_status={x.source_type:x.connection_status for x in s.scalars(select(ConnectedSource)).all()}
    source_copy={"gmail":("Gmail","Read selected mail scope with Gmail read-only OAuth."),"github":("GitHub","Import commits, pull requests, and issues from allowed repositories."),"slack":("Slack","Read manager-authorized channels with a read-only bot token."),"document":("Documents","Process manager-uploaded PDF, DOCX, and TXT files locally.")}
    if "integration_provider" not in st.session_state: st.session_state["integration_provider"]="gmail"
    def choose_integration(provider): st.session_state["integration_provider"]=provider
    cards=st.columns(4)
    for col,key in zip(cards,source_copy):
        name,desc=source_copy[key];state=source_status.get(key,"NOT CONNECTED");col.markdown(f'<div class="source-card"><span class="pill pill-DEMO">{state}</span><h3>{name}</h3><p>{desc}</p><span class="pill pill-muted">LOCAL ONLY</span></div>',unsafe_allow_html=True)
        label=f"Open {name}" if state=="CONNECTED" else f"Connect {name}"
        col.button(label,key=f"open_{key}",use_container_width=True,on_click=choose_integration,args=(key,))
    provider=st.session_state["integration_provider"]
    provider_name=source_copy[provider][0]
    st.write("")
    section(f"{provider_name} connection",source_copy[provider][1])
    if provider=="gmail":
        st.caption("Connect your own Gmail account using Google OAuth. Detect AI requests **gmail.readonly** only and imports only the selected date range.")
        g1,g2=st.columns(2);gmail_start=g1.date_input("From",value=datetime.now().date()-timedelta(days=7),key="gmail_start");gmail_end=g2.date_input("To",value=datetime.now().date(),key="gmail_end")
        gmail_filter=st.text_input("Optional sender or subject filter",key="gmail_filter")
        oauth_file=os.getenv("GOOGLE_CLIENT_SECRETS","")
        oauth_ready=bool(oauth_file) and Path(oauth_file).exists()
        if not oauth_ready: st.warning("Google OAuth setup is required. Add a valid GOOGLE_CLIENT_SECRETS path to .env, then restart Detect AI.")
        if st.button("Connect Gmail & sync now",type="primary",disabled=not oauth_ready,key="connect_gmail"):
            try:
                Path("tokens").mkdir(exist_ok=True)
                service=gmail_service(oauth_file,"tokens/gmail_token.json")
                records=fetch_messages(service,gmail_start.isoformat(),(gmail_end+timedelta(days=1)).isoformat(),sender=gmail_filter if "@" in gmail_filter else "",subject="" if "@" in gmail_filter else gmail_filter)
                with session() as s: result=ingest_records(s,"gmail",records)
                st.success(f"Gmail sync complete: {result['inserted']} new records, {result['skipped']} duplicates skipped.")
            except Exception as ex: st.error(f"Gmail sync failed: {ex}")
    elif provider=="github":
        st.caption("Sync an authorized public repository without a token, or use a fine-grained token for private repositories. Tokens should be limited to read-only Contents and Pull requests permissions.")
        repositories=st.text_input("Repositories (owner/repo, comma-separated)",placeholder="your-org/payment-api, your-org/mobile-app",key="github_repositories")
        github_token=os.getenv("GITHUB_TOKEN","")
        if not github_token: st.info("No GitHub token configured: public repositories can be synced at GitHub's anonymous rate limit. Add GITHUB_TOKEN in .env for private repositories or higher limits.")
        if st.button("Connect GitHub & sync now",type="primary",key="connect_github"):
            repo_list=[x.strip() for x in repositories.split(",") if x.strip()]
            if not repo_list: st.warning("Enter at least one authorized repository in owner/repo format.")
            else:
                try:
                    records=[]
                    for repo in repo_list: records.extend(github_records(github_token,repo))
                    with session() as s: result=ingest_records(s,"github",records)
                    st.success(f"GitHub sync complete: {result['inserted']} new records, {result['skipped']} duplicates skipped.")
                except Exception as ex: st.error(f"GitHub sync failed: {ex}")
    elif provider=="slack":
        st.caption("Create a Slack app for your workspace, install it with the **channels:history** scope, then authorize only work channels you manage.")
        channel_ids=st.text_input("Authorized Slack channel IDs (comma-separated)",value=os.getenv("SLACK_CHANNEL_IDS",""),placeholder="C012ABC3456, C078XYZ9012")
        slack_ready=bool(os.getenv("SLACK_BOT_TOKEN"))
        if not slack_ready: st.warning("Slack setup is required. Add SLACK_BOT_TOKEN and SLACK_CHANNEL_IDS in .env, then restart Detect AI.")
        if st.button("Connect Slack & sync now",type="primary",disabled=not slack_ready,key="connect_slack"):
            ids=[x.strip() for x in channel_ids.split(",") if x.strip()]
            if not ids: st.warning("Enter at least one manager-authorized Slack channel ID.")
            else:
                try:
                    records=slack_records(os.environ["SLACK_BOT_TOKEN"],ids)
                    with session() as s: result=ingest_records(s,"slack",records)
                    st.success(f"Slack sync complete: {result['inserted']} new records, {result['skipped']} duplicates skipped.")
                except Exception as ex: st.error(f"Slack sync failed: {ex}")
    else:
        st.caption("Upload a document from an authorized work source. It remains local, is added to evidence, and can be used by the agents.")
        upload=st.file_uploader("Upload PDF, DOCX or TXT",type=["pdf","docx","txt"])
        if upload:
            path=Path("uploads")/upload.name;path.write_bytes(upload.getvalue())
            try:
                txt=extract_document(str(path));st.success(f"Extracted {len(txt)} characters locally.");st.text_area("Preview",txt[:3000],height=180,key="document_preview")
                if st.button("Add document to local evidence",type="primary",key="connect_document"):
                    source_id=f"document:{hashlib.sha256(upload.getvalue()).hexdigest()}"
                    record={"source_id":source_id,"url":path.resolve().as_uri(),"text":txt,"author":"Local document upload","timestamp":datetime.now()}
                    with session() as s: result=ingest_records(s,"document",[record])
                    st.success(f"Document added: {result['inserted']} new record, {result['skipped']} duplicate skipped.")
            except Exception as ex:st.error(f"Could not extract document: {ex}")
elif page=="Settings":
    hero("Privacy is a feature.","Detect AI is designed for authorized work intelligence — not employee surveillance or productivity scoring.","SETTINGS & PRIVACY")
    st.markdown('<div class="assistant-answer"><b>Data principles</b><br><br>• Read only explicitly authorized sources<br>• Preserve source-level evidence for each claim<br>• No external LLM transmission<br>• Do not infer productivity from message or commit counts</div>',unsafe_allow_html=True)
    if st.button("Reset synthetic demo data"):
        reset_db()
        with session() as s:seed_demo(s)
        st.success("Synthetic demo data reset.")
