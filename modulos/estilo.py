import base64
import html
from pathlib import Path
import streamlit as st


def injetar_css_institucional() -> None:
    """Aplica o design system institucional PC&T / IEG / UFOPA."""
    st.markdown(
        """
        <style>
            @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

            html, body, [class*="css"] {
                font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
            }

            /* Espacamento mais limpo no topo do container principal */
            .block-container {
                padding-top: 1.35rem !important;
                padding-bottom: 2.5rem !important;
                max-width: 1480px;
            }

            /* Sidebar institucional branca com borda suave */
            section[data-testid="stSidebar"] {
                background-color: #FFFFFF;
                border-right: 1px solid #E2E8F0;
            }
            section[data-testid="stSidebar"] > div:first-child {
                padding-top: 1.1rem;
            }
            .sidebar-brand {
                background: linear-gradient(135deg, #1B365D 0%, #0F2544 100%);
                color: #FFFFFF;
                padding: 14px 16px;
                border-radius: 12px;
                margin-bottom: 14px;
                box-shadow: 0 4px 12px rgba(27, 54, 93, 0.16);
            }
            .sidebar-brand-kicker {
                font-size: 0.68rem;
                font-weight: 700;
                letter-spacing: 0.08em;
                text-transform: uppercase;
                color: #93C5FD;
                margin-bottom: 2px;
            }
            .sidebar-brand-title {
                font-size: 1.05rem;
                font-weight: 800;
                line-height: 1.2;
                color: #FFFFFF;
            }
            .sidebar-brand-sub {
                font-size: 0.74rem;
                color: #CBD5E1;
                margin-top: 4px;
            }

            /* Banner Executivo Principal */
            .hero-banner {
                background: linear-gradient(135deg, #1B365D 0%, #102A4C 62%, #155E75 100%);
                color: #FFFFFF;
                padding: 20px 24px;
                border-radius: 14px;
                margin-bottom: 16px;
                box-shadow: 0 6px 20px rgba(15, 23, 42, 0.12);
                display: flex;
                flex-wrap: wrap;
                align-items: center;
                justify-content: space-between;
                gap: 14px;
            }
            .hero-kicker {
                font-size: 0.72rem;
                font-weight: 700;
                letter-spacing: 0.09em;
                text-transform: uppercase;
                color: #93C5FD;
                margin-bottom: 4px;
            }
            .hero-title {
                font-size: 1.48rem;
                font-weight: 800;
                letter-spacing: -0.02em;
                line-height: 1.2;
                color: #FFFFFF;
            }
            .hero-sub {
                font-size: 0.82rem;
                color: #E2E8F0;
                margin-top: 5px;
            }
            .hero-pills {
                display: flex;
                flex-wrap: wrap;
                gap: 8px;
                align-items: center;
            }
            .hero-pill {
                display: inline-flex;
                align-items: center;
                gap: 6px;
                padding: 6px 12px;
                border-radius: 999px;
                font-size: 0.76rem;
                font-weight: 700;
                background: rgba(255, 255, 255, 0.14);
                border: 1px solid rgba(255, 255, 255, 0.24);
                color: #FFFFFF;
                backdrop-filter: blur(4px);
            }
            .hero-pill-ok {
                background: rgba(22, 163, 74, 0.24);
                border-color: rgba(134, 239, 172, 0.55);
                color: #DCFCE7;
            }
            .hero-pill-warn {
                background: rgba(217, 119, 6, 0.28);
                border-color: rgba(253, 224, 71, 0.55);
                color: #FEF3C7;
            }
            .hero-pill-err {
                background: rgba(220, 38, 38, 0.28);
                border-color: rgba(252, 165, 165, 0.60);
                color: #FEE2E2;
            }

            /* KPI Cards elevados */
            .kpi-card {
                background-color: #FFFFFF;
                border: 1px solid #E2E8F0;
                border-left: 4px solid #1B365D;
                padding: 14px 16px;
                border-radius: 12px;
                box-shadow: 0 2px 6px rgba(15, 23, 42, 0.04);
                margin-bottom: 8px;
                min-height: 112px;
                display: flex;
                flex-direction: column;
                justify-content: space-between;
                transition: transform 0.14s ease, box-shadow 0.14s ease;
            }
            .kpi-card:hover {
                transform: translateY(-2px);
                box-shadow: 0 6px 16px rgba(15, 23, 42, 0.08);
            }
            .kpi-green {
                border-left-color: #16A34A;
                background: linear-gradient(180deg, #FFFFFF 0%, #F7FEF9 100%);
            }
            .kpi-amber {
                border-left-color: #D97706;
                background: linear-gradient(180deg, #FFFFFF 0%, #FFFDF5 100%);
            }
            .kpi-red {
                border-left-color: #DC2626;
                background: linear-gradient(180deg, #FFFFFF 0%, #FFF8F8 100%);
            }
            .kpi-head {
                display: flex;
                align-items: center;
                justify-content: space-between;
                gap: 6px;
            }
            .kpi-label {
                font-size: 0.72rem;
                font-weight: 700;
                color: #475569;
                text-transform: uppercase;
                letter-spacing: 0.04em;
            }
            .kpi-dot {
                width: 9px;
                height: 9px;
                border-radius: 50%;
                background-color: #1B365D;
                flex-shrink: 0;
            }
            .kpi-green .kpi-dot { background-color: #16A34A; }
            .kpi-amber .kpi-dot { background-color: #D97706; }
            .kpi-red .kpi-dot   { background-color: #DC2626; }
            .kpi-value {
                font-size: 1.72rem;
                font-weight: 800;
                color: #0F172A;
                margin-top: 4px;
                line-height: 1.1;
                letter-spacing: -0.02em;
            }
            .kpi-sub {
                font-size: 0.75rem;
                color: #64748B;
                margin-top: 6px;
                line-height: 1.3;
            }

            /* Barra de Abas estilo Pills */
            .stTabs [data-baseweb="tab-list"] {
                background-color: #FFFFFF;
                border: 1px solid #E2E8F0;
                padding: 5px;
                border-radius: 12px;
                gap: 3px;
                box-shadow: 0 1px 4px rgba(15, 23, 42, 0.04);
                margin-bottom: 14px;
                flex-wrap: nowrap;
                overflow-x: auto;
                scrollbar-width: thin;
            }
            .stTabs [data-baseweb="tab"] {
                height: 36px;
                border-radius: 8px;
                padding: 0 10px;
                font-size: 0.78rem;
                font-weight: 600;
                white-space: nowrap;
                flex-shrink: 0;
                color: #475569;
                background-color: transparent;
                border: none;
                transition: all 0.15s ease;
            }
            .sidebar-file-badge {
                background: #F8FAFC;
                border: 1px solid #E2E8F0;
                border-radius: 8px;
                padding: 7px 10px;
                margin: 6px 0 10px 0;
            }
            .sidebar-file-label {
                font-size: 0.68rem;
                font-weight: 700;
                text-transform: uppercase;
                letter-spacing: 0.05em;
                color: #64748B;
                margin-bottom: 2px;
            }
            .sidebar-file-name {
                font-size: 0.75rem;
                font-weight: 600;
                color: #1E293B;
                word-break: break-word;
                line-height: 1.3;
            }
            .stTabs [data-baseweb="tab"]:hover {
                background-color: #F1F5F9;
                color: #0F172A;
            }
            .stTabs [aria-selected="true"] {
                background-color: #1B365D !important;
                color: #FFFFFF !important;
                box-shadow: 0 2px 6px rgba(27, 54, 93, 0.24);
            }
            .stTabs [data-baseweb="tab-highlight"],
            .stTabs [data-baseweb="tab-border"] {
                display: none !important;
            }

            /* Expanders e Cards de Salas (compatibilidade total com Aba 5) */
            div[data-testid="stExpander"] {
                background-color: #FFFFFF;
                border: 1px solid #E2E8F0;
                border-radius: 10px;
                overflow: hidden;
            }
            .room-box {
                background-color: #FFFFFF;
                border: 1px solid #E2E8F0;
                border-top: 4px solid #1B365D;
                border-radius: 10px;
                padding: 12px 14px;
                margin-bottom: 10px;
                box-shadow: 0 1px 4px rgba(15, 23, 42, 0.05);
            }
            .room-box-free {
                border-top-color: #0F766E;
                background-color: #F0FDFA;
            }
            .room-box-alert {
                border-top-color: #DC2626;
                background-color: #FEF2F2;
            }
            .room-title {
                font-weight: 800;
                font-size: 0.95rem;
                color: #0F172A;
            }
            .room-meta {
                font-size: 0.78rem;
                color: #475569;
                margin-top: 3px;
            }

            /* Cartao de Login */
            .login-hero {
                background: linear-gradient(135deg, #1B365D 0%, #155E75 100%);
                color: #FFFFFF;
                padding: 20px 22px;
                border-radius: 12px;
                margin-bottom: 14px;
                text-align: center;
            }
            .login-hero-title {
                font-size: 1.25rem;
                font-weight: 800;
                margin-bottom: 4px;
            }
            .login-hero-sub {
                font-size: 0.82rem;
                color: #DBEAFE;
            }

            /* Fase 2: Moldura branca para graficos, tabelas e containers com borda */
            div[data-testid="stPlotlyChart"] {
                background-color: #FFFFFF;
                border: 1px solid #E2E8F0;
                border-radius: 12px;
                padding: 10px 14px 6px 14px;
                box-shadow: 0 2px 6px rgba(15, 23, 42, 0.04);
                margin-bottom: 12px;
            }
            div[data-testid="stVerticalBlockBorderWrapper"] {
                background-color: #FFFFFF;
                border-color: #E2E8F0 !important;
                border-radius: 12px !important;
                box-shadow: 0 2px 6px rgba(15, 23, 42, 0.04);
            }
            div[data-testid="stDataFrame"] {
                border-radius: 10px;
                overflow: hidden;
            }

            /* Grade Semanal HTML (Calendario Academico) */
            .grade-card {
                background: #FFFFFF;
                border: 1px solid #E2E8F0;
                border-radius: 12px;
                padding: 14px 16px;
                box-shadow: 0 2px 8px rgba(15, 23, 42, 0.05);
                margin-bottom: 14px;
            }
            .grade-topbar {
                display: flex;
                flex-wrap: wrap;
                align-items: center;
                justify-content: space-between;
                gap: 10px;
                margin-bottom: 12px;
            }
            .grade-room-badge {
                font-size: 0.88rem;
                font-weight: 800;
                color: #1B365D;
                background: #EFF6FF;
                border: 1px solid #BFDBFE;
                padding: 5px 12px;
                border-radius: 999px;
            }
            .grade-legend {
                display: flex;
                flex-wrap: wrap;
                gap: 12px;
                font-size: 0.76rem;
                color: #475569;
                font-weight: 600;
            }
            .leg-item {
                display: inline-flex;
                align-items: center;
                gap: 5px;
            }
            .leg-dot {
                width: 9px;
                height: 9px;
                border-radius: 3px;
                display: inline-block;
            }
            .dot-ok   { background: #16A34A; }
            .dot-warn { background: #D97706; }
            .dot-unif { background: #2563EB; }
            .dot-err  { background: #DC2626; }
            .dot-free { background: #CBD5E1; }

            .grade-scroll {
                overflow-x: auto;
            }
            .grade-table {
                width: 100%;
                border-collapse: separate;
                border-spacing: 0;
                font-size: 0.78rem;
            }
            .grade-table thead th {
                background: #1B365D;
                color: #FFFFFF;
                font-weight: 700;
                text-align: left;
                padding: 9px 10px;
                border-right: 1px solid rgba(255, 255, 255, 0.14);
            }
            .grade-table thead th:first-child { border-top-left-radius: 8px; }
            .grade-table thead th:last-child  { border-top-right-radius: 8px; border-right: none; }
            .grade-turno-row td {
                background: #F1F5F9;
                color: #334155;
                font-weight: 800;
                font-size: 0.72rem;
                text-transform: uppercase;
                letter-spacing: 0.06em;
                padding: 6px 10px;
                border-top: 1px solid #CBD5E1;
                border-bottom: 1px solid #E2E8F0;
            }
            .grade-hor-col {
                background: #F8FAFC;
                color: #1E293B;
                font-weight: 700;
                padding: 7px 10px;
                border-bottom: 1px solid #E2E8F0;
                border-right: 1px solid #E2E8F0;
                white-space: nowrap;
            }
            .grade-cell {
                padding: 5px 6px;
                border-bottom: 1px solid #E2E8F0;
                border-right: 1px solid #F1F5F9;
                vertical-align: top;
                min-width: 155px;
            }
            .slot-free {
                display: block;
                text-align: center;
                color: #94A3B8;
                font-style: italic;
                padding: 4px 0;
            }
            .slot-chip {
                padding: 6px 8px;
                border-radius: 7px;
                line-height: 1.28;
                font-weight: 600;
                border-left: 3px solid transparent;
            }
            .slot-ok   { background: #ECFDF5; color: #065F46; border-left-color: #16A34A; }
            .slot-warn { background: #FFFBEB; color: #92400E; border-left-color: #D97706; }
            .slot-unif { background: #EFF6FF; color: #1E3A8A; border-left-color: #2563EB; }
            .slot-err  { background: #FEF2F2; color: #991B1B; border-left-color: #DC2626; font-weight: 700; }

            /* Logotipo institucional circular (Banner, Sidebar e Login) */
            .hero-left {
                display: flex;
                align-items: center;
                gap: 16px;
            }
            .hero-logo-wrap {
                width: 68px;
                height: 68px;
                border-radius: 50%;
                background: #FFFFFF;
                border: 2px solid rgba(255, 255, 255, 0.92);
                padding: 3px;
                overflow: hidden;
                display: flex;
                align-items: center;
                justify-content: center;
                flex-shrink: 0;
                box-shadow: 0 4px 14px rgba(0, 0, 0, 0.22);
            }
            .hero-logo-wrap img {
                width: 100%;
                height: 100%;
                object-fit: contain;
                border-radius: 50%;
                display: block;
            }
            .sidebar-brand-row {
                display: flex;
                align-items: center;
                gap: 11px;
            }
            .sidebar-logo-wrap {
                width: 46px;
                height: 46px;
                border-radius: 50%;
                background: #FFFFFF;
                border: 2px solid rgba(255, 255, 255, 0.90);
                padding: 2px;
                overflow: hidden;
                display: flex;
                align-items: center;
                justify-content: center;
                flex-shrink: 0;
                box-shadow: 0 2px 8px rgba(0, 0, 0, 0.20);
            }
            .sidebar-logo-wrap img {
                width: 100%;
                height: 100%;
                object-fit: contain;
                border-radius: 50%;
                display: block;
            }
            .login-logo-wrap {
                width: 78px;
                height: 78px;
                border-radius: 50%;
                background: #FFFFFF;
                border: 2px solid rgba(255, 255, 255, 0.95);
                padding: 4px;
                overflow: hidden;
                margin: 0 auto 10px auto;
                display: flex;
                align-items: center;
                justify-content: center;
                box-shadow: 0 4px 14px rgba(0, 0, 0, 0.18);
            }
            .login-logo-wrap img {
                width: 100%;
                height: 100%;
                object-fit: contain;
                border-radius: 50%;
                display: block;
            }
        </style>
        """,
        unsafe_allow_html=True,
    )



