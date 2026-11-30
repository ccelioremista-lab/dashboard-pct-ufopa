"""
app.py — Dashboard de Oferta e Credenciamento Docente (PC&T / IEG / UFOPA)
Etapa 7: Auditoria Individual PIT/Colegiado + Painel Visual das 5 Salas + Exportador IEG Expandido
"""

import os
import streamlit as st
import pandas as pd

from modulos.agente_ia import consultar_agente_groq
from modulos.dados import (
    SALAS_EXTERNAS_NSA,
    SALAS_INVENTARIO,
    SALAS_PCT,
    carregar_base,
    gerar_tabela_estruturas_sigaa,
    gerar_tabela_salas_inventario,
    norm,
)
from modulos.exportador import construir_auditoria_docentes_pit, gerar_excel_oficial_ieg
from modulos.otimizador import otimizar_oferta_ortools
from modulos.regras import (
    SEVERIDADE_AVISO,
    SEVERIDADE_ERRO,
    aplicar_edicoes_oferta,
    estilizar_malha_fina,
    executar_malha_fina_ir,
    sugerir_docentes_habilitados,
)
from modulos.visualizacoes import (
    calcular_resumo_ocupacao_espacos,
    construir_grade_semanal_sala,
    estilizar_grade_sala,
    renderizar_grade_html_sala,
    grafico_encargo_docente,
    grafico_ocupacao_salas,
)

# ==============================================================================
# 1. CONFIGURAÇÃO DA PÁGINA E ESTILO VISUAL EXECUTIVO
# ==============================================================================
st.set_page_config(
    page_title="PC&T / UFOPA — Gestão de Ofertas & Otimização",
    page_icon="assets/logo.png" if os.path.exists("assets/logo.png") else "🎓",
    layout="wide",
    initial_sidebar_state="expanded",
)

from modulos.estilo import (
    injetar_css_institucional,
    render_hero_header,
    render_kpi,
    render_login_hero,
    render_sidebar_brand,
    render_sidebar_file_badge,
)

injetar_css_institucional()


def _obter_segredo(chave: str, padrao: str = "") -> str:
    """Lê segredos do Streamlit Cloud (st.secrets) com fallback seguro para variáveis de ambiente."""
    try:
        if chave in st.secrets:
            return str(st.secrets[chave]).strip()
    except Exception:
        pass
    return os.environ.get(chave, padrao).strip()


def _verificar_acesso_opcional():
    """
    Se SENHA_ACESSO estiver configurada em st.secrets (nuvem), exibe tela de login em card centralizado.
    No uso local (sem SENHA_ACESSO definida), libera o dashboard imediatamente.
    """
    senha_config = _obter_segredo("SENHA_ACESSO", "")
    if not senha_config:
        return
    if st.session_state.get("autenticado_pct", False):
        return

    st.write("")
    st.write("")
    _, col_centro, _ = st.columns([1, 1.35, 1])
    with col_centro:
        with st.container(border=True):
            render_login_hero()
            with st.form("form_login_pct", clear_on_submit=False):
                senha_digitada = st.text_input("Senha institucional de acesso", type="password")
                entrar = st.form_submit_button("Entrar no Dashboard", type="primary", width="stretch")
                if entrar:
                    if senha_digitada == senha_config:
                        st.session_state["autenticado_pct"] = True
                        st.rerun()
                    else:
                        st.error("Senha incorreta. Solicite a senha vigente à Coordenação do PC&T.")
    st.stop()


_verificar_acesso_opcional()


# ==============================================================================
# 2. CARREGAMENTO COM SESSION_STATE (SIMULADOR + OTIMIZADOR)
# ==============================================================================
with st.sidebar:
    render_sidebar_brand()

    semestre_opcao = st.radio(
        "Semestre Letivo (Modo Anual)",
        [
            "2027.1 — Ímpares (1º, 3º, 5º, 7º, 9º)",
            "2027.2 — Pares (2º, 4º, 6º, 8º)",
        ],
        index=0,
        help="Alterna automaticamente entre as bases oficiais dos semestres ímpares e pares (4 matrizes SIGAA).",
    )
    semestre_cod = "2027.2" if "2027.2" in semestre_opcao else "2027.1"

    with st.expander("📂 Trocar Planilha Base (.xlsx)", expanded=False):
        arquivo_upload = st.file_uploader(
            "Carregar outra planilha (.xlsx)",
            type=["xlsx"],
            label_visibility="collapsed",
            help="Opcional: substitui temporariamente a planilha padrão da pasta dados/.",
        )

    chave_fonte = (
        f"upload::{arquivo_upload.name}"
        if arquivo_upload is not None
        else f"padrao::{semestre_cod}"
    )
    if (
        "df_oferta_ativa" not in st.session_state
        or st.session_state.get("chave_fonte_ativa") != chave_fonte
    ):
        df_of_init, df_cr_init, origem_init = carregar_base(
            arquivo_upload=arquivo_upload, semestre=semestre_cod
        )
        st.session_state["df_oferta_ativa"] = df_of_init
        st.session_state["df_cred_ativa"] = df_cr_init
        st.session_state["origem_ativa"] = origem_init
        st.session_state["chave_fonte_ativa"] = chave_fonte
        st.session_state["total_edicoes_manuais"] = 0
        st.session_state["otimizacao_aplicada"] = False
        st.session_state.pop("ultimo_resultado_otim", None)
        st.session_state.pop("excel_ieg_pronto", None)

    df_oferta = st.session_state["df_oferta_ativa"]
    df_cred = st.session_state["df_cred_ativa"]
    origem = st.session_state["origem_ativa"]

    render_sidebar_file_badge(origem)
    if st.session_state.get("otimizacao_aplicada") or st.session_state.get("total_edicoes_manuais", 0) > 0:
        tag_estado = (
            "🤖 Solução OR-Tools aplicada em memória."
            if st.session_state.get("otimizacao_aplicada")
            else f"✏️ {st.session_state['total_edicoes_manuais']} ajuste(s) simulado(s) em memória."
        )
        st.info(tag_estado)
        if st.button("🔄 Restaurar Planilha Original", width="stretch"):
            df_of_reset, df_cr_reset, origem_reset = carregar_base(
                arquivo_upload=arquivo_upload, semestre=semestre_cod
            )
            st.session_state["df_oferta_ativa"] = df_of_reset
            st.session_state["df_cred_ativa"] = df_cr_reset
            st.session_state["origem_ativa"] = origem_reset
            st.session_state["total_edicoes_manuais"] = 0
            st.session_state["otimizacao_aplicada"] = False
            st.session_state.pop("ultimo_resultado_otim", None)
            st.session_state.pop("excel_ieg_pronto", None)
            st.rerun()

    with st.expander("🔎 Filtros da Oferta", expanded=False):
        cursos_disponiveis = sorted(df_oferta["Curso"].dropna().unique().tolist())
        cursos_sel = st.multiselect("Curso", cursos_disponiveis, default=cursos_disponiveis)

        periodos_disponiveis = sorted(df_oferta["Período"].dropna().astype(str).unique().tolist())
        periodos_sel = st.multiselect("Período", periodos_disponiveis, default=periodos_disponiveis)

        gestoes_disponiveis = sorted(df_oferta["Gestão_Sala"].dropna().unique().tolist())
        gestoes_sel = st.multiselect("Gestão do Espaço", gestoes_disponiveis, default=gestoes_disponiveis)

        docentes_disponiveis = ["Todos"] + sorted(df_oferta["Docente_Alocado"].dropna().unique().tolist())
        docente_sel = st.selectbox("Filtrar por Docente", docentes_disponiveis)

        apenas_pendencias = st.toggle("Apenas pendências (Sem Docente/Sala)", value=False)
        busca_texto = st.text_input("Buscar disciplina ou código SIGAA", placeholder="Ex.: Cálculo, PCT300...")

    with st.expander("📐 Parâmetros Regimentais (PIT)", expanded=False):
        col_p1, col_p2 = st.columns(2)
        piso_ch = col_p1.number_input("Piso (h)", min_value=60, max_value=180, value=120, step=15)
        teto_ch = col_p2.number_input("Teto (h)", min_value=180, max_value=360, value=240, step=15)


