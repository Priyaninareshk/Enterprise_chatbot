import os

import requests
import streamlit as st

st.set_page_config(page_title="Enterprise Knowledge Assistant", page_icon="💼", layout="wide")

BASE_DEFAULT = os.getenv("API_BASE_URL", "http://127.0.0.1:8000")
DEPARTMENTS = ["HR", "Finance", "IT", "Sales"]

st.markdown(
    """
    <style>
      @import url('https://fonts.googleapis.com/css2?family=Manrope:wght@500;600;700;800&display=swap');

      html, body, [class*="css"] {
        font-family: 'Manrope', sans-serif;
      }

      .stApp {
        background:
          radial-gradient(circle at 8% 12%, rgba(255, 255, 255, 0.95), transparent 45%),
          radial-gradient(circle at 90% 4%, rgba(202, 233, 255, 0.45), transparent 42%),
          linear-gradient(150deg, #f4f8fc 0%, #eef5fb 42%, #f5fbf7 100%);
      }
      .block-container {
        padding-top: 1.4rem;
      }
      .hero {
        padding: 1.35rem 1.45rem;
        border-radius: 18px;
        background: linear-gradient(120deg, #0d3a63 0%, #165f78 50%, #2a8c6e 100%);
        color: white;
        box-shadow: 0 14px 34px rgba(13, 58, 99, 0.24);
      }
      .card {
        border: 1px solid #d3e2ef;
        background: #ffffff;
        border-radius: 14px;
        padding: 0.85rem 0.95rem;
        min-height: 90px;
      }
      .label {
        font-size: 0.74rem;
        color: #627a90;
        text-transform: uppercase;
        letter-spacing: 0.08rem;
      }
      .value {
        margin-top: 0.26rem;
        font-size: 1.35rem;
        color: #123f62;
        font-weight: 800;
      }
      .panel {
        border-radius: 14px;
        background: rgba(255, 255, 255, 0.78);
        border: 1px solid #d6e3ef;
        box-shadow: 0 8px 18px rgba(24, 71, 114, 0.08);
        padding: 0.95rem 1rem;
      }
      .status-pill {
        display: inline-block;
        padding: 0.16rem 0.5rem;
        border-radius: 999px;
        font-size: 0.74rem;
        font-weight: 700;
      }
      .status-online {
        color: #0b6d3e;
        background: #dff7ea;
        border: 1px solid #9ce3bc;
      }
      .status-offline {
        color: #92400e;
        background: #fff1e2;
        border: 1px solid #fdc088;
      }
      .stTabs [data-baseweb="tab-list"] {
        gap: 0.5rem;
      }
      .stTabs [data-baseweb="tab"] {
        border-radius: 10px;
        background: #edf3f9;
        padding: 0.45rem 0.85rem;
      }
      .stDataFrame {
        border: 1px solid #d6e3ef;
        border-radius: 12px;
        overflow: hidden;
      }
    </style>
    """,
    unsafe_allow_html=True,
)

if "api_base_url" not in st.session_state:
    st.session_state.api_base_url = BASE_DEFAULT
if "auth" not in st.session_state:
    st.session_state.auth = None
if "messages" not in st.session_state:
    st.session_state.messages = []
if "departments" not in st.session_state:
    st.session_state.departments = DEPARTMENTS


def api_call(method: str, path: str, **kwargs):
    base = st.session_state.api_base_url.rstrip("/")
    response = requests.request(method, f"{base}{path}", timeout=120, **kwargs)
    response.raise_for_status()
    return response.json()


def logout():
    auth = st.session_state.auth
    if auth:
        try:
            api_call("POST", "/auth/logout", data={"token": auth["token"]})
        except Exception:
            pass
    st.session_state.auth = None
    st.session_state.messages = []


def load_departments():
    try:
        data = api_call("GET", "/departments")
        items = data.get("departments", [])
        if items:
            st.session_state.departments = items
    except Exception:
        st.session_state.departments = DEPARTMENTS


st.sidebar.title("Control Center")
st.sidebar.text_input("API Base URL", key="api_base_url")

