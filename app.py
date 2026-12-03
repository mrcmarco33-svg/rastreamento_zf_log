import os
import re
import html
import base64
import hashlib
from io import BytesIO
from pathlib import Path
from datetime import datetime, date, timezone, timedelta
from zoneinfo import ZoneInfo

import pandas as pd
import streamlit as st
from supabase import create_client

BASE_DIR = Path(__file__).resolve().parent
ASSETS = BASE_DIR / "assets"
LOGO_SIDEBAR = ASSETS / "gree_logo.png"          # logo azul com fundo (barra lateral)
LOGO_BRANCO = ASSETS / "gree_logo_branco.png"    # logo branca transparente (cabeçalho azul)

st.set_page_config(
    page_title="ZF Log · Rastreamento de Expedições",
    page_icon=str(LOGO_SIDEBAR) if LOGO_SIDEBAR.exists() else "🚚",
    layout="wide",
)

# -----------------------------
# Identidade visual (Gree)
# -----------------------------
GREE_BLUE = "#2F5FD9"
GREE_BLUE_DARK = "#1E4FC8"

STATUS_COLORS = {
    "Entregue": "#16A34A",
    "Em trânsito": "#2F5FD9",
    "Preparação": "#7C3AED",
    "Atenção": "#F59E0B",
    "Atrasado": "#DC2626",
    "Aguardando frete": "#64748B",
    "Sem rastreio": "#94A3B8",
}


@st.cache_data(show_spinner=False)
def _img_b64(path_str):
    path = Path(path_str)
    if not path.exists():
        return ""
    return base64.b64encode(path.read_bytes()).decode("ascii")


st.markdown(
    f"""
<style>
:root {{ --gree: {GREE_BLUE}; --gree-dark: {GREE_BLUE_DARK}; }}
[data-testid="stMainBlockContainer"], .block-container {{ padding-top: 4.2rem; max-width: 1400px; }}
/* Barra lateral */
[data-testid="stSidebar"] {{ background: #FFFFFF; border-right: 1px solid #E6EAF2; }}
[data-testid="stSidebarNav"] {{ padding-top: .25rem; }}
[data-testid="stNavSectionHeader"] {{ color: #475569; font-weight: 600; font-size: .85rem; text-transform: none; }}
[data-testid="stSidebarNavLink"] {{ border-radius: 8px; margin: 1px 0; }}
[data-testid="stSidebarNavLink"]:hover {{ background: #EEF2FC; }}
[data-testid="stSidebarNavLink"][aria-current="page"] {{ background: #E3EAFB; }}
[data-testid="stLogo"] {{ height: 2.4rem; max-width: 100%; }}
.zf-usercard {{ border: 1px solid #E6EAF2; border-radius: 12px; padding: .8rem 1rem; background: #FAFBFE; margin-bottom: .5rem; }}
.zf-usercard .nm {{ font-weight: 700; color: #1F2A44; }}
.zf-usercard .rl {{ font-size: .82rem; color: #64748B; }}
/* Cabeçalho */
.zf-header {{ background: linear-gradient(100deg, var(--gree-dark) 0%, var(--gree) 55%, #4C7BEA 100%);
  border-radius: 14px; padding: 1.1rem 1.6rem; display: flex; align-items: center; justify-content: space-between;
  box-shadow: 0 8px 22px rgba(47,95,217,.22); margin-bottom: 1.1rem; gap: 1rem; flex-wrap: wrap; }}
.zf-header .left {{ display: flex; align-items: center; gap: 1.2rem; }}
.zf-header img {{ height: 30px; }}
.zf-header .sep {{ width: 1px; align-self: stretch; background: rgba(255,255,255,.35); }}
.zf-header .ttl {{ color: #fff; font-size: 1.35rem; font-weight: 700; line-height: 1.2; }}
.zf-header .sub {{ color: rgba(255,255,255,.85); font-size: .9rem; }}
.zf-header .pill {{ background: rgba(255,255,255,.18); color: #fff; border-radius: 999px; padding: .35rem .9rem;
  font-size: .85rem; font-weight: 600; white-space: nowrap; }}
/* Cards de indicadores */
.zf-kpis {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 1rem; margin: .2rem 0 1.2rem; }}
.zf-kpi {{ background: #fff; border: 1px solid #E6EAF2; border-left: 4px solid var(--gree); border-radius: 12px;
  padding: .9rem 1.1rem; box-shadow: 0 1px 2px rgba(16,24,40,.04); }}
.zf-kpi .lbl {{ color: #334155; font-size: .9rem; }}
.zf-kpi .val {{ color: #12203F; font-size: 2rem; font-weight: 800; line-height: 1.25; }}
.zf-kpi .hint {{ color: #64748B; font-size: .78rem; }}
/* Kanban */
.kb-head {{ display: flex; justify-content: space-between; align-items: center; font-weight: 700; color: #1F2A44;
  border-top: 4px solid #CBD5E1; background: #F8FAFD; border-radius: 10px; padding: .55rem .8rem; margin-bottom: .6rem; }}
.kb-head .n {{ background: #fff; border-radius: 999px; padding: 0 .55rem; font-size: .85rem; border: 1px solid #E2E8F0; }}
.kb-card {{ background: #fff; border: 1px solid #E6EAF2; border-radius: 10px; padding: .65rem .8rem; margin-bottom: .55rem;
  box-shadow: 0 1px 2px rgba(16,24,40,.04); font-size: .84rem; color: #334155; }}
.kb-card .t {{ font-weight: 700; color: #12203F; font-size: .92rem; }}
.kb-card .m {{ color: #64748B; font-size: .78rem; }}
.kb-card .d {{ float: right; font-weight: 800; color: var(--gree); }}
.kb-card .late {{ color: #DC2626; font-weight: 700; font-size: .78rem; }}
.zf-badge {{ display: inline-block; border-radius: 999px; padding: .1rem .6rem; font-size: .75rem; font-weight: 600; color: #fff; }}
/* Login */
.zf-login-head {{ background: linear-gradient(100deg, var(--gree-dark), var(--gree)); border-radius: 14px 14px 0 0;
  padding: 1.4rem; text-align: center; margin-top: 3rem; }}
.zf-login-head img {{ height: 34px; }}
.zf-login-head .ttl {{ color: #fff; font-weight: 700; font-size: 1.1rem; margin-top: .6rem; }}
.zf-login-head .sub {{ color: rgba(255,255,255,.85); font-size: .85rem; }}
/* Marca d'água */
.marca-dagua {{ position: fixed; bottom: 10px; right: 20px; font-size: 12px; color: rgba(120,120,120,.7);
  z-index: 9999; pointer-events: none; }}
</style>
<div class="marca-dagua">Desenvolvido por: Marco Antonio</div>
""",
    unsafe_allow_html=True,
)


def flash(message, kind="success"):
    """Guarda uma mensagem para exibir após o st.rerun()."""
    st.session_state["_flash"] = (kind, message)


def show_flash():
    item = st.session_state.pop("_flash", None)
    if item:
        kind, message = item
        getattr(st, kind, st.info)(message)


def page_header(title, subtitle=""):
    user = st.session_state.get("auth_user") or {}
    name = user.get("full_name") or user.get("username") or ""
    logo = _img_b64(str(LOGO_BRANCO))
    logo_html = f'<img src="data:image/png;base64,{logo}" alt="Gree">' if logo else "<b style='color:#fff'>GREE</b>"
    pill = f'<div class="pill">👤 {html.escape(name)}</div>' if name else ""
    st.markdown(
        '<div class="zf-header"><div class="left">'
        f'{logo_html}<div class="sep"></div>'
        f'<div><div class="ttl">{html.escape(title)}</div><div class="sub">{html.escape(subtitle)}</div></div>'
        f'</div>{pill}</div>',
        unsafe_allow_html=True,
    )
    show_flash()


def kpi_cards(items):
    """items: lista de (rótulo, valor) ou (rótulo, valor, cor, dica)."""
    parts = []
    for item in items:
        label, value = item[0], item[1]
        color = item[2] if len(item) > 2 and item[2] else GREE_BLUE
        hint = item[3] if len(item) > 3 else ""
        hint_html = f'<div class="hint">{html.escape(str(hint))}</div>' if hint else ""
        parts.append(
            f'<div class="zf-kpi" style="border-left-color:{color}"><div class="lbl">{html.escape(str(label))}</div>'
            f'<div class="val">{html.escape(str(value))}</div>{hint_html}</div>'
        )
    st.markdown('<div class="zf-kpis">' + "".join(parts) + "</div>", unsafe_allow_html=True)


def fmt_date_br(value):
    if value is None or value == "":
        return "—"
    dt = pd.to_datetime(value, errors="coerce")
    if pd.isna(dt):
        return str(value)
    return dt.strftime("%d/%m/%Y")


def login_screen():
    st.markdown("<style>[data-testid='stSidebar'],[data-testid='stSidebarCollapsedControl']{display:none}</style>",
                unsafe_allow_html=True)
    left, center, right = st.columns([1, 1.1, 1])
    with center:
        logo = _img_b64(str(LOGO_BRANCO))
        st.markdown(
            '<div class="zf-login-head">'
            + (f'<img src="data:image/png;base64,{logo}" alt="Gree">' if logo else "")
            + '<div class="ttl">Rastreamento de Expedições · ZF Log</div>'
            '<div class="sub">Acesso restrito</div></div>',
            unsafe_allow_html=True,
        )
        with st.form("login_form", border=True):
            login_value = st.text_input("Usuário ou e-mail")
            password = st.text_input("Senha", type="password")
            submitted = st.form_submit_button("Entrar", type="primary", use_container_width=True)

        if submitted:
            email = lookup_email(login_value)
            if not email:
                st.error("Usuário ou senha inválidos.")
                st.stop()
            try:
                client = anon_client()
                result = client.auth.sign_in_with_password({"email": email, "password": password})
                session = getattr(result, "session", None)
                user = getattr(result, "user", None)
                if not session or not user:
                    raise ValueError("Sessão não criada")

                st.session_state["access_token"] = session.access_token
                st.session_state["refresh_token"] = session.refresh_token

                auth_client = authenticated_client()
                profile = load_profile(str(user.id), auth_client)
                if not profile or not profile.get("is_active", False):
                    clear_session()
                    st.error("Usuário inativo ou sem perfil de acesso.")
                    st.stop()

                st.session_state["auth_user"] = profile
                # Atualiza last_login via service role para não ampliar permissões do usuário sobre o perfil.
                service_client().table("profiles").update({"last_login": utc_now_iso()}).eq("id", str(user.id)).execute()
                audit("LOGIN_SUCCESS", "Login realizado.")
                st.rerun()
            except Exception:
                clear_session()
                st.error("Usuário ou senha inválidos.")
    st.stop()

ROLE_LABELS = {
    "admin": "Administrador",
    "operator": "Operador",
    "viewer": "Consulta",
}

REQUIRED_COLS = {
    "Notas Fiscais",
    "Última ocorrência",
    "Data última ocorrência",
}

# -----------------------------
# Configuração Supabase
# -----------------------------
def _secret(name, default=None):
    try:
        if name in st.secrets:
            return st.secrets[name]
    except Exception:
        pass
    return os.getenv(name, default)

SUPABASE_URL = _secret("SUPABASE_URL")
SUPABASE_PUBLISHABLE_KEY = _secret("SUPABASE_PUBLISHABLE_KEY") or _secret("SUPABASE_ANON_KEY")
SUPABASE_SECRET_KEY = _secret("SUPABASE_SECRET_KEY") or _secret("SUPABASE_SERVICE_ROLE_KEY")


def ensure_config():
    missing = []
    if not SUPABASE_URL:
        missing.append("SUPABASE_URL")
    if not SUPABASE_PUBLISHABLE_KEY:
        missing.append("SUPABASE_PUBLISHABLE_KEY")
    if not SUPABASE_SECRET_KEY:
        missing.append("SUPABASE_SECRET_KEY")
    if missing:
        st.error(
            "Configuração do Supabase incompleta. Defina: " + ", ".join(missing)
        )
        st.code(
            '[supabase]\n# opcional: use seção se adaptar o código\n\n'
            'SUPABASE_URL = "https://SEU-PROJETO.supabase.co"\n'
            'SUPABASE_PUBLISHABLE_KEY = "sb_publishable_..."\n'
            'SUPABASE_SECRET_KEY = "sb_secret_..."',
            language="toml",
        )
        st.stop()


ensure_config()

# Fuso horário em que a transportadora informa as datas/horas das ocorrências.
APP_TIMEZONE = _secret("APP_TIMEZONE", "America/Manaus")
try:
    APP_TZ = ZoneInfo(APP_TIMEZONE)
except Exception:
    APP_TZ = ZoneInfo("America/Manaus")


def anon_client():
    return create_client(SUPABASE_URL, SUPABASE_PUBLISHABLE_KEY)