# ==============================================================================
# 3. FILTROS DINÂMICOS E MOTOR MALHA FINA IR (TEMPO REAL)
# ==============================================================================
df_filtrado = df_oferta.copy()

if cursos_sel:
    df_filtrado = df_filtrado[df_filtrado["Curso"].isin(cursos_sel)]
else:
    df_filtrado = df_filtrado.iloc[0:0]

if periodos_sel:
    df_filtrado = df_filtrado[df_filtrado["Período"].astype(str).isin(periodos_sel)]
else:
    df_filtrado = df_filtrado.iloc[0:0]

if gestoes_sel:
    df_filtrado = df_filtrado[df_filtrado["Gestão_Sala"].isin(gestoes_sel)]
else:
    df_filtrado = df_filtrado.iloc[0:0]

if docente_sel != "Todos":
    df_filtrado = df_filtrado[df_filtrado["Docente_Alocado"] == docente_sel]

if apenas_pendencias:
    cond_doc = df_filtrado["Docente_Alocado"].isin(["CONCURSO", "A definir"])
    cond_sala = df_filtrado["Sala_Alocada"] == "A DEFINIR"
    df_filtrado = df_filtrado[cond_doc | cond_sala]

if busca_texto.strip():
    termo = norm(busca_texto)
    cond_disc = df_filtrado["Componente_Curricular"].apply(lambda x: termo in norm(x))
    cond_cod = df_filtrado["Código_SIGAA"].apply(lambda x: termo in norm(x))
    df_filtrado = df_filtrado[cond_disc | cond_cod]

df_pendencias, df_encargo, unif_secundarias, resumo_ir = executar_malha_fina_ir(
    df_oferta, df_cred, piso_ch=piso_ch, teto_ch=teto_ch
)
df_ocupacao = calcular_resumo_ocupacao_espacos(df_oferta, unif_secundarias)
df_pit = construir_auditoria_docentes_pit(df_oferta, df_encargo, piso_ch=piso_ch, teto_ch=teto_ch)


# ==============================================================================
# 4. CABEÇALHO EXECUTIVO E CARTÕES DE KPIs
# ==============================================================================
if st.session_state.get("otimizacao_aplicada"):
    modo_label = "Grade Otimizada (OR-Tools)"
elif st.session_state.get("total_edicoes_manuais", 0) > 0:
    modo_label = f"Simulação ({st.session_state['total_edicoes_manuais']} edição)"
else:
    modo_label = "Planilha Original"

render_hero_header(
    semestre_cod=semestre_cod,
    piso_ch=int(piso_ch),
    teto_ch=int(teto_ch),
    erros=int(resumo_ir["erros"]),
    avisos=int(resumo_ir["avisos"]),
    modo_label=modo_label,
    modo_otimizado=bool(st.session_state.get("otimizacao_aplicada")),
)

total_turmas = len(df_filtrado)
ch_total = int(df_filtrado["CH_Total"].sum()) if total_turmas > 0 else 0
salas_ext = int(df_oferta["Sala_Alocada"].isin(SALAS_EXTERNAS_NSA).sum())
choques_salas_total = int(df_ocupacao["Choques_Slot"].sum())

k1, k2, k3, k4, k5 = st.columns(5)
render_kpi(
    k1,
    "Turmas no Recorte",
    total_turmas,
    f"de {len(df_oferta)} turmas totais ({ch_total}h)",
)
render_kpi(
    k2,
    "Erros Impeditivos (IR)",
    resumo_ir["erros"],
    f"Choques: {resumo_ir['choques_turma']} turma • {resumo_ir['choques_docente']} doc • {resumo_ir['choques_sala']} sala",
    variante="kpi-green" if resumo_ir["erros"] == 0 else "kpi-red",
)
render_kpi(
    k3,
    "Avisos de Atenção",
    resumo_ir["avisos"],
    "Lotação, Colab Seg/Sex, Labs e Piso CH",
    variante="kpi-green" if resumo_ir["avisos"] == 0 else "kpi-amber",
)
render_kpi(
    k4,
    "Sem Docente / Sem Sala",
    f"{resumo_ir['sem_docente']} / {resumo_ir['sem_sala']}",
    "CONCURSO-A definir • Sala A DEFINIR",
    variante="kpi-green" if (resumo_ir["sem_docente"] == 0 and resumo_ir["sem_sala"] == 0) else "kpi-red",
)
render_kpi(
    k5,
    "Salas Externas / Choques",
    f"{salas_ext} / {choques_salas_total}",
    "105A–110B • slots sobrepostos",
    variante="kpi-green" if (salas_ext == 0 and choques_salas_total == 0) else "kpi-amber",
)


# ==============================================================================
# 5. ABAS DO DASHBOARD (ETAPA 7)
# ==============================================================================
(
    aba_ir,
    aba_otim,
    aba_simulador,
    aba_encargo,
    aba_grade_salas,
    aba_exportar,
    aba_ia,
    aba_consulta,
) = st.tabs([
    f"🛡️ Malha Fina ({resumo_ir['erros']}•{resumo_ir['avisos']})",
    "⚙️ Otimizador",
    "✏️ Simulador",
    "📊 Encargo & PIT",
    "🏫 Salas PC&T",
    "📥 Exportar IEG",
    "💬 Agente IA",
    "📋 Base & PPC",
])

