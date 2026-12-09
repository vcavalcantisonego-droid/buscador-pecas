import streamlit as st
import pandas as pd
import urllib.parse
from datetime import datetime

st.set_page_config(page_title="Peças Express | Consulta & Romaneio", page_icon="⚡", layout="wide")

@st.cache_resource
def iniciar_supabase():
    try:
        from supabase import create_client
        url = st.secrets["SUPABASE_URL"]
        key = st.secrets["SUPABASE_KEY"]
        return create_client(url, key)
    except Exception:
        return None

supabase = iniciar_supabase()

if "logado" not in st.session_state:
    st.session_state.logado = False
    st.session_state.loja_atual = ""
    st.session_state.email_atual = ""

if not st.session_state.logado:
    col_esq, col_centro, col_dir = st.columns([1, 1.3, 1])
    with col_centro:
        st.title("⚡ Peças Express")
        st.caption("Consulta Rápida, Orçamento WhatsApp & Romaneio de Separação")

        aba_entrar, aba_criar, aba_recuperar = st.tabs(["🔐 Entrar", "✨ Criar Conta", "🔑 Esqueci a Senha"])

        with aba_entrar:
            with st.form("form_login"):
                email_login = st.text_input("E-mail ou Usuário:").strip().lower()
                senha_login = st.text_input("Senha:", type="password")
                btn_entrar = st.form_submit_button("Entrar no Sistema", type="primary", use_container_width=True)

                if btn_entrar:
                    if email_login == "admin" and senha_login == "1234":
                        st.session_state.logado = True
                        st.session_state.loja_atual = "Modo Teste Local"
                        st.session_state.email_atual = "admin"
                        st.rerun()
                    elif supabase is not None:
                        res = supabase.table("usuarios").select("*").eq("email", email_login).execute()
                        if len(res.data) > 0 and res.data[0]["senha"] == senha_login:
                            user = res.data[0]
                            if user["status"] == "ativo":
                                st.session_state.logado = True
                                st.session_state.loja_atual = user["loja"]
                                st.session_state.email_atual = user["email"]
                                st.rerun()
                            else:
                                st.error(f"🚫 Acesso suspenso para **{user['loja']}**. Assinatura pendente.")
                        else:
                            st.error("❌ E-mail ou senha incorretos.")
                    else:
                        st.error("❌ Banco de dados não conectado. Use admin / 1234 para teste local.")

        with aba_criar:
            with st.form("form_cadastro"):
                nova_loja = st.text_input("Nome da Loja / Concessionária:", placeholder="Ex: Auto Peças Cascavel").strip()
                novo_email = st.text_input("Seu melhor E-mail:", placeholder="contato@loja.com.br").strip().lower()
                novo_wpp = st.text_input("WhatsApp com DDD:", placeholder="45999998888").strip()
                nova_senha = st.text_input("Crie uma Senha:", type="password")
                btn_cadastrar = st.form_submit_button("Criar Minha Conta Grátis", type="primary", use_container_width=True)

                if btn_cadastrar:
                    if not nova_loja or not novo_email or not nova_senha:
                        st.warning("⚠️ Preencha o nome da loja, e-mail e senha.")
                    elif supabase is None:
                        st.error("⚠️ Conecte o Supabase nos Secrets para salvar novos cadastros na nuvem.")
                    else:
                        verifica = supabase.table("usuarios").select("id").eq("email", novo_email).execute()
                        if len(verifica.data) > 0:
                            st.error("❌ Este e-mail já possui cadastro. Vá na aba 'Entrar' ou 'Esqueci a Senha'.")
                        else:
                            wpp_limpo = "".join(filter(str.isdigit, novo_wpp))
                            supabase.table("usuarios").insert({
                                "email": novo_email,
                                "loja": nova_loja,
                                "whatsapp": wpp_limpo,
                                "senha": nova_senha,
                                "status": "ativo"
                            }).execute()
                            st.success("✅ Conta criada com sucesso! Já pode fazer login na aba **Entrar**.")

            with aba_recuperar:
                    st.caption("Enviaremos um código de 6 dígitos para o seu e-mail cadastrado.")
                    
                    if "codigo_rec" not in st.session_state:
                        st.session_state.codigo_rec = ""
                        st.session_state.email_rec_valido = ""

                    rec_email = st.text_input("E-mail cadastrado:", key="input_rec_email").strip().lower()

                    if st.button("📩 Enviar Código de Verificação", use_container_width=True):
                        if supabase is None:
                            st.error("⚠️ Banco de dados não conectado.")
                        elif not rec_email:
                            st.warning("⚠️ Digite seu e-mail.")
                        else:
                            res = supabase.table("usuarios").select("id").eq("email", rec_email).execute()
                            if len(res.data) == 0:
                                st.error("❌ E-mail não encontrado no sistema.")
                            else:
                                import random, smtplib
                                from email.mime.text import MIMEText
                                
                                codigo_gerado = str(random.randint(100000, 999999))
                                try:
                                    remetente = st.secrets["EMAIL_REMETENTE"]
                                    senha_app = st.secrets["EMAIL_SENHA_APP"]
                                    
                                    msg = MIMEText(f"Seu código de recuperação do Peças Express é: {codigo_gerado}\n\nSe você não solicitou, ignore este e-mail.")
                                    msg["Subject"] = "🔐 Código de Recuperação - Peças Express"
                                    msg["From"] = remetente
                                    msg["To"] = rec_email

                                    with smtplib.SMTP_SSL("https://gmail.com", 465) as server:
                                        server.login(remetente, senha_app)
                                        server.send_message(msg)

                                    st.session_state.codigo_rec = codigo_gerado
                                    st.session_state.email_rec_valido = rec_email
                                    st.success("✅ Código enviado! Verifique sua caixa de entrada (e o Spam).")
                                except Exception as erro_email:
                                    st.error(f"Erro ao enviar e-mail (verifique os Secrets): {erro_email}")

                    if st.session_state.codigo_rec != "":
                        st.divider()
                        with st.form("form_nova_senha_otp"):
                            cod_digitado = st.text_input("Código de 6 dígitos recebido no e-mail:").strip()
                            rec_nova_senha = st.text_input("Nova Senha (mínimo 6 caracteres):", type="password")
                            btn_redefinir = st.form_submit_button("Confirmar e Trocar Senha", type="primary", use_container_width=True)

                            if btn_redefinir:
                                if cod_digitado != st.session_state.codigo_rec:
                                    st.error("❌ Código incorreto.")
                                elif len(rec_nova_senha) < 6:
                                    st.warning("⚠️ A senha precisa ter pelo menos 6 caracteres.")
                                else:
                                    supabase.table("usuarios").update({"senha": rec_nova_senha}).eq("email", st.session_state.email_rec_valido).execute()
                                    st.session_state.codigo_rec = ""
                                    st.session_state.email_rec_valido = ""
                                    st.success("✅ Senha alterada com segurança! Volte na aba **Entrar**.")


        st.info("🔒 **Conformidade LGPD:** Ambiente seguro. Seus dados de estoque são processados apenas em memória temporária e nunca ficam salvos no servidor.")
    st.stop()

