"""
Gestão da Padaria (versão visual): pedidos + estoque.
Rodar:  py -m streamlit run app.py
"""
import sqlite3

from datetime import date
from html import escape

import altair as alt
import pandas as pd
import streamlit as st

DB = "padaria.db"
STATUS = ["recebido", "em_producao", "pronto", "entregue", "cancelado"]
BADGE = {
    "recebido": "🟡 recebido", "em_producao": "🟠 em produção", "pronto": "🔵 pronto",
    "entregue": "🟢 entregue", "cancelado": "🔴 cancelado",
}
LARANJA, VERDE, VERMELHO = "#C8702A", "#5B8C5A", "#B5473A"


# ---------- Banco de dados ----------
def conn():
    c = sqlite3.connect(DB)
    c.execute("PRAGMA foreign_keys = ON")
    return c


def init_db():
    c = conn()
    c.executescript(
        """
        CREATE TABLE IF NOT EXISTS produtos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT NOT NULL UNIQUE,
            preco REAL NOT NULL,
            estoque_atual INTEGER DEFAULT 0,
            estoque_minimo INTEGER DEFAULT 10
        );
        CREATE TABLE IF NOT EXISTS clientes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT NOT NULL,
            telefone TEXT
        );
        CREATE TABLE IF NOT EXISTS pedidos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            cliente_id INTEGER REFERENCES clientes(id),
            data_pedido TEXT DEFAULT (datetime('now','localtime')),
            status TEXT DEFAULT 'recebido'
        );
        CREATE TABLE IF NOT EXISTS itens_pedido (
            pedido_id INTEGER REFERENCES pedidos(id),
            produto_id INTEGER REFERENCES produtos(id),
            quantidade INTEGER NOT NULL,
            preco_unit REAL NOT NULL,
            PRIMARY KEY (pedido_id, produto_id)
        );
        CREATE TABLE IF NOT EXISTS movimentacao_estoque (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            produto_id INTEGER REFERENCES produtos(id),
            tipo TEXT NOT NULL,
            quantidade INTEGER NOT NULL,
            data_mov TEXT DEFAULT (datetime('now','localtime')),
            origem TEXT
        );
        """
    )
    c.commit()
    c.close()


def consulta(sql, params=()):
    c = conn()
    df = pd.read_sql_query(sql, c, params=params)
    c.close()
    return df


def executar(sql, params=()):
    c = conn()
    c.execute(sql, params)
    c.commit()
    c.close()


# ---------- Regras de negócio ----------
def criar_pedido(nome_cliente, telefone, itens):
    c = conn()
    row = c.execute("SELECT id FROM clientes WHERE nome = ?", (nome_cliente,)).fetchone()
    if row:
        cliente_id = row[0]
    else:
        cliente_id = c.execute(
            "INSERT INTO clientes (nome, telefone) VALUES (?, ?)", (nome_cliente, telefone)
        ).lastrowid
    pedido_id = c.execute("INSERT INTO pedidos (cliente_id) VALUES (?)", (cliente_id,)).lastrowid
    for prod_id, qtd, preco in itens:
        c.execute("INSERT INTO itens_pedido VALUES (?, ?, ?, ?)", (pedido_id, prod_id, qtd, preco))
    c.commit()
    c.close()
    return pedido_id


def mudar_status(pedido_id, novo_status):
    c = conn()
    atual = c.execute("SELECT status FROM pedidos WHERE id = ?", (pedido_id,)).fetchone()[0]
    if atual == "entregue":
        c.close()
        return False
    if novo_status == "entregue":
        itens = c.execute(
            "SELECT produto_id, quantidade FROM itens_pedido WHERE pedido_id = ?", (pedido_id,)
        ).fetchall()
        for prod_id, qtd in itens:
            c.execute("UPDATE produtos SET estoque_atual = estoque_atual - ? WHERE id = ?", (qtd, prod_id))
            c.execute(
                "INSERT INTO movimentacao_estoque (produto_id, tipo, quantidade, origem) "
                "VALUES (?, 'saida', ?, ?)", (prod_id, qtd, f"pedido {pedido_id}"),
            )
    c.execute("UPDATE pedidos SET status = ? WHERE id = ?", (novo_status, pedido_id))
    c.commit()
    c.close()
    return True


