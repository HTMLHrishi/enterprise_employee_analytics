import re
import streamlit as st
import plotly.express as px
from src.db_manager import DatabaseManager
from src.models import Employee
from src.services import EmployeeManager, AnalyticsService

st.set_page_config(
    page_title="Enterprise Employee Analytics & DW",
    page_icon="📊",
    layout="wide",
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
            "name": "HR Warehouse Admin",
        },
        auth_cfg.get("analyst_user", "analyst"): {
            "password": auth_cfg.get("analyst_pass", "Analyst@2026"),
            "role": "Analyst",
            "name": "BI Data Analyst",
        },
    }


def enforce_authentication():
    if "authenticated" not in st.session_state:
        st.session_state.authenticated = False
        st.session_state.username = None
        st.session_state.role = None
        st.session_state.display_name = None

    if not st.session_state.authenticated:
        _, center_col, _ = st.columns([1, 1.4, 1])
        with center_col:
            st.title("🔐 Enterprise HR Data Warehouse")
            st.caption("Hybrid 3NF OLTP + Kimball Star Schema OLAP Portal — Sign In")

            with st.form("login_form"):
                username = st.text_input("Username", placeholder="Enter username (admin or analyst)")
                password = st.text_input("Password", type="password", placeholder="Enter password")
                submitted = st.form_submit_button("Sign In", use_container_width=True)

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

            st.info("💡 **Demo Accounts:** `admin` / `Admin@2026` (Full CRUD + SCD2) | `analyst` / `Analyst@2026` (Read-Only Analytics)")
        st.stop()

    with st.sidebar:
        st.markdown(f"### 👤 {st.session_state.display_name}")
        st.caption(f"Signed in as `{st.session_state.username}` • Role: **{st.session_state.role}**")
        if st.button("🚪 Logout", use_container_width=True):
            st.session_state.authenticated = False
            st.session_state.username = None
            st.session_state.role = None
            st.session_state.display_name = None
            st.rerun()


enforce_authentication()