# ------------------------------------------------------------------------------
# ABA 1: VERIFICADOR ESTILO "MALHA FINA DO IMPOSTO DE RENDA"
# ------------------------------------------------------------------------------
with aba_ir:
    with st.container(border=True):
        st.subheader("Malha Fina da Oferta — Diagnóstico Automático de Pendências")
        st.caption(
            "🔴 Erros Impeditivos bloqueiam o lançamento limpo no SIGAA; "
            "🟡 Avisos pedem conferência da Coordenação."
        )

        col_ir1, col_ir2, col_ir3 = st.columns([1.4, 1.4, 1.2])
        filtro_sev = col_ir1.radio("Severidade:", ["Todos", SEVERIDADE_ERRO, SEVERIDADE_AVISO], horizontal=True)
        eixos_disp = ["Todos"] + sorted(df_pendencias["Eixo"].unique().tolist()) if not df_pendencias.empty else ["Todos"]
        filtro_eixo = col_ir2.selectbox("Filtrar por Eixo / Categoria:", eixos_disp)
        busca_ir = col_ir3.text_input("Buscar na Malha Fina:", placeholder="Ex.: 206B, Gilson, IR-04...")

    df_ir_view = df_pendencias.copy()
    if filtro_sev != "Todos":
        df_ir_view = df_ir_view[df_ir_view["Severidade"] == filtro_sev]
    if filtro_eixo != "Todos":
        df_ir_view = df_ir_view[df_ir_view["Eixo"] == filtro_eixo]
    if busca_ir.strip():
        t_ir = norm(busca_ir)
        df_ir_view = df_ir_view[
            df_ir_view["Código_Regra"].apply(lambda x: t_ir in norm(x))
            | df_ir_view["Alvo"].apply(lambda x: t_ir in norm(x))
            | df_ir_view["Descrição"].apply(lambda x: t_ir in norm(x))
        ]

    with st.container(border=True):
        if df_ir_view.empty:
            st.success("✅ Nenhuma pendência encontrada para este filtro!")
        else:
            col_top_ir1, col_top_ir2 = st.columns([2.4, 1.0])
            col_top_ir1.markdown(
                f"**Exibindo {len(df_ir_view)} de {len(df_pendencias)} ocorrência(s)** "
                f"({resumo_ir['erros']} erro(s) • {resumo_ir['avisos']} aviso(s))"
            )
            csv_ir = df_ir_view.to_csv(index=False, sep=";", encoding="utf-8-sig").encode("utf-8-sig")
            col_top_ir2.download_button(
                "⬇️ Exportar CSV da Malha Fina",
                data=csv_ir,
                file_name=f"malha_fina_ir_{semestre_cod.replace('.', '_')}.csv",
                mime="text/csv",
                width="stretch",
            )
            st.dataframe(
                estilizar_malha_fina(df_ir_view),
                width="stretch",
                hide_index=True,
                column_config={"Código_Regra": "Regra", "Ação_Recomendada": "Ação Recomendada"},
            )

    if not df_pendencias.empty:
        with st.expander("📊 Ver contagem de pendências agrupadas por regra"):
            resumo_regras = (
                df_pendencias.groupby(["Severidade", "Código_Regra", "Eixo"], as_index=False)
                .size()
                .rename(columns={"size": "Ocorrências", "Código_Regra": "Regra"})
                .sort_values(by=["Severidade", "Ocorrências"], ascending=[True, False])
            )
            max_oc = max(1, int(resumo_regras["Ocorrências"].max()))
            st.dataframe(
                resumo_regras,
                width="stretch",
                hide_index=True,
                column_config={
                    "Ocorrências": st.column_config.ProgressColumn(
                        "Ocorrências", min_value=0, max_value=max_oc, format="%d"
                    )
                },
            )

# ------------------------------------------------------------------------------
# ABA 2: OTIMIZADOR AUTOMÁTICO COM GOOGLE OR-TOOLS (CP-SAT)
# ------------------------------------------------------------------------------
with aba_otim:
    with st.container(border=True):
        st.subheader("Otimizador Matemático de Horários e Salas — Google OR-Tools (CP-SAT)")
        st.caption(
            "Execução determinística (semente fixa): resolve choques de turma, docente e sala, alinha turmas unificadas, "
            "preenche pendências e prioriza as 5 salas próprias do PC&T preservando ao máximo a grade original."
        )

        col_o1, col_o2, col_o3 = st.columns([1.25, 1.35, 1.0])
        opt_docentes = col_o1.checkbox(
            "Alocar automaticamente docentes habilitados (CONCURSO / A definir)",
            value=True,
        )
        opt_forcar_ter_qui = col_o2.checkbox(
            "Forçar Terça–Quinta para colaboradores externos (mover aulas de Seg/Sex)",
            value=True,
            help="Remaneja aulas de colaboradores externos que caem em segunda ou sexta-feira para zerar avisos IR-11.",
        )
        opt_tempo = col_o3.slider("Tempo determinístico (s)", min_value=3, max_value=20, value=10)

        col_o4, col_o5 = st.columns([1.25, 2.35])
        opt_priorizar_206b = col_o4.checkbox(
            "Priorizar sala 206B-NSA (55 lug.) para turmas de 50 vagas",
            value=True,
            help="Reserva a sala 206B-NSA preferencialmente para turmas com mais de 40 vagas (reduz avisos IR-10).",
        )
        opt_norm_cond = col_o5.checkbox(
            "Normalizar horários condensados divergentes da CH oficial (IR-07)",
            value=False,
            help="Quando marcado, ajusta também turmas condensadas (ex.: EMEC0028, EMEC0043, PCT30010) ao número exato de blocos da CH.",
        )

        st.write("")
        if st.button("🚀 Otimizar Grade Agora (OR-Tools CP-SAT)", type="primary"):
            with st.spinner(f"Executando otimização matemática CP-SAT nas {len(df_oferta)} turmas..."):
                resultado = otimizar_oferta_ortools(
                    df_oferta,
                    df_cred,
                    piso_ch=piso_ch,
                    teto_ch=teto_ch,
                    alocar_docentes_pendentes=opt_docentes,
                    evitar_seg_sex_colab=True,
                    forcar_ter_qui_colab=opt_forcar_ter_qui,
                    priorizar_206b_grandes=opt_priorizar_206b,
                    normalizar_horarios_condensados=opt_norm_cond,
                    tempo_limite_seg=float(opt_tempo),
                )
                st.session_state["ultimo_resultado_otim"] = resultado

    if "ultimo_resultado_otim" in st.session_state:
        res = st.session_state["ultimo_resultado_otim"]
        if not res["sucesso"]:
            st.error(f"Não foi possível encontrar solução viável ({res['status_solver']}). Tente aumentar o tempo limite.")
        else:
            r_ant = res["resumo_antes"]
            r_dep = res["resumo_depois"]
            df_ot = res["df_otimizado"]

            with st.container(border=True):
                st.success(
                    f"✅ Otimização concluída em **{res['tempo_seg']}s** (`{res['status_solver']}`): "
                    f"**Erros Impeditivos reduzidos de {r_ant['erros']} → {r_dep['erros']}**."
                )

                salas_pct_ot = int(df_ot["Sala_Alocada"].isin(SALAS_PCT).sum())
                salas_pct_ant = int(df_oferta["Sala_Alocada"].isin(SALAS_PCT).sum())
                d_err = r_dep["erros"] - r_ant["erros"]
                d_av = r_dep["avisos"] - r_ant["avisos"]
                d_chq = r_dep["choques_sala"] - r_ant["choques_sala"]
                d_ss = r_dep["sem_sala"] - r_ant["sem_sala"]
                d_pct = salas_pct_ot - salas_pct_ant

                m1, m2, m3, m4, m5 = st.columns(5)
                render_kpi(
                    m1,
                    "Erros Impeditivos",
                    f"{r_ant['erros']} → {r_dep['erros']}",
                    f"Variação: {d_err:+d} erro(s)",
                    variante="kpi-green" if r_dep["erros"] == 0 else "kpi-red",
                )
                render_kpi(
                    m2,
                    "Avisos (IR)",
                    f"{r_ant['avisos']} → {r_dep['avisos']}",
                    f"Variação: {d_av:+d} aviso(s)",
                    variante="kpi-green" if r_dep["avisos"] == 0 else "kpi-amber",
                )
                render_kpi(
                    m3,
                    "Choques de Sala",
                    f"{r_ant['choques_sala']} → {r_dep['choques_sala']}",
                    f"Variação: {d_chq:+d} choque(s)",
                    variante="kpi-green" if r_dep["choques_sala"] == 0 else "kpi-red",
                )
                render_kpi(
                    m4,
                    "Sem Sala",
                    f"{r_ant['sem_sala']} → {r_dep['sem_sala']}",
                    f"Variação: {d_ss:+d} pendência(s)",
                    variante="kpi-green" if r_dep["sem_sala"] == 0 else "kpi-red",
                )
                render_kpi(
                    m5,
                    "Nas 5 Salas PC&T",
                    f"{salas_pct_ant} → {salas_pct_ot}",
                    f"Variação: {d_pct:+d} turma(s)",
                    variante="kpi-green" if d_pct >= 0 else "kpi-amber",
                )

                st.write("")
                col_ap1, col_ap2 = st.columns([1.6, 2.4])
                if col_ap1.button("✅ Aplicar Solução Otimizada em Todo o Dashboard", type="primary", width="stretch"):
                    st.session_state["df_oferta_ativa"] = df_ot
                    st.session_state["otimizacao_aplicada"] = True
                    st.session_state.pop("excel_ieg_pronto", None)
                    st.rerun()
                col_ap2.caption(
                    "Após aplicar, todas as abas (Malha Fina, Encargo PIT, Salas PC&T e Exportador IEG) "
                    "passam a refletir instantaneamente esta grade."
                )

            with st.container(border=True):
                st.subheader(f"Registro de Alterações (Antes → Depois) — {len(res['df_log'])} turma(s)")
                if res["df_log"].empty:
                    st.info("A grade atual já estava otimizada sem necessidade de ajustes.")
                else:
                    st.dataframe(res["df_log"], width="stretch", hide_index=True)
