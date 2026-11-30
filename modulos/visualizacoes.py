"""
modulos/visualizacoes.py
Camada de Gráficos (Plotly) e Grade Visual das Salas — Dashboard PC&T / UFOPA

Responsabilidades:
1. Calcular o encargo efetivo docente (com deduplicação de turmas unificadas).
2. Gerar gráfico interativo Plotly de Carga Horária Docente com faixas de Piso (120h) e Teto (240h).
3. Gerar resumo e gráfico interativo de ocupação de espaços (5 salas PC&T + laboratórios),
   considerando lotação somada em turmas unificadas na mesma sala.
4. Montar e estilizar a grade semanal visual (Segunda a Sexta, Manhã/Tarde/Noite) das salas do PC&T,
   destacando janelas livres, turmas unificadas, excesso de capacidade (IR-10) e choques físicos.
"""

from __future__ import annotations

import html
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from modulos.dados import (
    LAB_ROOMS,
    SALAS_INVENTARIO,
    expandir_horario_sigaa,
    norm,
)

FONT_STACK = "Inter, -apple-system, BlinkMacSystemFont, sans-serif"


def _eh_sem_docente(valor: object) -> bool:
    return norm(str(valor)) in ("", "concurso", "a definir", "nan", "none")


def _eh_sem_sala(valor: object) -> bool:
    return norm(str(valor)) in ("", "a definir", "nan", "none")


def _primeiro_nome_docente(valor: object) -> str:
    partes = str(valor).strip().split()
    return partes[0] if partes else "Sem docente"


def _aplicar_estilo_plotly_base(fig: go.Figure) -> go.Figure:
    """Aplica tipografia, fundo transparente e hover institucional a qualquer figura Plotly."""
    fig.update_layout(
        font=dict(family=FONT_STACK, size=12, color="#0F172A"),
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        hoverlabel=dict(
            bgcolor="#FFFFFF",
            bordercolor="#CBD5E1",
            font=dict(family=FONT_STACK, size=12, color="#0F172A"),
        ),
        bargap=0.26,
    )
    try:
        fig.update_traces(marker_cornerradius=5)
    except Exception:
        pass
    return fig


# ==============================================================================
# 1. DETECÇÃO DE TURMAS UNIFICADAS E CÁLCULO DE ENCARGO DOCENTE
# ==============================================================================
def identificar_turmas_unificadas_secundarias(df_oferta: pd.DataFrame) -> set[int]:
    """
    Identifica índices de turmas secundárias unificadas (mesmo docente + mesma família
    unificável + sobreposição de slots) para evitar dupla contagem no encargo efetivo.
    """
    slot_rows = []
    for idx, row in df_oferta.iterrows():
        doc = str(row["Docente_Alocado"]).strip()
        if _eh_sem_docente(doc):
            continue
        fam = row.get("Família_Unificação", norm(row["Componente_Curricular"]))
        for sl in expandir_horario_sigaa(row["Horário_SIGAA"]):
            slot_rows.append({"idx": idx, "Docente": norm(doc), "Familia": fam, "Slot": sl})

    if not slot_rows:
        return set()

    df_sl = pd.DataFrame(slot_rows)
    secundarias: set[int] = set()
    for (_, _, _), grp in df_sl.groupby(["Docente", "Familia", "Slot"]):
        idxs = sorted(
            grp["idx"].unique().tolist(),
            key=lambda i: (-int(df_oferta.loc[i, "CH_Total"]), i),
        )
        if len(idxs) > 1:
            for sec_idx in idxs[1:]:
                secundarias.add(sec_idx)
    return secundarias


