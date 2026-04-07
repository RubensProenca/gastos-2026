import streamlit as st
from supabase import create_client
import pandas as pd

# ── Configuração da página ─────────────────────────────────────────────────────

st.set_page_config(
    page_title="Planilha de Gastos 2026",
    page_icon="💰",
    layout="wide",
)

st.markdown("""
<style>
    .block-container { padding-top: 2rem; }
    div[data-testid="stMetric"] {
        background: #f4f3ef;
        border-radius: 10px;
        padding: 1rem 1.5rem;
    }
</style>
""", unsafe_allow_html=True)

# ── Conexão com Supabase ───────────────────────────────────────────────────────

@st.cache_resource
def get_client():
    url = st.secrets["SUPABASE_URL"]
    key = st.secrets["SUPABASE_KEY"]
    return create_client(url, key)

supabase = get_client()

MESES = [
    "Janeiro", "Fevereiro", "Março", "Abril",
    "Maio", "Junho", "Julho", "Agosto",
    "Setembro", "Outubro", "Novembro", "Dezembro",
]

def fmt_brl(v):
    return f"R$ {v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")

# ── Funções de dados ───────────────────────────────────────────────────────────

def load_data(mes_filtro=None, busca=None):
    q = supabase.table("gastos").select("id, mes, descricao, valor_total").order("mes_num").order("id")
    res = q.execute()
    df = pd.DataFrame(res.data)
    if df.empty:
        return df
    if mes_filtro and mes_filtro != "Todos":
        df = df[df["mes"] == mes_filtro]
    if busca:
        df = df[df["descricao"].str.lower().str.contains(busca.lower())]
    return df.reset_index(drop=True)


def insert_gasto(mes, descricao, valor_total):
    mes_num = MESES.index(mes) + 1
    supabase.table("gastos").insert({
        "mes": mes,
        "mes_num": mes_num,
        "ano": 2026,
        "descricao": descricao,
        "valor_total": valor_total,
    }).execute()


def delete_gasto(gasto_id):
    supabase.table("gastos").delete().eq("id", gasto_id).execute()


def load_resumo():
    res = supabase.table("gastos").select("mes, mes_num, valor_total").execute()
    df = pd.DataFrame(res.data)
    if df.empty:
        return df
    df = df.groupby(["mes_num", "mes"], as_index=False)["valor_total"].sum()
    return df.sort_values("mes_num").reset_index(drop=True)


# ── Interface ──────────────────────────────────────────────────────────────────

st.title("💰 Planilha de Gastos 2026")

aba = st.tabs(["📋 Consultar", "➕ Nova Entrada", "📊 Resumo Mensal"])

# ── Aba 1: Consultar ───────────────────────────────────────────────────────────
with aba[0]:
    col1, col2 = st.columns([2, 1])
    with col1:
        busca = st.text_input("🔍 Buscar descrição", placeholder="Ex: Aluguel")
    with col2:
        mes_f = st.selectbox("📅 Filtrar por mês", ["Todos"] + MESES)

    df = load_data(mes_f, busca)

    if df.empty:
        st.info("Nenhum registro encontrado.")
    else:
        df_show = df.copy()
        df_show["valor_total"] = df_show["valor_total"].apply(fmt_brl)
        df_show.columns = ["ID", "Mês", "Descrição", "Valor Total"]
        st.dataframe(df_show.set_index("ID"), use_container_width=True, height=380)

        total = df["valor_total"].sum()
        c1, c2, c3 = st.columns(3)
        c1.metric("Total filtrado", fmt_brl(total))
        c2.metric("Registros", len(df))
        c3.metric("Média por item", fmt_brl(total / len(df)))

    st.divider()
    st.subheader("Remover registro")
    if not df.empty:
        descs = {row["id"]: f'#{row["id"]} — {row["mes"]} — {row["descricao"]}' for _, row in df.iterrows()}
        sel_id = st.selectbox("Selecione o registro", list(descs.keys()), format_func=lambda x: descs[x])
        if st.button("🗑️ Remover selecionado", type="secondary"):
            delete_gasto(sel_id)
            st.success(f"Registro #{sel_id} removido.")
            st.rerun()
    else:
        st.caption("Nenhum registro para remover.")

# ── Aba 2: Nova Entrada ────────────────────────────────────────────────────────
with aba[1]:
    st.subheader("Registrar novo gasto")

    with st.form("form_gasto", clear_on_submit=True):
        c1, c2, c3 = st.columns([1, 2, 1])
        with c1:
            mes_e = st.selectbox("Mês", MESES)
        with c2:
            desc_e = st.text_input("Descrição", placeholder="Ex: Conta de água")
        with c3:
            valor_e = st.number_input("Valor Total (R$)", min_value=0.01, step=0.01, format="%.2f")
        submitted = st.form_submit_button("✅ Adicionar gasto", type="primary", use_container_width=True)

    if submitted:
        if not desc_e.strip():
            st.error("Preencha a descrição.")
        elif valor_e <= 0:
            st.error("Informe um valor maior que zero.")
        else:
            insert_gasto(mes_e, desc_e.strip(), valor_e)
            st.success(f"✓ '{desc_e}' adicionado em {mes_e} — {fmt_brl(valor_e)}")
            st.rerun()

    st.divider()
    st.subheader("Últimos 10 registros")
    df_ult = load_data()
    if not df_ult.empty:
        df_show2 = df_ult.tail(10).copy()
        df_show2["valor_total"] = df_show2["valor_total"].apply(fmt_brl)
        df_show2.columns = ["ID", "Mês", "Descrição", "Valor Total"]
        st.dataframe(df_show2.set_index("ID"), use_container_width=True)

# ── Aba 3: Resumo Mensal ───────────────────────────────────────────────────────
with aba[2]:
    df_res = load_resumo()

    if df_res.empty:
        st.info("Nenhum dado disponível.")
    else:
        total_geral  = df_res["valor_total"].sum()
        media_mensal = total_geral / len(df_res)
        mes_caro     = df_res.loc[df_res["valor_total"].idxmax(), "mes"]

        c1, c2, c3 = st.columns(3)
        c1.metric("💰 Total Geral",   fmt_brl(total_geral))
        c2.metric("📅 Média Mensal",  fmt_brl(media_mensal))
        c3.metric("📈 Maior gasto",   mes_caro)

        st.divider()
        df_chart = df_res.set_index("mes")[["valor_total"]].rename(columns={"valor_total": "Valor Total (R$)"})
        st.bar_chart(df_chart, color="#1D9E75", use_container_width=True)

        st.divider()
        st.subheader("Detalhamento por mês")
        df_det = df_res[["mes", "valor_total"]].copy()
        df_det["valor_total"] = df_det["valor_total"].apply(fmt_brl)
        df_det.columns = ["Mês", "Total"]
        st.dataframe(df_det.set_index("Mês"), use_container_width=True)