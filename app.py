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
    col_left, col_right = st.columns([1.2, 1])

    with col_left:
        st.subheader("🔍 Directory Search (OLTP)")
        s_col1, s_col2 = st.columns([2, 1])
        search_term = s_col1.text_input("Search by Employee Code or Name", placeholder="e.g., EMP000001")
        departments = ["All"] + emp_mgr.get_departments()
        selected_dept = s_col2.selectbox("Filter Department", departments)

        results_df = emp_mgr.search_employees(search_term=search_term, department=selected_dept, limit=25)
        st.dataframe(results_df, use_container_width=True, hide_index=True)

    with col_right:
        st.subheader("🔄 Live SCD Type 2 Promotion / Transfer")
        with st.form("scd2_form"):
            target_code = st.text_input("Employee Code", value="EMP000001")
            new_dept = st.selectbox("New Department", emp_mgr.get_departments())
            new_role = st.text_input("New Job Role", value="Senior Lead Engineer")
            new_income = st.number_input("New Monthly Income ($)", min_value=1000.0, value=9500.0, step=250.0)
            submitted = st.form_submit_button("Apply SCD Type 2 Update")

            if submitted:
                try:
                    emp_mgr.update_employee_scd2(target_code.strip(), new_dept, new_role.strip(), new_income)
                    st.success(f"SCD Type 2 update applied for {target_code}! Old dimension row expired, new version active.")
                except Exception as e:
                    st.error(f"Update failed: {e}")

        st.subheader("📜 SCD Type 2 Dimension Audit Trail")
        audit_code = st.text_input("Inspect Version History for Employee Code", value="EMP000001")
        history_df = emp_mgr.get_scd2_history(audit_code.strip())
        st.dataframe(history_df, use_container_width=True, hide_index=True)

    st.divider()
    exp1, exp2 = st.columns(2)

    with exp1:
        with st.expander("➕ Onboard New Employee (OLTP + OLAP Dim_Employee v1)"):
            with st.form("create_emp_form"):
                c1, c2, c3 = st.columns(3)
                new_code = c1.text_input("Emp Code", placeholder="EMP999001")
                fname = c2.text_input("First Name", placeholder="Aarav")
                lname = c3.text_input("Last Name", placeholder="Sharma")

                c4, c5, c6 = st.columns(3)
                email = c4.text_input("Email", placeholder="aarav.sharma@enterprise.com")
                dept = c5.selectbox("Department", emp_mgr.get_departments(), key="create_dept")
                role = c6.text_input("Job Role", placeholder="Data Engineer")

                c7, c8, c9 = st.columns(3)
                level = c7.number_input("Job Level (1-5)", min_value=1, max_value=5, value=2)
                income = c8.number_input("Monthly Income ($)", min_value=1000.0, value=6000.0, step=250.0)
                gender = c9.selectbox("Gender", ["Male", "Female", "Other"])

                if st.form_submit_button("Create Employee"):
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
                        st.success(f"Employee {new_code} created in OLTP and Dim_Employee (Version 1)!")
                    except Exception as e:
                        st.error(f"Error creating employee: {e}")

    with exp2:
        with st.expander("🚫 Offboard / Terminate Employee (Soft Delete)"):
            with st.form("terminate_emp_form"):
                term_code = st.text_input("Employee Code to Terminate", placeholder="EMP999001")
                if st.form_submit_button("Terminate Employee"):
                    try:
                        emp_mgr.delete_employee(term_code.strip())
                        st.warning(f"Employee {term_code} marked as Terminated in OLTP and expired in Dim_Employee.")
                    except Exception as e:
                        st.error(f"Termination failed: {e}")