def calcular_encargo_docente(
    df_oferta: pd.DataFrame,
    df_cred: pd.DataFrame,
    piso_ch: int = 120,
    teto_ch: int = 240,
) -> tuple[pd.DataFrame, set[int]]:
    """Calcula a carga horária bruta e efetiva (deduplicada) por docente."""
    unif_secundarias = identificar_turmas_unificadas_secundarias(df_oferta)
    docentes_base = df_cred[["Docente", "Vínculo", "Titulação", "Área"]].drop_duplicates("Docente").copy()

    conhecidos = set(docentes_base["Docente"].astype(str).str.strip())
    extras = []
    for doc_of in df_oferta["Docente_Alocado"].dropna().astype(str).str.strip().unique():
        if not _eh_sem_docente(doc_of) and doc_of not in conhecidos:
            extras.append({
                "Docente": doc_of,
                "Vínculo": "Não cadastrado (Planilha)",
                "Titulação": "—",
                "Área": "—",
            })
    if extras:
        docentes_base = pd.concat([docentes_base, pd.DataFrame(extras)], ignore_index=True)

    doc_col_limpa = df_oferta["Docente_Alocado"].astype(str).str.strip()

    linhas = []
    for _, drow in docentes_base.iterrows():
        doc = str(drow["Docente"]).strip()
        vinc = str(drow["Vínculo"]).strip()
        sub = df_oferta[doc_col_limpa == doc]
        sub_efetiva = sub[~sub.index.isin(unif_secundarias)]

        ch_bruta = int(sub["CH_Total"].sum()) if not sub.empty else 0
        ch_efetiva = int(sub_efetiva["CH_Total"].sum()) if not sub_efetiva.empty else 0
        ch_semanal = round(ch_efetiva / 15.0, 1)
        saldo_teto = teto_ch - ch_efetiva

        if vinc == "Não cadastrado (Planilha)":
            status = "Não cadastrado (Planilha)"
        elif vinc != "PC&T (Permanente)":
            status = "Colaborador Externo"
        elif ch_efetiva == 0:
            status = "Sem Alocação (0h)"
        elif ch_efetiva < piso_ch:
            status = f"Abaixo do Piso (<{piso_ch}h)"
        elif ch_efetiva > teto_ch:
            status = f"Sobrecarga (>{teto_ch}h)"
        elif ch_efetiva == teto_ch:
            status = f"No Limite ({teto_ch}h)"
        else:
            status = f"Regular ({piso_ch}h–{teto_ch}h)"

        discs = (
            "; ".join(
                f"{r['Código_SIGAA']} {r['Componente_Curricular']} [{r['Aba_Origem']}]"
                + (" [UNIF]" if r.name in unif_secundarias else "")
                for _, r in sub.iterrows()
            )
            if not sub.empty
            else "—"
        )

        linhas.append({
            "Docente": doc,
            "Vínculo": vinc,
            "Titulação": drow["Titulação"],
            "Área": drow["Área"],
            "Turmas_Brutas": len(sub),
            "Turmas_Efetivas": len(sub_efetiva),
            "CH_Bruta": ch_bruta,
            "CH_Efetiva": ch_efetiva,
            "CH_Semanal": ch_semanal,
            "Saldo_Teto": saldo_teto,
            "Status_Encargo": status,
            "Disciplinas_Alocadas": discs,
            "_ordem_vinc": 0 if vinc == "PC&T (Permanente)" else (1 if vinc == "Colaborador Externo" else 2),
        })

    df_enc = (
        pd.DataFrame(linhas)
        .sort_values(by=["_ordem_vinc", "CH_Efetiva", "Docente"], ascending=[True, False, True])
        .drop(columns=["_ordem_vinc"])
        .reset_index(drop=True)
    )
    return df_enc, unif_secundarias