# ==============================================================================
# VALIDATION RULES & CONSTRAINTS (ALIGNED WITH HR DATASET & WAREHOUSE SCHEMA)
# ==============================================================================
EMP_CODE_PATTERN = re.compile(r"^EMP\d{6}$")
NAME_PATTERN = re.compile(r"^[A-Za-z][A-Za-z\s'-]{1,49}$")
EMAIL_PATTERN = re.compile(r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$")
ROLE_PATTERN = re.compile(r"^[A-Za-z][A-Za-z\s/&'-]{1,99}$")

VALID_GENDERS = ["Male", "Female", "Other"]

# Salary bands aligned with WA_Fn-UseC_-HR-Employee-Attrition.csv JobLevel distribution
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
    role_clean = (job_role or "").strip()

    # 1. Emp Code
    if not code_clean:
        errors.append("❌ **Emp Code** is required (format: `EMP` followed by 6 digits, e.g., `EMP200001`).")
    elif not EMP_CODE_PATTERN.match(code_clean):
        errors.append(
            f"❌ **Emp Code** (`{code_clean}`) is invalid. Must be uppercase `EMP` + exactly 6 digits (e.g., `EMP200001`)."
        )

    # 2. First Name
    if not fname_clean:
        errors.append("❌ **First Name** is required and cannot be blank.")
    elif not NAME_PATTERN.match(fname_clean):
        errors.append("❌ **First Name** must be 2–50 alphabetic characters (letters, spaces, hyphens, or apostrophes).")

    # 3. Last Name
    if not lname_clean:
        errors.append("❌ **Last Name** is required and cannot be blank.")
    elif not NAME_PATTERN.match(lname_clean):
        errors.append("❌ **Last Name** must be 2–50 alphabetic characters (letters, spaces, hyphens, or apostrophes).")

    # 4. Email
    if not email_clean:
        errors.append("❌ **Email** is required and cannot be blank.")
    elif not EMAIL_PATTERN.match(email_clean):
        errors.append(f"❌ **Email** (`{email_clean}`) is not a valid email address (e.g., `name@enterprise.com`).")

    # 5. Department
    if not department or department not in valid_departments:
        errors.append(f"❌ **Department** must be selected from: {', '.join(valid_departments)}.")

    # 6. Job Role (explicitly catches empty placeholder!)
    if not role_clean:
        errors.append("❌ **Job Role** is required and cannot be left empty.")
    elif not ROLE_PATTERN.match(role_clean):
        errors.append("❌ **Job Role** must be 2–100 characters and start with a letter.")

    # 7. Job Level
    if not isinstance(job_level, int) or not (1 <= job_level <= 5):
        errors.append("❌ **Job Level** must be an integer between `1` and `5`.")

    # 8. Monthly Income & Job Level alignment
    if monthly_income is None or monthly_income <= 0:
        errors.append("❌ **Monthly Income ($)** must be greater than `$0.00`.")
    elif job_level in LEVEL_SALARY_BOUNDS:
        min_sal, max_sal = LEVEL_SALARY_BOUNDS[job_level]
        if not (min_sal <= monthly_income <= max_sal):
            errors.append(
                f"❌ **Monthly Income (`${monthly_income:,.2f}`)** is outside the permitted range for **Job Level {job_level}** (`${min_sal:,.0f} – ${max_sal:,.0f}`)."
            )

    # 9. Gender
    if not gender or gender not in VALID_GENDERS:
        errors.append(f"❌ **Gender** must be selected from: {', '.join(VALID_GENDERS)}.")

    # 10. Duplicate Emp Code / Email check in database
    if EMP_CODE_PATTERN.match(code_clean):
        existing_code = emp_mgr.search_employees(search_term=code_clean, department="All", limit=5)
        if not existing_code.empty and "emp_code" in existing_code.columns:
            if (existing_code["emp_code"].str.upper() == code_clean.upper()).any():
                errors.append(f"❌ **Emp Code** `{code_clean}` already exists in the database.")

    if EMAIL_PATTERN.match(email_clean):
        existing_email = emp_mgr.search_employees(search_term=email_clean, department="All", limit=5)
        if not existing_email.empty and "email" in existing_email.columns:
            if (existing_email["email"].str.lower() == email_clean.lower()).any():
                errors.append(f"❌ **Email** `{email_clean}` is already registered to another employee.")

    return errors


def validate_scd2_form(
    emp_code: str,
    new_dept: str,
    valid_departments: list[str],
    new_role: str,
    new_income: float,
    emp_mgr: EmployeeManager,
) -> list[str]:
    errors = []
    code_clean = (emp_code or "").strip()
    role_clean = (new_role or "").strip()

    # 1. Employee Code
    if not code_clean:
        errors.append("❌ **Employee Code** is required (e.g., `EMP199999`).")
    elif not EMP_CODE_PATTERN.match(code_clean):
        errors.append(
            f"❌ **Employee Code** (`{code_clean}`) is invalid. Must match `EMP` + 6 digits (e.g., `EMP199999`)."
        )

    # 2. New Department
    if not new_dept or new_dept not in valid_departments:
        errors.append(f"❌ **New Department** must be selected from: {', '.join(valid_departments)}.")

    # 3. New Job Role
    if not role_clean:
        errors.append("❌ **New Job Role** is required and cannot be left empty.")
    elif not ROLE_PATTERN.match(role_clean):
        errors.append("❌ **New Job Role** must be 2–100 characters and start with a letter.")

    # 4. New Monthly Income
    if new_income is None or not (1000.0 <= new_income <= 25000.0):
        errors.append("❌ **New Monthly Income ($)** must be between `$1,000.00` and `$25,000.00`.")

    # 5. Existence, Active Status, and No-Op check
    if EMP_CODE_PATTERN.match(code_clean):
        hist_df = emp_mgr.get_scd2_history(code_clean)
        if hist_df.empty:
            errors.append(f"❌ **Employee Code** `{code_clean}` does not exist in `Dim_Employee` (valid range: `EMP100000`–`EMP199999`).")
        else:
            active_rows = hist_df[hist_df["is_current"] == 1] if "is_current" in hist_df.columns else hist_df
            if active_rows.empty:
                errors.append(f"❌ Employee `{code_clean}` has no active dimension record.")
            else:
                curr = active_rows.iloc[0]
                if curr.get("employment_status") == "Terminated":
                    errors.append(f"❌ Employee `{code_clean}` is **Terminated** and cannot receive a promotion or transfer.")
                elif (
                    curr.get("department_name") == new_dept
                    and str(curr.get("job_role", "")).strip().lower() == role_clean.lower()
                    and abs(float(curr.get("monthly_income", 0)) - float(new_income)) < 0.01
                ):
                    errors.append(
                        "⚠️ **No changes detected:** The selected Department, Job Role, and Monthly Income are identical to the employee's current active record."
                    )

    return errors


def validate_terminate_form(emp_code: str, emp_mgr: EmployeeManager) -> list[str]:
    errors = []
    code_clean = (emp_code or "").strip()

    if not code_clean:
        errors.append("❌ **Employee Code to Terminate** is required.")
    elif not EMP_CODE_PATTERN.match(code_clean):
        errors.append(
            f"❌ **Employee Code** (`{code_clean}`) is invalid. Must match `EMP` + 6 digits (e.g., `EMP199999`)."
        )
    else:
        hist_df = emp_mgr.get_scd2_history(code_clean)
        if hist_df.empty:
            errors.append(f"❌ **Employee Code** `{code_clean}` was not found in the database.")
        elif "is_current" in hist_df.columns and "employment_status" in hist_df.columns:
            active_rows = hist_df[hist_df["is_current"] == 1]
            if not active_rows.empty and active_rows.iloc[0]["employment_status"] == "Terminated":
                errors.append(f"⚠️ Employee `{code_clean}` is already marked as **Terminated**.")

    return errors


# ==============================================================================
# INITIALIZE SERVICES & MAIN DASHBOARD
# ==============================================================================
@st.cache_resource
def get_services():
    db = DatabaseManager()
    return EmployeeManager(db), AnalyticsService(db)


emp_mgr, analytics = get_services()

st.title("📊 Enterprise Employee Analytics & Data Warehouse")
st.caption("Hybrid 3NF OLTP + Kimball Star Schema OLAP with Slowly Changing Dimensions (SCD Type 2)")

tab1, tab2, tab3 = st.tabs([
    "📈 Executive Overview",
    "🏆 Department Rankings & Trends",
    "👥 Employee Management & SCD Type 2",
])

# ==============================================================================
# TAB 1: EXECUTIVE OVERVIEW
# ==============================================================================
with tab1:
    kpis = analytics.get_executive_kpis()
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Active Headcount", f"{int(kpis['active_headcount']):,}")
    col2.metric("Avg Monthly Income", f"${kpis['avg_income']:,.2f}")
    col3.metric("Avg KPI Score", f"{kpis['avg_kpi']:.2f} / 100")
    col4.metric("Avg Attrition Risk", f"{kpis['avg_attrition_risk']:.2f}%")

    st.divider()
    dept_df = analytics.get_department_summary()

    c1, c2 = st.columns(2)
    with c1:
        fig_kpi = px.bar(
            dept_df,
            x="Department",
            y="Avg_KPI",
            color="Avg_KPI",
            title="Average KPI Score by Department",
            color_continuous_scale="Blues",
        )
        st.plotly_chart(fig_kpi, use_container_width=True)

    with c2:
        fig_risk = px.bar(
            dept_df,
            x="Department",
            y="Avg_Attrition_Risk",
            color="Avg_Attrition_Risk",
            title="Average Attrition Risk (%) by Department",
            color_continuous_scale="Reds",
        )
        st.plotly_chart(fig_risk, use_container_width=True)

    st.subheader("Department Performance Summary (Star Schema Aggregation)")
    st.dataframe(dept_df, use_container_width=True, hide_index=True)

# ==============================================================================
# TAB 2: DEPARTMENT RANKINGS & QUARTERLY TRENDS
# ==============================================================================
with tab2:
    st.subheader("Top Performers by Department (SQL DENSE_RANK Window Function)")
    top_n = st.slider("Select Top N Performers per Department", min_value=3, max_value=15, value=5)
    top_df = analytics.get_top_performers_by_dept(top_n=top_n)
    st.dataframe(top_df, use_container_width=True, hide_index=True)

    st.divider()
    st.subheader("Quarterly KPI & Attrition Risk Trends")
    trends_df = analytics.get_quarterly_trends()
    fig_trend = px.line(
        trends_df,
        x="Period",
        y="Avg_KPI",
        color="Department",
        markers=True,
        title="Quarterly KPI Trajectory Across Departments",
    )
    st.plotly_chart(fig_trend, use_container_width=True)

# ==============================================================================
# TAB 3: EMPLOYEE CRUD & LIVE SCD TYPE 2 SIMULATOR
# ==============================================================================
with tab3:
    available_depts = emp_mgr.get_departments()
    is_admin = st.session_state.role == "Admin"

    col_left, col_right = st.columns([1.2, 1])

    with col_left:
        st.subheader("🔍 Directory Search (OLTP)")
        s_col1, s_col2 = st.columns([2, 1])
        search_term = s_col1.text_input("Search by Employee Code or Name", value="EMP199", placeholder="e.g., EMP199999")
        departments = ["All"] + available_depts
        selected_dept = s_col2.selectbox("Filter Department", departments)

        clean_search = (search_term or "").strip()
        if len(clean_search) > 50:
            st.error("❌ Search query cannot exceed 50 characters.")
        else:
            results_df = emp_mgr.search_employees(search_term=clean_search, department=selected_dept, limit=25)
            st.dataframe(results_df, use_container_width=True, hide_index=True)

    with col_right:
        st.subheader("🔄 Live SCD Type 2 Promotion / Transfer")
        if not is_admin:
            st.warning("🔒 **Read-Only Analyst Session:** Sign in as `admin` to execute SCD Type 2 updates.")
        else:
            with st.form("scd2_form"):
                target_code = st.text_input("Employee Code", value="EMP199999", placeholder="EMP199999")
                new_dept = st.selectbox("New Department", available_depts)
                new_role = st.text_input("New Job Role", value="Senior Lead Engineer", placeholder="e.g., Senior Lead Engineer")
                new_income = st.number_input("New Monthly Income ($)", min_value=1000.0, max_value=25000.0, value=9500.0, step=250.0)
                submitted = st.form_submit_button("Apply SCD Type 2 Update")

                if submitted:
                    scd2_errors = validate_scd2_form(
                        target_code, new_dept, available_depts, new_role, float(new_income), emp_mgr
                    )
                    if scd2_errors:
                        for err in scd2_errors:
                            st.error(err)
                    else:
                        try:
                            emp_mgr.update_employee_scd2(
                                target_code.strip(), new_dept, new_role.strip(), float(new_income)
                            )
                            st.success(
                                f"✅ SCD Type 2 update applied for `{target_code.strip()}`! Old dimension row expired (`is_current = 0`), new version active (`is_current = 1`)."
                            )
                        except Exception as e:
                            st.error(f"❌ Update failed: {e}")

        st.subheader("📜 SCD Type 2 Dimension Audit Trail")
        audit_code = st.text_input("Inspect Version History for Employee Code", value="EMP199999", placeholder="EMP199999")
        clean_audit = (audit_code or "").strip()
        if not clean_audit:
            st.warning("⚠️ Enter an **Employee Code** (e.g., `EMP199999`) to inspect its dimension history.")
        elif not EMP_CODE_PATTERN.match(clean_audit):
            st.error(f"❌ Invalid format `{clean_audit}`. Employee Code must match `EMP` + 6 digits (e.g., `EMP199999`).")
        else:
            history_df = emp_mgr.get_scd2_history(clean_audit)
            if history_df.empty:
                st.info(f"ℹ️ No dimension history records found for `{clean_audit}`.")
            else:
                st.dataframe(history_df, use_container_width=True, hide_index=True)

    st.divider()
    exp1, exp2 = st.columns(2)

    with exp1:
        with st.expander("➕ Onboard New Employee (OLTP + OLAP Dim_Employee v1)", expanded=is_admin):
            if not is_admin:
                st.warning("🔒 **Read-Only Analyst Session:** Sign in as `admin` to onboard new employees.")
            else:
                with st.form("create_emp_form"):
                    c1, c2, c3 = st.columns(3)
                    new_code = c1.text_input("Emp Code", placeholder="EMP200001")
                    fname = c2.text_input("First Name", placeholder="Aarav")
                    lname = c3.text_input("Last Name", placeholder="Sharma")

                    c4, c5, c6 = st.columns(3)
                    email = c4.text_input("Email", placeholder="aarav.sharma@enterprise.com")
                    dept = c5.selectbox("Department", available_depts, key="create_dept")
                    role = c6.text_input("Job Role", placeholder="Data Engineer")

                    c7, c8, c9 = st.columns(3)
                    level = c7.number_input("Job Level (1-5)", min_value=1, max_value=5, value=2, step=1)
                    income = c8.number_input("Monthly Income ($)", min_value=1000.0, max_value=25000.0, value=6000.0, step=250.0)
                    gender = c9.selectbox("Gender", VALID_GENDERS)

                    if st.form_submit_button("Create Employee"):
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
                                st.success(
                                    f"✅ Employee `{new_code.strip()}` created in OLTP and `Dim_Employee` (Version 1)!"
                                )
                            except Exception as e:
                                st.error(f"❌ Error creating employee: {e}")

    with exp2:
        with st.expander("🚫 Offboard / Terminate Employee (Soft Delete)", expanded=is_admin):
            if not is_admin:
                st.warning("🔒 **Read-Only Analyst Session:** Sign in as `admin` to terminate employees.")
            else:
                with st.form("terminate_emp_form"):
                    term_code = st.text_input("Employee Code to Terminate", placeholder="EMP200001")
                    if st.form_submit_button("Terminate Employee"):
                        term_errors = validate_terminate_form(term_code, emp_mgr)
                        if term_errors:
                            for err in term_errors:
                                st.error(err)
                        else:
                            try:
                                emp_mgr.delete_employee(term_code.strip())
                                st.warning(
                                    f"⚠️ Employee `{term_code.strip()}` marked as Terminated in OLTP and expired in `Dim_Employee`."
                                )
                            except Exception as e:
                                st.error(f"❌ Termination failed: {e}")