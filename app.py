import streamlit as st
import pandas as pd
import urllib.parse

st.set_page_config(page_title="Busca Rápida de Peças", page_icon="⚡", layout="wide")

# --- 1. TELA DE LOGIN ---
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
        
        st.info("🔒 **Conformidade LGPD:** Ambiente seguro. Nenhum dado de estoque ou cliente fica salvo em banco de dados.")
    st.stop()

# --- 2. CABEÇALHO E FUNÇÕES UNIVERSAIS MULTI-ERP ---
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
def ler_arquivo_bruto(arquivo, pular_linhas=0):
    nome = arquivo if isinstance(arquivo, str) else arquivo.name.lower()
    if nome.endswith(".csv"):
        for sep in [";", ",", "\t"]:
            for enc in ["latin1", "utf-8"]:
                try:
                    df_temp = pd.read_csv(arquivo, sep=sep, encoding=enc, skiprows=pular_linhas)
                    if len(df_temp.columns) > 1:
                        return df_temp
                except Exception:
                    if hasattr(arquivo, "seek"):
                        arquivo.seek(0)
        return pd.read_csv(arquivo, skiprows=pular_linhas)
    else:
        return pd.read_excel(arquivo, skiprows=pular_linhas)

def limpar_numero(coluna):
    s = coluna.astype(str).str.replace("R$", "", regex=False).str.strip()
    tem_virgula = s.str.contains(",", regex=False)
    s_br = s.str.replace(".", "", regex=False).str.replace(",", ".", regex=False)
    s_final = s_br.where(tem_virgula, s)
    return pd.to_numeric(s_final, errors="coerce").fillna(0.0)

def adivinhar_coluna(colunas, palavras_chave):
    for i, col in enumerate(colunas):
        for chave in palavras_chave:
            if chave in str(col).lower():
                return i
    return 0

# --- 3. BARRA LATERAL (IMPORTADOR UNIVERSAL) ---
with st.sidebar:
    st.header("1. Subir Planilha (Qualquer ERP)")
    arquivo_upload = st.file_uploader("Exportação Apollo, NBS, Linx, Bling (.xlsx ou .csv)", type=["xlsx", "csv"])
    pular_linhas = st.number_input("Pular linhas do topo (cabeçalho do relatório):", min_value=0, max_value=30, value=0)
    fonte_dados = arquivo_upload if arquivo_upload is not None else "estoque_teste.xlsx"

    try:
        df_bruto = ler_arquivo_bruto(fonte_dados, pular_linhas)
        df_bruto = df_bruto.dropna(how="all")
        colunas_disponiveis = list(df_bruto.columns)
        opcoes_opcionais = ["(Não tem na planilha)"] + colunas_disponiveis

        st.divider()
        st.header("2. Mapear Colunas")
        col_cod = st.selectbox("Código da Peça:", colunas_disponiveis, index=adivinhar_coluna(colunas_disponiveis, ["cod", "ref", "sku", "item", "part", "numero"]))
        col_desc = st.selectbox("Descrição / Nome:", colunas_disponiveis, index=adivinhar_coluna(colunas_disponiveis, ["desc", "nome", "peca", "produto", "denominacao"]))
        col_saldo = st.selectbox("Saldo em Estoque:", colunas_disponiveis, index=adivinhar_coluna(colunas_disponiveis, ["saldo", "qtd", "est", "disp", "fisico"]))
        col_preco = st.selectbox("Preço de Venda:", colunas_disponiveis, index=adivinhar_coluna(colunas_disponiveis, ["prec", "vlr", "valor", "pub", "venda", "tabela"]))
        
        idx_apl = adivinhar_coluna(opcoes_opcionais, ["apl", "carro", "mod", "veic", "linha"])
        col_apl = st.selectbox("Aplicação / Carro (Opcional):", opcoes_opcionais, index=idx_apl)
        
        idx_loc = adivinhar_coluna(opcoes_opcionais, ["loc", "end", "prat", "rua", "box", "gaveta"])
        col_loc = st.selectbox("Locação / Prateleira (Opcional):", opcoes_opcionais, index=idx_loc)

        df = pd.DataFrame()
        df["Codigo"] = df_bruto[col_cod].astype(str).str.strip()
        df["Descricao"] = df_bruto[col_desc].astype(str).str.strip()
        df["Aplicacao"] = df_bruto[col_apl].astype(str).str.strip() if col_apl != "(Não tem na planilha)" else "-"
        df["Locacao"] = df_bruto[col_loc].astype(str).str.strip() if col_loc != "(Não tem na planilha)" else "-"
        
        df["Saldo"] = limpar_numero(df_bruto[col_saldo]).astype(int)
        df["Preco"] = limpar_numero(df_bruto[col_preco])
        planilha_ok = True

    except FileNotFoundError:
        st.warning("Arquivo 'estoque_teste.xlsx' não encontrado. Suba uma planilha acima.")
        planilha_ok = False
    except Exception as erro:
        st.error(f"Erro ao ler a planilha: {erro}")
        planilha_ok = False

    st.divider()
    st.caption("🛡️ **Selo LGPD:** Planilha processada apenas em memória RAM temporária e descartada ao sair.")