# ==============================================================================
# 2. GRÁFICOS INTERATIVOS PLOTLY
# ==============================================================================
def grafico_encargo_docente(
    df_encargo: pd.DataFrame,
    piso_ch: int = 120,
    teto_ch: int = 240,
    apenas_efetivos: bool = True,
) -> go.Figure:
    """Gera gráfico de barras horizontais Plotly com faixas de Piso (120h) e Teto (240h)."""
    df_plot = df_encargo.copy()
    if apenas_efetivos:
        df_plot = df_plot[df_plot["Vínculo"] == "PC&T (Permanente)"]

    if df_plot.empty:
        fig_vazia = go.Figure()
        fig_vazia.update_layout(
            height=280,
            annotations=[
                dict(
                    text="Sem docentes para exibir neste filtro.",
                    showarrow=False,
                    font=dict(family=FONT_STACK, size=14, color="#64748B"),
                )
            ],
        )
        return _aplicar_estilo_plotly_base(fig_vazia)

    df_plot = df_plot.sort_values(by=["CH_Efetiva", "Docente"], ascending=[True, False])

    cor_map = {
        f"Regular ({piso_ch}h–{teto_ch}h)": "#16A34A",
        f"No Limite ({teto_ch}h)": "#D97706",
        f"Abaixo do Piso (<{piso_ch}h)": "#F59E0B",
        f"Sobrecarga (>{teto_ch}h)": "#DC2626",
        "Sem Alocação (0h)": "#991B1B",
        "Colaborador Externo": "#1B365D",
        "Não cadastrado (Planilha)": "#64748B",
    }

    fig = px.bar(
        df_plot,
        x="CH_Efetiva",
        y="Docente",
        color="Status_Encargo",
        orientation="h",
        text="CH_Efetiva",
        color_discrete_map=cor_map,
        custom_data=[
            "Vínculo",
            "CH_Bruta",
            "CH_Semanal",
            "Turmas_Efetivas",
            "Saldo_Teto",
            "Status_Encargo",
        ],
        labels={
            "CH_Efetiva": "Carga Horária Efetiva na Graduação (h/semestre)",
            "Docente": "",
            "Status_Encargo": "",
        },
    )

    fig.update_traces(
        texttemplate=" %{text}h",
        textposition="outside",
        textfont=dict(size=11, color="#334155"),
        cliponaxis=False,
        hovertemplate=(
            "<b>%{y}</b><br>"
            "Vínculo: %{customdata[0]}<br>"
            "CH Efetiva (PIT): <b>%{x}h</b> (%{customdata[2]}h/sem)<br>"
            "CH Bruta: %{customdata[1]}h • Turmas efetivas: %{customdata[3]}<br>"
            "Saldo até o teto: %{customdata[4]}h<br>"
            "Situação: %{customdata[5]}<extra></extra>"
        ),
    )

    # Faixa sombreada da zona regimental ideal (Piso -> Teto)
    fig.add_vrect(
        x0=piso_ch,
        x1=teto_ch,
        fillcolor="rgba(22, 163, 74, 0.06)",
        line_width=0,
        layer="below",
    )
    fig.add_vline(
        x=piso_ch,
        line_dash="dot",
        line_color="#D97706",
        line_width=1.8,
        annotation_text=f"Piso {piso_ch}h",
        annotation_position="top",
        annotation_font=dict(size=11, color="#B45309"),
    )
    fig.add_vline(
        x=teto_ch,
        line_dash="dot",
        line_color="#DC2626",
        line_width=1.8,
        annotation_text=f"Teto {teto_ch}h",
        annotation_position="top",
        annotation_font=dict(size=11, color="#B91C1C"),
    )

    max_ch = int(df_plot["CH_Efetiva"].max()) if not df_plot.empty else teto_ch
    max_x = max(teto_ch + 45, max_ch + 45)
    altura = max(440, len(df_plot) * 32 + 130)

    fig.update_layout(
        height=altura,
        xaxis_range=[0, max_x],
        margin=dict(l=8, r=42, t=72, b=24),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.08,
            xanchor="left",
            x=0,
            title_text="",
            font=dict(size=11, color="#334155"),
        ),
    )
    fig.update_xaxes(
        showgrid=True,
        gridcolor="#E2E8F0",
        zeroline=True,
        zerolinecolor="#CBD5E1",
        title_font=dict(size=12, color="#475569"),
        tickfont=dict(size=11, color="#475569"),
    )
    fig.update_yaxes(
        showgrid=False,
        tickfont=dict(size=12, color="#0F172A"),
    )
    return _aplicar_estilo_plotly_base(fig)