@st.cache_resource
def service_client():
    # A service role fica apenas no servidor/Secrets e nunca é enviada ao navegador.
    return create_client(SUPABASE_URL, SUPABASE_SECRET_KEY)


def authenticated_client():
    access = st.session_state.get("access_token")
    refresh = st.session_state.get("refresh_token")
    if not access or not refresh:
        return None
    client = anon_client()
    try:
        response = client.auth.set_session(access, refresh)
        session = getattr(response, "session", None)
        if session:
            st.session_state["access_token"] = session.access_token
            st.session_state["refresh_token"] = session.refresh_token
        return client
    except Exception:
        clear_session()
        return None


def clear_session():
    for key in ["access_token", "refresh_token", "auth_user"]:
        st.session_state.pop(key, None)


# -----------------------------
# Helpers Supabase / paginação
# -----------------------------
def fetch_all(client, table, columns="*", order=None, desc=False, filters=None, page_size=1000):
    rows = []
    start = 0
    while True:
        q = client.table(table).select(columns)
        if filters:
            for kind, col, value in filters:
                if kind == "eq":
                    q = q.eq(col, value)
                elif kind == "is":
                    q = q.is_(col, value)
                elif kind == "in":
                    q = q.in_(col, value)
        if order:
            q = q.order(order, desc=desc)
        response = q.range(start, start + page_size - 1).execute()
        batch = response.data or []
        rows.extend(batch)
        if len(batch) < page_size:
            break
        start += page_size
    return rows


def chunks(items, size=200):
    for i in range(0, len(items), size):
        yield items[i:i + size]


def utc_now_iso():
    return datetime.now(timezone.utc).isoformat()


# Tabelas operacionais lidas por todos os perfis ativos (mesmo resultado sob RLS).
# Ficam em cache por 2 minutos e o cache é limpo após qualquer gravação.
CACHEABLE_TABLES = {"orders", "invoices", "tracking_current", "imports", "ignored_invoices"}


@st.cache_data(ttl=120, show_spinner=False)
def _cached_rows(table, columns, order, desc):
    return fetch_all(DB, table, columns, order=order, desc=desc)


def get_rows(table, columns="*", order=None, desc=False):
    if table in CACHEABLE_TABLES:
        return _cached_rows(table, columns, order, desc)
    return fetch_all(DB, table, columns, order=order, desc=desc)


def invalidate_cache():
    _cached_rows.clear()


def ts_value(value):
    """Converte texto ISO em Timestamp UTC para comparações seguras."""
    if not value:
        return None
    ts = pd.to_datetime(value, errors="coerce", utc=True)
    return None if pd.isna(ts) else ts


# -----------------------------
# Autenticação / perfis
# -----------------------------
def lookup_email(login_value):
    login_value = login_value.strip()
    if "@" in login_value:
        return login_value.lower()
    # Busca de username é feita com service role no servidor.
    response = (
        service_client()
        .table("profiles")
        .select("email")
        .eq("username", login_value)
        .limit(1)
        .execute()
    )
    if not response.data:
        return None
    return response.data[0].get("email")


PROFILE_COLS = "id,username,email,full_name,role,is_active,created_at,last_login"


PERMISSIONS = {
    "can_edit_links": "Editar vínculos",
    "can_edit_freight": "Alterar data de frete",
    "can_delete_records": "Excluir registros",
    "can_edit_start_date": "Alterar início da expedição",
}


def select_profiles(client, user_id=None, order=None):
    """Lê perfis com as colunas de permissão existentes no banco (tolerante a migrações pendentes).
    Devolve (linhas, lista de colunas de permissão disponíveis)."""
    names = list(PERMISSIONS)
    # Tenta da lista completa para a menor (colunas criadas pelas migrações V5, V6 e V7).
    for extra in (names, names[:3], names[:1], []):
        cols = PROFILE_COLS + "".join("," + c for c in extra)
        try:
            if user_id is not None:
                res = client.table("profiles").select(cols).eq("id", user_id).limit(1).execute()
                return res.data or [], extra
            return fetch_all(client, "profiles", cols, order=order), extra
        except Exception:
            continue
    return [], []


def load_profile(user_id, client=None):
    client = client or authenticated_client()
    if client is None:
        return None
    rows, _ = select_profiles(client, user_id=user_id)
    return rows[0] if rows else None


def audit(action, details="", username=None):
    client = authenticated_client()
    user = st.session_state.get("auth_user", {})
    if client is None:
        return
    payload = {
        "user_id": user.get("id"),
        "username": username or user.get("username") or user.get("email"),
        "action": action,
        "details": details,
    }
    try:
        client.table("audit_log").insert(payload).execute()
    except Exception:
        # Auditoria não deve derrubar o fluxo operacional principal.
        pass




def ensure_logged_in():
    if not st.session_state.get("access_token"):
        login_screen()

    client = authenticated_client()
    if client is None:
        login_screen()

    try:
        auth_user = client.auth.get_user()
        user = getattr(auth_user, "user", None)
        if not user:
            raise ValueError("Usuário inválido")
        profile = load_profile(str(user.id), client)
        if not profile or not profile.get("is_active", False):
            clear_session()
            login_screen()
        st.session_state["auth_user"] = profile
        return client
    except Exception:
        clear_session()
        login_screen()


def require_role(*roles):
    user = st.session_state.get("auth_user") or {}
    if user.get("role") not in roles:
        st.error("Seu usuário não possui permissão para acessar esta função.")
        st.stop()


def user_can(permission, user=None):
    """Administrador pode tudo; os demais dependem da permissão marcada em Administração."""
    user = user or st.session_state.get("auth_user") or {}
    return user.get("role") == "admin" or bool(user.get(permission))


def can_edit_links(user=None):
    return user_can("can_edit_links", user)


DB = ensure_logged_in()
CURRENT_USER = st.session_state["auth_user"]


# -----------------------------
# Utilitários CSV
# -----------------------------
def clean_scalar(v):
    if v is None:
        return ""
    try:
        if pd.isna(v):
            return ""
    except Exception:
        pass
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    s = str(v).strip()
    # Planilhas exportadas para Excel trazem textos como ="37095" — remove o invólucro.
    m = re.fullmatch(r'=\s*"(.*)"', s)
    if m:
        s = m.group(1).strip()
    elif s.startswith("="):
        s = s.lstrip("=").strip().strip('"').strip()
    return s


def split_nfs(value):
    s = clean_scalar(value)
    if not s:
        return []
    parts = re.split(r"[,;/\n]+", s)
    result = []
    for p in parts:
        p = p.strip().lstrip("=").strip().strip('"').strip("'").strip()
        if not p:
            continue
        if re.fullmatch(r"\d+\.0", p):
            p = p[:-2]
        result.append(p)
    return result


def parse_br_datetime(value):
    s = clean_scalar(value)
    if not s:
        return None
    dt = pd.to_datetime(s, dayfirst=True, errors="coerce")
    if pd.isna(dt):
        return None
    return dt.to_pydatetime()


def iso_or_none(dt):
    if not dt:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=APP_TZ)
    return dt.astimezone(timezone.utc).isoformat()


def read_tracking_csv(uploaded):
    raw = uploaded.getvalue()
    attempts = [
        ("utf-8-sig", ";"),
        ("utf-8", ";"),
        ("latin1", ";"),
        ("cp1252", ";"),
        ("utf-8-sig", ","),
        ("latin1", ","),
    ]
    for enc, sep in attempts:
        try:
            frame = pd.read_csv(BytesIO(raw), encoding=enc, sep=sep)
            if len(frame.columns) > 1 and "Notas Fiscais" in frame.columns:
                return frame, enc, sep
        except Exception:
            pass
    raise ValueError("Não foi possível reconhecer o CSV da transportadora.")


def value_from(row, col):
    return clean_scalar(row[col]) if col in row.index else ""


def make_hash(nf, row):
    fields = [
        nf,
        value_from(row, "Data Frete"),
        value_from(row, "Tipo Frete"),
        value_from(row, "N° Minuta"),
        value_from(row, "N° CT-e"),
        value_from(row, "Série"),
        value_from(row, "Emissão CT-e"),
        value_from(row, "Prazo Entrega"),
        value_from(row, "Última ocorrência"),
        value_from(row, "Data última ocorrência"),
    ]
    return hashlib.sha256("||".join(fields).encode("utf-8")).hexdigest()


def tracking_payload(nf, row, filename):
    occ_dt = parse_br_datetime(value_from(row, "Data última ocorrência"))
    return {
        "nf_number": nf,
        "data_frete": value_from(row, "Data Frete") or None,
        "tipo_frete": value_from(row, "Tipo Frete") or None,
        "minuta": value_from(row, "N° Minuta") or None,
        "cte": value_from(row, "N° CT-e") or None,
        "serie": value_from(row, "Série") or None,
        "emissao_cte": value_from(row, "Emissão CT-e") or None,
        "destinatario": value_from(row, "Destinatário") or None,
        "cidade_destinatario": value_from(row, "Cidade Destinatário") or None,
        "uf_destinatario": value_from(row, "UF Destinatário") or None,
        "volumes": value_from(row, "Volumes") or None,
        "peso_real": value_from(row, "Peso real") or None,
        "valor_nf": value_from(row, "Valor NF") or None,
        "total_frete": value_from(row, "Total Frete") or None,
        "prazo_entrega": value_from(row, "Prazo Entrega") or None,
        "ultima_ocorrencia": value_from(row, "Última ocorrência") or None,
        "data_ultima_ocorrencia": value_from(row, "Data última ocorrência") or None,
        "occurrence_ts": iso_or_none(occ_dt),
        "source_filename": filename,
        "updated_at": utc_now_iso(),
    }


def is_newer_or_equal(new_ts, old_ts):
    """Regra de atualização do rastreio atual: a ocorrência nova precisa ser igual ou mais recente."""
    new_v, old_v = ts_value(new_ts), ts_value(old_ts)
    if new_v is not None:
        return old_v is None or new_v >= old_v
    return old_v is None


def build_import_data(frame, filename, now=None):
    """Lê o CSV e devolve NFs, histórico (por hash) e a ocorrência mais recente de cada NF no arquivo."""
    missing = REQUIRED_COLS - set(frame.columns)
    if missing:
        raise ValueError("Colunas obrigatórias ausentes: " + ", ".join(sorted(missing)))
    now = now or utc_now_iso()
    try:
        ignored = {r["nf_number"] for r in get_rows("ignored_invoices", "nf_number")}
    except Exception:
        ignored = set()  # banco sem a migração V6
    skipped = set()
    nf_mentions = 0
    invoice_numbers = []
    history_by_hash = {}
    newest_from_file = {}

    for _, row in frame.iterrows():
        for nf in split_nfs(row.get("Notas Fiscais", "")):
            if nf in ignored:
                skipped.add(nf)
                continue
            nf_mentions += 1
            invoice_numbers.append(nf)
            p = tracking_payload(nf, row, filename)
            h = make_hash(nf, row)
            history_payload = dict(p)
            history_payload.pop("updated_at", None)
            history_by_hash[h] = {**history_payload, "row_hash": h, "imported_at": now}

            existing = newest_from_file.get(nf)
            if existing is None or is_newer_or_equal(p.get("occurrence_ts"), existing.get("occurrence_ts")):
                newest_from_file[nf] = p

    return {
        "now": now,
        "nf_mentions": nf_mentions,
        "unique_nfs": sorted(set(invoice_numbers)),
        "history_by_hash": history_by_hash,
        "newest_from_file": newest_from_file,
        "skipped": sorted(skipped),
    }


def preview_import(frame, filename):
    """Compara o arquivo com o que já está no banco, sem gravar nada."""
    data = build_import_data(frame, filename)
    invoices = {r["nf_number"]: r.get("order_id") for r in get_rows("invoices", "nf_number,order_id")}
    orders = {o["id"]: o["order_number"] for o in get_rows("orders", "id,order_number")}
    current = {
        r["nf_number"]: r
        for r in get_rows("tracking_current", "nf_number,ultima_ocorrencia,occurrence_ts")
    }
    new_nfs = [nf for nf in data["unique_nfs"] if nf not in invoices]
    changes = []
    for nf, p in data["newest_from_file"].items():
        old = current.get(nf)
        if old is None:
            continue
        old_occ = old.get("ultima_ocorrencia") or ""
        new_occ = p.get("ultima_ocorrencia") or ""
        if new_occ != old_occ and is_newer_or_equal(p.get("occurrence_ts"), old.get("occurrence_ts")):
            changes.append({
                "NF": nf,
                "Pedido": orders.get(invoices.get(nf), ""),
                "Status anterior": classify_status(old_occ),
                "Status novo": classify_status(new_occ),
                "Ocorrência anterior": old_occ,
                "Ocorrência nova": new_occ,
            })
    changes_df = pd.DataFrame(changes, columns=["NF", "Pedido", "Status anterior", "Status novo", "Ocorrência anterior", "Ocorrência nova"])
    delivered = int(((changes_df["Status novo"] == "Entregue") & (changes_df["Status anterior"] != "Entregue")).sum()) if not changes_df.empty else 0
    attention = int(((changes_df["Status novo"] == "Atenção") & (changes_df["Status anterior"] != "Atenção")).sum()) if not changes_df.empty else 0
    same_name = [r for r in get_rows("imports", "filename,imported_at", order="id", desc=True) if r.get("filename") == filename]
    return {
        "nfs": len(data["unique_nfs"]),
        "new_nfs": new_nfs,
        "changes": changes_df,
        "delivered": delivered,
        "attention": attention,
        "same_name": same_name,
        "skipped": data["skipped"],
    }


