import streamlit as st
from streamlit_autorefresh import st_autorefresh
from curl_cffi import requests
from datetime import datetime, timedelta

# Configuración móvil
st.set_page_config(page_title="gachetoapuesta_APP", page_icon="⚽", layout="centered")

# Auto-refresco cada 60 segundos para tiempo real
st_autorefresh(interval=60000, key="live_refresh")

# --- ESTILO VISUAL OSCURO (FLASHSCORE + BET365) ---
st.markdown("""
<style>
    .stApp {
        background-color: #0b141a;
        color: #f0f2f5;
    }
    h1, h2, h3, p, span, div, label {
        color: #f0f2f5;
    }
    /* Botones principales */
    div.stButton > button {
        background-color: #16232b;
        color: #ffffff;
        border: 1px solid #263945;
        border-radius: 10px;
        font-weight: 600;
        padding: 0.45rem 0.6rem;
        transition: all 0.2s ease;
    }
    div.stButton > button:hover {
        background-color: #007b55;
        border-color: #00e676;
        color: #ffffff;
    }
    /* Tarjetas de resultados y estadísticas */
    .match-card {
        background-color: #132028;
        border-left: 4px solid #00e676;
        border-radius: 8px;
        padding: 10px 14px;
        margin-bottom: 6px;
    }
    .stat-row {
        background-color: #16232b;
        border-radius: 8px;
        padding: 8px 12px;
        margin-bottom: 6px;
        display: flex;
        justify-content: space-between;
        align-items: center;
        font-size: 0.92rem;
    }
    .badge-g { background: #00c853; color: #000; padding: 2px 7px; border-radius: 4px; font-weight: 800; font-size: 0.8rem; }
    .badge-e { background: #ffab00; color: #000; padding: 2px 7px; border-radius: 4px; font-weight: 800; font-size: 0.8rem; }
    .badge-p { background: #ff3d00; color: #fff; padding: 2px 7px; border-radius: 4px; font-weight: 800; font-size: 0.8rem; }
    .media-tag {
        color: #00e676;
        font-weight: 700;
        font-size: 0.85rem;
    }
    .player-img {
        width: 30px;
        height: 30px;
        border-radius: 50%;
        object-fit: cover;
        margin-right: 10px;
        vertical-align: middle;
        border: 1px solid #263945;
    }
    .vs-box {
        display: flex;
        align-items: center;
        justify-content: space-around;
        background: #132028;
        padding: 14px;
        border-radius: 12px;
        border: 1px solid #263945;
        margin-bottom: 14px;
    }
    /* Legibilidad de avisos y errores */
    div[data-testid="stAlert"] p, div[data-testid="stAlert"] div {
        color: #111111 !important;
    }
</style>
""", unsafe_allow_html=True)

BASE_URL = "https://api.sofascore.com/api/v1"
LEAGUES = {
    8: "LaLiga EA Sports",
    54: "LaLiga Hypermotion"
}

# --- FUNCIONES DE CONEXIÓN Y CACHÉ ---
BROWSER_HEADERS = {
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "es-ES,es;q=0.9,en;q=0.8",
    "Origin": "https://www.sofascore.com",
    "Referer": "https://www.sofascore.com/",
    "Sec-Fetch-Dest": "empty",
    "Sec-Fetch-Mode": "cors",
    "Sec-Fetch-Site": "same-site",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
}

def fetch_json(path):
    url = f"{BASE_URL}{path}"
    for profile in ("chrome120", "safari17_0", "chrome116"):
        try:
            session = requests.Session()
            r = session.get(url, headers=BROWSER_HEADERS, impersonate=profile, timeout=12)
            if r.status_code == 200:
                return r.json(), None
            last_err = f"HTTP {r.status_code}"
        except Exception as e:
            last_err = str(e)
    return None, last_err

@st.cache_data(ttl=45, show_spinner=False)
def get_fixtures_by_date(date_str):
    data, err = fetch_json(f"/sport/football/scheduled-events/{date_str}")
    if err:
        return [], err
    if not data or "events" not in data:
        return [], None
    partidos = []
    for ev in data["events"]:
        unique_tid = ev.get("tournament", {}).get("uniqueTournament", {}).get("id")
        if unique_tid not in LEAGUES:
            continue
        status_type = ev.get("status", {}).get("type", "")
        if status_type in ("finished", "canceled", "postponed"):
            continue
        partidos.append(ev)
    return partidos, None

