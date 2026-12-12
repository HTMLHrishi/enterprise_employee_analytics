import os
from urllib.parse import quote_plus
import pandas as pd
from sqlalchemy import create_engine
from dotenv import load_dotenv

load_dotenv()

user = os.getenv("DB_USER")
password = quote_plus(os.getenv("DB_PASS",""))
host = os.getenv("DB_HOST")
port = os.getenv("DB_PORT")
db_name = os.getenv("DB_NAME")

engine = create_engine(
    f"mysql+mysqlconnector://{user}:{password}@{host}:{port}/{db_name}"
)

print("Loading synthesized CSVs into MySQL staging tables...")
pd.read_csv("data/processed/synthesized_employees.csv").to_sql("stg_employees", engine, if_exists="append", index=False, chunksize=5000)
pd.read_csv("data/processed/synthesized_projects.csv").to_sql("stg_projects", engine, if_exists="append", index=False, chunksize=5000)
pd.read_csv("data/processed/synthesized_reviews.csv").to_sql("stg_reviews", engine, if_exists="append", index=False, chunksize=5000)
print("Done! Staging tables loaded.")