def import_csv(frame, filename):
    data = build_import_data(frame, filename)
    now = data["now"]
    rows_read = len(frame)
    nf_mentions = data["nf_mentions"]
    unique_nfs = data["unique_nfs"]
    history_by_hash = data["history_by_hash"]
    newest_from_file = data["newest_from_file"]

    # Descobre NFs já existentes para contabilizar novas inclusões.
    existing_nfs = set()
    for part in chunks(unique_nfs, 200):
        if not part:
            continue
        res = DB.table("invoices").select("nf_number").in_("nf_number", part).execute()
        existing_nfs.update(r["nf_number"] for r in (res.data or []))

    invoice_payloads = [{"nf_number": nf, "first_seen_at": now} for nf in unique_nfs]
    for part in chunks(invoice_payloads, 200):
        if part:
            DB.table("invoices").upsert(part, on_conflict="nf_number", ignore_duplicates=True).execute()

    # Histórico: primary key row_hash evita duplicação mesmo reimportando o arquivo.
    history_rows = list(history_by_hash.values())
    existing_hashes = set()
    hashes = list(history_by_hash.keys())
    for part in chunks(hashes, 150):
        if not part:
            continue
        res = DB.table("tracking_history").select("row_hash").in_("row_hash", part).execute()
        existing_hashes.update(r["row_hash"] for r in (res.data or []))

    for part in chunks(history_rows, 150):
        if part:
            DB.table("tracking_history").upsert(part, on_conflict="row_hash", ignore_duplicates=True).execute()

    # Atualiza somente se a nova ocorrência for mais recente.
    current_existing = {}
    for part in chunks(unique_nfs, 200):
        if not part:
            continue
        res = DB.table("tracking_current").select("nf_number,occurrence_ts").in_("nf_number", part).execute()
        for r in res.data or []:
            current_existing[r["nf_number"]] = r.get("occurrence_ts")

    current_updates = [
        p for nf, p in newest_from_file.items()
        if nf not in current_existing or is_newer_or_equal(p.get("occurrence_ts"), current_existing.get(nf))
    ]
    for part in chunks(current_updates, 150):
        if part:
            DB.table("tracking_current").upsert(part, on_conflict="nf_number").execute()

    new_history = len(set(hashes) - existing_hashes)
    new_invoices = len(set(unique_nfs) - existing_nfs)

    DB.table("imports").insert({
        "filename": filename,
        "imported_at": now,
        "rows_read": rows_read,
        "nf_mentions": nf_mentions,
        "new_history_records": new_history,
        "imported_by": CURRENT_USER.get("id"),
    }).execute()
    invalidate_cache()

    return {
        "linhas": rows_read,
        "nfs_lidas": nf_mentions,
        "novas_nfs": new_invoices,
        "novos_registros_historico": new_history,
        "rastreamentos_atualizados": len(current_updates),
    }


# -----------------------------
# Dados / relatórios
# -----------------------------
def classify_status(occ):
    if occ is None:
        return "Sem rastreio"
    try:
        if pd.isna(occ):
            return "Sem rastreio"
    except Exception:
        pass
    s = str(occ).strip().lower()
    if not s:
        return "Sem rastreio"
    if (
        s.startswith("001")
        or s.startswith("138")
        or "entrega realizada" in s
        or "comprovante digitalizado" in s
    ):
        return "Entregue"
    if any(x in s for x in [
        "devolu", "retida", "fiscalização", "analise fiscal", "análise fiscal",
        "mudou de endereço", "sinistro", "avaria"
    ]):
        return "Atenção"
    if "documento fiscal emitido" in s:
        return "Preparação"
    return "Em trânsito"


def df_from(rows, columns=None):
    if rows:
        return pd.DataFrame(rows)
    return pd.DataFrame(columns=columns or [])


def load_orders():
    orders = get_rows("orders", "id,order_number,expedition_start,created_at", order="id", desc=True)
    invoices = get_rows("invoices", "nf_number,order_id")
    count_map = {}
    for inv in invoices:
        oid = inv.get("order_id")
        if oid is not None:
            count_map[oid] = count_map.get(oid, 0) + 1
    for order in orders:
        order["qtd_nfs"] = count_map.get(order["id"], 0)
    return df_from(orders, ["id", "order_number", "expedition_start", "created_at", "qtd_nfs"])


def load_unlinked_invoices():
    invoices = get_rows("invoices", "nf_number,order_id")
    unlinked = [i for i in invoices if i.get("order_id") is None]
    if not unlinked:
        return pd.DataFrame(columns=["nf_number", "destinatario", "cidade_destinatario", "uf_destinatario", "ultima_ocorrencia", "data_ultima_ocorrencia", "cte", "minuta"])

    nf_set = {i["nf_number"] for i in unlinked}
    tracking = get_rows("tracking_current", "nf_number,destinatario,cidade_destinatario,uf_destinatario,ultima_ocorrencia,data_ultima_ocorrencia,cte,minuta,occurrence_ts")
    track_map = {t["nf_number"]: t for t in tracking if t.get("nf_number") in nf_set}
    rows = []
    for inv in unlinked:
        t = track_map.get(inv["nf_number"], {})
        rows.append({"nf_number": inv["nf_number"], **{k: t.get(k) for k in ["destinatario", "cidade_destinatario", "uf_destinatario", "ultima_ocorrencia", "data_ultima_ocorrencia", "cte", "minuta", "occurrence_ts"]}})
    return pd.DataFrame(rows).sort_values(by=["occurrence_ts", "nf_number"], ascending=[False, True], na_position="last")


def today_local():
    return datetime.now(APP_TZ).date()


def br_dates(date_col, text_col):
    """Usa a coluna de data do banco quando existir; senão interpreta o texto dd/mm/aaaa."""
    from_text = pd.to_datetime(text_col, dayfirst=True, errors="coerce")
    if date_col is None:
        return from_text
    from_db = pd.to_datetime(date_col, errors="coerce")
    return from_db.fillna(from_text)


def load_dashboard():
    orders = get_rows("orders", "id,order_number,expedition_start", order="id", desc=True)
    invoices = get_rows("invoices", "nf_number,order_id")
    track_cols = "nf_number,data_frete,tipo_frete,cte,minuta,destinatario,cidade_destinatario,uf_destinatario,prazo_entrega,ultima_ocorrencia,data_ultima_ocorrencia,occurrence_ts"
    tracking = []
    # Colunas extras dependem das migrações V5/V6; sem elas, as datas são lidas do texto.
    for extra in (",data_frete_dt,prazo_entrega_dt,data_frete_manual", ",data_frete_dt,prazo_entrega_dt", ""):
        try:
            tracking = get_rows("tracking_current", track_cols + extra)
            break
        except Exception:
            continue

    inv_by_order = {}
    for inv in invoices:
        inv_by_order.setdefault(inv.get("order_id"), []).append(inv)
    track_map = {t["nf_number"]: t for t in tracking}

    rows = []
    for o in orders:
        linked = inv_by_order.get(o["id"], [])
        if not linked:
            linked = [{"nf_number": None}]
        for inv in linked:
            nf = inv.get("nf_number")
            t = track_map.get(nf, {}) if nf else {}
            rows.append({
                "order_id": o["id"],
                "pedido": o["order_number"],
                "inicio_expedicao": o["expedition_start"],
                "nota_fiscal": nf,
                "data_frete": t.get("data_frete"),
                "tipo_frete": t.get("tipo_frete"),
                "cte": t.get("cte"),
                "minuta": t.get("minuta"),
                "destinatario": t.get("destinatario"),
                "cidade_destinatario": t.get("cidade_destinatario"),
                "uf_destinatario": t.get("uf_destinatario"),
                "prazo_entrega": t.get("prazo_entrega"),
                "ultima_ocorrencia": t.get("ultima_ocorrencia"),
                "data_ultima_ocorrencia": t.get("data_ultima_ocorrencia"),
                "occurrence_ts": t.get("occurrence_ts"),
                "data_frete_dt": t.get("data_frete_dt"),
                "prazo_entrega_dt": t.get("prazo_entrega_dt"),
                "data_frete_manual": t.get("data_frete_manual"),
            })

    df = pd.DataFrame(rows)
    if df.empty:
        return df

    df["status"] = df["ultima_ocorrencia"].apply(classify_status)
    start = pd.to_datetime(df["inicio_expedicao"], errors="coerce")
    manual = pd.to_datetime(df["data_frete_manual"], errors="coerce")
    df["frete_ajustado"] = manual.notna()
    data_frete = manual.fillna(br_dates(df["data_frete_dt"], df["data_frete"]))
    if df["frete_ajustado"].any():
        df.loc[df["frete_ajustado"], "data_frete"] = manual[df["frete_ajustado"]].dt.strftime("%d/%m/%Y")
    today = pd.Timestamp(today_local())
    end_date = data_frete.fillna(today)
    df["dias_em_expedicao"] = (end_date.dt.normalize() - start.dt.normalize()).dt.days
    df["dias_em_expedicao"] = df["dias_em_expedicao"].clip(lower=0)
    df["contagem_dias_status"] = data_frete.apply(
        lambda x: "Finalizada na Data Frete" if pd.notna(x) else "Contando até hoje"
    )

    prazo = br_dates(df["prazo_entrega_dt"], df["prazo_entrega"])
    df["data_frete_data"] = data_frete.dt.date
    occ = pd.to_datetime(df["occurrence_ts"], errors="coerce", utc=True)
    df["data_ocorrencia_local"] = occ.dt.tz_convert(APP_TZ).dt.date
    df["prazo_atrasado"] = (
        prazo.notna()
        & (prazo.dt.normalize() < today)
        & (df["status"] != "Entregue")
    )
    return df


def load_history(nf):
    response = (
        DB.table("tracking_history")
        .select("data_ultima_ocorrencia,ultima_ocorrencia,cte,minuta,prazo_entrega,source_filename,occurrence_ts,imported_at")
        .eq("nf_number", nf)
        .order("occurrence_ts", desc=True, nullsfirst=False)
        .limit(1000)
        .execute()
    )
    hist = df_from(response.data or [])
    if hist.empty:
        return hist
    return hist.rename(columns={
        "data_ultima_ocorrencia": "Data ocorrência",
        "ultima_ocorrencia": "Ocorrência",
        "cte": "CT-e",
        "minuta": "Minuta",
        "prazo_entrega": "Prazo entrega",
        "source_filename": "Arquivo importado",
        "imported_at": "Importado em",
    }).drop(columns=["occurrence_ts"], errors="ignore")


def load_linked():
    orders = get_rows("orders", "id,order_number")
    invoices = get_rows("invoices", "nf_number,order_id")
    tracking = get_rows("tracking_current", "nf_number,destinatario,ultima_ocorrencia")
    order_map = {o["id"]: o["order_number"] for o in orders}
    track_map = {t["nf_number"]: t for t in tracking}
    rows = []
    for inv in invoices:
        if inv.get("order_id") is None:
            continue
        t = track_map.get(inv["nf_number"], {})
        rows.append({
            "nf_number": inv["nf_number"],
            "order_id": inv["order_id"],
            "order_number": order_map.get(inv["order_id"], ""),
            "destinatario": t.get("destinatario"),
            "ultima_ocorrencia": t.get("ultima_ocorrencia"),
        })
    return pd.DataFrame(rows)


def load_link_table():
    """Todas as NFs com o pedido atual (se houver) e o último rastreio."""
    orders = get_rows("orders", "id,order_number")
    invoices = get_rows("invoices", "nf_number,order_id")
    tracking = get_rows("tracking_current", "nf_number,destinatario,cidade_destinatario,uf_destinatario,ultima_ocorrencia,data_ultima_ocorrencia")
    order_map = {o["id"]: str(o["order_number"]) for o in orders}
    track_map = {t["nf_number"]: t for t in tracking}
    rows = []
    for inv in invoices:
        t = track_map.get(inv["nf_number"], {})
        local = " / ".join(x for x in [t.get("cidade_destinatario") or "", t.get("uf_destinatario") or ""] if x)
        rows.append({
            "nf_number": str(inv["nf_number"]),
            "order_id": inv.get("order_id"),
            "order_number": order_map.get(inv.get("order_id"), ""),
            "destinatario": t.get("destinatario") or "",
            "local": local,
            "ultima_ocorrencia": t.get("ultima_ocorrencia") or "",
            "data_ultima_ocorrencia": t.get("data_ultima_ocorrencia") or "",
        })
    return pd.DataFrame(rows, columns=["nf_number", "order_id", "order_number", "destinatario", "local", "ultima_ocorrencia", "data_ultima_ocorrencia"])