@st.cache_data(ttl=120, show_spinner=False)
def get_event_odds(event_id):
    data, _ = fetch_json(f"/event/{event_id}/odds/1/all")
    return data

@st.cache_data(ttl=7200, show_spinner=False)
def get_team_last_matches(team_id, n_matches=5):
    data, _ = fetch_json(f"/team/{team_id}/events/last/0")
    if not data or "events" not in data:
        return []
    finished = [e for e in data["events"] if e.get("status", {}).get("type") == "finished"]
    last_n = finished[-n_matches:]
    last_n.reverse()
    return last_n

@st.cache_data(ttl=86400, show_spinner=False)
def get_event_stats(event_id):
    data, _ = fetch_json(f"/event/{event_id}/statistics")
    return data

@st.cache_data(ttl=86400, show_spinner=False)
def get_event_lineups(event_id):
    data, _ = fetch_json(f"/event/{event_id}/lineups")
    return data

def frac_to_dec(frac_str):
    try:
        if "/" in str(frac_str):
            num, den = str(frac_str).split("/")
            return round((float(num) / float(den)) + 1.0, 2)
        return round(float(frac_str), 2)
    except Exception:
        return None


# --- ESTADO ---
if "selected_match_id" not in st.session_state:
    st.session_state.selected_match_id = None
if "vista" not in st.session_state:
    st.session_state.vista = "ultimos"

# --- CABECERA ---
col_title, col_btn = st.columns([3, 1])
with col_title:
    st.markdown("<h1 style='margin-bottom:0; color:#00e676;'>⚽ gachetoapuesta_APP</h1>", unsafe_allow_html=True)
with col_btn:
    st.write("")
    if st.button("🔄 Live", use_container_width=True):
        st.cache_data.clear()
        st.rerun()

st.caption(f"⚡ Tiempo real (60s) | Sincronizado: {datetime.now().strftime('%H:%M:%S')}")

# Controles superiores: Fecha + Selector Últimos 5 / 10
f_col, n_col = st.columns([2, 1])
with f_col:
    dates = [(datetime.now() + timedelta(days=i)).strftime("%Y-%m-%d") for i in range(8)]
    selected_date = st.selectbox("📅 Fecha:", dates)
with n_col:
    n_matches = st.radio("📊 Analizar:", [5, 10], horizontal=True, format_func=lambda x: f"Úl. {x}")

with st.spinner("Cargando partidos..."):
    fixtures, error_msg = get_fixtures_by_date(selected_date)

if error_msg:
    st.error(f"Error al conectar ({error_msg}). Puede ser un bloqueo temporal de IP en la nube.")
    st.stop()

if not fixtures:
    st.info("No hay partidos pendientes o en juego de LaLiga EA Sports / Hypermotion en esta fecha.")
    st.stop()

# --- TARJETAS CLICABLES DE PARTIDOS ---
st.markdown("### 🏟️ Partidos disponibles")
for ev in fixtures:
    ev_id = ev["id"]
    ts = ev.get("startTimestamp", 0)
    status_type = ev.get("status", {}).get("type", "")
    is_live = status_type == "inprogress"
    if is_live:
        h_s = ev.get("homeScore", {}).get("current", 0)
        a_s = ev.get("awayScore", {}).get("current", 0)
        estado = f"🔴 LIVE {h_s}-{a_s}"
    else:
        estado = datetime.fromtimestamp(ts).strftime("%H:%M") if ts else "--:--"
    liga = LEAGUES[ev["tournament"]["uniqueTournament"]["id"]].replace("LaLiga ", "")
    label = f"{estado}  |  {liga}  •  {ev['homeTeam']['name']}  vs  {ev['awayTeam']['name']}"
    if st.button(label, key=f"fx_{ev_id}", use_container_width=True):
        st.session_state.selected_match_id = ev_id

# Partido seleccionado (por defecto el primero de la lista)
match = next((e for e in fixtures if e["id"] == st.session_state.selected_match_id), fixtures[0])
home_team = match["homeTeam"]
away_team = match["awayTeam"]

st.divider()