if not st.session_state.auth:
    st.markdown('<div class="hero"><h2 style="margin:0;">Enterprise Knowledge Assistant</h2><p style="margin:0.4rem 0 0 0;">Professional internal assistant for policy Q&A and admin operations.</p></div>', unsafe_allow_html=True)
    st.write("")

    col1, col2 = st.columns([1.2, 1])
    with col1:
        st.markdown("<div class='panel'>", unsafe_allow_html=True)
        st.subheader("Sign In")
        with st.form("login_form"):
            username = st.text_input("Username")
            password = st.text_input("Password", type="password")
            submit = st.form_submit_button("Login")

        if submit:
            try:
                auth = api_call("POST", "/auth/login", data={"username": username, "password": password})
                st.session_state.auth = auth
                st.rerun()
            except Exception as exc:
                st.error(f"Login failed: {exc}")
        st.markdown("</div>", unsafe_allow_html=True)

    with col2:
        st.markdown("<div class='panel'>", unsafe_allow_html=True)
        st.subheader("Quick Access")
        st.info("Demo credentials:\n- admin/admin123\n- hr_user/user123\n- finance_user/user123\n- it_user/user123")
        st.caption("Admins can manage users, documents, departments, and indexing from one workspace.")
        st.markdown("</div>", unsafe_allow_html=True)