def registrar_entrada(produto_id, qtd, origem):
    c = conn()
    c.execute("UPDATE produtos SET estoque_atual = estoque_atual + ? WHERE id = ?", (qtd, produto_id))
    c.execute(
        "INSERT INTO movimentacao_estoque (produto_id, tipo, quantidade, origem) "
        "VALUES (?, 'entrada', ?, ?)", (produto_id, qtd, origem),
    )
    c.commit()
    c.close()


# ---------- Visual ----------
def barras_agrupadas(df, cores):
    """df com colunas: dia, serie, valor"""
    return (
        alt.Chart(df)
        .mark_bar(cornerRadiusTopLeft=6, cornerRadiusTopRight=6)
        .encode(
            x=alt.X("dia:N", title=None),
            xOffset="serie:N",
            y=alt.Y("valor:Q", title=None),
            color=alt.Color(
                "serie:N",
                scale=alt.Scale(domain=list(cores), range=list(cores.values())),
                legend=alt.Legend(orient="bottom", title=None),
            ),
            tooltip=["dia", "serie", "valor"],
        )
        .properties(height=280)
    )


ICONES = [("pão", "🥖"), ("pao", "🥖"), ("bolo", "🎂"), ("coxinha", "🍗"), ("salgad", "🥟"),
          ("café", "☕"), ("cafe", "☕"), ("doce", "🍩"), ("sonho", "🍩"), ("torta", "🥧"),
          ("queijo", "🧀"), ("leite", "🥛"), ("suco", "🧃"), ("refri", "🥤")]


def icone(nome):
    n = nome.lower()
    for chave, emoji in ICONES:
        if chave in n:
            return emoji
    return "🥐"


def cards_produtos(df, com_estoque=True):
    html = '<div class="grid">'
    for _, p in df.iterrows():
        html += (
            f'<div class="card-prod"><div class="ico">{icone(p["nome"])}</div>'
            f'<div class="nome">{escape(p["nome"])}</div>'
            f'<div class="preco">R$ {p["preco"]:.2f}</div>'
        )
        if com_estoque:
            baixo = p["estoque_atual"] <= p["estoque_minimo"]
            teto = max(p["estoque_minimo"] * 3, p["estoque_atual"], 1)
            pct = max(0, min(100, int(p["estoque_atual"] / teto * 100)))
            cor = VERMELHO if baixo else VERDE
            alerta = '<span class="pill" style="background:#B5473A">estoque baixo</span>' if baixo else ""
            html += (
                f'<div class="barra"><div style="width:{pct}%;background:{cor}"></div></div>'
                f'<div class="info">{p["estoque_atual"]} em estoque (mín. {p["estoque_minimo"]}) {alerta}</div>'
            )
        else:
            html += f'<div class="info">estoque mínimo: {p["estoque_minimo"]}</div>'
        html += "</div>"
    return html + "</div>"


CORES_STATUS = {"recebido": "#E8C23A", "em_producao": "#E8913A", "pronto": "#4A90C2",
                "entregue": "#5B8C5A", "cancelado": "#B5473A"}
DIAS = ["segunda-feira", "terça-feira", "quarta-feira", "quinta-feira", "sexta-feira", "sábado", "domingo"]
MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto",
         "setembro", "outubro", "novembro", "dezembro"]


def kpi(emoji, titulo, valor, cor):
    return (f'<div class="kpi" style="--cor:{cor}"><div class="kpi-ico">{emoji}</div>'
            f'<div><div class="kpi-tit">{titulo}</div><div class="kpi-val">{valor}</div></div></div>')


def lista_pedidos(df):
    html = '<div class="feed">'
    for _, p in df.iterrows():
        html += (f'<div class="feed-item"><b>#{p["id"]}</b> {escape(str(p["cliente"]))}'
                 f'<span class="pill" style="background:{CORES_STATUS[p["status"]]}">'
                 f'{p["status"].replace("_", " ")}</span>'
                 f'<span class="feed-val">R$ {p["total"]:.2f}</span></div>')
    return html + "</div>"


def kanban(df):
    html = '<div class="kanban">'
    for s in ["recebido", "em_producao", "pronto", "entregue"]:
        sub = df[df["status"] == s]
        html += (f'<div class="col"><div class="col-tit" style="border-color:{CORES_STATUS[s]}">'
                 f'{BADGE[s]} <span>{len(sub)}</span></div>')
        for _, p in sub.head(8).iterrows():
            html += (f'<div class="ped"><b>#{p["id"]}</b> {escape(str(p["cliente"]))}'
                     f'<div class="ped-info">R$ {p["total"]:.2f} · {str(p["data_pedido"])[11:16]}</div></div>')
        html += "</div>"
    return html + "</div>"