def set_invoices_order(nfs, order_id):
    """Vincula (order_id) ou desvincula (None) um lote de NFs."""
    nfs = [str(n) for n in nfs]
    for part in chunks(nfs, 200):
        if part:
            DB.table("invoices").update({"order_id": order_id}).in_("nf_number", part).execute()
    invalidate_cache()


SEM_PEDIDO = "— sem pedido —"


# -----------------------------
# Páginas
# -----------------------------
def page_painel():
    page_header("Painel", "Pedidos, notas fiscais e indicadores de rastreio")
    df = load_dashboard()
    orders = load_orders()
    invoices_all = get_rows("invoices", "nf_number,order_id")
    total_orders = len(orders)
    total_nfs = len(invoices_all)
    linked_nfs = sum(1 for i in invoices_all if i.get("order_id") is not None)
    unlinked_nfs = total_nfs - linked_nfs
    late = int(df["prazo_atrasado"].sum()) if not df.empty else 0

    kpi_cards([
        ("Pedidos cadastrados", total_orders),
        ("NFs conhecidas", total_nfs),
        ("NFs vinculadas", linked_nfs, STATUS_COLORS["Entregue"]),
        ("NFs aguardando vínculo", unlinked_nfs, STATUS_COLORS["Atenção"]),
        ("Prazo de entrega vencido", late, STATUS_COLORS["Atrasado"]),
    ])

    if df.empty:
        st.info("Nenhum pedido cadastrado.")
        return

    # Alertas: pedidos sem Data Frete há muitos dias
    alert_days = st.session_state.get("alert_days", 5)
    waiting = df[df["data_frete_data"].isna()].copy()
    waiting = (
        waiting.groupby(["pedido", "inicio_expedicao"], as_index=False)
        .agg(dias=("dias_em_expedicao", "max"), nfs=("nota_fiscal", lambda x: int(x.notna().sum())))
    )
    waiting = waiting[waiting["dias"] > alert_days].sort_values("dias", ascending=False)
    with st.expander(f"⚠️ {len(waiting)} pedido(s) sem Data Frete há mais de {alert_days} dia(s)", expanded=False):
        st.number_input("Alertar pedidos sem Data Frete há mais de (dias)", min_value=0, max_value=365,
                        value=5, step=1, key="alert_days")
        if waiting.empty:
            st.caption("Nenhum pedido nessa situação.")
        else:
            w = waiting.rename(columns={"pedido": "Pedido", "inicio_expedicao": "Início expedição",
                                        "dias": "Dias aguardando", "nfs": "Qtd. NFs"})
            w["Início expedição"] = pd.to_datetime(w["Início expedição"], errors="coerce").dt.date
            st.dataframe(w, hide_index=True, use_container_width=True,
                         column_config={"Início expedição": st.column_config.DateColumn(format="DD/MM/YYYY")})

    st.subheader("Acompanhamento")
    f1, f2, f3 = st.columns([2, 2, 1])
    search = f1.text_input("Buscar pedido, NF ou destinatário")
    status_options = sorted(df["status"].dropna().unique().tolist())
    status_filter = f2.multiselect("Status", status_options)
    f3.write("")
    only_late = f3.checkbox("Somente prazo vencido")

    g1, g2 = st.columns([2, 2])
    starts = pd.to_datetime(df["inicio_expedicao"], errors="coerce")
    min_d = starts.min().date() if starts.notna().any() else today_local()
    period = g1.date_input("Período de início da expedição", value=(min_d, today_local()), format="DD/MM/YYYY")
    uf_options = sorted(x for x in df["uf_destinatario"].dropna().astype(str).unique() if x)
    uf_filter = g2.multiselect("UF de destino", uf_options)

    view = df.copy()
    if search:
        mask = (
            view["pedido"].fillna("").astype(str).str.contains(search, case=False, regex=False)
            | view["nota_fiscal"].fillna("").astype(str).str.contains(search, case=False, regex=False)
            | view["destinatario"].fillna("").astype(str).str.contains(search, case=False, regex=False)
        )
        view = view[mask]
    if status_filter:
        view = view[view["status"].isin(status_filter)]
    if only_late:
        view = view[view["prazo_atrasado"]]
    if isinstance(period, (tuple, list)) and len(period) == 2:
        vstart = pd.to_datetime(view["inicio_expedicao"], errors="coerce").dt.date
        view = view[(vstart >= period[0]) & (vstart <= period[1])]
    if uf_filter:
        view = view[view["uf_destinatario"].isin(uf_filter)]

    # Gráficos (respeitam os filtros)
    ch1, ch2 = st.columns(2)
    with ch1:
        st.markdown("##### Entregas por dia · últimos 30 dias")
        cutoff = today_local() - timedelta(days=29)
        delivered = view[(view["status"] == "Entregue") & view["data_ocorrencia_local"].notna()]
        delivered = delivered[delivered["data_ocorrencia_local"] >= cutoff]
        days = pd.DataFrame({"Dia": pd.date_range(cutoff, today_local(), freq="D")})
        per_day = delivered.groupby("data_ocorrencia_local")["nota_fiscal"].nunique()
        per_day.index = pd.to_datetime(per_day.index)
        days["NFs entregues"] = days["Dia"].map(per_day).fillna(0).astype(int)
        st.bar_chart(days, x="Dia", y="NFs entregues", color=GREE_BLUE, height=260)
    with ch2:
        st.markdown("##### NFs por status")
        by_status = (
            view[view["nota_fiscal"].notna()].groupby("status")["nota_fiscal"].nunique()
            .rename("NFs").reset_index().rename(columns={"status": "Status"})
            .sort_values("NFs", ascending=False)
        )
        if by_status.empty:
            st.caption("Sem NFs nos filtros selecionados.")
        else:
            st.bar_chart(by_status, x="Status", y="NFs", color=GREE_BLUE, height=260)

    display = view[[
        "pedido", "inicio_expedicao", "data_frete", "dias_em_expedicao", "contagem_dias_status",
        "nota_fiscal", "status", "ultima_ocorrencia", "data_ultima_ocorrencia", "prazo_entrega",
        "destinatario", "cidade_destinatario", "uf_destinatario", "cte", "minuta", "prazo_atrasado", "frete_ajustado"
    ]].rename(columns={
        "pedido": "Pedido",
        "inicio_expedicao": "Início expedição",
        "data_frete": "Data Frete",
        "dias_em_expedicao": "Dias até o frete",
        "contagem_dias_status": "Contagem",
        "nota_fiscal": "NF",
        "status": "Status",
        "ultima_ocorrencia": "Última ocorrência",
        "data_ultima_ocorrencia": "Data ocorrência",
        "prazo_entrega": "Prazo entrega",
        "destinatario": "Destinatário",
        "cidade_destinatario": "Cidade",
        "uf_destinatario": "UF",
        "cte": "CT-e",
        "minuta": "Minuta",
        "prazo_atrasado": "Prazo vencido",
        "frete_ajustado": "Frete ajustado",
    })
    display["Início expedição"] = pd.to_datetime(display["Início expedição"], errors="coerce").dt.date
    st.caption(f"{display['Pedido'].nunique()} pedido(s) · {display['NF'].notna().sum()} NF(s) nos filtros selecionados.")
    st.dataframe(
        display,
        use_container_width=True,
        hide_index=True,
        column_config={
            "Início expedição": st.column_config.DateColumn(format="DD/MM/YYYY"),
            "Dias até o frete": st.column_config.NumberColumn(format="%d"),
            "Prazo vencido": st.column_config.CheckboxColumn(),
            "Frete ajustado": st.column_config.CheckboxColumn(help="Data Frete alterada manualmente no app"),
        },
    )
    st.download_button(
        "⬇️ Exportar painel em CSV",
        data=display.to_csv(index=False, sep=";", encoding="utf-8-sig"),
        file_name=f"painel_rastreio_{today_local().isoformat()}.csv",
        mime="text/csv",
    )


def page_kanban():
    page_header("Kanban", "Situação de cada nota fiscal por etapa")
    df = load_dashboard()
    if df.empty:
        st.info("Nenhum pedido cadastrado.")
        return

    def kanban_bucket(r):
        if r["status"] == "Entregue":
            return "Entregue"
        if r["status"] == "Atenção":
            return "Atenção"
        if bool(r["prazo_atrasado"]):
            return "Atrasado"
        if pd.isna(pd.to_datetime(r.get("data_frete"), dayfirst=True, errors="coerce")):
            return "Aguardando frete"
        return "Em trânsito"

    df = df.copy()
    df["kanban"] = df.apply(kanban_bucket, axis=1)

    c1, c2 = st.columns([3, 1])
    search = c1.text_input("Buscar pedido, NF ou destinatário", key="kb_search")
    limit = c2.selectbox("Cartões por coluna", [30, 60, 120, 500], index=1)
    if search:
        mask = (
            df["pedido"].fillna("").astype(str).str.contains(search, case=False, regex=False)
            | df["nota_fiscal"].fillna("").astype(str).str.contains(search, case=False, regex=False)
            | df["destinatario"].fillna("").astype(str).str.contains(search, case=False, regex=False)
        )
        df = df[mask]

    columns = ["Aguardando frete", "Em trânsito", "Atrasado", "Atenção", "Entregue"]
    cols = st.columns(len(columns))
    for col, bucket in zip(cols, columns):
        subset = df[df["kanban"] == bucket].sort_values("dias_em_expedicao", ascending=False, na_position="last")
        color = STATUS_COLORS.get(bucket, GREE_BLUE)
        cards = []
        for _, r in subset.head(limit).iterrows():
            esc = lambda v, d="—": html.escape(clean_scalar(v) or d)
            dias = r.get("dias_em_expedicao")
            dias_txt = "—" if pd.isna(dias) else f"{int(dias)}d"
            local = " / ".join(x for x in [clean_scalar(r.get("cidade_destinatario")), clean_scalar(r.get("uf_destinatario"))] if x)
            late = '<div class="late">⚠ Prazo de entrega vencido</div>' if bool(r.get("prazo_atrasado")) else ""
            cards.append(
                f'<div class="kb-card"><span class="d" title="Dias até o frete">{dias_txt}</span>'
                f'<div class="t">Pedido {esc(r.get("pedido"))}</div>'
                f'<div class="m">NF {esc(r.get("nota_fiscal"), "sem NF")}</div>'
                f'<div>{esc(r.get("destinatario"), "Sem destinatário")}</div>'
                + (f'<div class="m">{html.escape(local)}</div>' if local else "")
                + f'<div class="m">Início {fmt_date_br(r.get("inicio_expedicao"))} · Frete {esc(r.get("data_frete"), "aguardando")}'
                f' · Prazo {esc(r.get("prazo_entrega"))}</div>{late}'
                f'<div style="margin-top:.3rem">{esc(r.get("ultima_ocorrencia"), "Sem rastreio")}</div></div>'
            )
        extra = len(subset) - limit
        if extra > 0:
            cards.append(f'<div class="m" style="text-align:center;color:#64748B">+ {extra} cartão(ões) não exibido(s)</div>')
        if not cards:
            cards.append('<div class="m" style="text-align:center;color:#94A3B8">Nenhum item</div>')
        with col:
            st.markdown(
                f'<div class="kb-head" style="border-top-color:{color}">{bucket}<span class="n">{len(subset)}</span></div>'
                + "".join(cards),
                unsafe_allow_html=True,
            )


def page_historico():
    page_header("Histórico", "Linha do tempo de rastreio por nota fiscal")
    invoices = get_rows("invoices", "nf_number", order="nf_number")
    all_nfs = [r["nf_number"] for r in invoices]
    if not all_nfs:
        st.info("Importe um CSV para consultar o histórico.")
        return
    nf = st.selectbox("Nota fiscal (digite para buscar)", all_nfs)
    hist = load_history(nf)
    if hist.empty:
        st.info("Sem histórico para esta NF.")
    else:
        st.dataframe(hist, use_container_width=True, hide_index=True)


