"""
data/seed_database.py
=====================
Seed the PostgreSQL / Neon database with realistic HR sample data.

Run:
  python data/seed_database.py

This creates all six tables and inserts synthetic records so the analytics
system has data to query immediately after setup.
"""

from __future__ import annotations

import random
import sys
import os
from datetime import date, timedelta

# Allow running from the project root
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from sqlalchemy import create_engine, text
import config

# ─── Seed data constants ─────────────────────────────────────────────────────

DEPARTMENTS = [
    "Engineering", "Sales", "HR", "Finance", "Marketing",
    "Operations", "Product", "Legal", "Customer Success", "Data Science",
]

REGIONS = ["North America", "Europe", "Asia Pacific", "Latin America", "Middle East"]

JOB_LEVELS = ["Junior", "Mid-Level", "Senior", "Lead", "Manager", "Director", "VP"]

EXIT_REASONS = [
    "Better opportunity", "Compensation", "Work-life balance",
    "Career growth", "Relocation", "Personal reasons", "Retirement",
]

LD_CATEGORIES = [
    "Technical Skills", "Leadership", "Communication",
    "Project Management", "Data & Analytics", "Compliance",
]

COURSE_NAMES = [
    "Python for Data Science", "Leadership Essentials", "Advanced SQL",
    "Project Management Professional", "Data Visualisation with Plotly",
    "Effective Communication", "Agile & Scrum", "Machine Learning Fundamentals",
    "Financial Modelling", "Compliance & Ethics", "Cloud Architecture",
    "Manager Development Programme",
]

random.seed(42)


def random_date(start: date, end: date) -> date:
    delta = (end - start).days
    return start + timedelta(days=random.randint(0, delta))