else:
    auth = st.session_state.auth
    role = auth["role"]
    username = auth["username"]

    st.sidebar.success(f"Signed in: {username} ({role})")
    if st.sidebar.button("Logout", use_container_width=True):
        logout()
        st.rerun()

    if role == "admin":
        page = st.sidebar.radio("Workspace", ["Admin", "Chatbot"], index=0)
    else:
        page = st.sidebar.radio("Workspace", ["Chatbot"], index=0)

    load_departments()

    if page == "Chatbot":
        st.markdown('<div class="hero"><h2 style="margin:0;">Chatbot Workspace</h2><p style="margin:0.4rem 0 0 0;">Ask department-specific questions and review trusted citations.</p></div>', unsafe_allow_html=True)
        st.write("")

        top_left, top_mid, top_right = st.columns([1.5, 1, 1])
        with top_left:
            if role == "admin":
                selected_role = st.selectbox("Department", st.session_state.departments, index=0)
            else:
                selected_role = auth.get("department", "HR")
                st.markdown(f"<div class='card'><div class='label'>Department</div><div class='value'>{selected_role}</div></div>", unsafe_allow_html=True)
        with top_mid:
            st.markdown(f"<div class='card'><div class='label'>Messages</div><div class='value'>{len(st.session_state.messages)}</div></div>", unsafe_allow_html=True)
        with top_right:
            st.markdown("<div class='card'><div class='label'>Session</div><div class='value'>Active</div></div>", unsafe_allow_html=True)

        for msg in st.session_state.messages:
            with st.chat_message(msg["role"]):
                st.markdown(msg["content"])
                if msg.get("citations"):
                    with st.expander("Citations"):
                        for idx, item in enumerate(msg["citations"], start=1):
                            st.write(
                                f"{idx}. source={item.get('source')} | page={item.get('page')} | "
                                f"chunk={item.get('chunk')} | department={item.get('department')}"
                            )

        with st.form("ask_form", clear_on_submit=True):
            query = st.text_input("Ask your question")
            send = st.form_submit_button("Send", use_container_width=True)

        if send and query.strip():
            st.session_state.messages.append({"role": "user", "content": query.strip()})
            try:
                data = api_call(
                    "GET",
                    "/ask/detailed",
                    params={"query": query.strip(), "role": selected_role, "token": auth["token"]},
                )
                st.session_state.messages.append(
                    {"role": "assistant", "content": data.get("answer", "No answer returned"), "citations": data.get("citations", [])}
                )
                st.rerun()
            except Exception as exc:
                st.session_state.messages.append(
                    {"role": "assistant", "content": f"Request failed: {exc}", "citations": []}
                )
                st.rerun()

        if st.button("Clear Chat History"):
            st.session_state.messages = []
            st.rerun()

    elif page == "Admin":
        st.markdown('<div class="hero"><h2 style="margin:0;">Admin Control Center</h2><p style="margin:0.4rem 0 0 0;">Manage users, documents, and indexing with operational visibility.</p></div>', unsafe_allow_html=True)
        st.write("")

        token = auth["token"]
        tab_dashboard, tab_upload, tab_manage, tab_users = st.tabs(
            ["Dashboard", "Upload Documents", "Manage Documents", "Users"]
        )

        with tab_dashboard:
            try:
                stats = api_call("GET", "/admin/dashboard", params={"token": token})
                c1, c2, c3 = st.columns(3)
                c1.markdown(f"<div class='card'><div class='label'>Documents</div><div class='value'>{stats.get('documents_count', 0)}</div></div>", unsafe_allow_html=True)
                c2.markdown(f"<div class='card'><div class='label'>Users</div><div class='value'>{stats.get('users_count', 0)}</div></div>", unsafe_allow_html=True)
                cache_text = "Online" if stats.get("cache_available", False) else "Offline"
                cache_status_class = "status-online" if cache_text == "Online" else "status-offline"
                c3.markdown(f"<div class='card'><div class='label'>Redis Cache</div><div class='value'><span class='status-pill {cache_status_class}'>{cache_text}</span></div></div>", unsafe_allow_html=True)
                st.caption("Departments: " + ", ".join(stats.get("departments", [])))

                with st.form("create_department_form"):
                    new_dept = st.text_input("Add Department")
                    create_dept = st.form_submit_button("Create Department")
                if create_dept and new_dept.strip():
                    try:
                        api_call("POST", "/create/", data={"token": token, "department": new_dept.strip()})
                        st.success(f"Department '{new_dept.strip()}' created")
                        load_departments()
                    except Exception as exc:
                        st.error(f"Create department failed: {exc}")
            except Exception as exc:
                st.error(f"Failed to load dashboard: {exc}")

        with tab_upload:
            department = st.selectbox("Department", st.session_state.departments, index=0)
            files = st.file_uploader("Upload PDF files", type=["pdf"], accept_multiple_files=True)

            col_upload, col_reindex = st.columns(2)
            with col_upload:
                if st.button("Upload Selected Files", use_container_width=True):
                    if not files:
                        st.warning("Select one or more PDF files first")
                    else:
                        uploaded = 0
                        for file in files:
                            try:
                                api_call(
                                    "POST",
                                    "/admin/upload",
                                    data={"token": token, "department": department},
                                    files={"file": (file.name, file.getvalue(), "application/pdf")},
                                )
                                uploaded += 1
                            except Exception as exc:
                                st.error(f"Failed to upload {file.name}: {exc}")
                        if uploaded:
                            st.success(f"Uploaded {uploaded} file(s)")

            with col_reindex:
                if st.button("Reindex Documents", use_container_width=True):
                    try:
                        result = api_call("POST", "/admin/reindex", data={"token": token})
                        st.success(f"{result.get('message')} | indexed_chunks={result.get('indexed_chunks')}")
                    except Exception as exc:
                        st.error(f"Reindex failed: {exc}")

        with tab_manage:
            try:
                docs = api_call("GET", "/admin/documents", params={"token": token}).get("documents", [])
                if not docs:
                    st.info("No documents found")
                else:
                    for item in docs:
                        col1, col2, col3 = st.columns([6, 2, 2])
                        with col1:
                            st.write(item["name"])
                        with col2:
                            st.caption(f"{item['size_bytes']} bytes")
                        with col3:
                            if st.button("Delete", key=f"del_{item['name']}", use_container_width=True):
                                try:
                                    api_call("DELETE", f"/admin/documents/{item['name']}", params={"token": token})
                                    st.success(f"Deleted {item['name']}")
                                    st.rerun()
                                except Exception as exc:
                                    st.error(f"Delete failed: {exc}")
            except Exception as exc:
                st.error(f"Failed to load documents: {exc}")

        with tab_users:
            st.subheader("Register New Account")
            with st.form("create_user_form"):
                new_username = st.text_input("Username")
                new_password = st.text_input("Password", type="password")
                new_role = st.selectbox("Role", ["user", "admin"], index=0)
                new_department = st.selectbox("Department", ["ALL", *st.session_state.departments], index=1)
                create_submit = st.form_submit_button("Create Account", use_container_width=True)

            if create_submit:
                try:
                    effective_department = "ALL" if new_role == "admin" else new_department
                    api_call(
                        "POST",
                        "/admin/users",
                        data={
                            "token": token,
                            "username": new_username,
                            "password": new_password,
                            "role": new_role,
                            "department": effective_department,
                        },
                    )
                    st.success(f"Account '{new_username}' created")
                except Exception as exc:
                    st.error(f"Create user failed: {exc}")

            st.subheader("Existing Users")
            try:
                users = api_call("GET", "/admin/users", params={"token": token}).get("users", [])
                if users:
                    st.dataframe(users, use_container_width=True, hide_index=True)
                else:
                    st.info("No users found")
            except Exception as exc:
                st.error(f"Failed to load users: {exc}")
