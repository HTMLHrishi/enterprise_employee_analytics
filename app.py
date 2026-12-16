import inspect
import re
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
# MODERN UI STYLING
# ==============================================================================
st.markdown(
    """
    <style>
        header[data-testid="stHeader"] {
            background: transparent;
        }
        .block-container {
            padding-top: 3.5rem;
            padding-bottom: 2.5rem;
            max-width: 1400px;
        }
        section[data-testid="stSidebar"] {
            border-right: 1px solid rgba(148, 163, 184, 0.18);
        }
        section[data-testid="stSidebar"] .block-container {
            padding-top: 1.5rem;
        }
        .sidebar-brand {
            padding: 0.75rem 0.9rem;
            border-radius: 12px;
            background: linear-gradient(135deg, rgba(30, 41, 59, 0.75), rgba(15, 23, 42, 0.9));
            border: 1px solid rgba(148, 163, 184, 0.2);
            margin-bottom: 1rem;
        }
        .sidebar-brand-title {
            font-size: 1.05rem;
            font-weight: 700;
            margin: 0;
        }
        .sidebar-brand-sub {
            color: #94a3b8;
            font-size: 0.76rem;
            margin-top: 0.15rem;
        }
        .banner-title {
            font-size: 1.5rem;
            font-weight: 700;
            letter-spacing: -0.02em;
            line-height: 1.25;
            margin: 0;
        }
        .user-pill {
            text-align: right;
            line-height: 1.35;
        }
        .user-pill .name {
            font-weight: 600;
            font-size: 0.95rem;
        }
        .user-pill .meta {
            color: #94a3b8;
            font-size: 0.8rem;
        }
        .role-badge {
            display: inline-block;
            padding: 0.1rem 0.5rem;
            border-radius: 999px;
            font-size: 0.72rem;
            font-weight: 600;
            background: rgba(56, 189, 248, 0.16);
            color: #38bdf8;
            border: 1px solid rgba(56, 189, 248, 0.35);
            margin-left: 0.3rem;
        }
        [data-testid="stMetric"] {
            background: rgba(30, 41, 59, 0.45);
            border: 1px solid rgba(148, 163, 184, 0.18);
            border-radius: 12px;
            padding: 0.95rem 1.1rem;
            transition: transform 0.15s ease, border-color 0.15s ease;
        }
        [data-testid="stMetric"]:hover {
            transform: translateY(-2px);
            border-color: rgba(56, 189, 248, 0.45);
        }
    </style>
    """,
    unsafe_allow_html=True,
)


# ==============================================================================
# AUTHENTICATION & ROLE-BASED ACCESS CONTROL (RBAC)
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


def enforce_authentication():
    if "authenticated" not in st.session_state:
        st.session_state.authenticated = False
        st.session_state.username = None
        st.session_state.role = None
        st.session_state.display_name = None

    if not st.session_state.authenticated:
        _, center_col, _ = st.columns([1, 1.25, 1])
        with center_col:
            with st.container(border=True):
                st.markdown("## 🔐 Enterprise People Analytics")
                st.caption("Sign in to access workforce metrics, department trends, and employee records.")

                with st.form("login_form"):
                    username = st.text_input("Username", placeholder="Enter username")
                    password = st.text_input("Password", type="password", placeholder="Enter password")
                    submitted = st.form_submit_button("Sign In", use_container_width=True, type="primary")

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

                st.info("💡 **Demo Accounts:** `admin` / `Admin@2026` (Full Access) | `analyst` / `Analyst@2026` (Read-Only)")
        st.stop()


