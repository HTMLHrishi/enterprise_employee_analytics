from datetime import date, timedelta
import inspect
import re
import pandas as pd
import streamlit as st
import plotly.express as px
from src.db_manager import DatabaseManager
from src.models import Employee
from src.services import EmployeeManager, AnalyticsService

st.set_page_config(
    page_title="Enterprise People & Performance Analytics",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ==============================================================================
# EXECUTIVE SAAS UI STYLING & SELF-CONTAINED INDIGO THEME
# ==============================================================================
st.markdown(
    """
    <style>
        #MainMenu { visibility: hidden; }
        footer { visibility: hidden; }
        header[data-testid="stHeader"] {
            background: transparent;
        }
        .block-container {
            padding-top: 2.5rem;
            padding-bottom: 3rem;
            max-width: 1420px;
        }

        /* Self-Contained Indigo Brand Theme */
        div.stButton > button[kind="primary"],
        div[data-testid="stFormSubmitButton"] > button[kind="primary"],
        div[data-testid="stFormSubmitButton"] > button {
            background-color: #6366f1 !important;
            border-color: #6366f1 !important;
            color: #ffffff !important;
        }
        div.stButton > button[kind="primary"]:hover,
        div[data-testid="stFormSubmitButton"] > button[kind="primary"]:hover,
        div[data-testid="stFormSubmitButton"] > button:hover {
            background-color: #4f46e5 !important;
            border-color: #4f46e5 !important;
            color: #ffffff !important;
        }
        div.stButton > button[kind="primary"]:focus,
        div[data-testid="stFormSubmitButton"] > button:focus {
            box-shadow: 0 0 0 0.2rem rgba(99, 102, 241, 0.35) !important;
        }
        div.stButton > button[kind="secondary"]:hover {
            border-color: #6366f1 !important;
            color: #818cf8 !important;
        }
        [data-baseweb="input"]:focus-within,
        [data-baseweb="select"] > div:focus-within {
            border-color: #6366f1 !important;
            box-shadow: 0 0 0 1px #6366f1 !important;
        }
        [data-testid="stTabs"] button[aria-selected="true"] {
            color: #818cf8 !important;
        }
        [data-testid="stTabs"] [data-baseweb="tab-highlight"] {
            background-color: #6366f1 !important;
        }

        /* Sidebar Styling */
        section[data-testid="stSidebar"] {
            border-right: 1px solid rgba(148, 163, 184, 0.16);
        }
        section[data-testid="stSidebar"] .block-container {
            padding-top: 1.4rem;
        }
        .sidebar-brand {
            padding: 1rem 1.05rem;
            border-radius: 14px;
            background: linear-gradient(135deg, rgba(99, 102, 241, 0.18), rgba(14, 165, 233, 0.10));
            border: 1px solid rgba(99, 102, 241, 0.30);
            margin-bottom: 1.15rem;
        }
        .sidebar-brand-title {
            font-size: 1.08rem;
            font-weight: 700;
            letter-spacing: -0.01em;
            margin: 0;
        }
        .sidebar-brand-sub {
            opacity: 0.72;
            font-size: 0.78rem;
            margin-top: 0.2rem;
        }
        .sidebar-section-label {
            font-size: 0.72rem;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.08em;
            opacity: 0.6;
            margin: 0.4rem 0 0.5rem 0.2rem;
        }

        /* Top Header & User Profile Pill */
        .page-header-title {
            font-size: 1.55rem;
            font-weight: 800;
            letter-spacing: -0.025em;
            line-height: 1.2;
            margin: 0;
        }
        .page-header-sub {
            opacity: 0.72;
            font-size: 0.86rem;
            margin-top: 0.25rem;
        }
        .user-pill {
            display: flex;
            flex-direction: column;
            align-items: flex-end;
            justify-content: center;
            line-height: 1.35;
        }
        .user-pill .name {
            font-weight: 650;
            font-size: 0.94rem;
        }
        .user-pill .meta {
            opacity: 0.75;
            font-size: 0.79rem;
        }
        .role-badge {
            display: inline-block;
            padding: 0.12rem 0.55rem;
            border-radius: 999px;
            font-size: 0.7rem;
            font-weight: 700;
            letter-spacing: 0.03em;
            background: rgba(99, 102, 241, 0.18);
            color: #a5b4fc;
            border: 1px solid rgba(99, 102, 241, 0.38);
            margin-left: 0.35rem;
        }
        .role-badge.analyst {
            background: rgba(16, 185, 129, 0.15);
            color: #34d399;
            border-color: rgba(16, 185, 129, 0.35);
        }

        /* Executive KPI Cards */
        .kpi-card {
            background: var(--secondary-background-color);
            border: 1px solid rgba(148, 163, 184, 0.18);
            border-radius: 14px;
            padding: 1.15rem 1.25rem;
            position: relative;
            overflow: hidden;
            transition: transform 0.18s ease, box-shadow 0.18s ease, border-color 0.18s ease;
        }
        .kpi-card:hover {
            transform: translateY(-2px);
            border-color: rgba(99, 102, 241, 0.45);
            box-shadow: 0 8px 24px rgba(15, 23, 42, 0.18);
        }
        .kpi-card::before {
            content: "";
            position: absolute;
            top: 0;
            left: 0;
            width: 4px;
            height: 100%;
            background: var(--accent, #6366f1);
        }
        .kpi-top {
            display: flex;
            align-items: center;
            justify-content: space-between;
            margin-bottom: 0.55rem;
        }
        .kpi-label {
            font-size: 0.78rem;
            font-weight: 650;
            text-transform: uppercase;
            letter-spacing: 0.04em;
            opacity: 0.72;
        }
        .kpi-icon {
            font-size: 1.05rem;
            padding: 0.25rem 0.5rem;
            border-radius: 8px;
            background: rgba(148, 163, 184, 0.12);
        }
        .kpi-value {
            font-size: 1.7rem;
            font-weight: 800;
            letter-spacing: -0.02em;
            line-height: 1.15;
        }
        .kpi-foot {
            font-size: 0.76rem;
            opacity: 0.65;
            margin-top: 0.4rem;
        }

        /* Contextual Employee Profile Snapshot Card */
        .emp-snapshot {
            display: flex;
            flex-wrap: wrap;
            align-items: center;
            justify-content: space-between;
            gap: 1rem;
            padding: 1rem 1.25rem;
            border-radius: 14px;
            background: linear-gradient(135deg, rgba(99, 102, 241, 0.10), rgba(15, 23, 42, 0.25));
            border: 1px solid rgba(99, 102, 241, 0.28);
            margin: 0.5rem 0 1rem 0;
        }
        .emp-identity {
            display: flex;
            align-items: center;
            gap: 0.85rem;
        }
        .emp-avatar {
            width: 44px;
            height: 44px;
            border-radius: 12px;
            background: rgba(99, 102, 241, 0.22);
            border: 1px solid rgba(99, 102, 241, 0.45);
            color: #c7d2fe;
            font-weight: 800;
            font-size: 1rem;
            display: flex;
            align-items: center;
            justify-content: center;
        }
        .emp-name {
            font-size: 1.05rem;
            font-weight: 750;
            line-height: 1.2;
        }
        .emp-sub {
            font-size: 0.8rem;
            opacity: 0.75;
            margin-top: 0.18rem;
        }
        .status-pill {
            display: inline-block;
            padding: 0.12rem 0.55rem;
            border-radius: 999px;
            font-size: 0.72rem;
            font-weight: 700;
            margin-left: 0.45rem;
            background: rgba(16, 185, 129, 0.16);
            color: #34d399;
            border: 1px solid rgba(16, 185, 129, 0.35);
        }
        .status-pill.terminated {
            background: rgba(244, 63, 94, 0.16);
            color: #fb7185;
            border-color: rgba(244, 63, 94, 0.35);
        }
        .emp-stats {
            display: flex;
            flex-wrap: wrap;
            gap: 1.5rem;
        }
        .emp-stat-item {
            display: flex;
            flex-direction: column;
        }
        .emp-stat-label {
            font-size: 0.7rem;
            text-transform: uppercase;
            letter-spacing: 0.05em;
            opacity: 0.65;
            font-weight: 600;
        }
        .emp-stat-val {
            font-size: 0.92rem;
            font-weight: 700;
            margin-top: 0.12rem;
        }

        /* Section Banner */
        .action-banner {
            padding: 0.85rem 1.1rem;
            border-radius: 12px;
            background: rgba(99, 102, 241, 0.09);
            border-left: 4px solid #6366f1;
            margin-bottom: 1rem;
        }
        .action-banner-title {
            font-weight: 700;
            font-size: 1.05rem;
            margin: 0;
        }
        .action-banner-desc {
            opacity: 0.78;
            font-size: 0.84rem;
            margin-top: 0.15rem;
        }

        div.stButton > button, div.stFormSubmitButton > button {
            border-radius: 10px;
            font-weight: 600;
            transition: all 0.15s ease;
        }
        [data-testid="stDataFrame"] {
            border-radius: 10px;
            overflow: hidden;
        }
    </style>
    """,
    unsafe_allow_html=True,
)


# ==============================================================================
# AUTHENTICATION & SESSION STATE
# ==============================================================================
def _get_auth_users() -> dict:
    try:
        auth_cfg = st.secrets.get("auth", {})
    except Exception:
        auth_cfg = {}

    return {
        auth_cfg.get("admin_user", "admin"): {
            "password": auth_cfg.get("admin_pass", "Admin@2026"),
            "role": "Admin",
            "name": "HR Administrator",
        },
        auth_cfg.get("analyst_user", "analyst"): {
            "password": auth_cfg.get("analyst_pass", "Analyst@2026"),
            "role": "Analyst",
            "name": "People Data Analyst",
        },
    }


def init_session_state():
    defaults = {
        "authenticated": False,
        "username": None,
        "role": None,
        "display_name": None,
    }
    for key, val in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = val


def enforce_authentication():
    init_session_state()

    if not st.session_state.authenticated:
        st.write("")
        _, center_col, _ = st.columns([1.05, 1.2, 1.05])
        with center_col:
            with st.container(border=True):
                st.markdown(
                    """
                    <div style="text-align:center; padding: 0.5rem 0 0.75rem 0;">
                        <div style="font-size: 2.2rem; margin-bottom: 0.3rem;">📊</div>
                        <div style="font-size: 1.45rem; font-weight: 800; letter-spacing: -0.02em;">
                            Enterprise People Analytics
                        </div>
                        <div style="opacity: 0.72; font-size: 0.86rem; margin-top: 0.25rem;">
                            Workforce Intelligence, Career Progression & Project Staffing
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

                with st.form("login_form", border=False):
                    username = st.text_input("Username", placeholder="Enter your username")
                    password = st.text_input("Password", type="password", placeholder="Enter your password")
                    st.write("")
                    submitted = st.form_submit_button("Sign In to Workspace", use_container_width=True, type="primary")

                    if submitted:
                        clean_user = (username or "").strip()
                        login_errors = []
                        if not clean_user:
                            login_errors.append("❌ **Username** is required.")
                        if not password:
                            login_errors.append("❌ **Password** is required.")

                        if login_errors:
                            for err in login_errors:
                                st.error(err)
                        else:
                            users = _get_auth_users()
                            user_rec = users.get(clean_user)
                            if user_rec and password == user_rec["password"]:
                                st.session_state.authenticated = True
                                st.session_state.username = clean_user
                                st.session_state.role = user_rec["role"]
                                st.session_state.display_name = user_rec["name"]
                                st.rerun()
                            else:
                                st.error("❌ Invalid username or password. Please verify your credentials.")

                st.caption("Demo Access — **Admin:** `admin` / `Admin@2026`  •  **Read-Only:** `analyst` / `Analyst@2026`")
        st.stop()


def render_top_header(subtitle: str):
    col_title, col_user, col_logout = st.columns([6.2, 2.6, 1.2], vertical_alignment="center")

    with col_title:
        st.markdown(
            f"""
            <div>
                <div class="page-header-title">📊 Enterprise People & Performance Analytics</div>
                <div class="page-header-sub">{subtitle}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    badge_cls = "role-badge analyst" if st.session_state.role == "Analyst" else "role-badge"
    with col_user:
        st.markdown(
            f"""
            <div class="user-pill">
                <div class="name">👤 {st.session_state.display_name}</div>
                <div class="meta">@{st.session_state.username} <span class="{badge_cls}">{st.session_state.role}</span></div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with col_logout:
        if st.button("🚪 Logout", use_container_width=True):
            st.session_state.authenticated = False
            st.session_state.username = None
            st.session_state.role = None
            st.session_state.display_name = None
            st.rerun()

    st.divider()


enforce_authentication()

# ==============================================================================
# VALIDATION RULES & CONSTRAINTS
# ==============================================================================
EMP_CODE_PATTERN = re.compile(r"^EMP\d{6}$")
PROJ_CODE_PATTERN = re.compile(r"^PRJ\d{3,6}$")
REV_CODE_PATTERN = re.compile(r"^REV\d{4,10}$")
NAME_PATTERN = re.compile(r"^[A-Za-z][A-Za-z\s'-]{1,49}$")
EMAIL_PATTERN = re.compile(r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$")

VALID_GENDERS = ["Male", "Female", "Other"]
VALID_ROLES = ["Data Engineer", "Data Scientist", "Developer"]
VALID_PROJECT_ROLES = ["Project Lead", "Data Engineer", "Data Scientist", "Developer"]
VALID_PROJECT_STATUSES = ["Active", "Planned", "On Hold", "At Risk", "Completed"]
VALID_JOB_LEVELS = [1, 2, 3, 4, 5]
RATING_LABELS = {
    1: "1 — Needs Improvement",
    2: "2 — Below Expectations",
    3: "3 — Meets Expectations",
    4: "4 — Exceeds Expectations",
    5: "5 — Outstanding",
}

LEVEL_SALARY_BOUNDS = {
    1: (1000.0, 6000.0),
    2: (2000.0, 11000.0),
    3: (5000.0, 15000.0),
    4: (10000.0, 20000.0),
    5: (17000.0, 25000.0),
}


def validate_onboarding_form(
    emp_code: str,
    first_name: str,
    last_name: str,
    email: str,
    department: str,
    valid_departments: list[str],
    job_role: str,
    job_level: int,
    monthly_income: float,
    gender: str,
    emp_mgr: EmployeeManager,
) -> list[str]:
    errors = []
    code_clean = (emp_code or "").strip()
    fname_clean = (first_name or "").strip()
    lname_clean = (last_name or "").strip()
    email_clean = (email or "").strip()

    if not code_clean:
        errors.append("❌ **Employee Code** is required (format: `EMP` followed by 6 digits, e.g., `EMP200001`).")
    elif not EMP_CODE_PATTERN.match(code_clean):
        errors.append(
            f"❌ **Employee Code** (`{code_clean}`) is invalid. Must be uppercase `EMP` + exactly 6 digits (e.g., `EMP200001`)."
        )

    if not fname_clean:
        errors.append("❌ **First Name** is required and cannot be blank.")
    elif not NAME_PATTERN.match(fname_clean):
        errors.append("❌ **First Name** must be 2–50 alphabetic characters (letters, spaces, hyphens, or apostrophes).")

    if not lname_clean:
        errors.append("❌ **Last Name** is required and cannot be blank.")
    elif not NAME_PATTERN.match(lname_clean):
        errors.append("❌ **Last Name** must be 2–50 alphabetic characters (letters, spaces, hyphens, or apostrophes).")

    if not email_clean:
        errors.append("❌ **Email** is required and cannot be blank.")
    elif not EMAIL_PATTERN.match(email_clean):
        errors.append(f"❌ **Email** (`{email_clean}`) is not a valid email address (e.g., `name@enterprise.com`).")

    if not department or department not in valid_departments:
        errors.append(f"❌ **Department** must be selected from: {', '.join(valid_departments)}.")

    if not job_role or job_role not in VALID_ROLES:
        errors.append(f"❌ **Job Role** must be selected from: {', '.join(VALID_ROLES)}.")

    if not isinstance(job_level, int) or job_level not in VALID_JOB_LEVELS:
        errors.append("❌ **Job Level** must be an integer between `1` and `5`.")

    if monthly_income is None or monthly_income <= 0:
        errors.append("❌ **Monthly Income ($)** must be greater than `$0.00`.")
    elif job_level in LEVEL_SALARY_BOUNDS:
        min_sal, max_sal = LEVEL_SALARY_BOUNDS[job_level]
        if not (min_sal <= monthly_income <= max_sal):
            errors.append(
                f"❌ **Monthly Income (`${monthly_income:,.2f}`)** is outside the permitted range for **Job Level {job_level}** (`${min_sal:,.0f} – ${max_sal:,.0f}`)."
            )

    if not gender or gender not in VALID_GENDERS:
        errors.append(f"❌ **Gender** must be selected from: {', '.join(VALID_GENDERS)}.")

    if EMP_CODE_PATTERN.match(code_clean):
        existing_code = emp_mgr.search_employees(search_term=code_clean, department="All", limit=5)
        if not existing_code.empty and "emp_code" in existing_code.columns:
            if (existing_code["emp_code"].str.upper() == code_clean.upper()).any():
                errors.append(f"❌ **Employee Code** `{code_clean}` already exists in employee records.")

    if EMAIL_PATTERN.match(email_clean):
        existing_email = emp_mgr.search_employees(search_term=email_clean, department="All", limit=5)
        if not existing_email.empty and "email" in existing_email.columns:
            if (existing_email["email"].str.lower() == email_clean.lower()).any():
                errors.append(f"❌ **Email** `{email_clean}` is already registered to another employee.")

    return errors


def validate_career_update_form(
    emp_code: str,
    new_dept: str,
    valid_departments: list[str],
    new_role: str,
    new_level: int,
    new_income: float,
    emp_mgr: EmployeeManager,
) -> list[str]:
    errors = []
    code_clean = (emp_code or "").strip()

    if not code_clean:
        errors.append("❌ **Employee Code** is required.")
    elif not EMP_CODE_PATTERN.match(code_clean):
        errors.append(f"❌ **Employee Code** (`{code_clean}`) is invalid. Must match `EMP` + 6 digits.")

    if not new_dept or new_dept not in valid_departments:
        errors.append(f"❌ **New Department** must be selected from: {', '.join(valid_departments)}.")

    if not new_role or new_role not in VALID_ROLES:
        errors.append(f"❌ **New Job Role** must be selected from: {', '.join(VALID_ROLES)}.")

    if not isinstance(new_level, int) or new_level not in VALID_JOB_LEVELS:
        errors.append("❌ **New Job Level** must be between `1` and `5`.")

    if new_income is None or not (1000.0 <= new_income <= 25000.0):
        errors.append("❌ **New Monthly Income ($)** must be between `$1,000.00` and `$25,000.00`.")
    elif new_level in LEVEL_SALARY_BOUNDS:
        min_sal, max_sal = LEVEL_SALARY_BOUNDS[new_level]
        if not (min_sal <= new_income <= max_sal):
            errors.append(
                f"❌ **New Monthly Income (`${new_income:,.2f}`)** is outside the permitted range for **Job Level {new_level}** (`${min_sal:,.0f} – ${max_sal:,.0f}`)."
            )

    if EMP_CODE_PATTERN.match(code_clean):
        hist_df = emp_mgr.get_scd2_history(code_clean)
        if hist_df.empty:
            errors.append(f"❌ **Employee Code** `{code_clean}` was not found in employee records.")
        else:
            active_rows = hist_df[hist_df["is_current"] == 1] if "is_current" in hist_df.columns else hist_df
            if active_rows.empty:
                errors.append(f"❌ Employee `{code_clean}` has no active profile.")
            else:
                curr = active_rows.iloc[0]
                curr_level = int(curr.get("job_level", new_level)) if curr.get("job_level") is not None else new_level
                if curr.get("employment_status") == "Terminated":
                    errors.append(f"❌ Employee `{code_clean}` is **Terminated** and cannot receive a promotion or transfer.")
                elif (
                    curr.get("department_name") == new_dept
                    and str(curr.get("job_role", "")).strip().lower() == new_role.strip().lower()
                    and curr_level == int(new_level)
                    and abs(float(curr.get("monthly_income", 0)) - float(new_income)) < 0.01
                ):
                    errors.append(
                        "⚠️ **No changes detected:** The selected Department, Job Role, Job Level, and Monthly Income match the employee's current active profile."
                    )

    return errors


def validate_project_assignment_form(
    emp_code: str,
    project_code: str,
    valid_project_codes: list[str],
    role_on_project: str,
    emp_mgr: EmployeeManager,
) -> list[str]:
    errors = []
    code_clean = (emp_code or "").strip()

    if not code_clean:
        errors.append("❌ **Employee Code** is required.")
    elif not EMP_CODE_PATTERN.match(code_clean):
        errors.append(f"❌ **Employee Code** (`{code_clean}`) is invalid. Must match `EMP` + 6 digits.")

    if not project_code or project_code not in valid_project_codes:
        errors.append("❌ Please select a valid **Project** from the dropdown.")

    if not role_on_project or role_on_project not in VALID_PROJECT_ROLES:
        errors.append(f"❌ **Project Role** must be selected from: {', '.join(VALID_PROJECT_ROLES)}.")

    if EMP_CODE_PATTERN.match(code_clean):
        hist_df = emp_mgr.get_scd2_history(code_clean)
        if hist_df.empty:
            errors.append(f"❌ **Employee Code** `{code_clean}` was not found in employee records.")
        else:
            active_rows = hist_df[hist_df["is_current"] == 1] if "is_current" in hist_df.columns else hist_df
            if not active_rows.empty and active_rows.iloc[0].get("employment_status") == "Terminated":
                errors.append(f"❌ Employee `{code_clean}` is **Terminated** and cannot be assigned to a project.")
            else:
                assigned_df = emp_mgr.get_employee_projects(code_clean)
                if not assigned_df.empty and "Project Code" in assigned_df.columns:
                    same_proj = assigned_df[assigned_df["Project Code"] == project_code]
                    if not same_proj.empty and same_proj.iloc[0]["Project Role"] == role_on_project:
                        errors.append(
                            f"⚠️ **Already Assigned:** `{code_clean}` is already assigned to `{project_code}` as **{role_on_project}**."
                        )

    return errors


def validate_create_project_form(
    project_code: str,
    project_name: str,
    department: str,
    valid_departments: list[str],
    start_date: date,
    end_date: date,
    budget: float,
    status: str,
    emp_mgr: EmployeeManager,
) -> list[str]:
    errors = []
    code_clean = (project_code or "").strip().upper()
    name_clean = (project_name or "").strip()

    if not code_clean:
        errors.append("❌ **Project Code** is required (e.g., `PRJ1021`).")
    elif not PROJ_CODE_PATTERN.match(code_clean):
        errors.append(f"❌ **Project Code** (`{code_clean}`) must be uppercase `PRJ` followed by 3–6 digits (e.g., `PRJ1021`).")
    elif emp_mgr.check_project_code_exists(code_clean):
        errors.append(f"❌ **Project Code** `{code_clean}` already exists.")

    if not name_clean:
        errors.append("❌ **Project Name** is required and cannot be blank.")
    elif not (3 <= len(name_clean) <= 150):
        errors.append("❌ **Project Name** must be between 3 and 150 characters.")

    if not department or department not in valid_departments:
        errors.append(f"❌ **Department** must be selected from: {', '.join(valid_departments)}.")

    if not status or status not in VALID_PROJECT_STATUSES:
        errors.append(f"❌ **Status** must be selected from: {', '.join(VALID_PROJECT_STATUSES)}.")

    if end_date < start_date:
        errors.append("❌ **End Date** cannot be earlier than **Start Date**.")

    if budget is None or budget <= 0:
        errors.append("❌ **Budget ($)** must be greater than `$0.00`.")
    elif budget > 100_000_000.0:
        errors.append("❌ **Budget ($)** cannot exceed `$100,000,000.00`.")

    return errors


def validate_performance_review_form(
    review_code: str,
    emp_code: str,
    project_code: str,
    valid_project_codes: list[str],
    review_date: date,
    kpi_score: float,
    performance_rating: int,
    hours_logged: float,
    attrition_risk_score: float,
    emp_mgr: EmployeeManager,
) -> list[str]:
    errors = []
    rcode_clean = (review_code or "").strip().upper()
    ecode_clean = (emp_code or "").strip().upper()

    if not rcode_clean:
        errors.append("❌ **Review Code** is required (e.g., `REV900001`).")
    elif not REV_CODE_PATTERN.match(rcode_clean):
        errors.append(f"❌ **Review Code** (`{rcode_clean}`) must be uppercase `REV` followed by 4–10 digits (e.g., `REV900001`).")
    elif emp_mgr.check_review_code_exists(rcode_clean):
        errors.append(f"❌ **Review Code** `{rcode_clean}` already exists.")

    if not ecode_clean:
        errors.append("❌ **Employee Code** is required.")
    elif not EMP_CODE_PATTERN.match(ecode_clean):
        errors.append(f"❌ **Employee Code** (`{ecode_clean}`) is invalid. Must match `EMP` + 6 digits.")
    else:
        hist_df = emp_mgr.get_scd2_history(ecode_clean)
        if hist_df.empty:
            errors.append(f"❌ **Employee Code** `{ecode_clean}` was not found in employee records.")
        else:
            active_rows = hist_df[hist_df["is_current"] == 1] if "is_current" in hist_df.columns else hist_df
            if not active_rows.empty and active_rows.iloc[0].get("employment_status") == "Terminated":
                errors.append(f"❌ Employee `{ecode_clean}` is **Terminated** and cannot receive a new performance review.")

    if not project_code or project_code not in valid_project_codes:
        errors.append("❌ Please select a valid **Project** from the dropdown.")

    if review_date > date.today():
        errors.append("❌ **Review Date** cannot be in the future.")

    if kpi_score is None or not (0.0 <= kpi_score <= 100.0):
        errors.append("❌ **KPI Score** must be between `0.00` and `100.00`.")

    if performance_rating not in RATING_LABELS:
        errors.append("❌ **Performance Rating** must be an integer between `1` and `5`.")

    if hours_logged is None or not (0.0 < hours_logged <= 300.0):
        errors.append("❌ **Hours Logged** must be between `0.1` and `300.0`.")

    if attrition_risk_score is None or not (0.0 <= attrition_risk_score <= 100.0):
        errors.append("❌ **Attrition Risk Score (%)** must be between `0.00` and `100.00`.")

    return errors


def validate_terminate_form(emp_code: str, emp_mgr: EmployeeManager) -> list[str]:
    errors = []
    code_clean = (emp_code or "").strip()

    if not code_clean:
        errors.append("❌ **Employee Code to Offboard** is required.")
    elif not EMP_CODE_PATTERN.match(code_clean):
        errors.append(f"❌ **Employee Code** (`{code_clean}`) is invalid. Must match `EMP` + 6 digits.")
    else:
        hist_df = emp_mgr.get_scd2_history(code_clean)
        if hist_df.empty:
            errors.append(f"❌ **Employee Code** `{code_clean}` was not found in employee records.")
        elif "is_current" in hist_df.columns and "employment_status" in hist_df.columns:
            active_rows = hist_df[hist_df["is_current"] == 1]
            if not active_rows.empty and active_rows.iloc[0]["employment_status"] == "Terminated":
                errors.append(f"⚠️ Employee `{code_clean}` is already marked as **Terminated**.")

    return errors


# ==============================================================================
# CACHED DATA ACCESS & VISUAL HELPERS
# ==============================================================================
@st.cache_resource
def get_services():
    db = DatabaseManager()
    return EmployeeManager(db), AnalyticsService(db)


emp_mgr, analytics = get_services()


@st.cache_data(ttl=120, show_spinner=False)
def load_executive_kpis():
    return analytics.get_executive_kpis()


@st.cache_data(ttl=120, show_spinner=False)
def load_department_summary():
    return analytics.get_department_summary()


@st.cache_data(ttl=120, show_spinner=False)
def load_top_performers(top_n: int):
    return analytics.get_top_performers_by_dept(top_n=top_n)


@st.cache_data(ttl=120, show_spinner=False)
def load_quarterly_trends():
    return analytics.get_quarterly_trends()


@st.cache_data(ttl=300, show_spinner=False)
def load_departments():
    return emp_mgr.get_departments()


@st.cache_data(ttl=120, show_spinner=False)
def load_projects():
    return emp_mgr.get_projects()


def get_employee_snapshot(emp_code: str) -> dict | None:
    """Fetches a single employee's current profile for contextual snapshot cards."""
    clean_code = (emp_code or "").strip().upper()
    if not EMP_CODE_PATTERN.match(clean_code):
        return None

    df = emp_mgr.search_employees(search_term=clean_code, department="All", limit=10)
    if not df.empty and "emp_code" in df.columns:
        exact = df[df["emp_code"].str.upper() == clean_code]
        if not exact.empty:
            row = exact.iloc[0]
            return {
                "emp_code": row["emp_code"],
                "full_name": f"{row['first_name']} {row['last_name']}",
                "email": row.get("email", "—"),
                "department": row.get("department", "—"),
                "job_role": row.get("job_role", "—"),
                "job_level": int(row["job_level"]) if row.get("job_level") is not None else 2,
                "monthly_income": float(row.get("monthly_income", 6000.0)),
                "employment_status": row.get("employment_status", "Active"),
                "hire_date": str(row.get("hire_date", "—")),
            }
    return None


def render_employee_snapshot_card(emp_code: str) -> dict | None:
    """Renders a compact profile summary card only after an Employee Code is entered."""
    clean_code = (emp_code or "").strip().upper()
    if not clean_code:
        return None
    if not EMP_CODE_PATTERN.match(clean_code):
        st.error(f"❌ Invalid format `{clean_code}`. Employee Code must match `EMP` + 6 digits.")
        return None

    snap = get_employee_snapshot(clean_code)
    if not snap:
        st.warning(f"⚠️ No employee record found for `{clean_code}`.")
        return None

    parts = snap["full_name"].split()
    initials = "".join(p[0].upper() for p in parts[:2]) if parts else "EM"
    status_cls = "status-pill terminated" if snap["employment_status"] == "Terminated" else "status-pill"

    st.markdown(
        f"""
        <div class="emp-snapshot">
            <div class="emp-identity">
                <div class="emp-avatar">{initials}</div>
                <div>
                    <div class="emp-name">
                        {snap['full_name']} ({snap['emp_code']})
                        <span class="{status_cls}">{snap['employment_status']}</span>
                    </div>
                    <div class="emp-sub">{snap['email']} • Joined {snap['hire_date']}</div>
                </div>
            </div>
            <div class="emp-stats">
                <div class="emp-stat-item">
                    <span class="emp-stat-label">Department</span>
                    <span class="emp-stat-val">{snap['department']}</span>
                </div>
                <div class="emp-stat-item">
                    <span class="emp-stat-label">Role & Level</span>
                    <span class="emp-stat-val">{snap['job_role']} (L{snap['job_level']})</span>
                </div>
                <div class="emp-stat-item">
                    <span class="emp-stat-label">Monthly Income</span>
                    <span class="emp-stat-val">${snap['monthly_income']:,.2f}</span>
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    return snap


def apply_career_update(emp_code: str, new_dept: str, new_role: str, new_level: int, new_income: float):
    sig = inspect.signature(emp_mgr.update_employee_scd2)
    if len(sig.parameters) >= 5:
        emp_mgr.update_employee_scd2(emp_code, new_dept, new_role, float(new_income), int(new_level))
    else:
        emp_mgr.update_employee_scd2(emp_code, new_dept, new_role, float(new_income))
        params = {"lvl": int(new_level), "code": emp_code}
        emp_mgr.db.execute_query(
            "UPDATE employees SET job_level = :lvl WHERE emp_code = :code",
            params,
        )
        emp_mgr.db.execute_query(
            "UPDATE Dim_Employee SET job_level = :lvl WHERE emp_code = :code AND is_current = 1",
            params,
        )


def render_kpi_card(label: str, value: str, subtitle: str, icon: str, accent: str):
    st.markdown(
        f"""
        <div class="kpi-card" style="--accent: {accent};">
            <div class="kpi-top">
                <span class="kpi-label">{label}</span>
                <span class="kpi-icon">{icon}</span>
            </div>
            <div class="kpi-value">{value}</div>
            <div class="kpi-foot">{subtitle}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_action_banner(title: str, desc: str):
    st.markdown(
        f"""
        <div class="action-banner">
            <div class="action-banner-title">{title}</div>
            <div class="action-banner-desc">{desc}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def style_plotly_chart(fig, y_max: float | None = None, show_legend: bool = False):
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=16, r=16, t=48, b=16),
        font=dict(size=13),
        hovermode="x unified",
        showlegend=show_legend,
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1, title=None),
    )
    fig.update_coloraxes(showscale=False)
    fig.update_xaxes(showgrid=False, title=None)
    fig.update_yaxes(
        gridcolor="rgba(148, 163, 184, 0.14)",
        zeroline=False,
        title=None,
        range=[0, y_max] if y_max else None,
    )
    return fig


EMPLOYEE_TABLE_CONFIG = {
    "emp_code": st.column_config.TextColumn("Employee Code", width="small"),
    "first_name": st.column_config.TextColumn("First Name"),
    "last_name": st.column_config.TextColumn("Last Name"),
    "full_name": st.column_config.TextColumn("Employee Name"),
    "email": st.column_config.TextColumn("Email Address"),
    "department": st.column_config.TextColumn("Department"),
    "department_name": st.column_config.TextColumn("Department"),
    "job_role": st.column_config.TextColumn("Job Role"),
    "job_level": st.column_config.NumberColumn("Level", format="L%d", width="small"),
    "monthly_income": st.column_config.NumberColumn("Monthly Income", format="$%,.2f"),
    "employment_status": st.column_config.TextColumn("Status", width="small"),
    "hire_date": st.column_config.DateColumn("Hire Date"),
    "start_date": st.column_config.DateColumn("Start Date"),
    "end_date": st.column_config.DateColumn("End Date"),
    "version_num": st.column_config.NumberColumn("Version", format="v%d", width="small"),
}

ANALYTICS_TABLE_CONFIG = {
    "Avg_Income": st.column_config.NumberColumn("Avg Monthly Income", format="$%,.2f"),
    "Avg_KPI": st.column_config.ProgressColumn("Avg KPI Score", min_value=0, max_value=100, format="%.2f"),
    "Avg_Attrition_Risk": st.column_config.NumberColumn("Attrition Risk", format="%.2f%%"),
    "Dept_Rank": st.column_config.NumberColumn("Rank", format="#%d", width="small"),
}

PROJECT_TABLE_CONFIG = {
    "project_code": st.column_config.TextColumn("Project Code", width="small"),
    "project_name": st.column_config.TextColumn("Project Name"),
    "department": st.column_config.TextColumn("Department"),
    "status": st.column_config.TextColumn("Status", width="small"),
    "budget": st.column_config.NumberColumn("Budget", format="$%,.2f"),
    "start_date": st.column_config.DateColumn("Start Date"),
    "end_date": st.column_config.DateColumn("End Date"),
}

REVIEW_TABLE_CONFIG = {
    "Review Code": st.column_config.TextColumn("Review Code", width="small"),
    "Project": st.column_config.TextColumn("Project"),
    "Review Date": st.column_config.DateColumn("Review Date"),
    "KPI Score": st.column_config.ProgressColumn("KPI Score", min_value=0, max_value=100, format="%.2f"),
    "Rating": st.column_config.NumberColumn("Rating", format="%d / 5", width="small"),
    "Hours Logged": st.column_config.NumberColumn("Hours Logged", format="%.1f hrs", width="small"),
    "Attrition Risk": st.column_config.NumberColumn("Attrition Risk", format="%.2f%%", width="small"),
}


# ==============================================================================
# LEFT SIDEBAR NAVIGATION
# ==============================================================================
with st.sidebar:
    st.markdown(
        """
        <div class="sidebar-brand">
            <div class="sidebar-brand-title">🏢 People Analytics</div>
            <div class="sidebar-brand-sub">Workforce & Performance Portal</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown('<div class="sidebar-section-label">Workspace</div>', unsafe_allow_html=True)
    nav_section = st.radio(
        "Navigation",
        [
            "📈 Executive Overview",
            "🏆 Department Rankings & Trends",
            "👥 Employee Management",
            "🗂️ Projects & Reviews",
        ],
        label_visibility="collapsed",
    )

    emp_action = None
    proj_rev_action = None

    if nav_section == "👥 Employee Management":
        st.divider()
        st.markdown('<div class="sidebar-section-label">Employee Workflows</div>', unsafe_allow_html=True)
        emp_action = st.selectbox(
            "Select Operation",
            [
                "🔍 Employee Directory",
                "🔄 Promotion & Transfer",
                "📌 Assign Project",
                "➕ Onboard Employee",
                "🚫 Offboard Employee",
            ],
            label_visibility="collapsed",
        )

    elif nav_section == "🗂️ Projects & Reviews":
        st.divider()
        st.markdown('<div class="sidebar-section-label">Projects & Reviews</div>', unsafe_allow_html=True)
        proj_rev_action = st.selectbox(
            "Select Workflow",
            [
                "🏗️ Create Project",
                "⭐ Submit Performance Review",
            ],
            label_visibility="collapsed",
        )


# ==============================================================================
# SECTION 1: EXECUTIVE OVERVIEW
# ==============================================================================
if nav_section == "📈 Executive Overview":
    render_top_header("Real-time workforce KPIs, compensation benchmarks, and department health")

    kpis = load_executive_kpis()
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        render_kpi_card(
            "Active Headcount",
            f"{int(kpis['active_headcount']):,}",
            "Current active employees",
            "👥",
            "#6366f1",
        )
    with col2:
        render_kpi_card(
            "Avg Monthly Income",
            f"${kpis['avg_income']:,.2f}",
            "Across active workforce",
            "💰",
            "#10b981",
        )
    with col3:
        render_kpi_card(
            "Avg KPI Score",
            f"{kpis['avg_kpi']:.2f} / 100",
            "Enterprise performance index",
            "🎯",
            "#0ea5e9",
        )
    with col4:
        render_kpi_card(
            "Avg Attrition Risk",
            f"{kpis['avg_attrition_risk']:.2f}%",
            "Predicted turnover exposure",
            "⚠️",
            "#f43f5e",
        )

    st.write("")
    dept_df = load_department_summary()

    c1, c2 = st.columns(2)
    with c1:
        with st.container(border=True):
            max_kpi = float(dept_df["Avg_KPI"].max()) * 1.18 if not dept_df.empty else 100
            fig_kpi = px.bar(
                dept_df,
                x="Department",
                y="Avg_KPI",
                color="Department",
                color_discrete_sequence=["#6366f1", "#0ea5e9", "#14b8a6", "#8b5cf6"],
                title="Average KPI Score by Department",
                text_auto=".2f",
            )
            fig_kpi.update_traces(textposition="outside", marker_line_width=0)
            st.plotly_chart(style_plotly_chart(fig_kpi, y_max=max_kpi), use_container_width=True)

    with c2:
        with st.container(border=True):
            max_risk = float(dept_df["Avg_Attrition_Risk"].max()) * 1.22 if not dept_df.empty else 100
            fig_risk = px.bar(
                dept_df,
                x="Department",
                y="Avg_Attrition_Risk",
                color="Department",
                color_discrete_sequence=["#f43f5e", "#fb7185", "#f59e0b", "#ec4899"],
                title="Average Attrition Risk (%) by Department",
                text_auto=".2f",
            )
            fig_risk.update_traces(textposition="outside", marker_line_width=0)
            st.plotly_chart(style_plotly_chart(fig_risk, y_max=max_risk), use_container_width=True)

    with st.container(border=True):
        st.subheader("Department Performance Summary")
        st.dataframe(
            dept_df,
            use_container_width=True,
            hide_index=True,
            column_config=ANALYTICS_TABLE_CONFIG,
        )

# ==============================================================================
# SECTION 2: DEPARTMENT RANKINGS & QUARTERLY TRENDS
# ==============================================================================
elif nav_section == "🏆 Department Rankings & Trends":
    render_top_header("Top-performing talent leaderboards and multi-quarter KPI trajectories")

    with st.container(border=True):
        header_col, slider_col = st.columns([2.2, 1], vertical_alignment="center")
        with header_col:
            st.subheader("🏅 Top Performers by Department")
        with slider_col:
            top_n = st.slider("Top N per Department", min_value=3, max_value=15, value=5)

        top_df = load_top_performers(top_n=top_n)
        st.dataframe(
            top_df,
            use_container_width=True,
            hide_index=True,
            column_config=ANALYTICS_TABLE_CONFIG,
        )

    st.write("")
    with st.container(border=True):
        st.subheader("📈 Quarterly KPI Trajectory Across Departments")
        trends_df = load_quarterly_trends()
        fig_trend = px.line(
            trends_df,
            x="Period",
            y="Avg_KPI",
            color="Department",
            color_discrete_sequence=["#6366f1", "#10b981", "#f59e0b", "#ec4899"],
            markers=True,
        )
        fig_trend.update_traces(line=dict(width=3), marker=dict(size=8))
        st.plotly_chart(style_plotly_chart(fig_trend, show_legend=True), use_container_width=True)

# ==============================================================================
# SECTION 3: EMPLOYEE MANAGEMENT
# ==============================================================================
elif nav_section == "👥 Employee Management":
    render_top_header("Directory lookup, career progression, project staffing, and employee lifecycle")

    available_depts = load_departments()
    is_admin = st.session_state.role == "Admin"

    # --------------------------------------------------------------------------
    # VIEW 1: EMPLOYEE DIRECTORY (SHOWS RECORDS ONLY WHEN INSPECT CODE ENTERED)
    # --------------------------------------------------------------------------
    if emp_action == "🔍 Employee Directory":
        with st.container(border=True):
            st.subheader("🔍 Employee Directory")
            f_col1, f_col2, f_col3 = st.columns([2, 1, 1.3])
            search_term = f_col1.text_input(
                "Search by Employee Code or Name",
                value="",
                placeholder="e.g., EMP199999 or Connor",
            )
            selected_dept = f_col2.selectbox("Department", ["All"] + available_depts)
            inspect_code = f_col3.text_input(
                "Inspect Employee (Employee Code)",
                value="",
                placeholder="e.g., EMP199999",
                key="dir_inspect_code",
            )

            clean_search = (search_term or "").strip()
            if len(clean_search) > 50:
                st.error("❌ Search query cannot exceed 50 characters.")
            else:
                results_df = emp_mgr.search_employees(search_term=clean_search, department=selected_dept, limit=30)
                if not clean_search and not results_df.empty and "emp_code" in results_df.columns:
                    results_df = results_df[results_df["emp_code"].str.match(r"^EMP\d{6}$", na=False)]

                st.dataframe(
                    results_df,
                    use_container_width=True,
                    hide_index=True,
                    height=310,
                    column_config=EMPLOYEE_TABLE_CONFIG,
                )

        clean_inspect = (inspect_code or "").strip()
        if clean_inspect:
            st.write("")
            with st.container(border=True):
                st.subheader("👤 Selected Employee Records")
                snap = render_employee_snapshot_card(clean_inspect)

                if snap:
                    hist_tab, proj_tab = st.tabs(["📜 Career & Compensation History", "📋 Assigned Projects"])

                    with hist_tab:
                        history_df = emp_mgr.get_scd2_history(snap["emp_code"])
                        if history_df.empty:
                            st.info(f"ℹ️ No career history records found for `{snap['emp_code']}`.")
                        else:
                            display_history_df = history_df.drop(columns=["is_current"], errors="ignore")
                            st.dataframe(
                                display_history_df,
                                use_container_width=True,
                                hide_index=True,
                                column_config=EMPLOYEE_TABLE_CONFIG,
                            )

                    with proj_tab:
                        roster_df = emp_mgr.get_employee_projects(snap["emp_code"])
                        if roster_df.empty:
                            st.info(f"ℹ️ No projects currently assigned to `{snap['emp_code']}`.")
                        else:
                            display_cols = [
                                c
                                for c in ["Project Code", "Project Name", "Department", "Project Role", "Assigned Date", "Project Status"]
                                if c in roster_df.columns
                            ]
                            st.dataframe(
                                roster_df[display_cols] if display_cols else roster_df,
                                use_container_width=True,
                                hide_index=True,
                            )

    # --------------------------------------------------------------------------
    # VIEW 2: PROMOTION & TRANSFER
    # --------------------------------------------------------------------------
    elif emp_action == "🔄 Promotion & Transfer":
        render_action_banner(
            "🔄 Promotion & Department Transfer",
            "Enter an Employee Code to load their current profile, then record a promotion, department move, or salary adjustment.",
        )

        with st.container(border=True):
            target_code = st.text_input(
                "Employee Code",
                value="",
                placeholder="e.g., EMP199999",
                key="promo_emp_lookup",
            )
            snap = render_employee_snapshot_card(target_code)

            if not is_admin:
                st.warning("🔒 **Read-Only Analyst Session:** Sign in as `admin` to record promotions or department transfers.")
            elif snap:
                default_dept_idx = available_depts.index(snap["department"]) if snap["department"] in available_depts else 0
                default_role_idx = VALID_ROLES.index(snap["job_role"]) if snap["job_role"] in VALID_ROLES else 0
                default_lvl_idx = VALID_JOB_LEVELS.index(snap["job_level"]) if snap["job_level"] in VALID_JOB_LEVELS else 2
                default_income = min(max(float(snap["monthly_income"]), 1000.0), 25000.0)

                with st.form("career_update_form", border=False):
                    r1_c1, r1_c2 = st.columns(2)
                    new_dept = r1_c1.selectbox("New Department", available_depts, index=default_dept_idx)
                    new_role = r1_c2.selectbox("New Job Role", VALID_ROLES, index=default_role_idx)

                    r2_c1, r2_c2 = st.columns(2)
                    new_level = r2_c1.selectbox(
                        "New Job Level",
                        VALID_JOB_LEVELS,
                        index=default_lvl_idx,
                        format_func=lambda lvl: f"Level {lvl} (${LEVEL_SALARY_BOUNDS[lvl][0]:,.0f}–${LEVEL_SALARY_BOUNDS[lvl][1]:,.0f})",
                    )
                    new_income = r2_c2.number_input(
                        "New Monthly Income ($)",
                        min_value=1000.0,
                        max_value=25000.0,
                        value=default_income,
                        step=250.0,
                    )

                    st.write("")
                    submitted = st.form_submit_button("Save Career Change", type="primary", use_container_width=True)

                    if submitted:
                        career_errors = validate_career_update_form(
                            snap["emp_code"], new_dept, available_depts, new_role, int(new_level), float(new_income), emp_mgr
                        )
                        if career_errors:
                            for err in career_errors:
                                st.error(err)
                        else:
                            try:
                                apply_career_update(
                                    snap["emp_code"],
                                    new_dept,
                                    new_role.strip(),
                                    int(new_level),
                                    float(new_income),
                                )
                                st.cache_data.clear()
                                st.success(
                                    f"✅ Career change saved for `{snap['emp_code']}` (Level {int(new_level)} • {new_role} • {new_dept})!"
                                )
                            except Exception as e:
                                st.error(f"❌ Update failed: {e}")

    # --------------------------------------------------------------------------
    # VIEW 3: ASSIGN PROJECT
    # --------------------------------------------------------------------------
    elif emp_action == "📌 Assign Project":
        render_action_banner(
            "📌 Project Staffing & Assignments",
            "Enter an Employee Code to inspect their current assignments and allocate them to a project.",
        )

        projects_list = load_projects()
        project_options = {
            f"{p['project_code']} — {p['project_name']} ({p['status']})": p["project_code"]
            for p in projects_list
        }

        proj_col1, proj_col2 = st.columns([1, 1.35])
        with proj_col1:
            with st.container(border=True):
                st.subheader("Assign Employee")
                assign_emp_code = st.text_input(
                    "Employee Code",
                    value="",
                    placeholder="e.g., EMP199999",
                    key="assign_emp_lookup",
                )
                clean_assign = (assign_emp_code or "").strip().upper()

                if not is_admin:
                    st.warning("🔒 **Read-Only Analyst Session:** Sign in as `admin` to assign projects.")
                elif not project_options:
                    st.info("ℹ️ No projects available for assignment.")
                else:
                    with st.form("project_assign_form", border=False):
                        selected_proj_label = st.selectbox("Project", list(project_options.keys()))
                        project_role = st.selectbox("Project Role", VALID_PROJECT_ROLES)

                        st.write("")
                        if st.form_submit_button("Assign Project", type="primary", use_container_width=True):
                            chosen_proj_code = project_options[selected_proj_label]
                            assign_errors = validate_project_assignment_form(
                                assign_emp_code,
                                chosen_proj_code,
                                list(project_options.values()),
                                project_role,
                                emp_mgr,
                            )
                            if assign_errors:
                                for err in assign_errors:
                                    st.error(err)
                            else:
                                try:
                                    action = emp_mgr.assign_employee_to_project(
                                        clean_assign,
                                        chosen_proj_code,
                                        project_role,
                                    )
                                    st.cache_data.clear()
                                    if action == "updated":
                                        st.success(
                                            f"✅ Updated `{clean_assign}` on `{chosen_proj_code}` to **{project_role}**!"
                                        )
                                    else:
                                        st.success(
                                            f"✅ Assigned `{clean_assign}` to `{chosen_proj_code}` as **{project_role}**!"
                                        )
                                except Exception as e:
                                    st.error(f"❌ Project assignment failed: {e}")

        with proj_col2:
            with st.container(border=True):
                st.subheader("Assigned Projects")
                if not clean_assign:
                    st.caption("Enter an Employee Code on the left to view their profile and assigned projects.")
                else:
                    snap = render_employee_snapshot_card(clean_assign)
                    if snap:
                        roster_df = emp_mgr.get_employee_projects(snap["emp_code"])
                        if roster_df.empty:
                            st.info(f"ℹ️ No projects currently assigned to `{snap['emp_code']}`.")
                        else:
                            display_cols = [
                                c
                                for c in ["Project Code", "Project Name", "Department", "Project Role", "Assigned Date", "Project Status"]
                                if c in roster_df.columns
                            ]
                            st.dataframe(
                                roster_df[display_cols] if display_cols else roster_df,
                                use_container_width=True,
                                hide_index=True,
                            )

    # --------------------------------------------------------------------------
    # VIEW 4: ONBOARD EMPLOYEE
    # --------------------------------------------------------------------------
    elif emp_action == "➕ Onboard Employee":
        render_action_banner(
            "➕ Onboard New Employee",
            "Create a new employee profile with department placement, role assignment, and level-aligned compensation.",
        )

        with st.container(border=True):
            if not is_admin:
                st.warning("🔒 **Read-Only Analyst Session:** Sign in as `admin` to onboard new employees.")
            else:
                with st.form("create_emp_form", border=False):
                    c1, c2, c3 = st.columns(3)
                    new_code = c1.text_input("Employee Code", placeholder="EMP200001")
                    fname = c2.text_input("First Name", placeholder="Aarav")
                    lname = c3.text_input("Last Name", placeholder="Sharma")

                    c4, c5, c6 = st.columns(3)
                    email = c4.text_input("Email", placeholder="aarav.sharma@enterprise.com")
                    dept = c5.selectbox("Department", available_depts, key="create_dept")
                    role = c6.selectbox("Job Role", VALID_ROLES, key="create_role")

                    c7, c8, c9 = st.columns(3)
                    level = c7.selectbox(
                        "Job Level",
                        VALID_JOB_LEVELS,
                        index=1,
                        format_func=lambda lvl: f"Level {lvl} (${LEVEL_SALARY_BOUNDS[lvl][0]:,.0f}–${LEVEL_SALARY_BOUNDS[lvl][1]:,.0f})",
                    )
                    income = c8.number_input("Monthly Income ($)", min_value=1000.0, max_value=25000.0, value=6000.0, step=250.0)
                    gender = c9.selectbox("Gender", VALID_GENDERS)

                    st.write("")
                    if st.form_submit_button("Onboard Employee", type="primary", use_container_width=True):
                        onboard_errors = validate_onboarding_form(
                            new_code,
                            fname,
                            lname,
                            email,
                            dept,
                            available_depts,
                            role,
                            int(level),
                            float(income),
                            gender,
                            emp_mgr,
                        )
                        if onboard_errors:
                            for err in onboard_errors:
                                st.error(err)
                        else:
                            try:
                                clean_new_code = new_code.strip().upper()
                                new_emp = Employee(
                                    emp_code=clean_new_code,
                                    first_name=fname.strip(),
                                    last_name=lname.strip(),
                                    email=email.strip(),
                                    department_name=dept,
                                    job_role=role.strip(),
                                    job_level=int(level),
                                    monthly_income=float(income),
                                    gender=gender,
                                )
                                emp_mgr.create_employee(new_emp)
                                st.cache_data.clear()
                                st.success(f"✅ Employee `{clean_new_code}` onboarded and active!")
                            except Exception as e:
                                st.error(f"❌ Error onboarding employee: {e}")

    # --------------------------------------------------------------------------
    # VIEW 5: OFFBOARD EMPLOYEE
    # --------------------------------------------------------------------------
    elif emp_action == "🚫 Offboard Employee":
        render_action_banner(
            "🚫 Offboard Employee",
            "Enter an Employee Code to verify their active profile before closing their assignment and marking them as Terminated.",
        )

        with st.container(border=True):
            term_code = st.text_input(
                "Employee Code to Offboard",
                value="",
                placeholder="e.g., EMP200001",
                key="offboard_emp_lookup",
            )
            snap = render_employee_snapshot_card(term_code)

            if not is_admin:
                st.warning("🔒 **Read-Only Analyst Session:** Sign in as `admin` to offboard employees.")
            elif snap:
                with st.form("terminate_emp_form", border=False):
                    st.write("")
                    if st.form_submit_button("Confirm Offboarding", type="primary", use_container_width=True):
                        term_errors = validate_terminate_form(snap["emp_code"], emp_mgr)
                        if term_errors:
                            for err in term_errors:
                                st.error(err)
                        else:
                            try:
                                emp_mgr.delete_employee(snap["emp_code"])
                                st.cache_data.clear()
                                st.warning(
                                    f"⚠️ Employee `{snap['emp_code']}` ({snap['full_name']}) has been offboarded and marked as Terminated."
                                )
                            except Exception as e:
                                st.error(f"❌ Offboarding failed: {e}")

# ==============================================================================
# SECTION 4: PROJECTS & PERFORMANCE REVIEWS
# ==============================================================================
elif nav_section == "🗂️ Projects & Reviews":
    render_top_header("Launch new initiatives and submit employee performance reviews directly to analytics")

    available_depts = load_departments()
    is_admin = st.session_state.role == "Admin"

    # --------------------------------------------------------------------------
    # VIEW 1: CREATE PROJECT
    # --------------------------------------------------------------------------
    if proj_rev_action == "🏗️ Create Project":
        render_action_banner(
            "🏗️ Create New Project",
            "Register a new initiative with department ownership, timeline, budget, and status. It becomes immediately available for staffing and reviews.",
        )

        with st.container(border=True):
            if not is_admin:
                st.warning("🔒 **Read-Only Analyst Session:** Sign in as `admin` to create new projects.")
            else:
                with st.form("create_project_form", border=False):
                    r1_c1, r1_c2 = st.columns([1, 2])
                    proj_code = r1_c1.text_input("Project Code", placeholder="PRJ1021")
                    proj_name = r1_c2.text_input("Project Name", placeholder="Cloud Data Platform Modernization")

                    r2_c1, r2_c2, r2_c3 = st.columns(3)
                    proj_dept = r2_c1.selectbox("Department", available_depts, key="new_proj_dept")
                    proj_status = r2_c2.selectbox("Status", VALID_PROJECT_STATUSES, index=0)
                    proj_budget = r2_c3.number_input(
                        "Budget ($)",
                        min_value=1000.0,
                        max_value=100_000_000.0,
                        value=250_000.0,
                        step=5000.0,
                    )

                    r3_c1, r3_c2 = st.columns(2)
                    proj_start = r3_c1.date_input("Start Date", value=date.today())
                    proj_end = r3_c2.date_input("End Date", value=date.today() + timedelta(days=180))

                    st.write("")
                    if st.form_submit_button("Create Project", type="primary", use_container_width=True):
                        proj_errors = validate_create_project_form(
                            proj_code,
                            proj_name,
                            proj_dept,
                            available_depts,
                            proj_start,
                            proj_end,
                            float(proj_budget),
                            proj_status,
                            emp_mgr,
                        )
                        if proj_errors:
                            for err in proj_errors:
                                st.error(err)
                        else:
                            try:
                                clean_pcode = proj_code.strip().upper()
                                emp_mgr.create_project(
                                    project_code=clean_pcode,
                                    project_name=proj_name.strip(),
                                    department_name=proj_dept,
                                    start_date=proj_start,
                                    end_date=proj_end,
                                    budget=float(proj_budget),
                                    status=proj_status,
                                )
                                st.cache_data.clear()
                                st.success(
                                    f"✅ Project `{clean_pcode}` (**{proj_name.strip()}**) created and synced for staffing and reviews!"
                                )
                            except Exception as e:
                                st.error(f"❌ Project creation failed: {e}")

        st.write("")
        with st.container(border=True):
            st.subheader("📋 Project Portfolio")
            projects_list = load_projects()
            if not projects_list:
                st.info("ℹ️ No projects found yet.")
            else:
                proj_df = pd.DataFrame(projects_list)
                display_cols = [
                    c
                    for c in ["project_code", "project_name", "department", "status", "budget", "start_date", "end_date"]
                    if c in proj_df.columns
                ]
                st.dataframe(
                    proj_df[display_cols],
                    use_container_width=True,
                    hide_index=True,
                    column_config=PROJECT_TABLE_CONFIG,
                )

    # --------------------------------------------------------------------------
    # VIEW 2: SUBMIT PERFORMANCE REVIEW
    # --------------------------------------------------------------------------
    elif proj_rev_action == "⭐ Submit Performance Review":
        render_action_banner(
            "⭐ Submit Performance Review",
            "Record KPI scores, ratings, logged hours, and attrition risk. Submitted reviews immediately update Executive Overview and Rankings.",
        )

        projects_list = load_projects()
        project_options = {
            f"{p['project_code']} — {p['project_name']} ({p['status']})": p["project_code"]
            for p in projects_list
        }

        rev_col1, rev_col2 = st.columns([1.05, 1.3])
        with rev_col1:
            with st.container(border=True):
                st.subheader("Review Details")
                rev_emp_code = st.text_input(
                    "Employee Code",
                    value="",
                    placeholder="e.g., EMP199999",
                    key="rev_emp_lookup",
                )
                clean_rev_emp = (rev_emp_code or "").strip().upper()

                if not is_admin:
                    st.warning("🔒 **Read-Only Analyst Session:** Sign in as `admin` to submit performance reviews.")
                elif not project_options:
                    st.info("ℹ️ No projects exist yet. Create a project first.")
                else:
                    with st.form("submit_review_form", border=False):
                        f1, f2 = st.columns(2)
                        review_code = f1.text_input("Review Code", placeholder="REV900001")
                        review_date = f2.date_input("Review Date", value=date.today(), max_value=date.today())

                        selected_proj_label = st.selectbox("Project", list(project_options.keys()))

                        f3, f4 = st.columns(2)
                        kpi_score = f3.number_input("KPI Score (0–100)", min_value=0.0, max_value=100.0, value=82.5, step=0.5)
                        perf_rating = f4.selectbox(
                            "Performance Rating",
                            list(RATING_LABELS.keys()),
                            index=3,
                            format_func=lambda r: RATING_LABELS[r],
                        )

                        f5, f6 = st.columns(2)
                        hours_logged = f5.number_input("Hours Logged", min_value=1.0, max_value=300.0, value=40.0, step=1.0)
                        attrition_risk = f6.number_input(
                            "Attrition Risk Score (%)",
                            min_value=0.0,
                            max_value=100.0,
                            value=18.0,
                            step=0.5,
                        )

                        st.write("")
                        if st.form_submit_button("Submit Performance Review", type="primary", use_container_width=True):
                            chosen_proj_code = project_options[selected_proj_label]
                            rev_errors = validate_performance_review_form(
                                review_code,
                                rev_emp_code,
                                chosen_proj_code,
                                list(project_options.values()),
                                review_date,
                                float(kpi_score),
                                int(perf_rating),
                                float(hours_logged),
                                float(attrition_risk),
                                emp_mgr,
                            )
                            if rev_errors:
                                for err in rev_errors:
                                    st.error(err)
                            else:
                                try:
                                    clean_rcode = review_code.strip().upper()
                                    emp_mgr.submit_performance_review(
                                        review_code=clean_rcode,
                                        emp_code=clean_rev_emp,
                                        project_code=chosen_proj_code,
                                        review_date=review_date,
                                        kpi_score=float(kpi_score),
                                        performance_rating=int(perf_rating),
                                        hours_logged=float(hours_logged),
                                        attrition_risk_score=float(attrition_risk),
                                    )
                                    st.cache_data.clear()
                                    st.success(
                                        f"✅ Review `{clean_rcode}` submitted for `{clean_rev_emp}` on `{chosen_proj_code}` — analytics dashboards refreshed!"
                                    )
                                except Exception as e:
                                    st.error(f"❌ Review submission failed: {e}")

        with rev_col2:
            with st.container(border=True):
                st.subheader("Recent Performance Reviews")
                if not clean_rev_emp:
                    st.caption("Enter an Employee Code on the left to view their profile and past reviews.")
                else:
                    snap = render_employee_snapshot_card(clean_rev_emp)
                    if snap:
                        reviews_df = emp_mgr.get_employee_reviews(snap["emp_code"])
                        if reviews_df.empty:
                            st.info(f"ℹ️ No performance reviews found for `{snap['emp_code']}`.")
                        else:
                            st.dataframe(
                                reviews_df,
                                use_container_width=True,
                                hide_index=True,
                                column_config=REVIEW_TABLE_CONFIG,
                            )