@st.cache_data(show_spinner=False)
def _ler_logo_data_uri(caminho_str: str, mtime: float) -> str:
    ext = Path(caminho_str).suffix.lower()
    mime_map = {
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".webp": "image/webp",
        ".svg": "image/svg+xml",
    }
    mime = mime_map.get(ext, "image/png")
    b64 = base64.b64encode(Path(caminho_str).read_bytes()).decode("ascii")
    return f"data:{mime};base64,{b64}"


def obter_logo_data_uri() -> str:
    """Procura automaticamente o logotipo em assets/ (logo.png, logo.svg, etc.)."""
    pasta = Path(__file__).resolve().parent.parent / "assets"
    if not pasta.exists():
        return ""
    prioritarios = [
        "logo.png", "logo_ieg.png", "logo_pct.png", "logo_ufopa.png",
        "logo.svg", "logo.webp", "logo.jpg", "logo.jpeg",
    ]
    for nome in prioritarios:
        arq = pasta / nome
        if arq.is_file():
            return _ler_logo_data_uri(str(arq), arq.stat().st_mtime)
    for arq in sorted(pasta.iterdir()):
        if arq.is_file() and arq.suffix.lower() in {".png", ".svg", ".webp", ".jpg", ".jpeg"}:
            return _ler_logo_data_uri(str(arq), arq.stat().st_mtime)
    return ""