def _agrupar_sessoes_fisicas_na_sala(sub: pd.DataFrame) -> list[dict]:
    """
    Agrupa linhas que representam a mesma aula física unificada dentro da mesma sala
    (mesmo docente válido + mesma família + sobreposição de slots), somando suas vagas.
    """
    if sub.empty:
        return []

    idxs = list(sub.index)
    visitados: set = set()
    grupos = []

    for pos_i, idx in enumerate(idxs):
        if idx in visitados:
            continue
        r_i = sub.loc[idx]
        doc_i = str(r_i["Docente_Alocado"]).strip()
        doc_i_norm = norm(doc_i)
        fam_i = r_i.get("Família_Unificação", norm(r_i["Componente_Curricular"]))
        slots_i = set(expandir_horario_sigaa(r_i["Horário_SIGAA"]))

        membros = [idx]
        visitados.add(idx)

        if not _eh_sem_docente(doc_i) and slots_i:
            for idx_j in idxs[pos_i + 1:]:
                if idx_j in visitados:
                    continue
                r_j = sub.loc[idx_j]
                doc_j_norm = norm(str(r_j["Docente_Alocado"]).strip())
                fam_j = r_j.get("Família_Unificação", norm(r_j["Componente_Curricular"]))
                slots_j = set(expandir_horario_sigaa(r_j["Horário_SIGAA"]))
                if doc_j_norm == doc_i_norm and fam_j == fam_i and (slots_i & slots_j):
                    membros.append(idx_j)
                    visitados.add(idx_j)
                    slots_i |= slots_j

        slots_uniao: set[str] = set()
        vagas_soma = 0
        for m in membros:
            slots_uniao.update(expandir_horario_sigaa(sub.loc[m, "Horário_SIGAA"]))
            vagas_soma += int(sub.loc[m, "Vagas"])

        grupos.append({
            "membros": membros,
            "slots": slots_uniao,
            "vagas": vagas_soma,
        })

    return grupos


def calcular_resumo_ocupacao_espacos(
    df_oferta: pd.DataFrame,
    unif_secundarias: set[int] | None = None,
) -> pd.DataFrame:
    """
    Calcula estatísticas de ocupação semanal, lotação (com soma de turmas unificadas
    na mesma sala) e choques físicos por sala/laboratório.
    """
    linhas = []
    sala_col_limpa = df_oferta["Sala_Alocada"].astype(str).str.strip()

    salas_todas = list(SALAS_INVENTARIO.keys())
    for s in sala_col_limpa.dropna().unique():
        if s not in salas_todas and not _eh_sem_sala(s):
            salas_todas.append(s)

    for sala in salas_todas:
        if _eh_sem_sala(sala):
            continue
        info = SALAS_INVENTARIO.get(
            sala, {"Gestao": "Externa (Outra)", "Tipo": "Sala", "Capacidade": 40, "Gargalo": "Sim"}
        )
        sub = df_oferta[sala_col_limpa == sala]
        grupos_fisicos = _agrupar_sessoes_fisicas_na_sala(sub)

        slot_counts: dict[str, int] = {}
        for g in grupos_fisicos:
            for sl in g["slots"]:
                slot_counts[sl] = slot_counts.get(sl, 0) + 1

        slots_unicos = len(slot_counts)
        slots_diurnos = sum(1 for sl in slot_counts if len(sl) >= 2 and sl[1] in ("M", "T"))
        choques = sum(1 for cnt in slot_counts.values() if cnt > 1)
        max_vagas = max((g["vagas"] for g in grupos_fisicos), default=0)
        cap = int(info["Capacidade"])
        excede = "SIM" if (cap > 0 and max_vagas > cap and sala not in LAB_ROOMS) else "Não"
        taxa_diurna = round((slots_diurnos / 50.0) * 100, 1)

        linhas.append({
            "Espaço / Sala": sala,
            "Gestão": info["Gestao"],
            "Capacidade": cap,
            "Turmas": len(grupos_fisicos),
            "Slots_Ocupados": slots_unicos,
            "Livres_Diurno": max(0, 50 - slots_diurnos),
            "Ocupação_Diurna_%": taxa_diurna,
            "Choques_Slot": choques,
            "Maior_Turma": max_vagas,
            "Excede_Cap?": excede,
        })

    return pd.DataFrame(linhas)