# ------------------------------------------------------------------------------
# ABA 3: SIMULADOR INTERATIVO DE ALOCAÇÃO
# ------------------------------------------------------------------------------
with aba_simulador:
    st.subheader("Simulador Interativo — Ajuste Docente, Sala, Horário SIGAA ou Vagas")
    st.caption(
        "Edite diretamente nas células abaixo e clique em **Aplicar Alterações** para revalidar "
        "instantaneamente a Malha Fina IR, o gráfico de encargo e a grade das 5 salas."
    )

    col_sim1, col_sim2, col_sim3 = st.columns([1.2, 1.2, 1.6])
    curso_sim = col_sim1.selectbox("Curso no editor:", ["Todos"] + cursos_disponiveis, key="sim_curso")
    aba_opcoes = ["Todas"] + sorted(df_oferta["Aba_Origem"].dropna().unique().tolist())
    aba_sim = col_sim2.selectbox("Turma / Período:", aba_opcoes, key="sim_aba")
    so_pend_sim = col_sim3.checkbox("Filtrar apenas turmas sem docente, sem sala ou sem horário", value=False)

    df_sim_base = df_oferta.copy()
    if curso_sim != "Todos":
        df_sim_base = df_sim_base[df_sim_base["Curso"] == curso_sim]
    if aba_sim != "Todas":
        df_sim_base = df_sim_base[df_sim_base["Aba_Origem"] == aba_sim]
    if so_pend_sim:
        df_sim_base = df_sim_base[
            df_sim_base["Docente_Alocado"].isin(["CONCURSO", "A definir"])
            | (df_sim_base["Sala_Alocada"] == "A DEFINIR")
            | df_sim_base["Horário_SIGAA"].str.upper().str.contains("SEM HORÁRIO", na=True)
        ]

    colunas_editor = [
        "Aba_Origem",
        "Código_SIGAA",
        "Componente_Curricular",
        "CH_Total",
        "Vagas",
        "Horário_SIGAA",
        "Sala_Alocada",
        "Docente_Alocado",
    ]
    opcoes_docentes = sorted(df_cred["Docente"].dropna().unique().tolist()) + ["CONCURSO", "A definir"]
    opcoes_salas_ed = list(SALAS_INVENTARIO.keys())
    for s_extra in df_oferta["Sala_Alocada"].dropna().unique():
        if s_extra not in opcoes_salas_ed:
            opcoes_salas_ed.append(s_extra)

    df_editado = st.data_editor(
        df_sim_base[colunas_editor],
        width="stretch",
        hide_index=True,
        disabled=["Aba_Origem", "Código_SIGAA", "Componente_Curricular", "CH_Total"],
        column_config={
            "Aba_Origem": "Turma",
            "Código_SIGAA": "Código",
            "Componente_Curricular": "Disciplina",
            "CH_Total": st.column_config.NumberColumn("CH (h)", format="%d h"),
            "Vagas": st.column_config.NumberColumn("Vagas", min_value=5, max_value=100, step=5),
            "Horário_SIGAA": st.column_config.TextColumn("Horário SIGAA (ex.: 24M12)"),
            "Sala_Alocada": st.column_config.SelectboxColumn("Sala / Laboratório", options=opcoes_salas_ed, required=True),
            "Docente_Alocado": st.column_config.SelectboxColumn("Docente", options=opcoes_docentes, required=True),
        },
        key="editor_simulador_pct",
    )

    if st.button("💾 Aplicar Alterações e Revalidar Malha Fina", type="primary"):
        df_atualizado, qtd_alt = aplicar_edicoes_oferta(df_oferta, df_editado)
        if qtd_alt > 0:
            st.session_state["df_oferta_ativa"] = df_atualizado
            st.session_state["total_edicoes_manuais"] = st.session_state.get("total_edicoes_manuais", 0) + qtd_alt
            st.success(f"✅ {qtd_alt} turma(s) atualizada(s)! Malha Fina IR recalculada.")
            st.rerun()
        else:
            st.info("Nenhuma alteração detectada nas células editadas.")

    with st.expander("💡 Consulta rápida: sugerir docentes habilitados com saldo para qualquer disciplina"):
        discs_todas = sorted(df_oferta["Componente_Curricular"].dropna().unique().tolist())
        disc_escolhida = st.selectbox("Escolha a disciplina:", discs_todas, key="sug_disc")
        sugestoes = sugerir_docentes_habilitados(disc_escolhida, df_cred, df_encargo, teto_ch=teto_ch, limite=5)
        if sugestoes:
            for item in sugestoes:
                st.write(f"• {item}")
        else:
            st.warning("Nenhum docente cadastrado na matriz para esta disciplina.")

