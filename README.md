# 📊 Enterprise Employee Analytics & Data Warehouse

**Live Application:** [Enterprise Employee Analytics Dashboard](https://enterpriseemployeeanalytics-lxs975e3237tkrnde8hac3.streamlit.app)

An end-to-end **Hybrid Enterprise Data Warehouse (3NF OLTP + Kimball Star Schema OLAP)** and interactive analytics platform built with **Python, MySQL 8 (Aiven Cloud), SQLAlchemy, and Streamlit**. Designed to ingest, normalize, and analyze **100,000+ employee records** with full **Slowly Changing Dimension (SCD Type 2)** career history tracking.

---

## 🏗️ System Architecture & ELT Pipeline

This project implements an **ELT (Extract, Load, Transform)** architecture separating operational consistency from analytical performance:

```text
┌─────────────────────────┐     ┌──────────────────────────┐     ┌──────────────────────────────────┐
│   1. Extract & Load     │     │   2. 3NF OLTP Layer      │     │   3. Kimball Star Schema OLAP    │
│   (Python Bulk Load)    │────▶│   (Current State)        │────▶│   (Historical & Analytics)       │
├─────────────────────────┤     ├──────────────────────────┤     ├──────────────────────────────────┤
│ • stg_employees         │     │ • departments            │     │ • Dim_Employee (SCD Type 2)      │
│ • stg_projects          │     │ • employees              │     │ • Dim_Department                 │
│ • stg_reviews           │     │ • projects               │     │ • Dim_Project                    │
│                         │     │ • performance_reviews    │     │ • Dim_Date                       │
│                         │     │                          │     │ • Fact_PerformanceReviews        │
└─────────────────────────┘     └──────────────────────────┘     └──────────────────────────────────┘
         ▲                                   ▲                                    ▲
   data_synthesizer.py               sp_run_full_etl()                   sp_update_employee_scd2()
   & load_staging.py                 (In-DB SQL Engine)                  (Live Streamlit Updates)
```

1. **Extract & Load (`src/data_synthesizer.py` & `src/load_staging.py`):** Generates realistic enterprise HR datasets (including historical promotions/transfers) and bulk-loads raw records into MySQL staging tables (`stg_*`).
2. **In-Database Transformation (`sql/02_etl_stored_procedures.sql`):** Set-based SQL stored procedures (`sp_run_full_etl`) normalize entities into 3NF OLTP tables, derive composite attrition risk scores, assign surrogate keys, and populate the Kimball Star Schema using CTEs and Window Functions.
3. **Live SCD Type 2 Engine (`sp_update_employee_scd2`):** Atomically updates an employee's active record in OLTP `employees`, expires their prior dimension record (`is_current = 0`, `end_date = CURDATE()`), and inserts a new active version (`version_num + 1`, `is_current = 1`) in `Dim_Employee`.

---

## 🗄️ Data Model & Warehouse Scale

### Database Layers (`hr_enterprise_dw`)

- **3NF OLTP Layer:** `departments`, `employees` (`100,000` active records, `EMP100000`–`EMP199999`), `projects`, and `performance_reviews` (`100,000` evaluations).
- **Kimball Star Schema OLAP Layer:**
  - **`Fact_PerformanceReviews`:** Central fact table storing `kpi_score`, `performance_rating`, `hours_logged`, and `attrition_risk_score` linked via surrogate keys.
  - **`Dim_Employee` (SCD Type 2):** Maintains **`117,078` total rows** (`100,000` active current snapshots + `17,078` historical career versions).
  - **`Dim_Department`, `Dim_Project`, `Dim_Date`:** Conformed dimensions enabling zero-overhead analytical slicing by department, project status, year, quarter, and month.

### Schema Diagrams

- **3NF Operational ER Diagram:** [`diagrams/ER Diagram.png`](diagrams/ER%20Diagram.png)
- **Kimball Star Schema Diagram:** [`diagrams/Star Schema.png`](diagrams/Star%20Schema.png)

---

## ✨ Key Application Features (`app.py`)

1. **Executive Overview:**
   - Real-time KPI cards (`100,000` Active Headcount, `$6,505.16` Avg Monthly Income, `77.19 / 100` Avg KPI Score, `32.49%` Avg Attrition Risk).
   - Interactive Plotly visualizations and Star Schema aggregations across **Research & Development**, **Sales**, and **Human Resources**.
2. **Department Rankings & Trends:**
   - Advanced SQL analytics (`sql/03_analytical_queries.sql`) leveraging **Common Table Expressions (CTEs)** and **Window Functions** (`RANK()`, `DENSE_RANK()`, running averages, and quarterly performance trends).
3. **Employee Management & Live SCD Type 2:**
   - Real-time OLTP directory search by employee code or name and department filter.
   - Live promotion/transfer workflow invoking `sp_update_employee_scd2` with built-in input validation and immediate SCD Type 2 version history verification.

---

## 📁 Repository Structure

```text
enterprise_employee_analytics/
├── diagrams/
│   ├── ER Diagram.png                   # 3NF OLTP Entity-Relationship diagram
│   └── Star Schema.png                  # Kimball Star Schema OLAP diagram
├── sql/
│   ├── 01_create_schemas_and_tables.sql # DDL for Staging, 3NF OLTP, and Star Schema tables
│   ├── 02_etl_stored_procedures.sql     # ELT transformation & SCD Type 2 stored procedures
│   └── 03_analytical_queries.sql        # OLAP CTE & Window Function queries
├── src/
│   ├── __init__.py
│   ├── data_synthesizer.py              # Synthetic HR & historical SCD2 dataset generator
│   ├── db_manager.py                    # Singleton DB connection manager (.env + Streamlit Secrets)
│   ├── load_staging.py                  # Batch staging loader into MySQL
│   ├── models.py                        # OOP domain entities
│   └── services.py                      # Data Access Layer (DAL) & analytical query services
├── .env.example                         # Environment variable template for local MySQL
├── .gitignore
├── README.md
├── app.py                               # Multi-tab Streamlit web application
└── requirements.txt                     # Python dependencies
```

---

## 🚀 Local Setup & Execution

### 1. Clone & Install Dependencies

```bash
git clone [https://github.com/HTMLHrishi/enterprise_employee_analytics.git](https://github.com/HTMLHrishi/enterprise_employee_analytics.git)
cd enterprise_employee_analytics
pip install -r requirements.txt
```

### 2. Configure Database Credentials

Copy `.env.example` to `.env` and fill in your local or Aiven MySQL credentials:

```env
DB_HOST=localhost
DB_PORT=3306
DB_USER=root
DB_PASSWORD=your_password
DB_NAME=hr_enterprise_dw
```

### 3. Initialize Schema & Run ELT Pipeline

1. Execute `sql/01_create_schemas_and_tables.sql` in MySQL to create the staging, OLTP, and OLAP tables.
2. Execute `sql/02_etl_stored_procedures.sql` to register `sp_run_full_etl` and `sp_update_employee_scd2`.
3. Generate and load data into the warehouse:
   ```bash
   python -m src.data_synthesizer
   python -m src.load_staging
   ```
4. Run `CALL sp_run_full_etl();` in MySQL to populate all 3NF and Star Schema tables.

### 4. Launch the Streamlit Dashboard

```bash
streamlit run app.py
```

---

## 🛠️ Tech Stack

- **Database & Data Warehouse:** MySQL 8.0 (Hosted on Aiven Cloud), Stored Procedures, CTEs, Window Functions, SCD Type 2
- **Backend & Data Engineering:** Python 3, SQLAlchemy (Singleton Pattern), `mysql-connector-python`, Pandas, Faker
- **Frontend & Visualization:** Streamlit, Plotly Express