if "carrinho" not in st.session_state:
    st.session_state.carrinho = []

col_titulo, col_sair = st.columns([0.85, 0.15])
with col_titulo:
    st.title("⚡ Peças Express")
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

def gerar_estoque_demonstracao():
    return pd.DataFrame([
        {"Codigo": "7701477028", "Descricao": "FILTRO DE OLEO MOTOR", "Aplicacao": "DUSTER / SANDERO / LOGAN", "Locacao": "RUA A - PRAT 01", "Saldo": 14, "Preco": 48.90},
        {"Codigo": "8200371661", "Descricao": "FILTRO DE AR DO MOTOR", "Aplicacao": "KWID / SANDERO 1.0", "Locacao": "RUA A - PRAT 04", "Saldo": 6, "Preco": 62.50},
        {"Codigo": "410608481R", "Descricao": "JOGO PASTILHA FREIO DIANT", "Aplicacao": "DUSTER / OROCH / CAPTUR", "Locacao": "RUA B - BOX 12", "Saldo": 2, "Preco": 249.00},
        {"Codigo": "543025219R", "Descricao": "AMORTECEDOR DIANTEIRO", "Aplicacao": "LOGAN / SANDERO 2014+", "Locacao": "RUA C - GAV 03", "Saldo": 0, "Preco": 389.90},
        {"Codigo": "7711943681", "Descricao": "OLEO SINTETICO 5W30 ELF (1L)", "Aplicacao": "LINHA RENAULT FLEX", "Locacao": "RUA A - PRAT 02", "Saldo": 38, "Preco": 54.00},
    ])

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