# --- CABECERA VISUAL CON ESCUDOS ---
h_logo = f"https://api.sofascore.app/api/v1/team/{home_team['id']}/image"
a_logo = f"https://api.sofascore.app/api/v1/team/{away_team['id']}/image"

st.markdown(f"""
<div class="vs-box">
    <div style="text-align:center; width:40%;">
        <img src="{h_logo}" width="52" onerror="this.style.display='none'" style="border-radius:6px; margin-bottom:6px;"><br>
        <span style="font-weight:700; font-size:0.95rem;">{home_team['name']}</span>
    </div>
    <div style="font-size:1.4rem; font-weight:900; color:#00e676;">VS</div>
    <div style="text-align:center; width:40%;">
        <img src="{a_logo}" width="52" onerror="this.style.display='none'" style="border-radius:6px; margin-bottom:6px;"><br>
        <span style="font-weight:700; font-size:0.95rem;">{away_team['name']}</span>
    </div>
</div>
""", unsafe_allow_html=True)

# --- BOTONES DE ESTADÍSTICAS ---
c1, c2, c3 = st.columns(3)
with c1:
    if st.button("📋 Últimos", use_container_width=True):
        st.session_state.vista = "ultimos"
with c2:
    if st.button("🚩 Córners", use_container_width=True):
        st.session_state.vista = "corners"
with c3:
    if st.button("🟨 Tarjetas", use_container_width=True):
        st.session_state.vista = "tarjetas"

c4, c5, c6 = st.columns(3)
with c4:
    if st.button("🤕 F. Recib.", use_container_width=True):
        st.session_state.vista = "wasFouled"
with c5:
    if st.button("🛑 F. Comet.", use_container_width=True):
        st.session_state.vista = "fouls"
with c6:
    if st.button("🎯 Remates", use_container_width=True):
        st.session_state.vista = "onTargetScoringAttempt"

if st.button("💰 Cuotas Bet365 & Análisis (1X2 / Goles)", use_container_width=True):
    st.session_state.vista = "cuotas"

st.write("")

# --- FUNCIONES DE RENDERIZADO ---
def render_ultimos(team):
    matches = get_team_last_matches(team["id"], n_matches)
    if not matches:
        st.info("Sin partidos recientes.")
        return
    for m in matches:
        h_g = m.get("homeScore", {}).get("current", 0)
        a_g = m.get("awayScore", {}).get("current", 0)
        is_home = m["homeTeam"]["id"] == team["id"]
        if h_g == a_g:
            badge = "<span class='badge-e'>E</span>"
        elif (is_home and h_g > a_g) or (not is_home and a_g > h_g):
            badge = "<span class='badge-g'>G</span>"
        else:
            badge = "<span class='badge-p'>P</span>"
        st.markdown(
            f"<div class='match-card'>{badge} &nbsp; {m['homeTeam']['name']} <b>{h_g} - {a_g}</b> {m['awayTeam']['name']}</div>",
            unsafe_allow_html=True
        )

def render_corners(team):
    matches = get_team_last_matches(team["id"], n_matches)
    if not matches:
        st.info("Sin datos de córners.")
        return
    for m in matches:
        stats = get_event_stats(m["id"])
        ch, ca = "-", "-"
        if stats and "statistics" in stats:
            all_p = next((p for p in stats["statistics"] if p.get("period") == "ALL"), None)
            if all_p:
                for g in all_p.get("groups", []):
                    for item in g.get("statisticsItems", []):
                        if item.get("name") == "Corner kicks":
                            ch, ca = item.get("home", "-"), item.get("away", "-")
        st.markdown(
            f"<div class='stat-row'><span>{m['homeTeam']['name']} vs {m['awayTeam']['name']}</span><span class='media-tag'>🚩 {ch} - {ca}</span></div>",
            unsafe_allow_html=True
        )