def main() -> None:
    engine = create_engine(config.DATABASE_URL)
    print(f"[Seed] Connecting to: {config.DATABASE_URL.split('@')[-1]}")

    with engine.begin() as conn:
        # ── Drop & recreate ────────────────────────────────────────────────
        print("[Seed] Dropping existing tables…")
        conn.execute(text("""
            DROP TABLE IF EXISTS
                learning_development, compensation, attrition,
                performance_metrics, engagement_surveys, employees
            CASCADE
        """))

        # ── DDL ───────────────────────────────────────────────────────────
        print("[Seed] Creating tables…")
        conn.execute(text("""
        CREATE TABLE employees (
            employee_id  SERIAL PRIMARY KEY,
            name         VARCHAR(100) NOT NULL,
            department   VARCHAR(100),
            job_level    VARCHAR(50),
            region       VARCHAR(100),
            hire_date    DATE,
            manager_id   INTEGER,
            status       VARCHAR(20) DEFAULT 'active'
        );

        CREATE TABLE engagement_surveys (
            survey_id        SERIAL PRIMARY KEY,
            employee_id      INTEGER REFERENCES employees,
            survey_date      DATE,
            engagement_score NUMERIC(4,2),
            satisfaction     NUMERIC(4,2),
            wellbeing        NUMERIC(4,2),
            region           VARCHAR(100)
        );

        CREATE TABLE performance_metrics (
            metric_id         SERIAL PRIMARY KEY,
            employee_id       INTEGER REFERENCES employees,
            review_period     VARCHAR(20),
            performance_score NUMERIC(4,2),
            goals_met         INTEGER,
            manager_rating    NUMERIC(4,2)
        );

        CREATE TABLE attrition (
            attrition_id INTEGER  PRIMARY KEY GENERATED ALWAYS AS IDENTITY,
            employee_id  INTEGER  REFERENCES employees,
            exit_date    DATE,
            exit_reason  VARCHAR(100),
            department   VARCHAR(100),
            voluntary    BOOLEAN
        );

        CREATE TABLE compensation (
            comp_id        SERIAL PRIMARY KEY,
            employee_id    INTEGER REFERENCES employees,
            base_salary    NUMERIC(12,2),
            bonus          NUMERIC(12,2),
            total_comp     NUMERIC(12,2),
            effective_date DATE,
            job_level      VARCHAR(50),
            department     VARCHAR(100)
        );

        CREATE TABLE learning_development (
            ld_id           SERIAL PRIMARY KEY,
            employee_id     INTEGER REFERENCES employees,
            course_name     VARCHAR(200),
            completion_date DATE,
            hours_spent     NUMERIC(6,2),
            score           NUMERIC(4,2),
            category        VARCHAR(100)
        );
        """))

        # ── Employees ─────────────────────────────────────────────────────
        print("[Seed] Inserting 500 employees…")
        employees = []
        for i in range(1, 501):
            hire = random_date(date(2018, 1, 1), date(2024, 6, 30))
            dept  = random.choice(DEPARTMENTS)
            level = random.choice(JOB_LEVELS)
            region = random.choice(REGIONS)
            status = "active" if random.random() > 0.18 else "terminated"
            employees.append({
                "name":       f"Employee_{i:04d}",
                "department": dept,
                "job_level":  level,
                "region":     region,
                "hire_date":  hire,
                "manager_id": random.randint(1, max(i - 1, 1)) if i > 1 else None,
                "status":     status,
            })

        conn.execute(
            text("""
                INSERT INTO employees (name, department, job_level, region, hire_date, manager_id, status)
                VALUES (:name, :department, :job_level, :region, :hire_date, :manager_id, :status)
            """),
            employees,
        )

        # ── Engagement Surveys ────────────────────────────────────────────
        print("[Seed] Inserting engagement surveys…")
        surveys = []
        for emp_id in range(1, 501):
            for _ in range(random.randint(1, 4)):
                s_date = random_date(date(2020, 1, 1), date(2024, 12, 31))
                surveys.append({
                    "employee_id":      emp_id,
                    "survey_date":      s_date,
                    "engagement_score": round(random.uniform(3.0, 10.0), 2),
                    "satisfaction":     round(random.uniform(3.0, 10.0), 2),
                    "wellbeing":        round(random.uniform(3.0, 10.0), 2),
                    "region":           random.choice(REGIONS),
                })
        conn.execute(
            text("""
                INSERT INTO engagement_surveys
                    (employee_id, survey_date, engagement_score, satisfaction, wellbeing, region)
                VALUES
                    (:employee_id, :survey_date, :engagement_score, :satisfaction, :wellbeing, :region)
            """),
            surveys,
        )

        # ── Performance Metrics ───────────────────────────────────────────
        print("[Seed] Inserting performance metrics…")
        periods = [f"{y}-Q{q}" for y in range(2020, 2025) for q in range(1, 5)]
        metrics = []
        for emp_id in range(1, 501):
            for period in random.sample(periods, k=random.randint(2, 8)):
                metrics.append({
                    "employee_id":      emp_id,
                    "review_period":    period,
                    "performance_score": round(random.uniform(1.5, 5.0), 2),
                    "goals_met":        random.randint(40, 100),
                    "manager_rating":   round(random.uniform(1.5, 5.0), 2),
                })
        conn.execute(
            text("""
                INSERT INTO performance_metrics
                    (employee_id, review_period, performance_score, goals_met, manager_rating)
                VALUES
                    (:employee_id, :review_period, :performance_score, :goals_met, :manager_rating)
            """),
            metrics,
        )

        # ── Attrition ─────────────────────────────────────────────────────
        print("[Seed] Inserting attrition records…")
        terminated_ids = [e["status"] for e in employees]
        attrition_rows = []
        for i, emp in enumerate(employees):
            if emp["status"] == "terminated":
                emp_id    = i + 1
                exit_date = emp["hire_date"] + timedelta(days=random.randint(90, 1800))
                attrition_rows.append({
                    "employee_id": emp_id,
                    "exit_date":   exit_date,
                    "exit_reason": random.choice(EXIT_REASONS),
                    "department":  emp["department"],
                    "voluntary":   random.random() > 0.25,
                })
        conn.execute(
            text("""
                INSERT INTO attrition (employee_id, exit_date, exit_reason, department, voluntary)
                VALUES (:employee_id, :exit_date, :exit_reason, :department, :voluntary)
            """),
            attrition_rows,
        )

        # ── Compensation ──────────────────────────────────────────────────
        print("[Seed] Inserting compensation records…")
        salary_bands = {
            "Junior":    (45_000,  75_000),
            "Mid-Level": (70_000, 100_000),
            "Senior":    (95_000, 140_000),
            "Lead":     (120_000, 170_000),
            "Manager":  (130_000, 180_000),
            "Director": (170_000, 240_000),
            "VP":       (220_000, 350_000),
        }
        comp_rows = []
        for i, emp in enumerate(employees):
            emp_id = i + 1
            lo, hi = salary_bands.get(emp["job_level"], (50_000, 90_000))
            base   = round(random.uniform(lo, hi), 2)
            bonus  = round(base * random.uniform(0.05, 0.25), 2)
            comp_rows.append({
                "employee_id":    emp_id,
                "base_salary":    base,
                "bonus":          bonus,
                "total_comp":     round(base + bonus, 2),
                "effective_date": emp["hire_date"],
                "job_level":      emp["job_level"],
                "department":     emp["department"],
            })
        conn.execute(
            text("""
                INSERT INTO compensation
                    (employee_id, base_salary, bonus, total_comp, effective_date, job_level, department)
                VALUES
                    (:employee_id, :base_salary, :bonus, :total_comp, :effective_date, :job_level, :department)
            """),
            comp_rows,
        )

        # ── Learning & Development ─────────────────────────────────────────
        print("[Seed] Inserting L&D records…")
        ld_rows = []
        for emp_id in range(1, 501):
            for _ in range(random.randint(0, 6)):
                ld_rows.append({
                    "employee_id":     emp_id,
                    "course_name":     random.choice(COURSE_NAMES),
                    "completion_date": random_date(date(2020, 1, 1), date(2024, 12, 31)),
                    "hours_spent":     round(random.uniform(2.0, 40.0), 1),
                    "score":           round(random.uniform(60.0, 100.0), 1),
                    "category":        random.choice(LD_CATEGORIES),
                })
        conn.execute(
            text("""
                INSERT INTO learning_development
                    (employee_id, course_name, completion_date, hours_spent, score, category)
                VALUES
                    (:employee_id, :course_name, :completion_date, :hours_spent, :score, :category)
            """),
            ld_rows,
        )

        print(f"\n[Seed] ✅ Done!")
        print(f"  employees          : 500")
        print(f"  engagement_surveys : {len(surveys)}")
        print(f"  performance_metrics: {len(metrics)}")
        print(f"  attrition          : {len(attrition_rows)}")
        print(f"  compensation       : {len(comp_rows)}")
        print(f"  learning_development: {len(ld_rows)}")


if __name__ == "__main__":
    main()
