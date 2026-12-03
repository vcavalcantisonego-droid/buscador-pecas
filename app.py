import streamlit as st
import pandas as pd
import urllib.parse

st.set_page_config(page_title="Busca Rápida de Peças", page_icon="⚡", layout="wide")

# --- TELA DE LOGIN ---
if "logado" not in st.session_state:
    st.session_state.logado = False
    st.session_state.loja_atual = ""

try:
    clientes_cadastrados = st.secrets["clientes"]
except Exception:
    clientes_cadastrados = {
        "admin": {"senha": "1234", "loja": "Modo Teste Local", "status": "ativo"},
        "caloteiro": {"senha": "1234", "loja": "Loja Bloqueada Teste", "status": "bloqueado"}
    }

if not st.session_state.logado:
    col_esq, col_centro, col_dir = st.columns([1, 1.2, 1])
    with col_centro:
        st.title("🔐 Acesso ao Sistema")
        st.caption("Consulta Rápida & Orçamento Express")
        
        with st.form("form_login"):
            usuario = st.text_input("Usuário da Loja:").strip().lower()
            senha = st.text_input("Senha:", type="password")
            entrar = st.form_submit_button("Entrar no Sistema", type="primary", use_container_width=True)

            if entrar:
                if usuario in clientes_cadastrados and clientes_cadastrados[usuario]["senha"] == senha:
                    dados = clientes_cadastrados[usuario]
                    if dados["status"] == "ativo":
                        st.session_state.logado = True
                        st.session_state.loja_atual = dados["loja"]
                        st.rerun()
                    else:
                        st.error(f"🚫 Acesso suspenso para **{dados['loja']}**. Mensalidade pendente.")
                else:
                    st.error("❌ Usuário ou senha incorretos.")
    st.stop()

# --- SISTEMA PRINCIPAL ---
if "carrinho" not in st.session_state:
    st.session_state.carrinho = []

col_titulo, col_sair = st.columns([0.85, 0.15])
with col_titulo:
    st.title("⚡ Consulta Rápida & Orçamento Express")
    st.caption(f"🏢 Conectado: **{st.session_state.loja_atual}**")
with col_sair:
    st.write("")
    if st.button("Sair 🚪", use_container_width=True):
        st.session_state.logado = False
        st.session_state.loja_atual = ""
        st.session_state.carrinho = []
        st.rerun()

@st.cache_data
def ler_arquivo_bruto(arquivo):
    nome = arquivo if isinstance(arquivo, str) else arquivo.name.lower()
    if nome.endswith(".csv"):
        try:
            return pd.read_csv(arquivo, sep=";", encoding="latin1")
        except Exception:
            return pd.read_csv(arquivo, sep=",")
    else:
        return pd.read_excel(arquivo)

def adivinhar_coluna(colunas, palavras_chave):
    for i, col in enumerate(colunas):
        for chave in palavras_chave:
            if chave in str(col).lower():
                return i
    return 0

with st.sidebar:
    st.header("1. Subir Planilha")
    arquivo_upload = st.file_uploader("Exportação do sistema (.xlsx ou .csv)", type=["xlsx", "csv"])
    fonte_dados = arquivo_upload if arquivo_upload is not None else "estoque_teste.xlsx"

    try:
        df_bruto = ler_arquivo_bruto(fonte_dados)
        colunas_disponiveis = list(df_bruto.columns)
        opcoes_opcionais = ["(Não tem na planilha)"] + colunas_disponiveis

        st.divider()
        st.header("2. Configurar Colunas")
        col_cod = st.selectbox("Código da Peça:", colunas_disponiveis, index=adivinhar_coluna(colunas_disponiveis, ["cod", "ref", "sku", "item"]))
        col_desc = st.selectbox("Descrição / Nome:", colunas_disponiveis, index=adivinhar_coluna(colunas_disponiveis, ["desc", "nome", "peca", "produto"]))
        col_saldo = st.selectbox("Saldo em Estoque:", colunas_disponiveis, index=adivinhar_coluna(colunas_disponiveis, ["saldo", "qtd", "est", "disp"]))
        col_preco = st.selectbox("Preço de Venda:", colunas_disponiveis, index=adivinhar_coluna(colunas_disponiveis, ["prec", "vlr", "valor", "pub"]))
        
        idx_apl = adivinhar_coluna(opcoes_opcionais, ["apl", "carro", "mod", "veic"])
        col_apl = st.selectbox("Aplicação / Carro (Opcional):", opcoes_opcionais, index=idx_apl)
        
        idx_loc = adivinhar_coluna(opcoes_opcionais, ["loc", "end", "prat", "rua"])
        col_loc = st.selectbox("Locação / Prateleira (Opcional):", opcoes_opcionais, index=idx_loc)

        df = pd.DataFrame()
        df["Codigo"] = df_bruto[col_cod].astype(str)
        df["Descricao"] = df_bruto[col_desc].astype(str)
        df["Aplicacao"] = df_bruto[col_apl].astype(str) if col_apl != "(Não tem na planilha)" else "-"
        df["Locacao"] = df_bruto[col_loc].astype(str) if col_loc != "(Não tem na planilha)" else "-"
        
        df["Saldo"] = pd.to_numeric(df_bruto[col_saldo], errors="coerce").fillna(0).astype(int)
        preco_limpo = df_bruto[col_preco].astype(str).str.replace("R$", "", regex=False).str.replace(".", "", regex=False).str.replace(",", ".", regex=False).str.strip()
        df["Preco"] = pd.to_numeric(preco_limpo, errors="coerce").fillna(0.0)
        planilha_ok = True

    except FileNotFoundError:
        st.warning("Arquivo 'estoque_teste.xlsx' não encontrado. Suba uma planilha acima.")
        planilha_ok = False
    except Exception as erro:
        st.error(f"Erro ao ler a planilha: {erro}")
        planilha_ok = False