# ------------------------------------------------------------------------------
# ABA 4: GRÁFICO DE ENCARGO DOCENTE + AUDITORIA PIT / COLEGIADO
# ------------------------------------------------------------------------------
with aba_encargo:
    with st.container(border=True):
        st.subheader("Distribuição de Carga Horária Efetiva na Graduação")
        col_e1, col_e2 = st.columns([2, 1])
        exibir_apenas_efetivos = col_e1.radio(
            "Escopo do gráfico:",
            ["Somente 19 Efetivos PC&T", "Todos (Efetivos + 4 Colaboradores Externos)"],
            horizontal=True,
        ) == "Somente 19 Efetivos PC&T"
        col_e2.info(f"ℹ️ **{len(unif_secundarias)} turma(s) unificada(s)** deduplicada(s) no cálculo efetivo.")

    fig_enc = grafico_encargo_docente(
        df_encargo,
        piso_ch=piso_ch,
        teto_ch=teto_ch,
        apenas_efetivos=exibir_apenas_efetivos,
    )
    st.plotly_chart(fig_enc, width="stretch")

    with st.container(border=True):
        st.subheader("📑 Auditoria Individual para PIT e Colegiado")
        st.caption(
            "Consolida CH efetiva (com deduplicação de unificadas), saldo até o teto e ocorrências em Seg/Sex "
            "para conferência do Plano Individual de Trabalho (PIT) e deliberação em Colegiado."
        )
        doc_foco = st.selectbox(
            "Inspecionar ficha individual de um docente (opcional):",
            ["Todos os docentes"] + sorted(df_pit["Docente"].unique().tolist()),
            key="foco_pit",
        )
        df_pit_view = df_pit.copy()
        if exibir_apenas_efetivos and doc_foco == "Todos os docentes":
            df_pit_view = df_pit_view[df_pit_view["Vínculo"] == "PC&T (Permanente)"]
        if doc_foco != "Todos os docentes":
            df_pit_view = df_pit_view[df_pit_view["Docente"] == doc_foco]

        st.dataframe(
            df_pit_view,
            width="stretch",
            hide_index=True,
            column_config={
                "CH_Efetiva_PIT": st.column_config.ProgressColumn(
                    "CH Efetiva (PIT)",
                    min_value=0,
                    max_value=int(teto_ch),
                    format="%d h",
                ),
                "CH_Bruta_Turmas": st.column_config.NumberColumn("CH Bruta", format="%d h"),
                "Saldo_Até_Teto": st.column_config.NumberColumn("Saldo p/ Teto", format="%d h"),
            },
        )