def render_top_header():
    col_title, col_user, col_logout = st.columns([6.3, 2.5, 1.2], vertical_alignment="center")

    with col_title:
        st.markdown(
            '<div class="banner-title">📊 Enterprise People & Performance Analytics</div>',
            unsafe_allow_html=True,
        )

    with col_user:
        st.markdown(
            f"""
            <div class="user-pill">
                <div class="name">👤 {st.session_state.display_name}</div>
                <div class="meta">@{st.session_state.username} <span class="role-badge">{st.session_state.role}</span></div>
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
render_top_header()

# ==============================================================================
# VALIDATION RULES & CONSTRAINTS
# ==============================================================================
EMP_CODE_PATTERN = re.compile(r"^EMP\d{6}$")
NAME_PATTERN = re.compile(r"^[A-Za-z][A-Za-z\s'-]{1,49}$")
EMAIL_PATTERN = re.compile(r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$")

VALID_GENDERS = ["Male", "Female", "Other"]
VALID_ROLES = ["Data Engineer", "Data Scientist", "Developer"]
VALID_PROJECT_ROLES = ["Project Lead", "Data Engineer", "Data Scientist", "Developer"]
VALID_JOB_LEVELS = [1, 2, 3, 4, 5]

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
        errors.append("❌ **Employee Code** is required (e.g., `EMP199999`).")
    elif not EMP_CODE_PATTERN.match(code_clean):
        errors.append(
            f"❌ **Employee Code** (`{code_clean}`) is invalid. Must match `EMP` + 6 digits (e.g., `EMP199999`)."
        )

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
        errors.append("❌ **Employee Code** is required (e.g., `EMP199999`).")
    elif not EMP_CODE_PATTERN.match(code_clean):
        errors.append(
            f"❌ **Employee Code** (`{code_clean}`) is invalid. Must match `EMP` + 6 digits (e.g., `EMP199999`)."
        )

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


def validate_terminate_form(emp_code: str, emp_mgr: EmployeeManager) -> list[str]:
    errors = []
    code_clean = (emp_code or "").strip()

    if not code_clean:
        errors.append("❌ **Employee Code to Offboard** is required.")
    elif not EMP_CODE_PATTERN.match(code_clean):
        errors.append(
            f"❌ **Employee Code** (`{code_clean}`) is invalid. Must match `EMP` + 6 digits (e.g., `EMP199999`)."
        )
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
# CACHED DATA ACCESS & SERVICES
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


def style_plotly_chart(fig):
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=20, r=20, t=50, b=20),
        font=dict(size=13),
        hovermode="x unified",
    )
    fig.update_xaxes(showgrid=False)
    fig.update_yaxes(gridcolor="rgba(148, 163, 184, 0.15)")
    return fig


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

    nav_section = st.radio(
        "Navigation",
        [
            "📈 Executive Overview",
            "🏆 Department Rankings & Trends",
            "👥 Employee Management",
        ],
        label_visibility="collapsed",
    )

    emp_action = None
    if nav_section == "👥 Employee Management":
        st.divider()
        st.markdown("**Employee Actions**")
        emp_action = st.selectbox(
            "Select Operation",
            [
                "🔍 Directory & Career History",
                "🔄 Promotion & Transfer",
                "📌 Assign Project",
                "➕ Onboard Employee",
                "🚫 Offboard Employee",
            ],
            label_visibility="collapsed",
        )


# ==============================================================================
# SECTION 1: EXECUTIVE OVERVIEW
# ==============================================================================
if nav_section == "📈 Executive Overview":
    kpis = load_executive_kpis()
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Active Headcount", f"{int(kpis['active_headcount']):,}")
    col2.metric("Avg Monthly Income", f"${kpis['avg_income']:,.2f}")
    col3.metric("Avg KPI Score", f"{kpis['avg_kpi']:.2f} / 100")
    col4.metric("Avg Attrition Risk", f"{kpis['avg_attrition_risk']:.2f}%")

    st.write("")
    dept_df = load_department_summary()

    c1, c2 = st.columns(2)
    with c1:
        with st.container(border=True):
            fig_kpi = px.bar(
                dept_df,
                x="Department",
                y="Avg_KPI",
                color="Avg_KPI",
                title="Average KPI Score by Department",
                color_continuous_scale="Blues",
                text_auto=".2f",
            )
            st.plotly_chart(style_plotly_chart(fig_kpi), use_container_width=True)

    with c2:
        with st.container(border=True):
            fig_risk = px.bar(
                dept_df,
                x="Department",
                y="Avg_Attrition_Risk",
                color="Avg_Attrition_Risk",
                title="Average Attrition Risk (%) by Department",
                color_continuous_scale="Reds",
                text_auto=".2f",
            )
            st.plotly_chart(style_plotly_chart(fig_risk), use_container_width=True)

    with st.container(border=True):
        st.subheader("Department Performance Summary")
        st.dataframe(dept_df, use_container_width=True, hide_index=True)

# ==============================================================================
# SECTION 2: DEPARTMENT RANKINGS & QUARTERLY TRENDS
# ==============================================================================
elif nav_section == "🏆 Department Rankings & Trends":
    with st.container(border=True):
        header_col, slider_col = st.columns([2, 1], vertical_alignment="center")
        with header_col:
            st.subheader("🏅 Top Performers by Department")
        with slider_col:
            top_n = st.slider("Top N per Department", min_value=3, max_value=15, value=5)

        top_df = load_top_performers(top_n=top_n)
        st.dataframe(top_df, use_container_width=True, hide_index=True)

    st.write("")
    with st.container(border=True):
        st.subheader("📈 Quarterly KPI Trajectory Across Departments")
        trends_df = load_quarterly_trends()
        fig_trend = px.line(
            trends_df,
            x="Period",
            y="Avg_KPI",
            color="Department",
            markers=True,
        )
        fig_trend.update_traces(line=dict(width=3), marker=dict(size=8))
        st.plotly_chart(style_plotly_chart(fig_trend), use_container_width=True)

# ==============================================================================
# SECTION 3: EMPLOYEE MANAGEMENT
# ==============================================================================
elif nav_section == "👥 Employee Management":
    available_depts = load_departments()
    is_admin = st.session_state.role == "Admin"

    def render_directory_and_audit():
        dir_col, hist_col = st.columns([1.25, 1])
        with dir_col:
            with st.container(border=True):
                st.subheader("🔍 Employee Directory")
                s_col1, s_col2 = st.columns([2, 1])
                search_term = s_col1.text_input("Search by Employee Code or Name", value="", placeholder="e.g., EMP199999")
                departments = ["All"] + available_depts
                selected_dept = s_col2.selectbox("Filter Department", departments)

                clean_search = (search_term or "").strip()
                if len(clean_search) > 50:
                    st.error("❌ Search query cannot exceed 50 characters.")
                else:
                    results_df = emp_mgr.search_employees(search_term=clean_search, department=selected_dept, limit=25)
                    st.dataframe(results_df, use_container_width=True, hide_index=True, height=340)

        with hist_col:
            with st.container(border=True):
                st.subheader("📜 Career & Compensation History")
                audit_code = st.text_input("Employee Code", value="EMP199999", placeholder="EMP199999", key="audit_emp_code")
                clean_audit = (audit_code or "").strip()
                if not clean_audit:
                    st.warning("⚠️ Enter an **Employee Code** (e.g., `EMP199999`).")
                elif not EMP_CODE_PATTERN.match(clean_audit):
                    st.error(f"❌ Invalid format `{clean_audit}`. Must match `EMP` + 6 digits.")
                else:
                    history_df = emp_mgr.get_scd2_history(clean_audit)
                    if history_df.empty:
                        st.info(f"ℹ️ No career history records found for `{clean_audit}`.")
                    else:
                        st.dataframe(history_df, use_container_width=True, hide_index=True, height=340)

    # --------------------------------------------------------------------------
    # ACTION 1: DIRECTORY & CAREER HISTORY
    # --------------------------------------------------------------------------
    if emp_action == "🔍 Directory & Career History":
        render_directory_and_audit()
        st.write("")
        with st.container(border=True):
            st.subheader("📋 Employee Project Roster")
            roster_code = st.text_input("Employee Code", value="EMP199999", placeholder="EMP199999", key="dir_roster_code")
            clean_roster = (roster_code or "").strip()
            if not clean_roster:
                st.warning("⚠️ Enter an **Employee Code** to view assigned projects.")
            elif not EMP_CODE_PATTERN.match(clean_roster):
                st.error(f"❌ Invalid format `{clean_roster}`. Employee Code must match `EMP` + 6 digits.")
            else:
                roster_df = emp_mgr.get_employee_projects(clean_roster)
                if roster_df.empty:
                    st.info(f"ℹ️ No projects currently assigned to `{clean_roster}`.")
                else:
                    st.dataframe(roster_df, use_container_width=True, hide_index=True)

    # --------------------------------------------------------------------------
    # ACTION 2: PROMOTION & TRANSFER
    # --------------------------------------------------------------------------
    elif emp_action == "🔄 Promotion & Transfer":
        with st.container(border=True):
            st.subheader("🔄 Promotion & Department Transfer")
            if not is_admin:
                st.warning("🔒 **Read-Only Analyst Session:** Sign in as `admin` to record promotions or department transfers.")
            else:
                with st.form("career_update_form"):
                    r1_c1, r1_c2, r1_c3 = st.columns(3)
                    target_code = r1_c1.text_input("Employee Code", value="EMP199999", placeholder="EMP199999")
                    new_dept = r1_c2.selectbox("New Department", available_depts)
                    new_role = r1_c3.selectbox("New Job Role", VALID_ROLES)

                    r2_c1, r2_c2 = st.columns(2)
                    new_level = r2_c1.selectbox(
                        "New Job Level",
                        VALID_JOB_LEVELS,
                        index=2,
                        format_func=lambda lvl: f"Level {lvl} (${LEVEL_SALARY_BOUNDS[lvl][0]:,.0f}–${LEVEL_SALARY_BOUNDS[lvl][1]:,.0f})",
                    )
                    new_income = r2_c2.number_input(
                        "New Monthly Income ($)",
                        min_value=1000.0,
                        max_value=25000.0,
                        value=9500.0,
                        step=250.0,
                    )

                    submitted = st.form_submit_button("Save Career Change", type="primary", use_container_width=True)

                    if submitted:
                        career_errors = validate_career_update_form(
                            target_code, new_dept, available_depts, new_role, int(new_level), float(new_income), emp_mgr
                        )
                        if career_errors:
                            for err in career_errors:
                                st.error(err)
                        else:
                            try:
                                apply_career_update(
                                    target_code.strip(),
                                    new_dept,
                                    new_role.strip(),
                                    int(new_level),
                                    float(new_income),
                                )
                                st.cache_data.clear()
                                st.success(
                                    f"✅ Career change saved for `{target_code.strip()}` (Level {int(new_level)} • {new_role} • {new_dept})!"
                                )
                            except Exception as e:
                                st.error(f"❌ Update failed: {e}")

        st.write("")
        render_directory_and_audit()

    # --------------------------------------------------------------------------
    # ACTION 3: ASSIGN PROJECT
    # --------------------------------------------------------------------------
    elif emp_action == "📌 Assign Project":
        projects_list = load_projects()
        project_options = {
            f"{p['project_code']} — {p['project_name']} ({p['status']})": p["project_code"]
            for p in projects_list
        }

        proj_col1, proj_col2 = st.columns([1, 1.25])
        with proj_col1:
            with st.container(border=True):
                st.subheader("📌 Assign Employee to Project")
                if not is_admin:
                    st.warning("🔒 **Read-Only Analyst Session:** Sign in as `admin` to assign projects.")
                elif not project_options:
                    st.info("ℹ️ No projects available for assignment.")
                else:
                    with st.form("project_assign_form"):
                        assign_emp_code = st.text_input("Employee Code", value="EMP199999", placeholder="e.g., EMP199999")
                        selected_proj_label = st.selectbox("Project", list(project_options.keys()))
                        project_role = st.selectbox("Project Role", VALID_PROJECT_ROLES)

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
                                        assign_emp_code.strip(),
                                        chosen_proj_code,
                                        project_role,
                                    )
                                    st.cache_data.clear()
                                    if action == "updated":
                                        st.success(
                                            f"✅ Updated `{assign_emp_code.strip()}` on project `{chosen_proj_code}` to **{project_role}**!"
                                        )
                                    else:
                                        st.success(
                                            f"✅ Assigned `{assign_emp_code.strip()}` to project `{chosen_proj_code}` as **{project_role}**!"
                                        )
                                except Exception as e:
                                    st.error(f"❌ Project assignment failed: {e}")

        with proj_col2:
            with st.container(border=True):
                st.subheader("📋 Employee Project Roster")
                roster_code = st.text_input("Employee Code", value="EMP199999", placeholder="EMP199999", key="proj_roster_code")
                clean_roster = (roster_code or "").strip()
                if not clean_roster:
                    st.warning("⚠️ Enter an **Employee Code** to view assigned projects.")
                elif not EMP_CODE_PATTERN.match(clean_roster):
                    st.error(f"❌ Invalid format `{clean_roster}`. Employee Code must match `EMP` + 6 digits.")
                else:
                    roster_df = emp_mgr.get_employee_projects(clean_roster)
                    if roster_df.empty:
                        st.info(f"ℹ️ No projects currently assigned to `{clean_roster}`.")
                    else:
                        st.dataframe(roster_df, use_container_width=True, hide_index=True)

        st.write("")
        render_directory_and_audit()

    # --------------------------------------------------------------------------
    # ACTION 4: ONBOARD EMPLOYEE
    # --------------------------------------------------------------------------
    elif emp_action == "➕ Onboard Employee":
        with st.container(border=True):
            st.subheader("➕ Onboard New Employee")
            if not is_admin:
                st.warning("🔒 **Read-Only Analyst Session:** Sign in as `admin` to onboard new employees.")
            else:
                with st.form("create_emp_form"):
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
                                new_emp = Employee(
                                    emp_code=new_code.strip(),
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
                                st.success(f"✅ Employee `{new_code.strip()}` onboarded and active!")
                            except Exception as e:
                                st.error(f"❌ Error onboarding employee: {e}")

        st.write("")
        render_directory_and_audit()

    # --------------------------------------------------------------------------
    # ACTION 5: OFFBOARD EMPLOYEE
    # --------------------------------------------------------------------------
    elif emp_action == "🚫 Offboard Employee":
        with st.container(border=True):
            st.subheader("🚫 Offboard Employee")
            if not is_admin:
                st.warning("🔒 **Read-Only Analyst Session:** Sign in as `admin` to offboard employees.")
            else:
                with st.form("terminate_emp_form"):
                    term_code = st.text_input("Employee Code to Offboard", placeholder="EMP200001")
                    if st.form_submit_button("Offboard Employee", type="primary", use_container_width=True):
                        term_errors = validate_terminate_form(term_code, emp_mgr)
                        if term_errors:
                            for err in term_errors:
                                st.error(err)
                        else:
                            try:
                                emp_mgr.delete_employee(term_code.strip())
                                st.cache_data.clear()
                                st.warning(
                                    f"⚠️ Employee `{term_code.strip()}` has been offboarded and marked as Terminated."
                                )
                            except Exception as e:
                                st.error(f"❌ Offboarding failed: {e}")

        st.write("")
        render_directory_and_audit()