# --- 4. SISTEMA PRINCIPAL (ABAS) ---
if planilha_ok:
    aba_consulta, aba_critico = st.tabs(["🔍 Consulta & Orçamento", "🚨 Estoque Crítico"])

    # --- ABA 1: CONSULTA E ORÇAMENTO ---
    with aba_consulta:
        col_busca, col_carrinho = st.columns([0.62, 0.38])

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
            
            with st.expander("📋 Dados do Atendimento (Cliente / Placa / Vendedor)", expanded=True):
                nome_cliente = st.text_input("Nome do Cliente / Oficina:", placeholder="Ex: Oficina do João")
                c_placa, c_vend = st.columns(2)
                with c_placa:
                    placa_veiculo = st.text_input("Placa / Chassi:", placeholder="Ex: ABC1D23").upper()
                with c_vend:
                    nome_vendedor = st.text_input("Consultor / Vendedor:", placeholder="Seu nome")

            if len(st.session_state.carrinho) == 0:
                st.info("Nenhuma peça adicionada ainda. Selecione ao lado para montar o orçamento.")
            else:
                subtotal_geral = 0.0
                itens_wpp = []

                for i, prod in enumerate(st.session_state.carrinho):
                    if prod["saldo"] >= prod["qtd"]:
                        status = "✅ Pronta entrega"
                    elif prod["saldo"] > 0:
                        faltam = prod["qtd"] - prod["saldo"]
                        status = f"⚠️ {prod['saldo']} pronta entrega + {faltam} sob encomenda"
                    else:
                        status = "⏳ Sob encomenda"

                    col_item, col_rem = st.columns([0.85, 0.15])
                    with col_item:
                        st.write(f"**{prod['qtd']}x {prod['descricao']}** (`{prod['codigo']}`)")
                        st.caption(f"R$ {prod['unitario']:.2f} un. | Subtotal: **R$ {prod['subtotal']:.2f}** ({status})")
                    with col_rem:
                        if st.button("❌", key=f"rem_{i}", help="Remover item"):
                            st.session_state.carrinho.pop(i)
                            st.rerun()
                    
                    subtotal_geral += prod["subtotal"]
                    itens_wpp.append(
                        f"• {prod['qtd']}x {prod['descricao']} (Cód: {prod['codigo']}) - R$ {prod['subtotal']:.2f} [{status}]"
                    )

                st.divider()
                
                desconto_pct = st.number_input("🏷️ Desconto (%):", min_value=0.0, max_value=100.0, value=0.0, step=1.0)
                valor_desconto = subtotal_geral * (desconto_pct / 100.0)
                total_final = subtotal_geral - valor_desconto

                if desconto_pct > 0:
                    st.caption(f"Subtotal: R$ {subtotal_geral:.2f} | Desconto ({desconto_pct:.1f}%): -R$ {valor_desconto:.2f}")
                
                st.metric("💰 TOTAL DO ORÇAMENTO", f"R$ {total_final:.2f}")

                if st.button("🗑️ Limpar Carrinho", use_container_width=True):
                    st.session_state.carrinho = []
                    st.rerun()

                saudacao = f"Olá *{nome_cliente}*!" if nome_cliente else "Olá!"
                cabecalho_wpp = [f"{saudacao} Segue o orçamento das peças solicitadas:"]
                if placa_veiculo:
                    cabecalho_wpp.append(f"🚗 *Veículo/Placa:* {placa_veiculo}")
                if nome_vendedor:
                    cabecalho_wpp.append(f"👤 *Consultor:* {nome_vendedor}")
                cabecalho_wpp.append("")

                rodape_wpp = [""]
                if desconto_pct > 0:
                    rodape_wpp.append(f"Subtotal: R$ {subtotal_geral:.2f}")
                    rodape_wpp.append(f"Desconto ({desconto_pct:.1f}%): -R$ {valor_desconto:.2f}")
                rodape_wpp.append(f"*Valor Total: R$ {total_final:.2f}*")

                mensagem_final = "\n".join(cabecalho_wpp + itens_wpp + rodape_wpp)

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

    # --- ABA 2: ESTOQUE CRÍTICO ---
    with aba_critico:
        st.subheader("🚨 Monitoramento de Ruptura & Estoque Baixo")
        st.caption("Identifique rapidamente peças zeradas ou próximas de acabar para solicitar reposição.")

        c_filtro1, c_filtro2 = st.columns([0.4, 0.6])
        with c_filtro1:
            limite_critico = st.number_input("Considerar crítico saldo menor ou igual a:", min_value=0, value=2, step=1)
        with c_filtro2:
            filtro_critico_txt = st.text_input("Filtrar na lista crítica (código, descrição ou locação):", placeholder="Ex: filtro, óleo, RUA A...")

        df_critico = df[df["Saldo"] <= limite_critico].copy()

        if filtro_critico_txt:
            p_crit = filtro_critico_txt.lower()
            df_critico = df_critico[
                df_critico["Codigo"].str.lower().str.contains(p_crit, na=False) |
                df_critico["Descricao"].str.lower().str.contains(p_crit, na=False) |
                df_critico["Locacao"].str.lower().str.contains(p_crit, na=False)
            ]

        m1, m2, m3 = st.columns(3)
        zerados = len(df[df["Saldo"] == 0])
        baixo = len(df[(df["Saldo"] > 0) & (df["Saldo"] <= limite_critico)])
        m1.metric("🔴 Itens Zerados (Saldo = 0)", f"{zerados} un.")
        m2.metric(f"🟡 Estoque Baixo (1 a {limite_critico})", f"{baixo} un.")
        m3.metric("📦 Total Crítico Filtrado", f"{len(df_critico)} itens")

        st.dataframe(
            df_critico.sort_values(by=["Saldo", "Descricao"]),
            use_container_width=True,
            hide_index=True,
            column_config={
                "Preco": st.column_config.NumberColumn("Preço (R$)", format="R$ %.2f"),
                "Saldo": st.column_config.NumberColumn("Saldo Atual", format="%d un.")
            }
        )

        csv_critico = df_critico.to_csv(index=False, sep=";").encode("utf-8-sig")
        st.download_button(
            label="📥 Baixar Relatório de Reposição (.csv)",
            data=csv_critico,
            file_name="estoque_critico_reposicao.csv",
            mime="text/csv"
        )