# ------------------------------------------------------------------------------
# ABA 5: GRADE VISUAL DAS 5 SALAS DO PC&T
# ------------------------------------------------------------------------------
with aba_grade_salas:
    st.subheader("Mapa Visual Semanal — As 5 Salas Próprias do PC&T (NSA)")

    # Cartões rápidos das 5 salas sob gestão direta do PC&T com barra de ocupação
    df_5_salas = df_ocupacao[df_ocupacao["Espaço / Sala"].isin(SALAS_PCT)].copy()
    cols_5 = st.columns(5)
    for idx_s, sala_id in enumerate(SALAS_PCT):
        row_s = df_5_salas[df_5_salas["Espaço / Sala"] == sala_id]
        if row_s.empty:
            continue
        rs = row_s.iloc[0]
        choq_s = int(rs["Choques_Slot"])
        ocup_s = int(rs["Slots_Ocupados"])
        livres_s = int(rs["Livres_Diurno"])
        cap_s = int(rs["Capacidade"])
        pct_s = float(rs["Ocupação_Diurna_%"])
        excede_s = str(rs["Excede_Cap?"]) == "SIM"

        if choq_s > 0:
            box_cls, bar_color = "room-box room-box-alert", "#DC2626"
            status_txt = f"🔴 {choq_s} choque(s)"
        elif ocup_s == 0:
            box_cls, bar_color = "room-box room-box-free", "#0F766E"
            status_txt = "🟢 100% livre (diurno)"
        elif excede_s:
            box_cls, bar_color = "room-box", "#D97706"
            status_txt = f"⚡ {livres_s} livres • lotação > {cap_s}"
        else:
            box_cls, bar_color = "room-box", "#1B365D"
            status_txt = f"✅ {livres_s} livres (diurno)"

        pct_largura = min(100.0, max(0.0, pct_s))
        cols_5[idx_s].markdown(
            f"""
            <div class="{box_cls}">
                <div class="room-title">{sala_id} ({cap_s} lug.)</div>
                <div class="room-meta">{int(rs['Turmas'])} turma(s) • {ocup_s} slots ({pct_s:.0f}%)</div>
                <div style="height:6px;background:#E2E8F0;border-radius:999px;margin:7px 0 6px 0;overflow:hidden;">
                    <div style="height:100%;width:{pct_largura:.1f}%;background:{bar_color};border-radius:999px;"></div>
                </div>
                <div class="room-meta"><b>{status_txt}</b></div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with st.container(border=True):
        st.dataframe(
            df_5_salas,
            width="stretch",
            hide_index=True,
            column_config={
                "Capacidade": st.column_config.NumberColumn("Capacidade", format="%d lug."),
                "Slots_Ocupados": "Slots Ocupados",
                "Livres_Diurno": "Janelas Livres (Diurno)",
                "Ocupação_Diurna_%": st.column_config.ProgressColumn(
                    "Ocupação Diurna", min_value=0, max_value=100, format="%.1f%%"
                ),
                "Choques_Slot": "Choques (Slots)",
                "Maior_Turma": "Maior Turma (Vagas)",
            },
        )

    with st.container(border=True):
        col_s1, col_s2, col_s3 = st.columns([2.2, 1.3, 1.0])
        opcoes_salas = SALAS_PCT + [s for s in df_ocupacao["Espaço / Sala"].tolist() if s not in SALAS_PCT]
        sala_sel = col_s1.selectbox(
            "Selecione uma sala ou laboratório para inspecionar a grade semanal:",
            opcoes_salas,
            index=0,
        )
        info_sala = SALAS_INVENTARIO.get(sala_sel, {"Gestao": "Externa", "Capacidade": 40})
        df_grade, qtd_ocup, qtd_choq = construir_grade_semanal_sala(df_oferta, sala_sel, unif_secundarias)

        if qtd_choq > 0:
            col_s2.error(f"🔴 **{qtd_choq} choque(s)** em {sala_sel} ({info_sala['Capacidade']} lug.)")
        else:
            col_s2.success(f"✅ **Zero choques** ({qtd_ocup} slots • {info_sala['Capacidade']} lug.)")

        modo_tabela_grade = col_s3.toggle("Tabela compacta", value=False, key="toggle_tabela_grade_sala")

    if modo_tabela_grade:
        with st.container(border=True):
            st.dataframe(estilizar_grade_sala(df_grade), width="stretch", hide_index=True)
    else:
        st.markdown(renderizar_grade_html_sala(df_grade, sala_sel), unsafe_allow_html=True)

    st.subheader("Ocupação Geral de Salas e Laboratórios (Slots Semanais)")
    fig_salas = grafico_ocupacao_salas(df_ocupacao)
    st.plotly_chart(fig_salas, width="stretch")

    with st.expander("📋 Inventário completo de espaços e capacidades"):
        st.dataframe(gerar_tabela_salas_inventario(), width="stretch", hide_index=True)

# ------------------------------------------------------------------------------
# ABA 6: EXPORTAÇÃO OFICIAL SINCRONIZADA PARA O IEG
# ------------------------------------------------------------------------------
with aba_exportar:
    abas_orig_lista = sorted(df_oferta["Aba_Origem"].dropna().unique().tolist())
    abas_atuais_txt = ", ".join(f"`{a}`" for a in abas_orig_lista)
    salas_pct_qtd = int(df_oferta["Sala_Alocada"].isin(SALAS_PCT).sum())
    salas_ext_qtd = int(df_oferta["Sala_Alocada"].isin(SALAS_EXTERNAS_NSA).sum())
    log_atual = (
        st.session_state["ultimo_resultado_otim"].get("df_log")
        if st.session_state.get("otimizacao_aplicada") and "ultimo_resultado_otim" in st.session_state
        else None
    )
    total_abas_prev = len(abas_orig_lista) + (6 if log_atual is not None else 5)

    col_exp_esq, col_exp_dir = st.columns([1.25, 1.45])

    with col_exp_esq:
        with st.container(border=True):
            st.subheader("📋 Prontidão da Entrega")
            st.caption(f"Estado sincronizado que será gravado no pacote de **{semestre_cod}**.")

            e_k1, e_k2 = st.columns(2)
            render_kpi(
                e_k1,
                "Malha Fina IR",
                f"{resumo_ir['erros']}E • {resumo_ir['avisos']}A",
                "Erros impeditivos • Avisos",
                variante="kpi-green" if resumo_ir["erros"] == 0 else "kpi-red",
            )
            render_kpi(
                e_k2,
                "Estrutura do Pacote",
                f"{total_abas_prev} abas",
                f"{salas_pct_qtd} PC&T • {salas_ext_qtd} NSA ext.",
            )

            if resumo_ir["erros"] > 0:
                st.warning(
                    f"Ainda há **{resumo_ir['erros']} erro(s) impeditivo(s)** na grade atual. "
                    "Recomenda-se aplicar o **Otimizador** antes de gerar o pacote final do IEG."
                )
            else:
                st.success("✅ Grade com **0 erros impeditivos** — pronta para protocolo no IEG e lançamento no SIGAA.")

            st.markdown(
                f"""
                **Conteúdo do arquivo `.xlsx`:**
                - **Abas executivas:** `Resumo_Malha_Fina_IR`, `Encargo_Docente`, `Auditoria_Docentes_PIT`, `Mapa_Salas_PCT`, `Oferta_Consolidada`{' e `Log_Otimizacao`' if log_atual is not None else ''}.
                - **Abas por período/curso ({len(abas_orig_lista)}):** {abas_atuais_txt} (tabela de oferta + grade semanal).
                """
            )

    with col_exp_dir:
        with st.container(border=True):
            st.subheader("📦 Exportador Oficial IEG / SIGAA")
            st.caption(
                "Gere separadamente a **planilha não otimizada** (original, sem ajustes de erros) "
                "e a **planilha otimizada** (com resolução automática de conflitos)."
            )

            chave_exp_atual = str(st.session_state.get("chave_fonte_ativa", semestre_cod))
            sem_slug = semestre_cod.replace(".", "_")
            col_out_orig, col_out_otim = st.columns(2)

            with col_out_orig:
                st.markdown("**1️⃣ Planilha Não Otimizada**")
                st.caption("Mantém a base original intacta, preservando todos os apontamentos sem ajuste.")
                nome_nao_otim = f"Pacote_IEG_{sem_slug}_Nao_Otimizada.xlsx"
                if st.button("📄 Gerar Não Otimizada", key=f"btn_gerar_orig_{sem_slug}", width="stretch"):
                    with st.spinner("Gerando planilha original sem ajustes..."):
                        df_of_orig, df_cr_orig, _ = carregar_base(
                            arquivo_upload=arquivo_upload, semestre=semestre_cod
                        )
                        bytes_orig = gerar_excel_oficial_ieg(
                            df_of_orig,
                            df_cr_orig,
                            piso_ch=piso_ch,
                            teto_ch=teto_ch,
                            df_log_otim=None,
                            semestre=semestre_cod,
                        )
                        st.session_state["excel_ieg_nao_otim_bytes"] = bytes_orig
                        st.session_state["excel_ieg_nao_otim_chave"] = chave_exp_atual

                if (
                    "excel_ieg_nao_otim_bytes" in st.session_state
                    and st.session_state.get("excel_ieg_nao_otim_chave") == chave_exp_atual
                ):
                    bytes_o = st.session_state["excel_ieg_nao_otim_bytes"]
                    st.download_button(
                        "⬇️ Baixar Não Otimizada (.xlsx)",
                        data=bytes_o,
                        file_name=nome_nao_otim,
                        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        key=f"dl_orig_{sem_slug}",
                        width="stretch",
                    )
                    st.caption(f"✅ `{nome_nao_otim}` ({len(bytes_o) // 1024} KB)")

            with col_out_otim:
                st.markdown("**2️⃣ Planilha Otimizada**")
                st.caption("Aplica a otimização do painel para eliminar choques e inclui `Log_Otimizacao`.")
                nome_otim = f"Pacote_IEG_{sem_slug}_Otimizada.xlsx"
                if st.button("🤖 Gerar Otimizada", type="primary", key=f"btn_gerar_otim_{sem_slug}", width="stretch"):
                    with st.spinner("Otimizando grade e montando planilha final..."):
                        if st.session_state.get("otimizacao_aplicada"):
                            df_para_otim = df_oferta
                            log_para_otim = log_atual
                        else:
                            res_cache = st.session_state.get("ultimo_resultado_otim")
                            if res_cache and res_cache.get("sucesso"):
                                res_exp = res_cache
                            else:
                                res_exp = otimizar_oferta_ortools(
                                    df_oferta,
                                    df_cred,
                                    piso_ch=piso_ch,
                                    teto_ch=teto_ch,
                                )
                                st.session_state["ultimo_resultado_otim"] = res_exp
                            if res_exp.get("sucesso"):
                                df_para_otim = res_exp["df_otimizado"]
                                log_para_otim = res_exp.get("df_log")
                            else:
                                st.warning(
                                    f"Solver retornou '{res_exp.get('status_solver')}'; "
                                    "exportando com o estado atual da grade."
                                )
                                df_para_otim = df_oferta
                                log_para_otim = log_atual

                        bytes_otim = gerar_excel_oficial_ieg(
                            df_para_otim,
                            df_cred,
                            piso_ch=piso_ch,
                            teto_ch=teto_ch,
                            df_log_otim=log_para_otim,
                            semestre=semestre_cod,
                        )
                        st.session_state["excel_ieg_otim_bytes"] = bytes_otim
                        st.session_state["excel_ieg_otim_chave"] = chave_exp_atual

                if (
                    "excel_ieg_otim_bytes" in st.session_state
                    and st.session_state.get("excel_ieg_otim_chave") == chave_exp_atual
                ):
                    bytes_f = st.session_state["excel_ieg_otim_bytes"]
                    st.download_button(
                        "⬇️ Baixar Otimizada (.xlsx)",
                        data=bytes_f,
                        file_name=nome_otim,
                        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        key=f"dl_otim_{sem_slug}",
                        width="stretch",
                    )
                    st.caption(f"✅ `{nome_otim}` ({len(bytes_f) // 1024} KB)")

            st.divider()

            # Resumo sincronizado para Oficio ao IEG (gerado em tempo real da mesma grade)
            linhas_of = [f"RESUMO PARA OFICIO IEG - SEMESTRE {semestre_cod} ({modo_label})", ""]
            for reg_cod, reg_tit in [
                ("IR-12", "LABORATORIOS EXTERNOS (IR-12)"),
                ("IR-02", "TURMAS UNIFICADAS (IR-02)"),
                ("IR-10", "CAPACIDADE EXCEDIDA (IR-10)"),
            ]:
                sub_reg = (
                    df_pendencias[df_pendencias["Código_Regra"] == reg_cod]
                    if not df_pendencias.empty
                    else df_pendencias
                )
                linhas_of.append(f"--- {reg_tit} [{len(sub_reg)}] ---")
                for _, rp in sub_reg.iterrows():
                    linhas_of.append(f"  * {rp['Alvo']} :: {rp['Descrição']}")
                linhas_of.append("")

            df_ext_of = df_oferta[df_oferta["Sala_Alocada"].isin(SALAS_EXTERNAS_NSA)].sort_values(
                ["Sala_Alocada", "Horário_SIGAA"]
            )
            linhas_of.append(f"--- SALAS EXTERNAS NSA (105A-110B) [{len(df_ext_of)} turmas] ---")
            for _, rext in df_ext_of.iterrows():
                linhas_of.append(
                    f"  * {rext['Sala_Alocada']} | {rext['Horário_SIGAA']} | {int(rext['Vagas'])}v | "
                    f"[{rext['Aba_Origem']}] {rext['Código_SIGAA']} - {rext['Componente_Curricular']} ({rext['Docente_Alocado']})"
                )
            txt_oficio = "\n".join(linhas_of).encode("utf-8")

            st.download_button(
                "📄 Baixar Resumo Sincronizado para Ofício IEG (.txt)",
                data=txt_oficio,
                file_name=f"Resumo_Oficio_IEG_{semestre_cod.replace('.', '_')}_{suf_modo}.txt",
                mime="text/plain",
                width="stretch",
            )
# ------------------------------------------------------------------------------
# ABA 7: AGENTE IA DA COORDENAÇÃO (LANGCHAIN + GROQ + FALLBACK LOCAL)
# ------------------------------------------------------------------------------
with aba_ia:
    st.subheader("Assistente IA da Coordenação — PC&T / UFOPA")
    st.caption(
        "Faça perguntas sobre a oferta ativa, choques, encargo docente ou peça rascunhos de ofícios ao IEG. "
        "Sem chave Groq, responde em Modo Local; com a chave ativa na nuvem, seleciona automaticamente o melhor modelo disponível."
    )

    if "chat_pct_historico" not in st.session_state:
        st.session_state["chat_pct_historico"] = []

    groq_key_secret = _obter_segredo("GROQ_API_KEY", "")
    col_status, col_limpar = st.columns([4, 1])

    if groq_key_secret:
        col_status.success("🔑 Assistente IA conectado automaticamente via Groq (nuvem).")
        with st.expander("⚙️ Configurações avançadas (substituir chave Groq)", expanded=False):
            groq_key_manual = st.text_input(
                "Substituir chave Groq (opcional):",
                value="",
                type="password",
                placeholder="Deixe vazio para usar a chave configurada na nuvem",
            )
        groq_key = groq_key_manual.strip() or groq_key_secret
    else:
        groq_key = col_status.text_input(
            "GROQ_API_KEY (opcional — gratuita em console.groq.com):",
            value="",
            type="password",
            placeholder="gsk_...",
        )

    if col_limpar.button("🗑️ Limpar chat", width="stretch"):
        st.session_state["chat_pct_historico"] = []
        st.rerun()

    st.caption("Sugestões rápidas:")
    b1, b2, b3, b4 = st.columns(4)
    pergunta_rapida = None
    if b1.button("📋 Malha Fina", width="stretch"):
        pergunta_rapida = "Faça um resumo objetivo dos erros impeditivos da Malha Fina atual."
    if b2.button("🏫 5 Salas PC&T", width="stretch"):
        pergunta_rapida = "Como está a ocupação e quais janelas livres existem nas 5 salas próprias do PC&T?"
    if b3.button("👨‍🏫 Sem docente", width="stretch"):
        pergunta_rapida = "Quem pode assumir as turmas sem docente considerando habilitação e saldo até 240h?"
    if b4.button("📄 Ofício IEG", width="stretch"):
        pergunta_rapida = (
            "Redija um rascunho de ofício oficial à Direção do IEG encaminhando o panorama "
            "da oferta ativa do PC&T, destacando eventuais pendências de docentes ou salas externas no NSA."
        )

    for msg in st.session_state["chat_pct_historico"]:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    pergunta_usuario = st.chat_input("Digite sua pergunta sobre a oferta do PC&T...") or pergunta_rapida
    if pergunta_usuario:
        st.session_state["chat_pct_historico"].append({"role": "user", "content": pergunta_usuario})
        with st.chat_message("user"):
            st.markdown(pergunta_usuario)

        with st.chat_message("assistant"):
            with st.spinner("Consultando dados da oferta ativa..."):
                resposta, modo = consultar_agente_groq(
                    pergunta_usuario,
                    df_oferta,
                    df_cred,
                    api_key=groq_key,
                    piso_ch=piso_ch,
                    teto_ch=teto_ch,
                )
                texto_final = f"{resposta}\n\n*— Respondido via `{modo}`*"
                st.markdown(texto_final)
                st.session_state["chat_pct_historico"].append({"role": "assistant", "content": texto_final})

# ------------------------------------------------------------------------------
# ABA 8: CONSULTA DE OFERTA FILTRADA, RESUMO POR CURSO E CREDENCIAMENTO
# ------------------------------------------------------------------------------
with aba_consulta:
    sub1, sub2, sub3, sub4 = st.tabs([
        f"📋 Oferta Filtrada ({total_turmas})",
        "📈 Resumo por Curso",
        "📚 Matriz de Credenciamento",
        "🏛️ Estruturas Curriculares SIGAA (4 Matrizes)",
    ])

    with sub1:
        if df_filtrado.empty:
            st.info("Nenhuma turma encontrada para a combinação atual de filtros.")
        else:
            colunas_exibir = [
                "Aba_Origem", "Curso", "Período", "Código_SIGAA", "Componente_Curricular",
                "Matriz_SIGAA", "Natureza_SIGAA",
                "CH_Total", "Vagas", "Horário_SIGAA", "Sala_Alocada", "Capacidade_Sala",
                "Gestão_Sala", "Docente_Alocado",
            ]
            colunas_existentes = [c for c in colunas_exibir if c in df_filtrado.columns]
            st.dataframe(
                df_filtrado[colunas_existentes],
                width="stretch",
                hide_index=True,
                column_config={
                    "Aba_Origem": "Turma",
                    "Código_SIGAA": "Código",
                    "Componente_Curricular": "Disciplina",
                    "CH_Total": st.column_config.NumberColumn("CH (h)", format="%d h"),
                    "Capacidade_Sala": st.column_config.NumberColumn("Cap. Sala", format="%d"),
                    "Horário_SIGAA": "Horário SIGAA",
                    "Sala_Alocada": "Sala / Laboratório",
                    "Gestão_Sala": "Gestão",
                    "Docente_Alocado": "Docente",
                },
            )
            csv_bytes = df_filtrado[colunas_existentes].to_csv(index=False, sep=";", encoding="utf-8-sig").encode("utf-8-sig")
            st.download_button(
                "⬇️ Baixar recorte filtrado (.csv)",
                data=csv_bytes,
                file_name="recorte_oferta_pct.csv",
                mime="text/csv",
            )

    with sub2:
        if df_filtrado.empty:
            st.info("Ajuste os filtros na barra lateral para visualizar o resumo.")
        else:
            df_aux = df_filtrado.copy()
            df_aux["_sem_doc"] = df_aux["Docente_Alocado"].isin(["CONCURSO", "A definir"]).astype(int)
            df_aux["_sem_sala"] = (df_aux["Sala_Alocada"] == "A DEFINIR").astype(int)
            df_aux["_ext_cac"] = df_aux["Sala_Alocada"].isin(SALAS_EXTERNAS_NSA).astype(int)
            resumo = (
                df_aux.groupby(["Curso", "Aba_Origem"], as_index=False)
                .agg(
                    Turmas=("Código_SIGAA", "count"),
                    CH_Total=("CH_Total", "sum"),
                    Sem_Docente=("_sem_doc", "sum"),
                    Sem_Sala=("_sem_sala", "sum"),
                    Salas_Externas_CAC=("_ext_cac", "sum"),
                )
                .rename(columns={"Aba_Origem": "Período / Aba", "CH_Total": "CH Total (h)"})
            )
            st.dataframe(resumo, width="stretch", hide_index=True)

    with sub3:
        col_c1, col_c2 = st.columns(2)
        filtro_vinculo = col_c1.multiselect(
            "Vínculo",
            sorted(df_cred["Vínculo"].unique().tolist()),
            default=sorted(df_cred["Vínculo"].unique().tolist()),
        )
        busca_cred = col_c2.text_input("Buscar por docente ou disciplina habilitada", placeholder="Ex.: Termodinâmica, Diego...")
        df_cred_view = df_cred[df_cred["Vínculo"].isin(filtro_vinculo)].copy()
        if busca_cred.strip():
            t_c = norm(busca_cred)
            df_cred_view = df_cred_view[
                df_cred_view["Docente"].apply(lambda x: t_c in norm(x))
                | df_cred_view["Componente Curricular Habilitado"].apply(lambda x: t_c in norm(x))
            ]
        st.dataframe(df_cred_view, width="stretch", hide_index=True)

    with sub4:
        st.subheader("Estruturas Curriculares Vigentes no SIGAA (BICT24, EMEC21, EFIS17 e EFIS23)")
        st.caption("Base oficial extraída dos currículos do Portal do Coordenador SIGAA para alimentação das planilhas de oferta.")
        df_est_all = gerar_tabela_estruturas_sigaa()
        c_s1, c_s2, c_s3 = st.columns([1.2, 1.2, 1.6])
        matrizes_sel = c_s1.multiselect(
            "Matriz Curricular:",
            ["BICT24", "EMEC21", "EFIS17", "EFIS23"],
            default=["BICT24", "EMEC21", "EFIS17", "EFIS23"],
        )
        nat_sel = c_s2.multiselect(
            "Natureza:",
            ["OBRIGATÓRIO", "OPTATIVO"],
            default=["OBRIGATÓRIO", "OPTATIVO"],
        )
        busca_sigaa = c_s3.text_input("Buscar código ou disciplina SIGAA:", placeholder="Ex.: EMEC0018, SFIS0007, SBCT...")

        df_est_view = df_est_all[
            df_est_all["Matriz"].isin(matrizes_sel) & df_est_all["Natureza"].isin(nat_sel)
        ].copy()
        if busca_sigaa.strip():
            ts = norm(busca_sigaa)
            df_est_view = df_est_view[
                df_est_view["Código_SIGAA"].apply(lambda x: ts in norm(x))
                | df_est_view["Componente_Curricular"].apply(lambda x: ts in norm(x))
            ]
        st.dataframe(
            df_est_view,
            width="stretch",
            hide_index=True,
            column_config={
                "Código_SIGAA": "Código SIGAA",
                "Componente_Curricular": "Componente Curricular",
                "CH_SIGAA": st.column_config.NumberColumn("CH Oficial", format="%d h"),
            },
        )
