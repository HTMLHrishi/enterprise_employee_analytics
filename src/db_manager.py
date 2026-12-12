import os
from typing import Optional
from urllib.parse import quote_plus
import pandas as pd
from sqlalchemy import create_engine, text
from dotenv import load_dotenv

load_dotenv()


class DatabaseManager:
    """Manages MySQL connections, parameterized queries, and stored procedures."""

    def __init__(self):
        user = os.getenv("DB_USER", "root")
        password = quote_plus(os.getenv("DB_PASS", ""))
        host = os.getenv("DB_HOST", "localhost")
        port = os.getenv("DB_PORT", "3306")
        db_name = os.getenv("DB_NAME", "hr_enterprise_dw")

        conn_str = f"mysql+mysqlconnector://{user}:{password}@{host}:{port}/{db_name}"
        self.engine = create_engine(conn_str, pool_pre_ping=True, pool_recycle=3600)

    def fetch_dataframe(self, query: str, params: Optional[dict] = None) -> pd.DataFrame:
        """Executes a SELECT query safely and returns a Pandas DataFrame."""
        with self.engine.connect() as conn:
            return pd.read_sql(text(query), conn, params=params or {})

    def execute_query(self, query: str, params: Optional[dict] = None) -> None:
        """Executes an INSERT, UPDATE, or DELETE statement inside a transaction."""
        with self.engine.begin() as conn:
            conn.execute(text(query), params or {})

    def call_procedure(self, proc_name: str, args: tuple = ()) -> None:
        """Executes a MySQL stored procedure (e.g., sp_update_employee_scd2)."""
        raw_conn = self.engine.raw_connection()
        try:
            cursor = raw_conn.cursor()
            cursor.callproc(proc_name, args)
            raw_conn.commit()
            cursor.close()
        finally:
            raw_conn.close()