st.set_page_config(page_title="Padaria café em família", page_icon="🥖", layout="wide")
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Poppins:wght@400;600;700&display=swap');
    h1, h2, h3, .banner, [data-testid="stMetric"], .stTabs button, .card-prod {font-family: 'Poppins', sans-serif;}
    #MainMenu, footer {visibility: hidden;}
    .block-container {padding-top: 4.5rem; max-width: 1200px;}
    @keyframes subir {from {opacity: 0; transform: translateY(10px);} to {opacity: 1; transform: none;}}

    .banner {position: relative; overflow: hidden; color: #fff; padding: 26px 30px; border-radius: 22px;
             margin-bottom: 18px; background: linear-gradient(135deg, #F0A04B, #B5541C);
             box-shadow: 0 10px 26px rgba(181,84,28,.35);}
    .banner::after {content: "🥐"; position: absolute; right: 26px; top: -8px; font-size: 6rem;
             opacity: .25; transform: rotate(-12deg);}
    .banner h1 {margin: 0; color: #fff; font-size: 2.1rem; padding: 0;}
    .banner p {margin: 6px 0 0; opacity: .92;}

    [data-testid="stMetric"] {background: rgba(200,112,42,.12); border-left: 6px solid #C8702A;
             border-radius: 18px; padding: 14px 18px; animation: subir .5s ease both;
             transition: transform .2s, box-shadow .2s;}
    [data-testid="stMetric"]:hover {transform: translateY(-3px); box-shadow: 0 8px 20px rgba(200,112,42,.25);}
    [data-testid="stMetricValue"] {color: #C8702A; font-weight: 700;}

    .stTabs [data-baseweb="tab-list"] {gap: 8px; flex-wrap: wrap; border-bottom: 0;}
    .stTabs [data-baseweb="tab-highlight"], .stTabs [data-baseweb="tab-border"] {display: none;}
    .stTabs [data-baseweb="tab"] {border-radius: 999px; padding: 8px 18px; background: rgba(200,112,42,.10);}
    .stTabs [aria-selected="true"] {background: #C8702A;}
    .stTabs [aria-selected="true"] p {color: #fff; font-weight: 600;}

    .stButton > button, .stFormSubmitButton > button {background: #C8702A; color: #fff; border: 0;
             border-radius: 999px; font-weight: 600; padding: 8px 22px; transition: transform .15s;}
    .stButton > button:hover, .stFormSubmitButton > button:hover {background: #A95A1D; color: #fff;
             transform: scale(1.04);}
    [data-testid="stVerticalBlockBorderWrapper"] {border-radius: 18px; transition: transform .2s, box-shadow .2s;}
    [data-testid="stVerticalBlockBorderWrapper"]:hover {box-shadow: 0 6px 18px rgba(200,112,42,.2);}

    .grid {display: grid; grid-template-columns: repeat(auto-fill, minmax(210px, 1fr)); gap: 14px; margin: 8px 0 18px;}
    .card-prod {background: rgba(200,112,42,.10); border: 1px solid rgba(200,112,42,.25); border-radius: 20px;
             padding: 16px; animation: subir .5s ease both; transition: transform .2s, box-shadow .2s;}
    .card-prod:hover {transform: translateY(-4px); box-shadow: 0 10px 24px rgba(200,112,42,.28);}
    .card-prod .ico {font-size: 2.4rem;}
    .card-prod .nome {font-weight: 700; font-size: 1.05rem; margin-top: 4px;}
    .card-prod .preco {color: #C8702A; font-weight: 700; font-size: 1.3rem;}
    .card-prod .barra {height: 8px; border-radius: 99px; background: rgba(128,128,128,.25); overflow: hidden; margin-top: 10px;}
    .card-prod .barra > div {height: 100%; border-radius: 99px;}
    .card-prod .info {font-size: .8rem; opacity: .85; margin-top: 6px;}
    .pill {display: inline-block; padding: 2px 10px; border-radius: 99px; font-size: .7rem; font-weight: 600; color: #fff;}

    .stApp {background-image: radial-gradient(900px 420px at 100% 0%, rgba(240,160,75,.16), transparent 60%),
                             radial-gradient(700px 420px at 0% 100%, rgba(181,84,28,.12), transparent 60%);}
    h3 {border-left: 5px solid #C8702A; padding-left: 12px !important;}
    .banner .data {text-transform: capitalize; opacity: .92; font-size: .85rem; font-weight: 600; letter-spacing: .04em;}
    .chips {display: flex; gap: 8px; flex-wrap: wrap; margin-top: 14px;}
    .chips span {background: rgba(255,255,255,.22); padding: 5px 14px; border-radius: 999px; font-size: .8rem;}
    .kpis {display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: 14px; margin-bottom: 10px;}
    .kpi {display: flex; align-items: center; gap: 14px; padding: 18px; border-radius: 22px;
          background: linear-gradient(135deg, color-mix(in srgb, var(--cor) 24%, transparent), rgba(128,128,128,.05));
          border: 1px solid color-mix(in srgb, var(--cor) 45%, transparent);
          animation: subir .5s ease both; transition: transform .2s, box-shadow .2s;}
    .kpi:hover {transform: translateY(-4px); box-shadow: 0 10px 24px color-mix(in srgb, var(--cor) 35%, transparent);}
    .kpi-ico {font-size: 1.9rem; width: 58px; height: 58px; display: grid; place-items: center;
              border-radius: 18px; background: var(--cor);}
    .kpi-tit {font-size: .75rem; opacity: .8; text-transform: uppercase; letter-spacing: .06em;}
    .kpi-val {font-size: 1.7rem; font-weight: 700; line-height: 1.15;}
    .card-prod .ico {width: 58px; height: 58px; display: grid; place-items: center; font-size: 2rem;
                     border-radius: 18px; background: rgba(200,112,42,.22);}
    .kanban {display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: 14px; margin: 8px 0 18px;}
    .col {background: rgba(128,128,128,.08); border-radius: 20px; padding: 12px; min-height: 110px;}
    .col-tit {font-weight: 700; border-bottom: 3px solid; padding-bottom: 8px; margin-bottom: 10px;
              display: flex; justify-content: space-between; align-items: center;}
    .col-tit span {background: rgba(128,128,128,.28); border-radius: 999px; padding: 0 10px; font-size: .85rem;}
    .ped {background: rgba(200,112,42,.14); border-radius: 14px; padding: 10px 12px; margin-bottom: 8px;
          animation: subir .4s ease both; transition: transform .2s;}
    .ped:hover {transform: translateY(-2px);}
    .ped-info {font-size: .8rem; opacity: .8; margin-top: 2px;}
    .feed-item {display: flex; align-items: center; gap: 10px; padding: 10px 14px; border-radius: 14px;
                background: rgba(200,112,42,.10); margin-bottom: 8px;}
    .feed-item .pill {margin-left: auto;}
    .feed-val {font-weight: 700; color: #C8702A; min-width: 84px; text-align: right;}

    @media (max-width: 640px) {
      .banner h1 {font-size: 1.5rem;} .banner::after {font-size: 3.6rem;} .banner {padding: 18px 20px;}
    }
    </style>
    """,
    unsafe_allow_html=True,
)
init_db()

hoje = date.today()
n_aberto = consulta("SELECT COUNT(*) AS n FROM pedidos WHERE status NOT IN ('entregue','cancelado')").iloc[0]["n"]
n_prod = consulta("SELECT COUNT(*) AS n FROM produtos").iloc[0]["n"]
n_baixo = consulta("SELECT COUNT(*) AS n FROM produtos WHERE estoque_atual <= estoque_minimo").iloc[0]["n"]
st.markdown(
    f'<div class="banner"><div class="data">{DIAS[hoje.weekday()]}, {hoje.day} de {MESES[hoje.month - 1]}</div>'
    '<h1>🥖 Padaria café em família</h1><p>Pedidos, estoque e vendas em um só lugar</p>'
    f'<div class="chips"><span>⏳ {n_aberto} pedidos em aberto</span><span>🍞 {n_prod} produtos</span>'
    f'<span>⚠️ {n_baixo} com estoque baixo</span></div></div>',
    unsafe_allow_html=True,
)

tab_dash, tab_prod, tab_novo, tab_ped, tab_est = st.tabs(
    ["📊 Painel", "🍞 Produtos", "🧾 Novo pedido", "📦 Pedidos", "🏬 Estoque"]
)

# ----- Painel -----
with tab_dash:
    r = consulta(
        """
        SELECT
          COALESCE(SUM(date(data_pedido) = date('now','localtime')), 0) AS recebidos_hoje,
          COALESCE(SUM(status = 'entregue'
                       AND date(data_pedido) = date('now','localtime')), 0) AS entregues_hoje,
          COALESCE(SUM(status NOT IN ('entregue','cancelado')), 0) AS em_aberto
        FROM pedidos
        """
    ).iloc[0]
    fat = consulta(
        """
        SELECT COALESCE(SUM(i.quantidade * i.preco_unit), 0) AS total
        FROM pedidos p JOIN itens_pedido i ON i.pedido_id = p.id
        WHERE p.status = 'entregue'
        """
    ).iloc[0]["total"]

    st.markdown(
        '<div class="kpis">'
        + kpi("📥", "Recebidos hoje", int(r["recebidos_hoje"]), "#E8913A")
        + kpi("📤", "Entregues hoje", int(r["entregues_hoje"]), "#5B8C5A")
        + kpi("⏳", "Em aberto", int(r["em_aberto"]), "#4A90C2")
        + kpi("💰", "Faturamento", f"R$ {fat:,.2f}", "#B5541C")
        + "</div>",
        unsafe_allow_html=True,
    )

    g1, g2 = st.columns(2)
    with g1:
        st.subheader("Pedidos por dia")
        por_dia = consulta(
            """
            SELECT date(data_pedido) AS dia, COUNT(*) AS recebidos,
                   SUM(status = 'entregue') AS entregues
            FROM pedidos GROUP BY dia ORDER BY dia
            """
        )
        if por_dia.empty:
            st.info("Ainda não há pedidos.")
        else:
            longo = por_dia.melt("dia", var_name="serie", value_name="valor")
            st.altair_chart(barras_agrupadas(longo, {"recebidos": LARANJA, "entregues": VERDE}),
                            width="stretch")
    with g2:
        st.subheader("Entradas x saídas de estoque")
        mov = consulta(
            """
            SELECT date(data_mov) AS dia, tipo AS serie, SUM(quantidade) AS valor
            FROM movimentacao_estoque GROUP BY dia, tipo ORDER BY dia
            """
        )
        if mov.empty:
            st.info("Ainda não há movimentações.")
        else:
            st.altair_chart(barras_agrupadas(mov, {"entrada": VERDE, "saida": VERMELHO}),
                            width="stretch")

    g3, g4 = st.columns(2)
    with g3:
        st.subheader("🏆 Mais vendidos")
        top = consulta(
            """
            SELECT pr.nome, SUM(i.quantidade) AS vendidos
            FROM itens_pedido i
            JOIN pedidos p ON p.id = i.pedido_id AND p.status = 'entregue'
            JOIN produtos pr ON pr.id = i.produto_id
            GROUP BY pr.nome ORDER BY vendidos DESC LIMIT 5
            """
        )
        if top.empty:
            st.info("Nenhuma venda entregue ainda.")
        else:
            st.altair_chart(
                alt.Chart(top).mark_bar(cornerRadius=6, color=LARANJA).encode(
                    x=alt.X("vendidos:Q", title=None),
                    y=alt.Y("nome:N", sort="-x", title=None),
                    tooltip=["nome", "vendidos"],
                ).properties(height=240),
                width="stretch",
            )
    with g4:
        st.subheader("📦 Estoque atual")
        est = consulta("SELECT nome, estoque_atual, estoque_minimo FROM produtos")
        if est.empty:
            st.info("Cadastre produtos para ver o estoque.")
        else:
            est["situação"] = est.apply(
                lambda x: "baixo" if x["estoque_atual"] <= x["estoque_minimo"] else "ok", axis=1
            )
            st.altair_chart(
                alt.Chart(est).mark_bar(cornerRadius=6).encode(
                    x=alt.X("estoque_atual:Q", title=None),
                    y=alt.Y("nome:N", sort="-x", title=None),
                    color=alt.Color("situação:N", legend=alt.Legend(orient="bottom", title=None),
                                    scale=alt.Scale(domain=["ok", "baixo"], range=[VERDE, VERMELHO])),
                    tooltip=["nome", "estoque_atual", "estoque_minimo"],
                ).properties(height=240),
                width="stretch",
            )
            baixo = est[est["situação"] == "baixo"]["nome"].tolist()
            if baixo:
                st.warning("⚠️ Estoque baixo: " + ", ".join(baixo))

    g5, g6 = st.columns(2)
    with g5:
        st.subheader("🍩 Pedidos por status")
        por_status = consulta("SELECT status, COUNT(*) AS qtd FROM pedidos GROUP BY status")
        if por_status.empty:
            st.info("Ainda não há pedidos.")
        else:
            por_status["status"] = por_status["status"].map(BADGE)
            st.altair_chart(
                alt.Chart(por_status).mark_arc(innerRadius=60, cornerRadius=6).encode(
                    theta="qtd:Q",
                    color=alt.Color("status:N", legend=alt.Legend(orient="bottom", title=None),
                                    scale=alt.Scale(domain=list(BADGE.values()),
                                                    range=list(CORES_STATUS.values()))),
                    tooltip=["status", "qtd"],
                ).properties(height=260),
                width="stretch",
            )
    with g6:
        st.subheader("🕒 Últimos pedidos")
        ult = consulta(
            """
            SELECT p.id, c.nome AS cliente, p.status, COALESCE(SUM(i.quantidade * i.preco_unit), 0) AS total
            FROM pedidos p LEFT JOIN clientes c ON c.id = p.cliente_id
            LEFT JOIN itens_pedido i ON i.pedido_id = p.id
            GROUP BY p.id ORDER BY p.id DESC LIMIT 5
            """
        )
        if ult.empty:
            st.info("Ainda não há pedidos.")
        else:
            st.markdown(lista_pedidos(ult), unsafe_allow_html=True)

# ----- Produtos -----
with tab_prod:
    st.subheader("Cadastrar produto")
    with st.form("form_produto", clear_on_submit=True):
        f1, f2, f3, f4 = st.columns(4)
        nome = f1.text_input("Nome")
        preco = f2.number_input("Preço (R$)", min_value=0.0, step=0.5)
        est_ini = f3.number_input("Estoque inicial (vai p/ aba Estoque)", min_value=0, step=1)
        est_min = f4.number_input("Estoque mínimo", min_value=0, step=1, value=10)
        if st.form_submit_button("Salvar produto") and nome.strip():
            try:
                c = conn()
                novo_id = c.execute(
                    "INSERT INTO produtos (nome, preco, estoque_atual, estoque_minimo) "
                    "VALUES (?, ?, ?, ?)", (nome.strip(), preco, est_ini, est_min),
                ).lastrowid
                if est_ini > 0:
                    c.execute(
                        "INSERT INTO movimentacao_estoque (produto_id, tipo, quantidade, origem) "
                        "VALUES (?, 'entrada', ?, 'estoque inicial')", (novo_id, est_ini),
                    )
                c.commit()
                c.close()
                st.rerun()
            except sqlite3.IntegrityError:
                st.error("Já existe um produto com esse nome.")

    st.subheader("Catálogo de produtos")
    st.caption("Aqui ficam nome, preço e estoque mínimo. As quantidades em estoque ficam na aba Estoque.")
    catalogo = consulta("SELECT nome, preco, estoque_minimo FROM produtos")
    if catalogo.empty:
        st.info("Nenhum produto cadastrado ainda.")
    else:
        st.markdown(cards_produtos(catalogo, com_estoque=False), unsafe_allow_html=True)

produtos = consulta("SELECT id, nome, preco, estoque_atual FROM produtos")

# ----- Novo pedido -----
with tab_novo:
    if "aviso" in st.session_state:
        st.success(st.session_state.pop("aviso"))
    st.subheader("Registrar pedido")
    if produtos.empty:
        st.warning("Cadastre produtos primeiro.")
    else:
        n = st.session_state.setdefault("ped_n", 0)
        c1, c2 = st.columns(2)
        cliente = c1.text_input("👤 Nome do cliente", key=f"cli_{n}")
        telefone = c2.text_input("📞 Telefone", key=f"tel_{n}")
        st.write("**Escolha os itens:**")
        cols = st.columns(3)
        qtds = {}
        for k, p in produtos.iterrows():
            with cols[k % 3].container(border=True):
                st.markdown(f"**{icone(p['nome'])} {p['nome']}**")
                st.caption(f"R$ {p['preco']:.2f} · estoque {p['estoque_atual']}")
                qtds[int(p["id"])] = st.number_input(
                    "Quantidade", min_value=0, step=1, key=f"q_{p['id']}_{n}",
                    label_visibility="collapsed",
                )
        precos = dict(zip(produtos["id"].astype(int), produtos["preco"]))
        itens = [(pid, q, float(precos[pid])) for pid, q in qtds.items() if q > 0]
        total = sum(q * pr for _, q, pr in itens)
        st.metric("🧾 Total do pedido", f"R$ {total:,.2f}")
        if st.button("✅ Criar pedido"):
            if not cliente.strip() or not itens:
                st.error("Informe o cliente e pelo menos um item.")
            else:
                pid = criar_pedido(cliente.strip(), telefone, itens)
                st.session_state["aviso"] = f"Pedido #{pid} criado com sucesso!"
                st.session_state["ped_n"] += 1
                st.rerun()

# ----- Pedidos -----
with tab_ped:
    st.subheader("Pedidos")
    pedidos = consulta(
        """
        SELECT p.id, c.nome AS cliente, p.data_pedido, p.status,
               COALESCE(SUM(i.quantidade * i.preco_unit), 0) AS total
        FROM pedidos p
        LEFT JOIN clientes c ON c.id = p.cliente_id
        LEFT JOIN itens_pedido i ON i.pedido_id = p.id
        GROUP BY p.id ORDER BY p.id DESC
        """
    )
    if not pedidos.empty:
        st.markdown(kanban(pedidos), unsafe_allow_html=True)
        st.subheader("Todos os pedidos")
    mostrar = pedidos.copy()
    mostrar["status"] = mostrar["status"].map(BADGE)
    st.dataframe(
        mostrar, hide_index=True, width="stretch",
        column_config={
            "id": "Nº", "cliente": "Cliente", "data_pedido": "Data", "status": "Status",
            "total": st.column_config.NumberColumn("Total", format="R$ %.2f"),
        },
    )
    if not pedidos.empty:
        st.subheader("Atualizar status")
        u1, u2, u3 = st.columns([1, 2, 1])
        pid_sel = u1.selectbox("Pedido nº", pedidos["id"])
        novo = u2.selectbox("Novo status", STATUS, format_func=lambda s: BADGE[s])
        u3.write("")
        if u3.button("Atualizar"):
            if mudar_status(int(pid_sel), novo):
                st.rerun()
            else:
                st.warning("Esse pedido já foi entregue e não pode mudar.")

# ----- Estoque -----
with tab_est:
    st.subheader("Estoque atual")
    atual = consulta("SELECT nome, preco, estoque_atual, estoque_minimo FROM produtos")
    if atual.empty:
        st.info("Nenhum produto cadastrado ainda.")
    else:
        st.markdown(cards_produtos(atual), unsafe_allow_html=True)

    st.subheader("Registrar entrada de estoque")
    if produtos.empty:
        st.warning("Cadastre produtos primeiro.")
    else:
        with st.form("form_entrada", clear_on_submit=True):
            e1, e2, e3 = st.columns(3)
            prod_sel = e1.selectbox(
                "Produto", produtos["id"],
                format_func=lambda i: produtos.loc[produtos.id == i, "nome"].iloc[0],
            )
            qtd_ent = e2.number_input("Quantidade", min_value=1, step=1)
            origem = e3.text_input("Origem", value="produção")
            if st.form_submit_button("Registrar entrada"):
                registrar_entrada(int(prod_sel), int(qtd_ent), origem)
                st.rerun()

    st.subheader("Movimentações")
    movs = consulta(
        """
        SELECT m.data_mov, p.nome AS produto, m.tipo, m.quantidade, m.origem
        FROM movimentacao_estoque m JOIN produtos p ON p.id = m.produto_id
        ORDER BY m.id DESC
        """
    )
    movs["tipo"] = movs["tipo"].map({"entrada": "⬆️ entrada", "saida": "⬇️ saída"})
    st.dataframe(
        movs, hide_index=True, width="stretch",
        column_config={"data_mov": "Data", "produto": "Produto", "tipo": "Tipo",
                       "quantidade": "Qtd", "origem": "Origem"},
    )