def page_novo_pedido():
    require_role("admin", "operator")
    page_header("Novo pedido", "Cadastre o início da expedição antes de vincular as notas")
    with st.form("new_order", clear_on_submit=True, border=True):
        c1, c2 = st.columns(2)
        order_number = c1.text_input("Número do pedido *", placeholder="Ex.: PV123456")
        expedition_start = c2.date_input("Data de início da expedição *", value=today_local(), format="DD/MM/YYYY")
        submitted = st.form_submit_button("Cadastrar pedido", type="primary")
    if submitted:
        order_number = order_number.strip()
        if not order_number:
            st.error("Informe o número do pedido.")
        else:
            try:
                DB.table("orders").insert({
                    "order_number": order_number,
                    "expedition_start": expedition_start.isoformat(),
                    "created_by": CURRENT_USER.get("id"),
                }).execute()
                invalidate_cache()
                audit("ORDER_CREATED", f"Pedido {order_number}; início {expedition_start.isoformat()}.")
                st.success(f"Pedido {order_number} cadastrado com sucesso.")
            except Exception as exc:
                if "duplicate" in str(exc).lower() or "unique" in str(exc).lower():
                    st.error("Esse número de pedido já está cadastrado.")
                else:
                    st.error(f"Não foi possível cadastrar o pedido: {exc}")

    orders = load_orders()
    if not orders.empty:
        st.subheader("Pedidos recentes")
        view = orders[["order_number", "expedition_start", "qtd_nfs"]].rename(columns={
            "order_number": "Pedido", "expedition_start": "Início expedição", "qtd_nfs": "Qtd. NFs",
        })
        view["Início expedição"] = pd.to_datetime(view["Início expedição"], errors="coerce").dt.date
        st.dataframe(view, use_container_width=True, hide_index=True,
                     column_config={"Início expedição": st.column_config.DateColumn(format="DD/MM/YYYY")})


def page_vincular():
    require_role("admin", "operator")
    page_header("Vincular NFs", "Associe notas fiscais livres a um pedido")
    orders = load_orders()
    nfs = load_unlinked_invoices()
    if orders.empty:
        st.warning("Cadastre ao menos um pedido primeiro.")
        return
    if nfs.empty:
        st.info("Não há NFs livres. Importe um CSV de rastreio ou verifique os vínculos existentes.")
        return

    labels = {
        int(r["id"]): f"{r['order_number']} — início {fmt_date_br(r['expedition_start'])} — {r['qtd_nfs']} NF(s)"
        for _, r in orders.iterrows()
    }
    selected_order_id = st.selectbox("Pedido", list(labels.keys()), format_func=lambda i: labels[i])

    st.caption("Marque as NFs na coluna **Vincular** e confirme.")
    table = nfs.drop(columns=["occurrence_ts"], errors="ignore").rename(columns={
        "nf_number": "NF", "destinatario": "Destinatário", "cidade_destinatario": "Cidade",
        "uf_destinatario": "UF", "ultima_ocorrencia": "Última ocorrência",
        "data_ultima_ocorrencia": "Data ocorrência", "cte": "CT-e", "minuta": "Minuta",
    })
    table.insert(0, "Vincular", False)
    version = st.session_state.get("vinc_version", 0)
    edited = st.data_editor(
        table,
        key=f"vinc_editor_{version}",
        hide_index=True,
        use_container_width=True,
        disabled=[c for c in table.columns if c != "Vincular"],
        column_config={"Vincular": st.column_config.CheckboxColumn(width="small")},
    )
    selected_nfs = edited.loc[edited["Vincular"], "NF"].astype(str).tolist()
    if st.button(f"Vincular {len(selected_nfs)} NF(s) selecionada(s)", type="primary", disabled=not selected_nfs):
        set_invoices_order(selected_nfs, selected_order_id)
        audit("INVOICES_LINKED", f"Pedido ID {selected_order_id}; NFs: {', '.join(selected_nfs)}")
        st.session_state["vinc_version"] = version + 1
        flash(f"{len(selected_nfs)} NF(s) vinculada(s) ao pedido.")
        st.rerun()


def _tab_editar_por_nf(orders):
    base = load_link_table()
    if base.empty:
        st.info("Nenhuma NF cadastrada ainda. Importe um CSV de rastreio.")
        return

    order_numbers = orders["order_number"].astype(str).tolist()
    number_to_id = dict(zip(orders["order_number"].astype(str), orders["id"].astype(int)))

    c1, c2 = st.columns([2, 1])
    search = c1.text_input("Buscar NF, pedido ou destinatário", key="ev_search")
    mode = c2.radio("Mostrar", ["Vinculadas", "Sem pedido", "Todas"], horizontal=True, key="ev_mode")

    view = base.copy()
    if mode == "Vinculadas":
        view = view[view["order_id"].notna()]
    elif mode == "Sem pedido":
        view = view[view["order_id"].isna()]
    if search:
        s = search.strip()
        view = view[
            view["nf_number"].str.contains(s, case=False, regex=False)
            | view["order_number"].str.contains(s, case=False, regex=False)
            | view["destinatario"].str.contains(s, case=False, regex=False)
        ]
    view = view.sort_values(["order_number", "nf_number"]).reset_index(drop=True)

    if view.empty:
        st.info("Nenhuma NF encontrada com esses filtros.")
        return

    original = pd.DataFrame({
        "NF": view["nf_number"],
        "Pedido": view["order_number"].replace("", SEM_PEDIDO),
        "Destinatário": view["destinatario"],
        "Cidade / UF": view["local"],
        "Última ocorrência": view["ultima_ocorrencia"],
        "Data ocorrência": view["data_ultima_ocorrencia"],
    })

    st.caption("Altere a coluna **Pedido** para mover a NF, ou escolha “— sem pedido —” para desvincular. "
               "Nada é gravado até clicar em **Salvar alterações**.")
    version = st.session_state.get("ev_version", 0)
    edited = st.data_editor(
        original,
        key=f"ev_editor_{version}_{mode}_{search}",
        hide_index=True,
        use_container_width=True,
        num_rows="fixed",
        disabled=[c for c in original.columns if c != "Pedido"],
        column_config={
            "Pedido": st.column_config.SelectboxColumn(
                "Pedido ✏️", options=[SEM_PEDIDO] + order_numbers, required=True, width="medium",
            ),
        },
    )

    diff = original.assign(Novo=edited["Pedido"].values)
    diff = diff[diff["Pedido"] != diff["Novo"]][["NF", "Pedido", "Novo"]]
    if diff.empty:
        st.caption("Nenhuma alteração pendente.")
        return

    st.warning(f"{len(diff)} alteração(ões) pendente(s):")
    st.dataframe(diff.rename(columns={"Pedido": "De", "Novo": "Para"}), hide_index=True, use_container_width=True)
    b1, b2, _ = st.columns([1, 1, 3])
    if b1.button("💾 Salvar alterações", type="primary", use_container_width=True):
        groups = {}
        for _, r in diff.iterrows():
            target = None if r["Novo"] == SEM_PEDIDO else number_to_id[r["Novo"]]
            groups.setdefault(target, []).append(r["NF"])
        try:
            for target, nfs in groups.items():
                set_invoices_order(nfs, target)
            details = "; ".join(f"NF {r['NF']}: {r['Pedido']} → {r['Novo']}" for _, r in diff.iterrows())
            audit("INVOICES_RELINKED", details)
            st.session_state["ev_version"] = version + 1
            flash(f"{len(diff)} vínculo(s) atualizado(s).")
            st.rerun()
        except Exception as exc:
            st.error(f"Não foi possível salvar: {exc}")
    if b2.button("Descartar", use_container_width=True):
        st.session_state["ev_version"] = version + 1
        st.rerun()


def _tab_editar_pedido(orders):
    if orders.empty:
        st.info("Nenhum pedido cadastrado.")
        return

    labels = {
        int(r["id"]): f"{r['order_number']} · início {fmt_date_br(r['expedition_start'])} · {r['qtd_nfs']} NF(s)"
        for _, r in orders.iterrows()
    }
    if st.session_state.get("ep_order") not in labels:
        st.session_state.pop("ep_order", None)
    oid = st.selectbox("Pedido (digite para buscar)", list(labels.keys()), format_func=lambda i: labels[i], key="ep_order")
    row = orders.loc[orders["id"] == oid].iloc[0]
    current_number = str(row["order_number"])

    st.markdown("##### Dados do pedido")
    with st.form(f"ep_form_{oid}", border=True):
        c1, c2 = st.columns(2)
        new_number = c1.text_input("Número do pedido", value=current_number)
        start_dt = pd.to_datetime(row["expedition_start"], errors="coerce")
        old_start = start_dt.date() if pd.notna(start_dt) else None
        can_start = user_can("can_edit_start_date")
        new_start = c2.date_input(
            "Início da expedição",
            value=old_start or today_local(),
            format="DD/MM/YYYY",
            disabled=not can_start,
            help=None if can_start else "Requer a permissão “Alterar início da expedição”.",
        )
        save = st.form_submit_button("Salvar dados do pedido", type="primary")
    if save:
        new_number = new_number.strip()
        if not new_number:
            st.error("Informe o número do pedido.")
        else:
            try:
                upd = {}
                if new_number != current_number:
                    upd["order_number"] = new_number
                if can_start and new_start != old_start:
                    upd["expedition_start"] = new_start.isoformat()
                if upd:
                    DB.table("orders").update(upd).eq("id", oid).execute()
                    invalidate_cache()
                    audit("ORDER_UPDATED", f"Pedido {current_number}: " + ", ".join(f"{k}={v}" for k, v in upd.items()))
                    flash("Pedido atualizado.")
                else:
                    flash("Nenhuma alteração.", "info")
                st.rerun()
            except Exception as exc:
                if "duplicate" in str(exc).lower() or "unique" in str(exc).lower():
                    st.error("Já existe outro pedido com esse número.")
                else:
                    st.error(f"Não foi possível atualizar: {exc}")

    base = load_link_table()
    linked = base[base["order_id"] == oid]
    st.markdown(f"##### Notas fiscais deste pedido ({len(linked)})")
    if linked.empty:
        st.caption("Nenhuma NF vinculada.")
    else:
        st.dataframe(
            linked[["nf_number", "destinatario", "local", "ultima_ocorrencia"]].rename(columns={
                "nf_number": "NF", "destinatario": "Destinatário", "local": "Cidade / UF",
                "ultima_ocorrencia": "Última ocorrência",
            }),
            hide_index=True, use_container_width=True,
        )
        c1, c2, c3 = st.columns([2, 2, 1])
        sel = c1.multiselect("NFs para mover ou remover", linked["nf_number"].tolist(), key=f"ep_sel_{oid}")
        others = [n for n in orders["order_number"].astype(str).tolist() if n != current_number]
        target = c2.selectbox("Destino", [SEM_PEDIDO] + others, key=f"ep_target_{oid}")
        c3.write("")
        if c3.button("Aplicar", disabled=not sel, use_container_width=True, key=f"ep_apply_{oid}"):
            if target == SEM_PEDIDO:
                set_invoices_order(sel, None)
                audit("INVOICE_UNLINKED", f"Pedido {current_number}; NFs desvinculadas: {', '.join(sel)}")
                flash(f"{len(sel)} NF(s) desvinculada(s).")
            else:
                tid = int(orders.loc[orders["order_number"].astype(str) == target, "id"].iloc[0])
                set_invoices_order(sel, tid)
                audit("INVOICE_MOVED", f"NFs {', '.join(sel)}: {current_number} → {target}")
                flash(f"{len(sel)} NF(s) movida(s) para o pedido {target}.")
            st.rerun()

    free = base[base["order_id"].isna()]["nf_number"].tolist()
    st.markdown("##### Adicionar NFs livres")
    if not free:
        st.caption("Não há NFs sem pedido no momento.")
    else:
        c1, c2 = st.columns([4, 1])
        add = c1.multiselect("NFs sem pedido", free, key=f"ep_add_{oid}")
        c2.write("")
        if c2.button("Adicionar", type="primary", disabled=not add, use_container_width=True, key=f"ep_addbtn_{oid}"):
            set_invoices_order(add, oid)
            audit("INVOICES_LINKED", f"Pedido {current_number}; NFs: {', '.join(add)}")
            flash(f"{len(add)} NF(s) adicionada(s) ao pedido {current_number}.")
            st.rerun()

    if user_can("can_delete_records"):
        with st.expander("🗑️ Excluir pedido"):
            st.write(f"O pedido **{current_number}** será excluído e suas {len(linked)} NF(s) ficarão sem pedido. "
                     "O histórico de rastreio das NFs é mantido.")
            confirm = st.checkbox("Confirmo a exclusão deste pedido", key=f"ep_confirm_{oid}")
            if st.button("Excluir pedido", disabled=not confirm, key=f"ep_del_{oid}"):
                try:
                    DB.table("orders").delete().eq("id", oid).execute()
                    invalidate_cache()
                    audit("ORDER_DELETED", f"Pedido {current_number} excluído; NFs liberadas: {len(linked)}.")
                    st.session_state.pop("ep_order", None)
                    flash(f"Pedido {current_number} excluído.")
                    st.rerun()
                except Exception as exc:
                    st.error(f"Não foi possível excluir: {exc}")


