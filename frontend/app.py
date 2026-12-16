from pathlib import Path
import streamlit as st
import api_client as api
from components.auth_session import logout, restore, sync_cookie
from components.ui import dashboard, esc

st.set_page_config(page_title="RelayMind", page_icon=":material/hub:", layout="wide", initial_sidebar_state="expanded")
s = st.session_state
restore()  # stay logged in after a page refresh
sync_cookie()
auth = s.get("auth")
role = auth["user"]["role"] if auth else "guest"
forced = auth and auth["user"]["must_change_password"]
spec = {
    "login": ("login", "Log in", "login"),
    "setup": ("setup_account", "Set up account", "how_to_reg"),
    "register": ("register", "Register", "domain_add"),
    "demo": ("demo", "Try the demo", "play_circle"),
    "password": ("change_password", "Change password", "lock"),
    "home": ("admin_home" if role == "admin" else dashboard, "Dashboard", "dashboard"),
    "members": ("admin_members", "Members", "group"),
    "expert": ("expert_home", "Expert workspace", "mic"),
    "sessions": ("sessions", "My sessions", "history"),
    "ask": ("successor_home", "Ask RelayMind", "forum"),
    "map": ("3_Knowledge_Map", "Knowledge map", "hub"),
    "account": ("change_password", "Account", "person"),
}
keys = {"guest": ["login", "setup", "register", "demo"], "admin": ["home","members","ask","map"],
        "expert": ["home","expert","sessions","ask","map"], "successor": ["home","ask","map"]}[role]
if forced:
    keys = ["password"]
elif auth and not auth["organization"]["is_demo"]:
    keys.append("account")
routes = {}
for k in keys:
    source, title, icon = spec[k]
    routes[k] = st.Page(f"pages/{source}.py" if isinstance(source, str) else source,
                        title=title, icon=f":material/{icon}:", url_path=k, default=k == keys[0])
s.routes = routes
current = st.navigation(list(routes.values()), position="hidden")
if s.pop("home", False) and current.url_path:
    st.switch_page(routes[keys[0]])
with st.sidebar:
    st.html(f'<div class="brand"><b>R</b><div>RelayMind<small>{role.title() if auth else "Knowledge handover"}</small></div></div>')
    for k, page in routes.items():
        with st.container(key="nav_"+k if current.url_path != page.url_path else "selected"):
            st.page_link(page)
    st.divider()
    if auth:
        st.text(auth["organization"]["name"])
        st.caption(auth["department"]["label"])
        if auth["organization"]["is_demo"]:
            st.badge("Offline demo" if api.offline() else "Demo organization", color="orange")
        st.write(auth["user"]["name"])
        if st.button("Log out", width="stretch", icon=":material/logout:"):
            logout()
    dark = st.toggle("Dark theme", key="dark", value=s.get("theme_pref", False))
    if not api.offline() and (auth or current.url_path == "demo"):
        try:
            status = api.health()
            s.unavailable = False
            if status["status"] == "ok":
                st.badge("Connected", color="green")
            else:
                st.badge("Degraded · " + ", ".join(status.get("errors", {})), color="orange")
        except api.BackendError:
            s.unavailable = True
            st.caption("●  Server unavailable")
        if st.button("Refresh", icon=":material/refresh:", width="stretch"):
            api.refresh()
            st.rerun()

css = Path(__file__).with_name("style.css").read_text(encoding="utf8")
palette = ("#0c0e14","#161923","#f3f5fb","#a9b1c3","#303545") if dark else (
    "#f4f5f7","#fff","#111827","#667085","#e1e5eb")
css += ":root{" + "".join(f"--{k}:{v};" for k,v in zip(("bg","card","ink","muted","line"),palette)) + "}"
if dark:
    css += """
    .stMain :is(h1,h2,h3,h4,label,summary,p,[data-testid=stPageLink-NavLink],.stTabs [role=tab]){color:var(--ink)}
    .stMain button p,.stMain [data-baseweb=select] p,.stMain [data-testid=stAlert] p{color:inherit}
    .stMain button[kind=primary],.stMain button[kind=primaryFormSubmit]{background:#b0ef37;color:#101827}
    .stMain button[kind=secondary],.stMain button[kind=secondaryFormSubmit]{background:#252b38;color:white}
    .stMain button:is([kind=primary],[kind=primaryFormSubmit]) p{color:#111827!important}
    .stMain [data-baseweb=textarea],.stMain [data-baseweb=input],.stMain [data-baseweb=select]>div{background:#242b39!important;color:white!important}
    .stMain [data-baseweb=base-input],.stMain textarea,.stMain [data-baseweb=input] input{background:#242b39!important;color:white!important;-webkit-text-fill-color:white}
    .stMain [data-testid=stCaptionContainer]{opacity:1!important}
    .stMain [data-baseweb=select] svg{fill:white}
    .stMain [data-testid=stCaptionContainer] p{color:#ccd2de!important}
    .stMain textarea::placeholder,.stMain input::placeholder{color:#bec6d6!important;-webkit-text-fill-color:#bec6d6}
    .stMain .tile:first-child{background:#222a3f}
    .stMain [data-testid=stAlert]{background:#283344;color:white}
    .stMain [data-baseweb=select],.stMain input,.stMain textarea{color:#111827}
    """
st.html("<style>" + css + "</style>")
if notice := s.pop("notice", ""):
    st.toast(notice)
if auth:
    st.html(f'<div class="crumb">{esc(auth["organization"]["name"])} &nbsp; / &nbsp; {esc(current.title)} &nbsp; · &nbsp; {esc(auth["user"]["name"])}</div>')
try:
    current.run()
except api.BackendError as exc:
    if exc.status == 401 and auth and str(exc) != "Your current password is incorrect.":
        logout("Please log in again.")
    st.error(str(exc))