def grafico_ocupacao_salas(df_ocupacao: pd.DataFrame) -> go.Figure:
    """Gera gráfico Plotly de slots semanais ocupados por sala/laboratório."""
    df_p = df_ocupacao[df_ocupacao["Slots_Ocupados"] > 0].sort_values("Slots_Ocupados", ascending=True)
    if df_p.empty:
        df_p = df_ocupacao.head(5)

    cor_gestao = {
        "PC&T (Gestão Direta)": "#1B365D",
        "PC&T (Lab Próprio)": "#0F766E",
        "Externa (CAC / IEG)": "#D97706",
        "Externa (IEG / Computação)": "#DC2626",
        "Externa (IBEF / IEG)": "#E11D48",
        "Externa (ICED - Rondon)": "#6366F1",
        "Externa (Outra)": "#64748B",
    }

    fig = px.bar(
        df_p,
        x="Slots_Ocupados",
        y="Espaço / Sala",
        color="Gestão",
        orientation="h",
        text="Slots_Ocupados",
        color_discrete_map=cor_gestao,
        custom_data=[
            "Gestão",
            "Capacidade",
            "Turmas",
            "Livres_Diurno",
            "Ocupação_Diurna_%",
            "Maior_Turma",
            "Choques_Slot",
            "Excede_Cap?",
        ],
        labels={"Slots_Ocupados": "Slots Semanais Ocupados", "Espaço / Sala": "", "Gestão": ""},
    )

    max_slots = int(df_p["Slots_Ocupados"].max()) if not df_p.empty else 10
    fig.update_traces(
        texttemplate=" %{text} slots",
        textposition="outside",
        textfont=dict(size=11, color="#334155"),
        cliponaxis=False,
        hovertemplate=(
            "<b>%{y}</b><br>"
            "Gestão: %{customdata[0]}<br>"
            "Slots ocupados: <b>%{x}</b> (%{customdata[4]:.1f}% diurno • %{customdata[3]} livres)<br>"
            "Turmas físicas: %{customdata[2]} • Capacidade: %{customdata[1]} lug.<br>"
            "Maior turma: %{customdata[5]}v (Excede cap.: %{customdata[7]})<br>"
            "Choques físicos: %{customdata[6]}<extra></extra>"
        ),
    )

    if max_slots >= 25:
        fig.add_vline(
            x=40,
            line_dash="dot",
            line_color="#155E75",
            line_width=1.6,
            annotation_text="40 slots padrão (M1–M4 / T1–T4)",
            annotation_position="top right",
            annotation_font=dict(size=11, color="#155E75"),
        )

    fig.update_layout(
        height=max(370, len(df_p) * 34 + 105),
        xaxis_range=[0, max(45 if max_slots >= 25 else 12, int(max_slots * 1.24) + 3)],
        margin=dict(l=8, r=52, t=64, b=24),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.06,
            xanchor="left",
            x=0,
            title_text="",
            font=dict(size=11, color="#334155"),
        ),
    )
    fig.update_xaxes(
        showgrid=True,
        gridcolor="#E2E8F0",
        zeroline=True,
        zerolinecolor="#CBD5E1",
        title_font=dict(size=12, color="#475569"),
        tickfont=dict(size=11, color="#475569"),
    )
    fig.update_yaxes(
        showgrid=False,
        tickfont=dict(size=12, color="#0F172A"),
    )
    return _aplicar_estilo_plotly_base(fig)