def gerar_html_romaneio(loja, cliente, placa, vendedor, itens_carrinho):
    data_hora = datetime.now().strftime("%d/%m/%Y às %H:%M")
    df_rom = pd.DataFrame(itens_carrinho).sort_values(by=["locacao", "descricao"])
    
    linhas_tabela = ""
    for _, item in df_rom.iterrows():
        linhas_tabela += f"""
        <tr>
            <td style="text-align:center; font-size:18px;">☐</td>
            <td><strong>{item['locacao']}</strong></td>
            <td>{item['codigo']}</td>
            <td>{item['descricao']}</td>
            <td style="text-align:center; font-weight:bold;">{item['qtd']}</td>
            <td style="text-align:center;">{item['saldo']}</td>
        </tr>
        """

    return f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="utf-8">
        <title>Romaneio de Separação - {loja}</title>
        <style>
            body {{ font-family: Arial, sans-serif; margin: 30px; color: #222; }}
            .topo {{ border-bottom: 2px solid #000; padding-bottom: 10px; margin-bottom: 20px; display: flex; justify-content: space-between; }}
            .info {{ background: #f4f4f4; padding: 12px; border-radius: 6px; margin-bottom: 20px; line-height: 1.6; }}
            table {{ width: 100%; border-collapse: collapse; margin-bottom: 30px; }}
            th, td {{ border: 1px solid #999; padding: 10px; text-align: left; }}
            th {{ background-color: #222; color: #fff; }}
            .assinaturas {{ display: flex; justify-content: space-between; margin-top: 50px; }}
            .linha-ass {{ width: 45%; border-top: 1px solid #000; text-align: center; padding-top: 5px; }}
            @media print {{ .no-print {{ display: none; }} }}
        </style>
    </head>
    <body>
        <div class="no-print" style="margin-bottom: 15px;">
            <button onclick="window.print()" style="padding: 10px 20px; font-size: 16px; background: #0066cc; color: white; border: none; border-radius: 5px; cursor: pointer;">🖨️ Imprimir / Salvar PDF</button>
        </div>
        <div class="topo">
            <div>
                <h2 style="margin:0;">📦 ROMANEIO DE SEPARAÇÃO DE PEÇAS</h2>
                <small>{loja}</small>
            </div>
            <div style="text-align:right;">
                <strong>Emissão:</strong><br>{data_hora}
            </div>
        </div>
        <div class="info">
            <strong>Cliente / Oficina:</strong> {cliente if cliente else 'Balcão'} &nbsp;|&nbsp;
            <strong>Veículo / Placa:</strong> {placa if placa else 'Não informada'} &nbsp;|&nbsp;
            <strong>Consultor:</strong> {vendedor if vendedor else 'Não informado'}
        </div>
        <table>
            <thead>
                <tr>
                    <th style="width:50px; text-align:center;">OK</th>
                    <th>Locação / Prateleira</th>
                    <th>Código</th>
                    <th>Descrição da Peça</th>
                    <th style="width:80px; text-align:center;">Separar</th>
                    <th style="width:80px; text-align:center;">Estoque</th>
                </tr>
            </thead>
            <tbody>
                {linhas_tabela}
            </tbody>
        </table>
        <div class="assinaturas">
            <div class="linha-ass">Separado por (Estoquista)</div>
            <div class="linha-ass">Conferido por (Balcão / Expedição)</div>
        </div>
    </body>
    </html>
    """

with st.expander("📂 Importar / Configurar Planilha de Estoque (Qualquer ERP)", expanded=False):
    c_up1, c_up2 = st.columns([0.7, 0.3])
    with c_up1:
        arquivo_upload = st.file_uploader("Exportação do ERP (.xlsx ou .csv)", type=["xlsx", "csv"])
    with c_up2:
        pular_linhas = st.number_input("Pular linhas do topo:", min_value=0, max_value=30, value=0)

    if arquivo_upload is not None:
        try:
            df_bruto = ler_arquivo_bruto(arquivo_upload, pular_linhas).dropna(how="all")
            colunas_disponiveis = list(df_bruto.columns)
            opcoes_opcionais = ["(Não tem na planilha)"] + colunas_disponiveis

            st.markdown("#### Mapear Colunas")
            m1, m2, m3 = st.columns(3)
            with m1:
                col_cod = st.selectbox("Código da Peça:", colunas_disponiveis, index=adivinhar_coluna(colunas_disponiveis, ["cod", "ref", "sku", "item", "part", "numero"]))
                col_desc = st.selectbox("Descrição / Nome:", colunas_disponiveis, index=adivinhar_coluna(colunas_disponiveis, ["desc", "nome", "peca", "produto", "denominacao"]))
            with m2:
                col_saldo = st.selectbox("Saldo em Estoque:", colunas_disponiveis, index=adivinhar_coluna(colunas_disponiveis, ["saldo", "qtd", "est", "disp", "fisico"]))
                col_preco = st.selectbox("Preço de Venda:", colunas_disponiveis, index=adivinhar_coluna(colunas_disponiveis, ["prec", "vlr", "valor", "pub", "venda", "tabela"]))
            with m3:
                idx_apl = adivinhar_coluna(opcoes_opcionais, ["apl", "carro", "mod", "veic", "linha"])
                col_apl = st.selectbox("Aplicação / Carro (Opcional):", opcoes_opcionais, index=idx_apl)
                idx_loc = adivinhar_coluna(opcoes_opcionais, ["loc", "end", "prat", "rua", "box", "gaveta"])
                col_loc = st.selectbox("Locação / Prateleira (Opcional):", opcoes_opcionais, index=idx_loc)

            df = pd.DataFrame()
            df["Codigo"] = df_bruto[col_cod].astype(str).str.strip()
            df["Descricao"] = df_bruto[col_desc].astype(str).str.strip()
            df["Aplicacao"] = df_bruto[col_apl].astype(str).str.strip() if col_apl != "(Não tem na planilha)" else "-"
            df["Locacao"] = df_bruto[col_loc].astype(str).str.strip() if col_loc != "(Não tem na planilha)" else "SEM LOCAÇÃO"
            df["Saldo"] = limpar_numero(df_bruto[col_saldo]).astype(int)
            df["Preco"] = limpar_numero(df_bruto[col_preco])
        except Exception as erro:
            st.error(f"Erro ao ler a planilha: {erro}")
            df = gerar_estoque_demonstracao()
    else:
        st.info("💡 Usando **estoque de demonstração**. Suba sua planilha acima para usar seus dados reais.")
        df = gerar_estoque_demonstracao()

    st.caption("🛡️ **Selo LGPD:** Planilha processada apenas em memória RAM temporária e descartada ao sair.")

    aba_consulta, aba_romaneio, aba_critico = st.tabs([
    "🔍 Consulta & Orçamento",
    f"📦 Romaneio de Separação ({len(st.session_state.carrinho)})",
    "🚨 Estoque Crítico"
])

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
            st.markdown("### ➕ Adicionar ao Orçamento / Romaneio")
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
                        "locacao": item["Locacao"],
                        "qtd": qtd,
                        "unitario": float(item["Preco"]),
                        "subtotal": float(item["Preco"]) * qtd,
                        "saldo": int(item["Saldo"])
                    })
                    st.toast(f"{qtd}x {item['Descricao']} adicionado!")
                    st.rerun()

    with col_carrinho:
        st.subheader("🛒 Orçamento Atual")
        
        with st.expander("📋 Dados do Atendimento (Cliente / Placa / Vendedor)", expanded=True):
            nome_cliente = st.text_input("Nome do Cliente / Oficina:", placeholder="Ex: Oficina do João", key="cli_input")
            c_placa, c_vend = st.columns(2)
            with c_placa:
                placa_veiculo = st.text_input("Placa / Chassi:", placeholder="Ex: ABC1D23", key="placa_input").upper()
            with c_vend:
                nome_vendedor = st.text_input("Consultor / Vendedor:", placeholder="Seu nome", key="vend_input")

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

with aba_romaneio:
    st.subheader("📦 Romaneio Automático de Separação")
    st.caption("Lista ordenada automaticamente por **Locação / Prateleira** para agilizar a coleta no estoque.")

    if len(st.session_state.carrinho) == 0:
        st.info("Adicione peças na aba **Consulta & Orçamento** para gerar o romaneio de separação automaticamente.")
    else:
        df_romaneio = pd.DataFrame(st.session_state.carrinho)[["locacao", "codigo", "descricao", "qtd", "saldo"]]
        df_romaneio = df_romaneio.sort_values(by=["locacao", "descricao"])
        df_romaneio.columns = ["Locação / Prateleira", "Código", "Descrição", "Qtd a Separar", "Saldo Estoque"]

        st.dataframe(df_romaneio, use_container_width=True, hide_index=True)

        html_romaneio = gerar_html_romaneio(
            st.session_state.loja_atual,
            st.session_state.get("cli_input", ""),
            st.session_state.get("placa_input", ""),
            st.session_state.get("vend_input", ""),
            st.session_state.carrinho
        )

        st.download_button(
            label="🖨️ Baixar Romaneio Pronto para Imprimir (PDF/HTML)",
            data=html_romaneio.encode("utf-8"),
            file_name=f"romaneio_{datetime.now().strftime('%d%m_%H%M')}.html",
            mime="text/html",
            type="primary"
        )
        st.caption("💡 Dica: Ao abrir o arquivo baixado no navegador, clique no botão azul **Imprimir / Salvar PDF** no topo da folha.")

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