def require_link_permission():
    if not can_edit_links():
        page_header("Editar vínculos", "Mova, remova ou corrija vínculos entre pedidos e notas fiscais")
        st.error("Seu usuário não tem permissão para editar vínculos. Peça a um administrador para liberar o acesso.")
        st.stop()


def page_editar_vinculos():
    require_link_permission()
    page_header("Editar vínculos", "Mova, remova ou corrija vínculos entre pedidos e notas fiscais")
    orders = load_orders()
    tab_nf, tab_pedido = st.tabs(["✏️ Editar por nota fiscal", "📦 Editar por pedido"])
    with tab_nf:
        _tab_editar_por_nf(orders)
    with tab_pedido:
        _tab_editar_pedido(orders)


def to_local_str(value):
    ts = pd.to_datetime(value, errors="coerce", utc=True)
    if pd.isna(ts):
        return value
    return ts.tz_convert(APP_TZ).strftime("%d/%m/%Y %H:%M")


def page_importar():
    require_role("admin", "operator")
    page_header("Importar rastreio", "Importação diária da planilha da transportadora")
    st.write("Reimporte o arquivo completo diariamente. O histórico não é duplicado e os vínculos de NF são preservados.")
    uploaded = st.file_uploader("Selecione o CSV exportado pela transportadora", type=["csv"])

    result = st.session_state.pop("_import_result", None)
    if result:
        st.success(f"Importação de **{result['arquivo']}** concluída.")
        kpi_cards([
            ("Linhas lidas", result["linhas"]),
            ("NFs lidas", result["nfs_lidas"]),
            ("Novas NFs", result["novas_nfs"]),
            ("Novos históricos", result["novos_registros_historico"]),
            ("Rastreios atualizados", result["rastreamentos_atualizados"]),
        ])

    if uploaded is not None:
        try:
            preview_df, enc, sep = read_tracking_csv(uploaded)
            missing = REQUIRED_COLS - set(preview_df.columns)
            if missing:
                st.error("O arquivo não contém as colunas esperadas: " + ", ".join(sorted(missing)))
            else:
                with st.spinner("Comparando com o banco..."):
                    prev = preview_import(preview_df, uploaded.name)
                st.subheader("Prévia da importação")
                st.caption(f"Formato reconhecido: codificação {enc}, separador {repr(sep)} · nada foi gravado ainda.")
                if prev["same_name"]:
                    last = to_local_str(prev["same_name"][0].get("imported_at"))
                    st.warning(f"Um arquivo com o mesmo nome já foi importado ({len(prev['same_name'])}x, última vez em {last}). "
                               "Reimportar é seguro (o histórico não duplica), mas confira se é o arquivo certo.")
                kpi_cards([
                    ("Linhas no arquivo", len(preview_df)),
                    ("NFs no arquivo", prev["nfs"]),
                    ("NFs novas", len(prev["new_nfs"]), STATUS_COLORS["Preparação"]),
                    ("NFs com nova ocorrência", len(prev["changes"])),
                    ("Passaram a Entregue", prev["delivered"], STATUS_COLORS["Entregue"]),
                    ("Passaram a Atenção", prev["attention"], STATUS_COLORS["Atenção"]),
                ])
                if prev["skipped"]:
                    st.info(f"{len(prev['skipped'])} NF(s) do arquivo estão na lista de NFs excluídas e serão ignoradas: "
                            + ", ".join(prev["skipped"][:30]) + (" …" if len(prev["skipped"]) > 30 else ""))
                t1, t2, t3 = st.tabs(["Mudanças de ocorrência", "NFs novas", "Conteúdo do arquivo"])
                with t1:
                    if prev["changes"].empty:
                        st.caption("Nenhuma NF existente muda de ocorrência com este arquivo.")
                    else:
                        st.dataframe(prev["changes"], hide_index=True, use_container_width=True)
                with t2:
                    if not prev["new_nfs"]:
                        st.caption("Nenhuma NF nova.")
                    else:
                        st.dataframe(pd.DataFrame({"NF": prev["new_nfs"]}), hide_index=True, use_container_width=True)
                with t3:
                    cols = [c for c in ["Data Frete", "Notas Fiscais", "Destinatário", "Prazo Entrega", "Última ocorrência", "Data última ocorrência"] if c in preview_df.columns]
                    st.dataframe(preview_df[cols].head(50), use_container_width=True, hide_index=True)

                if st.button("✅ Confirmar importação", type="primary"):
                    with st.spinner("Atualizando Supabase..."):
                        res = import_csv(preview_df, uploaded.name)
                    audit("TRACKING_IMPORTED", f"Arquivo {uploaded.name}; {res['linhas']} linhas; {res['nfs_lidas']} NFs.")
                    st.session_state["_import_result"] = {**res, "arquivo": uploaded.name}
                    st.rerun()
        except Exception as exc:
            st.error(f"Erro ao importar: {exc}")

    st.subheader("Últimas importações")
    imports_rows = get_rows("imports", "filename,imported_at,rows_read,nf_mentions,new_history_records", order="id", desc=True)
    imports_df = df_from(imports_rows[:20])
    if imports_df.empty:
        st.caption("Nenhuma importação realizada.")
    else:
        imports_df["imported_at"] = imports_df["imported_at"].apply(to_local_str)
        st.dataframe(imports_df.rename(columns={
            "filename": "Arquivo", "imported_at": "Importado em", "rows_read": "Linhas",
            "nf_mentions": "NFs lidas", "new_history_records": "Novos históricos",
        }), use_container_width=True, hide_index=True)


# -----------------------------
# Data de frete (ajuste manual)
# -----------------------------
def load_freight_table():
    orders = {o["id"]: str(o["order_number"]) for o in get_rows("orders", "id,order_number")}
    invoices = get_rows("invoices", "nf_number,order_id")
    tracking = {}
    for cols in ("nf_number,data_frete,destinatario,ultima_ocorrencia,data_frete_manual",
                 "nf_number,data_frete,destinatario,ultima_ocorrencia"):
        try:
            tracking = {t["nf_number"]: t for t in get_rows("tracking_current", cols)}
            break
        except Exception:
            continue
    rows = []
    for inv in invoices:
        t = tracking.get(inv["nf_number"], {})
        manual = pd.to_datetime(t.get("data_frete_manual"), errors="coerce")
        rows.append({
            "nf_number": str(inv["nf_number"]),
            "order_id": inv.get("order_id"),
            "pedido": orders.get(inv.get("order_id"), ""),
            "destinatario": t.get("destinatario") or "",
            "data_frete_transp": t.get("data_frete") or "",
            "data_frete_manual": None if pd.isna(manual) else manual.date(),
            "ultima_ocorrencia": t.get("ultima_ocorrencia") or "",
        })
    return pd.DataFrame(rows, columns=["nf_number", "order_id", "pedido", "destinatario", "data_frete_transp",
                                       "data_frete_manual", "ultima_ocorrencia"])


def set_manual_freight(nfs, new_date):
    """Grava (ou remove, com None) a Data Frete ajustada. A importação não sobrescreve esse campo."""
    now = utc_now_iso()
    payload = [{
        "nf_number": str(nf),
        "data_frete_manual": new_date.isoformat() if new_date else None,
        "data_frete_manual_by": CURRENT_USER.get("id") if new_date else None,
        "data_frete_manual_at": now if new_date else None,
    } for nf in nfs]
    for part in chunks(payload, 200):
        if part:
            DB.table("tracking_current").upsert(part, on_conflict="nf_number").execute()
    invalidate_cache()


def set_expedition_start(order_ids, new_date):
    for part in chunks([int(i) for i in order_ids], 200):
        DB.table("orders").update({"expedition_start": new_date.isoformat()}).in_("id", part).execute()
    invalidate_cache()


def _start_date_tab():
    orders = load_orders()
    if orders.empty:
        st.info("Nenhum pedido cadastrado.")
        return
    st.caption("O início da expedição é a base da contagem de dias até o frete. Altere a coluna **Início da expedição** "
               "e clique em **Salvar datas de início**.")
    search = st.text_input("Buscar pedido", key="st_search")
    view = orders.copy()
    if search:
        view = view[view["order_number"].astype(str).str.contains(search.strip(), case=False, regex=False)]
    view = view.reset_index(drop=True)
    if view.empty:
        st.info("Nenhum pedido encontrado.")
        return
    original = pd.DataFrame({
        "id": view["id"].astype(int),
        "Pedido": view["order_number"].astype(str),
        "Início da expedição": pd.to_datetime(view["expedition_start"], errors="coerce"),
        "Qtd. NFs": view["qtd_nfs"],
    })
    version = st.session_state.get("st_version", 0)
    edited = st.data_editor(
        original,
        key=f"st_editor_{version}_{search}",
        hide_index=True,
        use_container_width=True,
        num_rows="fixed",
        disabled=["id", "Pedido", "Qtd. NFs"],
        column_config={
            "id": None,
            "Início da expedição": st.column_config.DateColumn("Início da expedição ✏️", format="DD/MM/YYYY", required=True),
        },
    )
    old_vals = pd.to_datetime(original["Início da expedição"], errors="coerce").dt.date
    new_vals = pd.to_datetime(edited["Início da expedição"], errors="coerce").dt.date
    changed = [i for i in range(len(original)) if not pd.isna(new_vals.iloc[i]) and new_vals.iloc[i] != old_vals.iloc[i]]
    if not changed:
        st.caption("Nenhuma alteração pendente.")
        return
    diff = pd.DataFrame({
        "Pedido": original["Pedido"].iloc[changed].values,
        "De": [fmt_date_br(old_vals.iloc[i]) for i in changed],
        "Para": [fmt_date_br(new_vals.iloc[i]) for i in changed],
    })
    st.warning(f"{len(diff)} alteração(ões) pendente(s):")
    st.dataframe(diff, hide_index=True, use_container_width=True)
    b1, b2, _ = st.columns([1, 1, 3])
    if b1.button("💾 Salvar datas de início", type="primary", use_container_width=True, key="st_save"):
        try:
            groups = {}
            for i in changed:
                groups.setdefault(new_vals.iloc[i], []).append(int(original["id"].iloc[i]))
            for d, ids in groups.items():
                set_expedition_start(ids, d)
            audit("EXPEDITION_START_UPDATED", "; ".join(f"Pedido {r.Pedido}: {r.De} → {r.Para}" for r in diff.itertuples()))
            st.session_state["st_version"] = version + 1
            flash(f"{len(diff)} data(s) de início atualizada(s).")
            st.rerun()
        except Exception as exc:
            st.error(f"Não foi possível salvar: {exc}")
    if b2.button("Descartar", use_container_width=True, key="st_discard"):
        st.session_state["st_version"] = version + 1
        st.rerun()


def page_datas():
    can_freight = user_can("can_edit_freight")
    can_start = user_can("can_edit_start_date")
    if not (can_freight or can_start):
        page_header("Datas", "Data Frete e início da expedição")
        st.error("Seu usuário não tem permissão para alterar datas. Peça a um administrador.")
        st.stop()
    page_header("Datas", "Ajuste da Data Frete e do início da expedição")
    names = (["Data Frete por NF", "Data Frete por pedido"] if can_freight else []) + (["Início da expedição"] if can_start else [])
    tabs = dict(zip(names, st.tabs(names)))
    if can_freight:
        _freight_tabs(tabs["Data Frete por NF"], tabs["Data Frete por pedido"])
    if can_start:
        with tabs["Início da expedição"]:
            _start_date_tab()