def render_sidebar_brand() -> None:
    logo_uri = obter_logo_data_uri()
    logo_html = (
        f'<div class="sidebar-logo-wrap"><img src="{logo_uri}" alt="Logo IEG/PC&amp;T"></div>'
        if logo_uri
        else ""
    )
    st.markdown(
        f"""
        <div class="sidebar-brand">
            <div class="sidebar-brand-row">
                {logo_html}
                <div>
                    <div class="sidebar-brand-kicker">IEG • UFOPA</div>
                    <div class="sidebar-brand-title">Coordenação PC&amp;T</div>
                    <div class="sidebar-brand-sub">Oferta, PIT &amp; Otimização CP-SAT</div>
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_login_hero() -> None:
    logo_uri = obter_logo_data_uri()
    logo_html = (
        f'<div class="login-logo-wrap"><img src="{logo_uri}" alt="Logo IEG/PC&amp;T"></div>'
        if logo_uri
        else ""
    )
    st.markdown(
        f"""
        <div class="login-hero">
            {logo_html}
            <div class="login-hero-title">Acesso Restrito — PC&amp;T / UFOPA</div>
            <div class="login-hero-sub">Gestão de Oferta Semestral, Encargo Docente (PIT) e Otimização de Salas</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_hero_header(
    semestre_cod: str,
    piso_ch: int,
    teto_ch: int,
    erros: int,
    avisos: int,
    modo_label: str,
    modo_otimizado: bool = False,
) -> None:
    if erros > 0:
        status_cls = "hero-pill hero-pill-err"
        status_txt = f"Malha Fina: {erros} erro(s) • {avisos} aviso(s)"
    elif avisos > 0:
        status_cls = "hero-pill hero-pill-warn"
        status_txt = f"0 Erros • {avisos} aviso(s) de gestão"
    else:
        status_cls = "hero-pill hero-pill-ok"
        status_txt = "Grade 100% Limpa"

    modo_cls = "hero-pill hero-pill-ok" if modo_otimizado else "hero-pill"
    logo_uri = obter_logo_data_uri()
    logo_html = (
        f'<div class="hero-logo-wrap"><img src="{logo_uri}" alt="Logo IEG/PC&amp;T"></div>'
        if logo_uri
        else ""
    )

    st.markdown(
        f"""
        <div class="hero-banner">
            <div class="hero-left">
                {logo_html}
                <div>
                    <div class="hero-kicker">Instituto de Engenharia e Geociências • UFOPA</div>
                    <div class="hero-title">Dashboard de Oferta e Credenciamento — PC&amp;T</div>
                    <div class="hero-sub">
                        Matrizes SIGAA • Malha Fina IR • Otimizador OR-Tools Determinístico • Auditoria PIT • Faixa {piso_ch}h–{teto_ch}h
                    </div>
                </div>
            </div>
            <div class="hero-pills">
                <span class="hero-pill">Semestre {semestre_cod}</span>
                <span class="{modo_cls}">{modo_label}</span>
                <span class="{status_cls}">{status_txt}</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_kpi(col, titulo: str, valor, subtitulo: str = "", variante: str = "") -> None:
    classe = f"kpi-card {variante}".strip()
    col.markdown(
        f"""
        <div class="{classe}">
            <div class="kpi-head">
                <div class="kpi-label">{titulo}</div>
                <span class="kpi-dot"></span>
            </div>
            <div class="kpi-value">{valor}</div>
            <div class="kpi-sub">{subtitulo}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_sidebar_file_badge(origem: str) -> None:
    limpo = (
        str(origem)
        .replace("Arquivo local: dados/", "")
        .replace("Arquivo local: dados\\", "")
        .replace("Arquivo local: ", "")
    )
    st.markdown(
        f"""
        <div class="sidebar-file-badge">
            <div class="sidebar-file-label">Base ativa</div>
            <div class="sidebar-file-name">{html.escape(limpo)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