def render_player_stat(team, stat_key):
    matches = get_team_last_matches(team["id"], n_matches)
    totals, played, player_ids = {}, {}, {}
    for m in matches:
        lineups = get_event_lineups(m["id"])
        if not lineups:
            continue
        side = "home" if m["homeTeam"]["id"] == team["id"] else "away"
        for p in lineups.get(side, {}).get("players", []):
            p_info = p.get("player", {})
            name = p_info.get("name", "Desconocido")
            player_ids[name] = p_info.get("id")
            st_p = p.get("statistics", {})
            if st_p.get("minutesPlayed", 0) or st_p.get(stat_key, 0):
                played[name] = played.get(name, 0) + 1
            val = st_p.get(stat_key, 0) or 0
            if val > 0:
                totals[name] = totals.get(name, 0) + val
    if not totals:
        st.info("Sin registros en estos partidos.")
        return
    for name, count in sorted(totals.items(), key=lambda x: x[1], reverse=True):
        pj = max(played.get(name, 1), 1)
        avg = count / pj
        pid = player_ids.get(name)
        img_html = (
            f"<img src='https://api.sofascore.app/api/v1/player/{pid}/image' "
            f"class='player-img' onerror=\"this.style.display='none'\">"
        ) if pid else ""
        st.markdown(
            f"<div class='stat-row'><span>{img_html}<b>{name}</b></span>"
            f"<span class='media-tag'>{count} total | {avg:.1f}/part.</span></div>",
            unsafe_allow_html=True
        )

def render_tarjetas(team):
    matches = get_team_last_matches(team["id"], n_matches)
    cards, player_ids = {}, {}
    for m in matches:
        lineups = get_event_lineups(m["id"])
        if not lineups:
            continue
        side = "home" if m["homeTeam"]["id"] == team["id"] else "away"
        for p in lineups.get(side, {}).get("players", []):
            p_info = p.get("player", {})
            name = p_info.get("name", "Desconocido")
            player_ids[name] = p_info.get("id")
            st_p = p.get("statistics", {})
            y = st_p.get("yellowCards", 0) or 0
            r = st_p.get("redCards", 0) or 0
            if y > 0 or r > 0:
                py, pr = cards.get(name, (0, 0))
                cards[name] = (py + y, pr + r)
    if not cards:
        st.info("Sin tarjetas registradas.")
        return
    for name, (y, r) in sorted(cards.items(), key=lambda x: (x[1][0] + x[1][1]*2), reverse=True):
        pid = player_ids.get(name)
        img_html = (
            f"<img src='https://api.sofascore.app/api/v1/player/{pid}/image' "
            f"class='player-img' onerror=\"this.style.display='none'\">"
        ) if pid else ""
        txt = f"🟨 {y}" + (f" &nbsp; 🟥 {r}" if r > 0 else "")
        st.markdown(
            f"<div class='stat-row'><span>{img_html}<b>{name}</b></span><span class='media-tag'>{txt}</span></div>",
            unsafe_allow_html=True
        )

def mostrar_cuotas():
    st.subheader("💰 Cuotas en Tiempo Real (Bet365)")
    odds_data = get_event_odds(match["id"])
    if not odds_data or "markets" not in odds_data:
        st.info("No hay cuotas disponibles para este partido ahora mismo.")
        return
    for market in odds_data["markets"]:
        m_name = market.get("marketName", "")
        if m_name in ("Full time", "Match goals", "Both teams to score"):
            st.markdown(f"**{m_name}**")
            choices = market.get("choices", [])
            cols = st.columns(len(choices) if choices else 1)
            for idx, ch in enumerate(choices):
                dec = frac_to_dec(ch.get("fractionalValue"))
                prob = round((1 / dec) * 100, 1) if dec and dec > 0 else 0
                with cols[idx]:
                    st.metric(
                        label=ch.get("name", "-"),
                        value=f"{dec:.2f}" if dec else "-",
                        delta=f"{prob}% prob.",
                        delta_color="off"
                    )

# --- MOSTRAR VISTA SELECCIONADA ---
vista = st.session_state.vista
with st.spinner("Cargando datos..."):
    if vista == "cuotas":
        mostrar_cuotas()
    else:
        tab_home, tab_away = st.tabs([f"🏠 {home_team['name']}", f"✈️ {away_team['name']}"])
        with tab_home:
            if vista == "ultimos":
                render_ultimos(home_team)
            elif vista == "corners":
                render_corners(home_team)
            elif vista == "tarjetas":
                render_tarjetas(home_team)
            else:
                render_player_stat(home_team, vista)
        with tab_away:
            if vista == "ultimos":
                render_ultimos(away_team)
            elif vista == "corners":
                render_corners(away_team)
            elif vista == "tarjetas":
                render_tarjetas(away_team)
            else:
                render_player_stat(away_team, vista)