# ==============================================================================
# 3. GRADE VISUAL SEMANAL DAS 5 SALAS DO PC&T (E DEMAIS ESPAÇOS)
# ==============================================================================
def construir_grade_semanal_sala(
    df_oferta: pd.DataFrame,
    sala_nome: str,
    unif_secundarias: set[int] | None = None,
) -> tuple[pd.DataFrame, int, int]:
    """
    Monta a matriz semanal (Horário x Segunda..Sexta) da sala escolhida,
    consolidando turmas unificadas na mesma célula e acusando excesso de capacidade
    e choques físicos reais.
    Retorna (df_grade, qtd_slots_ocupados, qtd_choques).
    """
    dias = [("2", "Segunda"), ("3", "Terça"), ("4", "Quarta"), ("5", "Quinta"), ("6", "Sexta")]
    horarios = [
        ("M1", "Manhã 1º (07:30)"),
        ("M2", "Manhã 2º (08:20)"),
        ("M3", "Manhã 3º (09:20)"),
        ("M4", "Manhã 4º (10:10)"),
        ("M5", "Manhã 5º (11:00)"),
        ("T1", "Tarde 1º (14:00)"),
        ("T2", "Tarde 2º (14:50)"),
        ("T3", "Tarde 3º (15:50)"),
        ("T4", "Tarde 4º (16:40)"),
        ("T5", "Tarde 5º (17:30)"),
        ("N1", "Noite 1º (18:30)"),
        ("N2", "Noite 2º (19:20)"),
        ("N3", "Noite 3º (20:20)"),
        ("N4", "Noite 4º (21:10)"),
    ]

    sala_alvo = str(sala_nome).strip()
    cap_sala = int(SALAS_INVENTARIO.get(sala_alvo, {}).get("Capacidade", 0))
    eh_lab = sala_alvo in LAB_ROOMS
    sub = df_oferta[df_oferta["Sala_Alocada"].astype(str).str.strip() == sala_alvo]

    slot_grupos: dict[str, dict[tuple, list[pd.Series]]] = {}
    for idx, r in sub.iterrows():
        doc = str(r["Docente_Alocado"]).strip()
        fam = r.get("Família_Unificação", norm(r["Componente_Curricular"]))
        chave_fisica = (norm(doc), fam) if not _eh_sem_docente(doc) else ("__sem_doc__", idx)
        for sl in expandir_horario_sigaa(r["Horário_SIGAA"]):
            slot_grupos.setdefault(sl, {}).setdefault(chave_fisica, []).append(r)

    slot_entries: dict[str, list[str]] = {}
    for sl, grupos_sl in slot_grupos.items():
        rotulos_sl = []
        for rows_grp in grupos_sl.values():
            rows_ord = sorted(rows_grp, key=lambda x: -int(x["CH_Total"]))
            r0 = rows_ord[0]
            primeiro_nome = _primeiro_nome_docente(r0["Docente_Alocado"])
            vagas_tot = sum(int(x["Vagas"]) for x in rows_ord)
            excede = (not eh_lab) and cap_sala > 0 and vagas_tot > cap_sala

            if len(rows_ord) == 1:
                if excede:
                    rotulos_sl.append(
                        f"⚡ [{r0['Aba_Origem']}] {r0['Componente_Curricular']} ({primeiro_nome} • {vagas_tot}v/{cap_sala})"
                    )
                else:
                    rotulos_sl.append(
                        f"[{r0['Aba_Origem']}] {r0['Componente_Curricular']} ({primeiro_nome} • {vagas_tot}v)"
                    )
            else:
                abas = " + ".join(dict.fromkeys(str(x["Aba_Origem"]) for x in rows_ord))
                suf_v = f"{vagas_tot}v/{cap_sala}" if excede else f"{vagas_tot}v"
                rotulos_sl.append(
                    f"🔗 [{abas}] {r0['Componente_Curricular']} ({primeiro_nome} • {suf_v})"
                )
        slot_entries[sl] = rotulos_sl

    tem_noite = any(
        f"{dc}{hc}" in slot_entries
        for dc, _ in dias
        for hc, _ in horarios
        if hc.startswith("N")
    )

    linhas = []
    choques = 0
    for hc, hlbl in horarios:
        if hc.startswith("N") and not tem_noite:
            continue
        linha = {"Horário": hlbl}
        for dc, dlbl in dias:
            itens = slot_entries.get(f"{dc}{hc}", [])
            if not itens:
                linha[dlbl] = "— Livre —"
            elif len(itens) == 1:
                linha[dlbl] = itens[0]
            else:
                choques += 1
                linha[dlbl] = "⚠️ CHOQUE: " + " | ".join(itens)
        linhas.append(linha)

    return pd.DataFrame(linhas), len(slot_entries), choques


