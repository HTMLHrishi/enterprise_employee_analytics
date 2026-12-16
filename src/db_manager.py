import os
from typing import Optional
from urllib.parse import quote_plus #UTF-8 encoding
import pandas as pd
from sqlalchemy import create_engine, text
from dotenv import load_dotenv

load_dotenv()
# This loads variables stored in the .env file into the application's environment.

"""It provides four main functionalities:
1. Connects Python to a MySQL database.
2. Loads database credentials securely.
3. Executes SQL queries and returns results as Pandas DataFrames.
4. Executes INSERT, UPDATE, DELETE queries and calls stored procedures."""


class DatabaseManager:
    """Singleton manager for MySQL connections, parameterized queries, and stored procedures."""

    _instance = None

    # Allocates and returns a single shared instance of DatabaseManager (Singleton Pattern)
    # to prevent creating duplicate connection pools across the application.
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    # Initializes the SQLAlchemy engine and connection pool once using loaded credentials,
    # URL-encoding the password and enabling connection health checks (pool_pre_ping).
    def __init__(self):
        if self._initialized:
            return

        creds = self._load_credentials()
        user = creds["user"]
        password = quote_plus(creds["password"])
        host = creds["host"]
        port = creds["port"]
        db_name = creds["database"]

        conn_str = f"mysql+mysqlconnector://{user}:{password}@{host}:{port}/{db_name}"
        self.engine = create_engine(conn_str, pool_pre_ping=True, pool_recycle=3600)
        self._initialized = True

    # Loads database connection credentials by checking Streamlit Cloud secrets first
    # and falling back to local .env / environment variables if running locally.
    @staticmethod
    def _load_credentials() -> dict:
        # 1. Check Streamlit Cloud secrets first (supports [mysql] section or top-level keys)
        try:
            import streamlit as st
            if "mysql" in st.secrets:
                s = st.secrets["mysql"]
                return {
                    "user": s.get("user", "root"),
                    "password": str(s.get("password") or s.get("pass", "")),
                    "host": s.get("host", "localhost"),
                    "port": str(s.get("port", "3306")),
                    "database": s.get("database", "hr_enterprise_dw"),
                }
            if "DB_HOST" in st.secrets:
                return {
                    "user": st.secrets.get("DB_USER", "root"),
                    "password": str(st.secrets.get("DB_PASS", "")),
                    "host": st.secrets.get("DB_HOST", "localhost"),
                    "port": str(st.secrets.get("DB_PORT", "3306")),
                    "database": st.secrets.get("DB_NAME", "hr_enterprise_dw"),
                }
        except Exception:
            pass

        # 2. Fallback to local .env / environment variables
        return {
            "user": os.getenv("DB_USER", "root"),
            "password": os.getenv("DB_PASS", ""),
            "host": os.getenv("DB_HOST", "localhost"),
            "port": os.getenv("DB_PORT", "3306"),
            "database": os.getenv("DB_NAME", "hr_enterprise_dw"),
        }

    # Runs a parameterized SELECT query over a pooled connection and returns the
    # resulting records directly as a Pandas DataFrame for analytics or UI tables.
    def fetch_dataframe(self, query: str, params: Optional[dict] = None) -> pd.DataFrame:
        """Executes a SELECT query safely and returns a Pandas DataFrame."""
        with self.engine.connect() as conn:
            return pd.read_sql(text(query), conn, params=params or {})

    # Runs a parameterized write statement (INSERT, UPDATE, or DELETE) inside an
    # atomic transaction that automatically commits on success or rolls back on error.
    def execute_query(self, query: str, params: Optional[dict] = None) -> None:
        """Executes an INSERT, UPDATE, or DELETE statement inside a transaction."""
        with self.engine.begin() as conn:
            conn.execute(text(query), params or {})

    # Invokes a MySQL stored procedure (e.g., sp_update_employee_scd2) via a raw
    # DB-API cursor, commits the changes, and safely closes cursor and connection resources.
    def call_procedure(self, proc_name: str, args: tuple = ()) -> None:
        """Executes a MySQL stored procedure (e.g., sp_update_employee_scd2)."""
        raw_conn = self.engine.raw_connection()
        try:
            cursor = raw_conn.cursor()  #heps us send SQL queries
            cursor.callproc(proc_name, args)
            raw_conn.commit()
            cursor.close()
        finally:
            raw_conn.close()