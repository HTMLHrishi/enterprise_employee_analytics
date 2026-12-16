from dataclasses import dataclass
from datetime import date
from typing import Optional

#@dataclass (from Python's standard dataclasses module) is a code-generation
# decorator that inspects your type-annotated fields and automatically writes repetitive boilerplate methods at class creation time: no need to initialize for every attribute

@dataclass
class Employee:
    emp_code: str
    first_name: str
    last_name: str
    email: str
    department_name: str
    job_role: str
    job_level: int
    monthly_income: float
    gender: str = "Male"
    employment_status: str = "Active"
    hire_date: Optional[date] = None

    def validate(self) -> None:
        if not self.emp_code.strip():
            raise ValueError("Employee code cannot be empty.")
        if "@" not in self.email:
            raise ValueError("Invalid email address format.")
        if self.monthly_income < 0:
            raise ValueError("Monthly income cannot be negative.")
        if not (1 <= self.job_level <= 5):
            raise ValueError("Job level must be between 1 and 5.")


@dataclass
class PerformanceReview:
    review_code: str
    emp_code: str
    project_code: str
    review_date: date
    kpi_score: float
    performance_rating: int
    hours_logged: float = 40.0

    def validate(self) -> None:
        if not (0 <= self.kpi_score <= 100):
            raise ValueError("KPI score must be between 0 and 100.")
        if not (1 <= self.performance_rating <= 5):
            raise ValueError("Performance rating must be between 1 and 5.")