def _freight_tabs(tab_nf, tab_pedido):
    base = load_freight_table()
    if base.empty:
        with tab_nf:
            st.info("Nenhuma NF cadastrada ainda.")
        return
    with tab_nf:
        st.caption("A data ajustada substitui a informada pela transportadora em todo o app (painel, kanban e contagem de dias) "
                   "e **não é sobrescrita** pelas próximas importações. Deixe em branco para voltar a usar a data da transportadora.")
        c1, c2 = st.columns([2, 1])
        search = c1.text_input("Buscar NF, pedido ou destinatário", key="fr_search")
        mode = c2.radio("Mostrar", ["Todas", "Sem Data Frete", "Ajustadas"], horizontal=True, key="fr_mode")
        view = base.copy()
        if mode == "Sem Data Frete":
            view = view[(view["data_frete_transp"] == "") & view["data_frete_manual"].isna()]
        elif mode == "Ajustadas":
            view = view[view["data_frete_manual"].notna()]
        if search:
            q = search.strip()
            view = view[
                view["nf_number"].str.contains(q, case=False, regex=False)
                | view["pedido"].str.contains(q, case=False, regex=False)
                | view["destinatario"].str.contains(q, case=False, regex=False)
            ]
        view = view.sort_values(["pedido", "nf_number"]).reset_index(drop=True)
        if view.empty:
            st.info("Nenhuma NF encontrada com esses filtros.")
        else:
            original = pd.DataFrame({
                "NF": view["nf_number"],
                "Pedido": view["pedido"],
                "Destinatário": view["destinatario"],
                "Data Frete (transportadora)": view["data_frete_transp"],
                "Data Frete ajustada": pd.to_datetime(view["data_frete_manual"], errors="coerce"),
                "Última ocorrência": view["ultima_ocorrencia"],
            })
            version = st.session_state.get("fr_version", 0)
            edited = st.data_editor(
                original,
                key=f"fr_editor_{version}_{mode}_{search}",
                hide_index=True,
                use_container_width=True,
                num_rows="fixed",
                disabled=[c for c in original.columns if c != "Data Frete ajustada"],
                column_config={"Data Frete ajustada": st.column_config.DateColumn("Data Frete ajustada ✏️", format="DD/MM/YYYY")},
            )
            old_vals = pd.to_datetime(original["Data Frete ajustada"], errors="coerce").dt.date
            new_vals = pd.to_datetime(edited["Data Frete ajustada"], errors="coerce").dt.date
            changed_idx = [i for i in range(len(original))
                           if not (pd.isna(old_vals.iloc[i]) and pd.isna(new_vals.iloc[i]))
                           and old_vals.iloc[i] != new_vals.iloc[i]]
            if changed_idx:
                diff = pd.DataFrame({
                    "NF": original["NF"].iloc[changed_idx].values,
                    "De": [fmt_date_br(old_vals.iloc[i]) if not pd.isna(old_vals.iloc[i]) else "—" for i in changed_idx],
                    "Para": [fmt_date_br(new_vals.iloc[i]) if not pd.isna(new_vals.iloc[i]) else "data da transportadora" for i in changed_idx],
                })
                st.warning(f"{len(diff)} alteração(ões) pendente(s):")
                st.dataframe(diff, hide_index=True, use_container_width=True)
                b1, b2, _ = st.columns([1, 1, 3])
                if b1.button("💾 Salvar datas", type="primary", use_container_width=True, key="fr_save"):
                    try:
                        groups = {}
                        for i in changed_idx:
                            d = new_vals.iloc[i]
                            groups.setdefault(None if pd.isna(d) else d, []).append(original["NF"].iloc[i])
                        for d, nfs in groups.items():
                            set_manual_freight(nfs, d)
                        audit("FREIGHT_DATE_UPDATED", "; ".join(f"NF {r.NF}: {r.De} → {r.Para}" for r in diff.itertuples()))
                        st.session_state["fr_version"] = version + 1
                        flash(f"{len(diff)} data(s) de frete atualizada(s).")
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Não foi possível salvar: {exc}")
                if b2.button("Descartar", use_container_width=True, key="fr_discard"):
                    st.session_state["fr_version"] = version + 1
                    st.rerun()

    with tab_pedido:
        orders = load_orders()
        if orders.empty:
            st.info("Nenhum pedido cadastrado.")
        else:
            labels = {int(r["id"]): f"{r['order_number']} · início {fmt_date_br(r['expedition_start'])} · {r['qtd_nfs']} NF(s)"
                      for _, r in orders.iterrows()}
            oid = st.selectbox("Pedido (digite para buscar)", list(labels.keys()), format_func=lambda i: labels[i], key="fr_order")
            nfs = base[base["order_id"] == oid]
            if nfs.empty:
                st.info("Este pedido não tem NFs vinculadas. A Data Frete é registrada por nota fiscal.")
            else:
                st.dataframe(pd.DataFrame({
                    "NF": nfs["nf_number"],
                    "Data Frete (transportadora)": nfs["data_frete_transp"],
                    "Data Frete ajustada": [fmt_date_br(d) if d else "—" for d in nfs["data_frete_manual"]],
                }), hide_index=True, use_container_width=True)
                c1, c2, c3 = st.columns([2, 1, 1])
                new_date = c1.date_input("Nova Data Frete para todas as NFs do pedido", value=today_local(),
                                         format="DD/MM/YYYY", key=f"fr_date_{oid}")
                c2.write("")
                c3.write("")
                pedido = labels[oid].split(" · ")[0]
                if c2.button("Aplicar", type="primary", use_container_width=True, key=f"fr_apply_{oid}"):
                    set_manual_freight(nfs["nf_number"].tolist(), new_date)
                    audit("FREIGHT_DATE_UPDATED", f"Pedido {pedido}: Data Frete {new_date.isoformat()} em {len(nfs)} NF(s).")
                    flash(f"Data Frete {fmt_date_br(new_date)} aplicada a {len(nfs)} NF(s) do pedido {pedido}.")
                    st.rerun()
                if c3.button("Remover ajuste", use_container_width=True, key=f"fr_clear_{oid}",
                             disabled=nfs["data_frete_manual"].isna().all()):
                    set_manual_freight(nfs["nf_number"].tolist(), None)
                    audit("FREIGHT_DATE_CLEARED", f"Pedido {pedido}: ajuste removido de {len(nfs)} NF(s).")
                    flash(f"Ajuste removido; o pedido {pedido} volta a usar a data da transportadora.")
                    st.rerun()


# -----------------------------
# Exclusão de registros
# -----------------------------
def delete_invoices(nfs, ignore_future):
    nfs = [str(n) for n in nfs]
    if ignore_future:
        payload = [{"nf_number": nf, "deleted_by": CURRENT_USER.get("id")} for nf in nfs]
        for part in chunks(payload, 200):
            DB.table("ignored_invoices").upsert(part, on_conflict="nf_number").execute()
    for part in chunks(nfs, 200):
        DB.table("invoices").delete().in_("nf_number", part).execute()
    invalidate_cache()


def page_excluir():
    if not user_can("can_delete_records"):
        page_header("Excluir registros", "Exclusão de pedidos e notas fiscais")
        st.error("Seu usuário não tem permissão para excluir registros. Peça a um administrador.")
        st.stop()
    page_header("Excluir registros", "Exclusão de pedidos e notas fiscais")
    st.caption("A exclusão é definitiva e fica registrada na auditoria.")
    tab_ped, tab_nf, tab_ign = st.tabs(["📦 Pedidos", "🧾 Notas fiscais", "🚫 NFs ignoradas na importação"])

    with tab_ped:
        orders = load_orders()
        if orders.empty:
            st.info("Nenhum pedido cadastrado.")
        else:
            search = st.text_input("Buscar pedido", key="del_ord_search")
            view = orders.copy()
            if search:
                view = view[view["order_number"].astype(str).str.contains(search.strip(), case=False, regex=False)]
            table = pd.DataFrame({
                "Excluir": False,
                "id": view["id"].astype(int).values,
                "Pedido": view["order_number"].astype(str).values,
                "Início expedição": pd.to_datetime(view["expedition_start"], errors="coerce").dt.date.values,
                "Qtd. NFs": view["qtd_nfs"].values,
            })
            ver = st.session_state.get("del_ord_version", 0)
            edited = st.data_editor(
                table, key=f"del_ord_{ver}_{search}", hide_index=True, use_container_width=True,
                disabled=["id", "Pedido", "Início expedição", "Qtd. NFs"],
                column_config={"id": None, "Excluir": st.column_config.CheckboxColumn(width="small"),
                               "Início expedição": st.column_config.DateColumn(format="DD/MM/YYYY")},
            )
            sel = edited[edited["Excluir"]]
            if not sel.empty:
                n_nfs = int(sel["Qtd. NFs"].sum())
                also_nfs = st.checkbox(f"Excluir também as {n_nfs} NF(s) vinculadas (com rastreio e histórico)",
                                       key="del_ord_nfs", disabled=n_nfs == 0)
                ignore = also_nfs and st.checkbox("Ignorar essas NFs nas próximas importações", value=True,
                                                  key="del_ord_ignore")
                if not also_nfs and n_nfs:
                    st.caption(f"As {n_nfs} NF(s) vinculadas continuarão cadastradas, sem pedido.")
                confirm = st.checkbox(f"Confirmo a exclusão de {len(sel)} pedido(s)", key="del_ord_confirm")
                if st.button("🗑️ Excluir pedidos selecionados", type="primary", disabled=not confirm):
                    try:
                        ids = sel["id"].astype(int).tolist()
                        removed_nfs = []
                        if also_nfs:
                            removed_nfs = [str(i["nf_number"]) for i in get_rows("invoices", "nf_number,order_id")
                                           if i.get("order_id") in ids]
                            delete_invoices(removed_nfs, ignore)
                        for part in chunks(ids, 200):
                            DB.table("orders").delete().in_("id", part).execute()
                        invalidate_cache()
                        audit("ORDERS_DELETED", f"Pedidos: {', '.join(sel['Pedido'])}"
                              + (f"; NFs excluídas: {', '.join(removed_nfs)}" if removed_nfs else ""))
                        for k in ("del_ord_confirm", "del_ord_nfs", "del_ord_ignore", "ep_order", "fr_order"):
                            st.session_state.pop(k, None)
                        st.session_state["del_ord_version"] = ver + 1
                        flash(f"{len(ids)} pedido(s) excluído(s)" + (f" e {len(removed_nfs)} NF(s)." if removed_nfs else "."))
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Não foi possível excluir: {exc}")

    with tab_nf:
        base = load_link_table()
        if base.empty:
            st.info("Nenhuma NF cadastrada.")
        else:
            c1, c2 = st.columns([2, 1])
            search = c1.text_input("Buscar NF, pedido ou destinatário", key="del_nf_search")
            mode = c2.radio("Mostrar", ["Todas", "Sem pedido", "Vinculadas"], horizontal=True, key="del_nf_mode")
            view = base.copy()
            if mode == "Sem pedido":
                view = view[view["order_id"].isna()]
            elif mode == "Vinculadas":
                view = view[view["order_id"].notna()]
            if search:
                q = search.strip()
                view = view[
                    view["nf_number"].str.contains(q, case=False, regex=False)
                    | view["order_number"].str.contains(q, case=False, regex=False)
                    | view["destinatario"].str.contains(q, case=False, regex=False)
                ]
            view = view.sort_values(["order_number", "nf_number"])
            table = pd.DataFrame({
                "Excluir": False,
                "NF": view["nf_number"].values,
                "Pedido": view["order_number"].values,
                "Destinatário": view["destinatario"].values,
                "Última ocorrência": view["ultima_ocorrencia"].values,
            })
            ver = st.session_state.get("del_nf_version", 0)
            edited = st.data_editor(
                table, key=f"del_nf_{ver}_{mode}_{search}", hide_index=True, use_container_width=True,
                disabled=["NF", "Pedido", "Destinatário", "Última ocorrência"],
                column_config={"Excluir": st.column_config.CheckboxColumn(width="small")},
            )
            sel = edited.loc[edited["Excluir"], "NF"].astype(str).tolist()
            if sel:
                st.write(f"**{len(sel)} NF(s)** serão excluídas junto com o rastreio atual e o histórico.")
                ignore = st.checkbox("Ignorar essas NFs nas próximas importações (recomendado — senão elas voltam "
                                     "se ainda estiverem no arquivo da transportadora)", value=True, key="del_nf_ignore")
                confirm = st.checkbox(f"Confirmo a exclusão de {len(sel)} NF(s)", key="del_nf_confirm")
                if st.button("🗑️ Excluir NFs selecionadas", type="primary", disabled=not confirm):
                    try:
                        delete_invoices(sel, ignore)
                        audit("INVOICES_DELETED", f"NFs: {', '.join(sel)}" + ("; ignoradas nas importações" if ignore else ""))
                        for k in ("del_nf_confirm", "del_nf_ignore"):
                            st.session_state.pop(k, None)
                        st.session_state["del_nf_version"] = ver + 1
                        flash(f"{len(sel)} NF(s) excluída(s).")
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Não foi possível excluir: {exc}")

    with tab_ign:
        try:
            ignored = get_rows("ignored_invoices", "nf_number,deleted_at", order="deleted_at", desc=True)
        except Exception:
            st.warning("Execute `migrations/v6_frete_e_exclusao.sql` no Supabase para usar a lista de NFs ignoradas.")
            ignored = None
        if ignored is not None:
            if not ignored:
                st.caption("Nenhuma NF na lista. NFs excluídas com a opção “ignorar” aparecem aqui.")
            else:
                st.caption("Estas NFs são puladas na importação. Remova da lista para que voltem na próxima importação.")
                ign = pd.DataFrame(ignored)
                ign["deleted_at"] = ign["deleted_at"].apply(to_local_str)
                st.dataframe(ign.rename(columns={"nf_number": "NF", "deleted_at": "Excluída em"}),
                             hide_index=True, use_container_width=True)
                restore = st.multiselect("Remover da lista", ign["nf_number"].tolist(), key="del_restore")
                if st.button("Remover da lista", disabled=not restore):
                    for part in chunks(restore, 200):
                        DB.table("ignored_invoices").delete().in_("nf_number", part).execute()
                    invalidate_cache()
                    audit("IGNORED_INVOICES_RESTORED", f"NFs: {', '.join(restore)}")
                    flash(f"{len(restore)} NF(s) removida(s) da lista; voltarão na próxima importação.")
                    st.rerun()