if planilha_ok:
    col_busca, col_carrinho = st.columns([0.65, 0.35])

    with col_busca:
        busca = st.text_input("🔍 Digite o código, nome da peça ou carro:", placeholder="Ex: filtro duster, pastilha, 7701...")

        if busca:
            palavras = busca.lower().split()
            mascara = pd.Series([True] * len(df))
            for palavra in palavras:
                combinado = (
                    df["Codigo"].str.lower().str.contains(palavra, na=False) |
                    df["Descricao"].str.lower().str.contains(palavra, na=False) |
                    df["Aplicacao"].str.lower().str.contains(palavra, na=False)
                )
                mascara = mascara & combinado
            resultados = df[mascara]
        else:
            resultados = df

        st.dataframe(
            resultados,
            use_container_width=True,
            hide_index=True,
            column_config={
                "Preco": st.column_config.NumberColumn("Preço (R$)", format="R$ %.2f"),
                "Saldo": st.column_config.NumberColumn("Saldo", format="%d un.")
            }
        )

        if len(resultados) > 0:
            st.markdown("### ➕ Adicionar ao Orçamento")
            c1, c2, c3 = st.columns([0.55, 0.20, 0.25])
            
            with c1:
                peca_sel = st.selectbox("Escolha a peça:", resultados["Codigo"] + " - " + resultados["Descricao"], label_visibility="collapsed")
            with c2:
                qtd = st.number_input("Qtd", min_value=1, value=1, label_visibility="collapsed")
            with c3:
                if st.button("Adicionar 🛒", use_container_width=True):
                    item = resultados[resultados["Codigo"] + " - " + resultados["Descricao"] == peca_sel].iloc[0]
                    st.session_state.carrinho.append({
                        "codigo": item["Codigo"],
                        "descricao": item["Descricao"],
                        "qtd": qtd,
                        "unitario": float(item["Preco"]),
                        "subtotal": float(item["Preco"]) * qtd,
                        "saldo": int(item["Saldo"])
                    })
                    st.toast(f"{qtd}x {item['Descricao']} adicionado!")

    with col_carrinho:
        st.subheader("🛒 Orçamento Atual")
        
        if len(st.session_state.carrinho) == 0:
            st.info("Nenhuma peça adicionada ainda. Selecione ao lado para montar o orçamento.")
        else:
            total_geral = 0.0
            linhas_texto = ["Olá! Segue o orçamento das peças solicitadas:\n"]

            for i, prod in enumerate(st.session_state.carrinho):
                if prod["saldo"] >= prod["qtd"]:
                    status = "✅ Pronta entrega"
                elif prod["saldo"] > 0:
                    faltam = prod["qtd"] - prod["saldo"]
                    status = f"⚠️ {prod['saldo']} pronta entrega + {faltam} sob encomenda"
                else:
                    status = "⏳ Sob encomenda"

                st.write(f"**{prod['qtd']}x {prod['descricao']}** (`{prod['codigo']}`)")
                st.caption(f"R$ {prod['unitario']:.2f} un. | Subtotal: **R$ {prod['subtotal']:.2f}** ({status})")
                
                total_geral += prod["subtotal"]
                linhas_texto.append(
                    f"• {prod['qtd']}x {prod['descricao']} (Cód: {prod['codigo']}) - R$ {prod['subtotal']:.2f} [{status}]"
                )

            st.divider()
            st.metric("💰 TOTAL DO ORÇAMENTO", f"R$ {total_geral:.2f}")

            if st.button("🗑️ Limpar Carrinho", use_container_width=True):
                st.session_state.carrinho = []
                st.rerun()

            linhas_texto.append(f"\n*Valor Total: R$ {total_geral:.2f}*")
            mensagem_final = "\n".join(linhas_texto)

            st.markdown("---")
            telefone = st.text_input("📱 WhatsApp do Cliente (com DDD, opcional):", placeholder="Ex: 45999998888")
            
            texto_codificado = urllib.parse.quote(mensagem_final)
            numero_limpo = "".join(filter(str.isdigit, telefone))
            
            base_url = "https://" + "wa.me/"
            if numero_limpo:
                link_wpp = base_url + "55" + numero_limpo + "?text=" + texto_codificado
            else:
                link_wpp = base_url + "?text=" + texto_codificado

            st.link_button("📲 Abrir no WhatsApp Pronto", link_wpp, type="primary", use_container_width=True)

            with st.expander("Ver texto gerado"):
                st.code(mensagem_final, language="text")