def estilizar_grade_sala(df_grade: pd.DataFrame):
    """Aplica cores semânticas às células da grade semanal no Streamlit."""
    def _cor_celula(val):
        texto = str(val)
        if texto == "— Livre —":
            return "background-color: #F8FAFC; color: #94A3B8; font-style: italic;"
        if texto.startswith("⚠️ CHOQUE"):
            return "background-color: #FEF2F2; color: #991B1B; font-weight: 700;"
        if texto.startswith("⚡"):
            return "background-color: #FFFBEB; color: #92400E; font-weight: 600;"
        if texto.startswith("🔗"):
            return "background-color: #EFF6FF; color: #1E40AF; font-weight: 600;"
        return "background-color: #ECFDF5; color: #065F46; font-weight: 600;"

    def _cor_horario(_val):
        return "background-color: #F1F5F9; color: #1E293B; font-weight: 700;"

    colunas_dias = [c for c in df_grade.columns if c != "Horário"]
    styler = df_grade.style
    if hasattr(styler, "map"):
        styler = styler.map(_cor_celula, subset=colunas_dias)
        if "Horário" in df_grade.columns:
            styler = styler.map(_cor_horario, subset=["Horário"])
        return styler
    styler = styler.applymap(_cor_celula, subset=colunas_dias)
    if "Horário" in df_grade.columns:
        styler = styler.applymap(_cor_horario, subset=["Horário"])
    return styler


def renderizar_grade_html_sala(df_grade: pd.DataFrame, sala_nome: str) -> str:
    """
    Gera um calendário semanal HTML responsivo (sem truncamento de texto) com legenda
    semântica e separação visual entre os turnos Manhã, Tarde e Noite.
    """
    colunas_dias = [c for c in df_grade.columns if c != "Horário"]
    cap = int(SALAS_INVENTARIO.get(str(sala_nome).strip(), {}).get("Capacidade", 0))
    cap_txt = f"{cap} lugares" if cap > 0 else "Laboratório"

    cab = "".join(f"<th>{html.escape(c)}</th>" for c in colunas_dias)
    linhas_html = []
    turno_anterior = ""

    for _, row in df_grade.iterrows():
        hor_txt = str(row["Horário"])
        turno_atual = hor_txt.split()[0] if hor_txt else ""
        if turno_atual and turno_atual != turno_anterior:
            linhas_html.append(
                f'<tr class="grade-turno-row"><td colspan="{len(colunas_dias) + 1}">Turno: {html.escape(turno_atual)}</td></tr>'
            )
            turno_anterior = turno_atual

        celulas = [f'<td class="grade-hor-col">{html.escape(hor_txt)}</td>']
        for d in colunas_dias:
            txt = str(row[d])
            esc = html.escape(txt)
            if txt == "— Livre —":
                celulas.append('<td class="grade-cell"><span class="slot-free">Livre</span></td>')
            elif txt.startswith("⚠️ CHOQUE"):
                celulas.append(f'<td class="grade-cell"><div class="slot-chip slot-err">{esc}</div></td>')
            elif txt.startswith("⚡"):
                celulas.append(f'<td class="grade-cell"><div class="slot-chip slot-warn">{esc}</div></td>')
            elif txt.startswith("🔗"):
                celulas.append(f'<td class="grade-cell"><div class="slot-chip slot-unif">{esc}</div></td>')
            else:
                celulas.append(f'<td class="grade-cell"><div class="slot-chip slot-ok">{esc}</div></td>')
        linhas_html.append("<tr>" + "".join(celulas) + "</tr>")

    return f"""
    <div class="grade-card">
        <div class="grade-topbar">
            <div class="grade-room-badge">{html.escape(str(sala_nome))} • {html.escape(cap_txt)}</div>
            <div class="grade-legend">
                <span class="leg-item"><span class="leg-dot dot-ok"></span>Regular</span>
                <span class="leg-item"><span class="leg-dot dot-warn"></span>Acima da capacidade (IR-10)</span>
                <span class="leg-item"><span class="leg-dot dot-unif"></span>Unificada (IR-02)</span>
                <span class="leg-item"><span class="leg-dot dot-err"></span>Choque</span>
                <span class="leg-item"><span class="leg-dot dot-free"></span>Livre</span>
            </div>
        </div>
        <div class="grade-scroll">
            <table class="grade-table">
                <thead>
                    <tr>
                        <th style="width: 145px;">Horário</th>
                        {cab}
                    </tr>
                </thead>
                <tbody>
                    {"".join(linhas_html)}
                </tbody>
            </table>
        </div>
    </div>
    """