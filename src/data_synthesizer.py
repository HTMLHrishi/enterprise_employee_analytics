import os
import random
from datetime import datetime, timedelta
import pandas as pd
import numpy as np
from faker import Faker

fake = Faker()
Faker.seed(42)
np.random.seed(42)
random.seed(42)


class HRDataSynthesizer:
    def __init__(self, raw_csv_path: str, target_employees: int = 100000):
        self.raw_df = pd.read_csv(raw_csv_path)
        self.target_employees = target_employees
        self.departments = self.raw_df["Department"].unique().tolist()

    def generate_employees_with_history(self) -> pd.DataFrame:
        """Scales to 100k+ employees and creates historical SCD Type 2 rows for ~20%."""
        sampled = self.raw_df.sample(n=self.target_employees, replace=True, random_state=42).reset_index(drop=True)
        records = []

        for idx, row in sampled.iterrows():
            emp_id = f"EMP{100000 + idx}"
            first_name = fake.first_name()
            last_name = fake.last_name()
            email = f"{first_name.lower()}.{last_name.lower()}.{idx}@company.com"

            days_employed = int(row["YearsAtCompany"]) * 365 + random.randint(30, 300)
            hire_date = datetime.today().date() - timedelta(days=max(days_employed, 180))

            # Simulate SCD Type 2 history for 20% of employees employed > 2 years
            has_history = (days_employed > 730) and (random.random() < 0.20)

            if has_history:
                change_date = hire_date + timedelta(days=random.randint(365, days_employed - 180))
                other_depts = [d for d in self.departments if d != row["Department"]]
                old_dept = random.choice(other_depts) if other_depts else row["Department"]
                old_income = int(row["MonthlyIncome"] * random.uniform(0.75, 0.90))

                # 1. Historical Record (Expired)
                records.append({
                    "employee_id": emp_id,
                    "first_name": first_name,
                    "last_name": last_name,
                    "email": email,
                    "age": max(21, int(row["Age"]) - 2),
                    "gender": row["Gender"],
                    "department": old_dept,
                    "job_role": row["JobRole"],
                    "job_level": max(1, int(row["JobLevel"]) - 1),
                    "monthly_income": old_income,
                    "attrition": "No",
                    "performance_rating": int(row["PerformanceRating"]),
                    "job_satisfaction": int(row["JobSatisfaction"]),
                    "years_at_company": max(1, int(row["YearsAtCompany"]) - 2),
                    "effective_start_date": hire_date,
                    "effective_end_date": change_date - timedelta(days=1),
                    "is_current": 0
                })

                # 2. Current Record (Active)
                records.append({
                    "employee_id": emp_id,
                    "first_name": first_name,
                    "last_name": last_name,
                    "email": email,
                    "age": int(row["Age"]),
                    "gender": row["Gender"],
                    "department": row["Department"],
                    "job_role": row["JobRole"],
                    "job_level": int(row["JobLevel"]),
                    "monthly_income": int(row["MonthlyIncome"]),
                    "attrition": row["Attrition"],
                    "performance_rating": int(row["PerformanceRating"]),
                    "job_satisfaction": int(row["JobSatisfaction"]),
                    "years_at_company": int(row["YearsAtCompany"]),
                    "effective_start_date": change_date,
                    "effective_end_date": None,
                    "is_current": 1
                })
            else:
                records.append({
                    "employee_id": emp_id,
                    "first_name": first_name,
                    "last_name": last_name,
                    "email": email,
                    "age": int(row["Age"]),
                    "gender": row["Gender"],
                    "department": row["Department"],
                    "job_role": row["JobRole"],
                    "job_level": int(row["JobLevel"]),
                    "monthly_income": int(row["MonthlyIncome"]),
                    "attrition": row["Attrition"],
                    "performance_rating": int(row["PerformanceRating"]),
                    "job_satisfaction": int(row["JobSatisfaction"]),
                    "years_at_company": int(row["YearsAtCompany"]),
                    "effective_start_date": hire_date,
                    "effective_end_date": None,
                    "is_current": 1
                })

        return pd.DataFrame(records)

    def generate_projects(self, num_projects: int = 50) -> pd.DataFrame:
        """Generates enterprise projects across departments."""
        statuses = ["Active", "Completed", "On Hold", "At Risk"]
        projects = []
        for i in range(1, num_projects + 1):
            start = fake.date_between(start_date="-3y", end_date="-3m")
            projects.append({
                "project_id": f"PRJ{1000 + i}",
                "project_name": f"{fake.bs().title()} Initiative",
                "department": random.choice(self.departments),
                "budget": round(random.uniform(50000, 500000), 2),
                "status": random.choice(statuses),
                "start_date": start,
                "end_date": start + timedelta(days=random.randint(90, 540))
            })
        return pd.DataFrame(projects)

    def generate_reviews(self, emp_df: pd.DataFrame, proj_df: pd.DataFrame) -> pd.DataFrame:
        """Generates performance review facts linked to active employees and projects."""
        active_emps = emp_df[emp_df["is_current"] == 1]
        project_ids = proj_df["project_id"].tolist()
        reviews = []

        for idx, row in active_emps.iterrows():
            review_date = fake.date_between(start_date="-2y", end_date="today")
            reviews.append({
                "review_id": f"REV{200000 + idx}",
                "employee_id": row["employee_id"],
                "project_id": random.choice(project_ids),
                "review_date": review_date,
                "kpi_score": round(random.uniform(55.0, 99.5), 2),
                "performance_rating": row["performance_rating"],
                "hours_allocated": random.randint(10, 40)
            })
        return pd.DataFrame(reviews)


if __name__ == "__main__":
    os.makedirs("data/processed", exist_ok=True)
    raw_file = "data/raw/WA_Fn-UseC_-HR-Employee-Attrition.csv"

    print("Synthesizing 100,000+ employee records with SCD Type 2 history...")
    synthesizer = HRDataSynthesizer(raw_file, target_employees=100000)

    df_emp = synthesizer.generate_employees_with_history()
    df_emp.to_csv("data/processed/synthesized_employees.csv", index=False)
    print(f"Saved {len(df_emp)} employee rows.")

    df_proj = synthesizer.generate_projects(num_projects=50)
    df_proj.to_csv("data/processed/synthesized_projects.csv", index=False)
    print(f"Saved {len(df_proj)} project rows.")

    df_rev = synthesizer.generate_reviews(df_emp, df_proj)
    df_rev.to_csv("data/processed/synthesized_reviews.csv", index=False)
    print(f"Saved {len(df_rev)} review rows.")