def page_minha_senha():
    page_header("Minha senha", "Altere a senha do seu acesso")
    with st.form("my_password", clear_on_submit=True, border=True):
        current = st.text_input("Senha atual", type="password")
        new1 = st.text_input("Nova senha", type="password")
        new2 = st.text_input("Confirme a nova senha", type="password")
        submitted = st.form_submit_button("Alterar senha", type="primary")
    if submitted:
        if len(new1) < 8:
            st.error("A nova senha deve ter pelo menos 8 caracteres.")
        elif new1 != new2:
            st.error("A confirmação não confere com a nova senha.")
        else:
            try:
                anon_client().auth.sign_in_with_password({"email": CURRENT_USER.get("email"), "password": current})
            except Exception:
                st.error("Senha atual incorreta.")
                return
            try:
                DB.auth.update_user({"password": new1})
                audit("PASSWORD_CHANGED", "Usuário alterou a própria senha.")
                st.success("Senha alterada com sucesso.")
            except Exception as exc:
                st.error(f"Não foi possível alterar a senha: {exc}")


def page_usuarios():
    require_role("admin")
    page_header("Administração", "Usuários, permissões e auditoria")
    tab1, tab2 = st.tabs(["Usuários", "Auditoria"])

    with tab1:
        with st.expander("Criar novo usuário", expanded=False):
            with st.form("create_user_form", clear_on_submit=True):
                new_full_name = st.text_input("Nome completo")
                new_username = st.text_input("Usuário")
                new_email = st.text_input("E-mail")
                new_password = st.text_input("Senha inicial", type="password")
                new_role_label = st.selectbox("Perfil", ["Operador", "Consulta", "Administrador"])
                st.caption("Permissões especiais (administradores sempre têm todas)")
                new_perms = {c: st.checkbox(label, key=f"new_perm_{c}") for c, label in PERMISSIONS.items()}
                create_btn = st.form_submit_button("Criar usuário", type="primary")
            if create_btn:
                role_map = {"Administrador": "admin", "Operador": "operator", "Consulta": "viewer"}
                if len(new_username.strip()) < 3:
                    st.error("O usuário deve ter pelo menos 3 caracteres.")
                elif len(new_password) < 8:
                    st.error("A senha deve ter pelo menos 8 caracteres.")
                elif "@" not in new_email:
                    st.error("Informe um e-mail válido.")
                else:
                    try:
                        result = service_client().auth.admin.create_user({
                            "email": new_email.strip().lower(),
                            "password": new_password,
                            "email_confirm": True,
                            "user_metadata": {
                                "full_name": new_full_name.strip(),
                                "username": new_username.strip(),
                                "role": role_map[new_role_label],
                            },
                        })
                        created = getattr(result, "user", None)
                        if not created:
                            raise ValueError("Supabase não retornou o usuário criado.")
                        service_client().table("profiles").update({
                            "full_name": new_full_name.strip(),
                            "username": new_username.strip(),
                            "email": new_email.strip().lower(),
                            "role": role_map[new_role_label],
                            "is_active": True,
                        }).eq("id", str(created.id)).execute()
                        chosen = {c: True for c, v in (new_perms or {}).items() if v}
                        if chosen:
                            try:
                                service_client().table("profiles").update(chosen).eq("id", str(created.id)).execute()
                            except Exception:
                                st.warning("Usuário criado, mas as permissões especiais exigem as migrações do banco.")
                        audit("USER_CREATED", f"Usuário {new_username.strip()} criado como {role_map[new_role_label]}.")
                        flash("Usuário criado.")
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Não foi possível criar o usuário: {exc}")

        users_rows, perm_cols = select_profiles(DB, order="full_name")
        users_df = df_from(users_rows)
        for col in PERMISSIONS:
            if not users_df.empty and col not in users_df.columns:
                users_df[col] = False
        if not users_df.empty:
            users_view = users_df.copy()
            users_view["role"] = users_view["role"].map(ROLE_LABELS)
            users_view["is_active"] = users_view["is_active"].map({True: "Ativo", False: "Inativo"})
            for col in PERMISSIONS:
                users_view[col] = [True if r == "admin" else bool(v) for r, v in zip(users_df["role"], users_df[col].fillna(False))]
            for col in ["created_at", "last_login"]:
                users_view[col] = users_view[col].apply(to_local_str)
            st.dataframe(
                users_view.rename(columns={
                    "username": "Usuário", "email": "E-mail", "full_name": "Nome", "role": "Perfil",
                    "is_active": "Status", "created_at": "Criado em", "last_login": "Último login",
                    **PERMISSIONS,
                }).drop(columns=["id"]),
                use_container_width=True, hide_index=True,
                column_config={label: st.column_config.CheckboxColumn() for label in PERMISSIONS.values()},
            )

            st.markdown("##### Permissões especiais")
            missing_perm = [PERMISSIONS[c] for c in PERMISSIONS if c not in perm_cols]
            if missing_perm:
                st.warning("Algumas permissões ainda não existem no banco (" + ", ".join(missing_perm) + "). "
                           "Execute os arquivos da pasta `migrations/` no SQL Editor do Supabase, em ordem.")
            if perm_cols:
                st.caption("Marque o que cada usuário pode fazer além do perfil. Administradores sempre podem tudo.")
                perm = users_df[users_df["role"] != "admin"][["id", "full_name", "username", "role"] + perm_cols].copy()
                for col in perm_cols:
                    perm[col] = perm[col].fillna(False).astype(bool)
                perm["role"] = perm["role"].map(ROLE_LABELS)
                if perm.empty:
                    st.caption("Não há usuários além de administradores.")
                else:
                    pver = st.session_state.get("perm_version", 0)
                    labels = {c: PERMISSIONS[c] for c in perm_cols}
                    edited_perm = st.data_editor(
                        perm.rename(columns={"full_name": "Nome", "username": "Usuário", "role": "Perfil", **labels}),
                        key=f"perm_editor_{pver}",
                        hide_index=True,
                        use_container_width=True,
                        disabled=["id", "Nome", "Usuário", "Perfil"],
                        column_config={"id": None, **{lb: st.column_config.CheckboxColumn() for lb in labels.values()}},
                    )
                    changes = []
                    for i in range(len(perm)):
                        upd = {c: bool(edited_perm.iloc[i][labels[c]]) for c in perm_cols
                               if bool(edited_perm.iloc[i][labels[c]]) != bool(perm.iloc[i][c])}
                        if upd:
                            changes.append((perm.iloc[i]["id"], perm.iloc[i]["username"], upd))
                    if st.button(f"Salvar permissões ({len(changes)} usuário(s) alterado(s))", type="primary",
                                 disabled=not changes):
                        try:
                            for uid, uname, upd in changes:
                                service_client().table("profiles").update(upd).eq("id", str(uid)).execute()
                            audit("PERMISSIONS_UPDATED", "; ".join(
                                f"{uname}: " + ", ".join(f"{PERMISSIONS[c]} {'liberado' if v else 'removido'}" for c, v in upd.items())
                                for uid, uname, upd in changes
                            ))
                            st.session_state["perm_version"] = pver + 1
                            flash("Permissões atualizadas.")
                            st.rerun()
                        except Exception as exc:
                            st.error(f"Não foi possível salvar as permissões: {exc}")

            st.markdown("##### Gerenciar usuário")

            options = {
                f"{r['full_name']} (@{r['username']}) — {ROLE_LABELS[r['role']]} — {'Ativo' if r['is_active'] else 'Inativo'}": r["id"]
                for _, r in users_df.iterrows()
            }
            selected_label = st.selectbox("Usuário", list(options.keys()))
            selected_id = options[selected_label]
            selected_row = users_df.loc[users_df["id"] == selected_id].iloc[0]
            c1, c2 = st.columns(2)
            role_label = c1.selectbox(
                "Perfil do usuário",
                ["Administrador", "Operador", "Consulta"],
                index=["admin", "operator", "viewer"].index(selected_row["role"]),
                key=f"manage_role_{selected_id}",
            )
            active = c2.checkbox("Usuário ativo", value=bool(selected_row["is_active"]), key=f"manage_active_{selected_id}")
            new_pwd = st.text_input("Nova senha (deixe vazio para manter)", type="password", key=f"manage_password_{selected_id}")
            if st.button("Salvar usuário", type="primary"):
                if str(selected_id) == str(CURRENT_USER["id"]) and not active:
                    st.error("Você não pode desativar o usuário com o qual está conectado.")
                elif new_pwd and len(new_pwd) < 8:
                    st.error("A nova senha deve ter pelo menos 8 caracteres.")
                else:
                    role_map = {"Administrador": "admin", "Operador": "operator", "Consulta": "viewer"}
                    try:
                        service_client().table("profiles").update({
                            "role": role_map[role_label],
                            "is_active": bool(active),
                        }).eq("id", str(selected_id)).execute()
                        if new_pwd:
                            service_client().auth.admin.update_user_by_id(str(selected_id), {"password": new_pwd})
                        audit("USER_UPDATED", f"Usuário {selected_row['username']} atualizado.")
                        flash("Usuário atualizado.")
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Não foi possível atualizar o usuário: {exc}")

    with tab2:
        audit_rows = fetch_all(DB, "audit_log", "created_at,username,action,details", order="id", desc=True)
        audit_df = df_from(audit_rows[:300])
        if audit_df.empty:
            st.caption("Nenhum evento de auditoria.")
        else:
            audit_df["created_at"] = audit_df["created_at"].apply(to_local_str)
            st.dataframe(audit_df.rename(columns={
                "created_at": "Data/hora", "username": "Usuário", "action": "Ação", "details": "Detalhes"
            }), use_container_width=True, hide_index=True)


# -----------------------------
# Navegação (barra lateral)
# -----------------------------
if LOGO_SIDEBAR.exists():
    st.logo(str(LOGO_SIDEBAR))

role = CURRENT_USER.get("role")
sections = {
    "Consulta": [
        st.Page(page_painel, title="Painel", icon=":material/dashboard:", url_path="painel", default=True),
        st.Page(page_kanban, title="Kanban", icon=":material/view_kanban:", url_path="kanban"),
        st.Page(page_historico, title="Histórico", icon=":material/history:", url_path="historico"),
    ],
}
operacao = []
if role in ("admin", "operator"):
    operacao += [
        st.Page(page_novo_pedido, title="Novo pedido", icon=":material/add_box:", url_path="novo-pedido"),
        st.Page(page_vincular, title="Vincular NFs", icon=":material/link:", url_path="vincular"),
    ]
if can_edit_links():
    operacao.append(st.Page(page_editar_vinculos, title="Editar vínculos", icon=":material/edit_note:", url_path="editar-vinculos"))
if user_can("can_edit_freight") or user_can("can_edit_start_date"):
    operacao.append(st.Page(page_datas, title="Datas", icon=":material/event:", url_path="datas"))
if role in ("admin", "operator"):
    operacao.append(st.Page(page_importar, title="Importar rastreio", icon=":material/upload_file:", url_path="importar"))
if user_can("can_delete_records"):
    operacao.append(st.Page(page_excluir, title="Excluir registros", icon=":material/delete:", url_path="excluir"))
if operacao:
    sections["Operação"] = operacao
conta = [st.Page(page_minha_senha, title="Minha senha", icon=":material/key:", url_path="minha-senha")]
if role == "admin":
    conta.append(st.Page(page_usuarios, title="Administração", icon=":material/admin_panel_settings:", url_path="administracao"))
sections["Conta"] = conta

nav = st.navigation(sections)

with st.sidebar:
    st.divider()
    st.markdown(
        f'<div class="zf-usercard"><div class="nm">{html.escape(CURRENT_USER.get("full_name") or CURRENT_USER.get("username") or "")}</div>'
        f'<div class="rl">@{html.escape(str(CURRENT_USER.get("username") or ""))} · {html.escape(ROLE_LABELS.get(role, role or ""))}</div></div>',
        unsafe_allow_html=True,
    )
    b1, b2 = st.columns(2)
    if b1.button("Atualizar", icon=":material/refresh:", use_container_width=True):
        invalidate_cache()
        st.rerun()
    if b2.button("Sair", icon=":material/logout:", use_container_width=True):
        audit("LOGOUT", "Logout realizado.")
        try:
            DB.auth.sign_out()
        except Exception:
            pass
        clear_session()
        st.rerun()

nav.run()
