# Enterprise Employee Analytics & Data Warehouse

A full-stack, cloud-deployed **Hybrid OLTP + OLAP Data Warehouse & Executive Analytics Platform** built with **MySQL 8**, **Python (Pandas, SQLAlchemy, Faker)**, and **Streamlit**.

The system models an enterprise workforce of **100,000+ employees**, combining a normalized **3NF Operational (OLTP)** layer for live HR updates with a **Kimball Star Schema (OLAP)** layer featuring **Slowly Changing Dimensions (SCD Type 2)** for historical career tracking and executive reporting.

---

## Live Deployment

- **Live Web Application:** [Enterprise Employee Analytics Dashboard](https://enterpriseemployeeanalytics-lxs975e3237tkrnde8hac3.streamlit.app)
- **Cloud Database:** Managed MySQL 8.0 Instance (Aiven Cloud)

---

## System Architecture

The platform follows a three-layer **ELT (Extract, Load, Transform)** data pipeline:

```text
┌─────────────────────────┐     ┌─────────────────────────┐     ┌─────────────────────────────┐
│   1. Staging Layer      │     │   2. 3NF OLTP Layer     │     │   3. Star Schema OLAP       │
│   (Raw Bulk Landing)    │     │   (Current State)       │     │   (Analytics & History)     │
├─────────────────────────┤     ├─────────────────────────┤     ├─────────────────────────────┤
│ • stg_employees         │     │ • departments           │     │ • Dim_Department            │
│ • stg_projects          │ ──▶ │ • employees             │ ──▶ │ • Dim_Employee (SCD Type 2) │
│ • stg_reviews           │     │ • projects              │     │ • Dim_Project               │
└─────────────────────────┘     │ • performance_reviews   │     │ • Dim_Date                  │
                                └─────────────────────────┘     │ • Fact_PerformanceReviews   │
                                                                └─────────────────────────────┘
```

### Key Architectural Highlights

1. **In-Database ELT Transformations:** Python extracts synthesized workforce records and bulk-loads them into indexed staging tables (`stg_*`). All normalization, surrogate key assignment, composite attrition risk scoring, and SCD Type 2 versioning execute inside MySQL via set-based SQL, CTEs, and Window Functions (`sp_run_full_etl`).
2. **Slowly Changing Dimensions (SCD Type 2):** `Dim_Employee` preserves complete career trajectories (`117,078` versioned rows across `100,000` unique employees). Promotions and department transfers expire the active record (`is_current = 0`, `end_date = CURDATE()`) and insert a new version (`version_num + 1`, `is_current = 1`) atomically.
3. **Singleton Data Access Layer (DAL):** `src/db_manager.py` implements a thread-safe Singleton connection pool using SQLAlchemy, supporting both Streamlit Cloud `st.secrets` and local `.env` configurations.

---

## Database Schema Design

### Normalized 3NF OLTP Tables (Operational System)

- **`departments`**: Master lookup table eliminating redundant department strings.
- **`employees`**: Stores the active operational snapshot of each employee (`EMP100000` – `EMP199999`), current job role, compensation, and status.
- **`projects`**: Tracks departmental initiatives, budgets, timelines, and delivery status.
- **`performance_reviews`**: Stores granular project evaluations, KPI scores, logged hours, and derived `attrition_risk_score`.

### Kimball Star Schema OLAP Tables (Data Warehouse)

- **`Dim_Employee` (SCD Type 2)**: Uses auto-incrementing surrogate keys (`employee_sk`) alongside business natural keys (`emp_code`) to maintain full historical versions of department transfers and salary revisions.
- **`Dim_Department`**: Departmental context (`dept_sk`, `dept_code`, `dept_name`).
- **`Dim_Project`**: Project metadata (`project_sk`, `project_code`, `project_name`, `budget`, `status`).
- **`Dim_Date`**: Pre-parsed calendar dimension (`date_key` in `YYYYMMDD` format, year, quarter, month) for high-speed temporal rollups without runtime date parsing.
- **`Fact_PerformanceReviews`**: Central fact table connecting all four dimensions (`employee_sk`, `dept_sk`, `project_sk`, `date_key`) and storing core analytical metrics (`kpi_score`, `performance_rating`, `hours_logged`, `attrition_risk_score`).

---

## Dashboard Features

1. **Executive Overview**
   - Real-time workforce KPIs: Active Headcount (`100,000`), Average Monthly Income, Average KPI Score, and Composite Attrition Risk (`%`).
   - Cross-departmental performance and flight-risk comparisons powered by Star Schema aggregations.
2. **Department Rankings & Trends**
   - Advanced analytical queries utilizing SQL **Common Table Expressions (CTEs)** and **Window Functions** (`DENSE_RANK()`, `LAG()`, rolling averages) to benchmark top performers and quarterly KPI trajectories.
3. **Employee Management & Live SCD Type 2 Portal**
   - Instant OLTP directory search by employee code or name.
   - Interactive promotion/transfer workflow invoking `sp_update_employee_scd2` to update the 3NF operational table and version `Dim_Employee` in real time.

---

## Repository Structure

```text
enterprise_employee_analytics/
├── app.py                              # Main Streamlit multi-tab analytical application
├── requirements.txt                    # Python dependencies for local & cloud execution
├── README.md                           # Project architecture and setup documentation
├── diagrams/
│   ├── ER Diagram.png                  # 3NF OLTP Entity-Relationship diagram
│   └── Star Schema.png                 # Kimball OLAP Star Schema diagram
├── sql/
│   ├── 01_create_schemas_and_tables.sql # DDL for Staging, OLTP, and Star Schema tables
│   ├── 02_etl_stored_procedures.sql     # ELT pipeline & SCD Type 2 stored procedures
│   └── 03_analytical_queries.sql        # CTE & Window Function OLAP queries
└── src/
    ├── db_manager.py                   # Singleton SQLAlchemy connection manager
    ├── generate_data.py                # Synthetic enterprise dataset generator (100K+ rows)
    └── load_staging.py                 # High-throughput bulk loader into MySQL staging
```

---

## Local Setup & Execution

### 1. Clone the Repository & Install Dependencies

```bash
git clone https://github.com/HTMLHrishi/enterprise_employee_analytics.git
cd enterprise_employee_analytics
pip install -r requirements.txt
```

### 2. Configure Database Credentials

Create a `.env` file in the root directory:

```env
DB_HOST=localhost
DB_PORT=3306
DB_USER=root
DB_PASS=your_mysql_password
DB_NAME=hr_enterprise_dw
```

### 3. Initialize Database & Run the ELT Pipeline

1. Execute `sql/01_create_schemas_and_tables.sql` in MySQL to create the schema and tables.
2. Execute `sql/02_etl_stored_procedures.sql` to register `sp_run_full_etl` and `sp_update_employee_scd2`.
3. Generate and load the staging data, then trigger the in-database transformation:
   ```bash
   python src/generate_data.py
   python src/load_staging.py
   ```
   ```sql
   CALL hr_enterprise_dw.sp_run_full_etl();
   ```

### 4. Launch the Streamlit Application

```bash
streamlit run app.py
```

---

## Technology Stack

- **Database & Data Warehousing:** MySQL 8.0, Stored Procedures, CTEs, Window Functions, SCD Type 2
- **Backend & Data Engineering:** Python 3, SQLAlchemy, MySQL Connector, Pandas, Faker
- **Frontend & Visualization:** Streamlit, Plotly Express
- **Cloud & DevOps:** Streamlit Community Cloud, Aiven Managed MySQL, Git/GitHub
