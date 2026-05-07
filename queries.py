# queries.py
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy import select, between
from models import get_engine, Employee, Department, Position, Compensation
from models import Workday


def list_all_employees(session: Session):
    print("\n👥 Tüm çalışanlar:")
    stmt = (
        select(Employee)
        .order_by(Employee.department_id, Employee.last_name)
    )
    for emp in session.scalars(stmt):
        print(f"- {emp.full_name} ({emp.status}) | {emp.department.name} - {emp.position.name}")

def list_department(session: Session, dept_name: str):
    print(f"\n🏭 {dept_name} departmanındaki aktif çalışanlar:")
    stmt = (
        select(Employee)
        .join(Employee.department)
        .where(Department.name == dept_name, Employee.status == "active")
    )
    for emp in session.scalars(stmt):
        print(f"- {emp.full_name} ({emp.position.name})")

def list_salary_range(session: Session, min_salary: int, max_salary: int):
    print(f"\n💰 Maaşı {min_salary}-{max_salary} TRY arasında olan çalışanlar:")
    stmt = (
        select(Employee, Compensation.base_salary)
        .join(Compensation, Compensation.employee_id == Employee.id)
        .where(
            Compensation.effective_to.is_(None),  # aktif maaş
            Compensation.base_salary.between(min_salary, max_salary),
            Employee.status == "active"
        )
    )
    for emp, salary in session.execute(stmt):
        print(f"- {emp.full_name} | {emp.department.name} - {emp.position.name} | {salary} TRY")

def list_recent_hires(session: Session, year: int):
    print(f"\n📅 {year} yılında işe giren çalışanlar:")
    stmt = (
        select(Employee)
        .where(Employee.hire_date.between(f"{year}-01-01", f"{year}-12-31"))
        .order_by(Employee.hire_date)
    )
    for emp in session.scalars(stmt):
        print(f"- {emp.full_name} | {emp.hire_date} | {emp.department.name}")

def main(db_url="sqlite:///fabrika.db"):
    engine = get_engine(db_url)
    SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)

    with SessionLocal() as session:
        list_all_employees(session)
        list_department(session, "İmalat")
        list_salary_range(session, 14000, 18000)
        list_recent_hires(session, 2021)

if __name__ == "__main__":
    main()

def list_recent_workdays(session, limit=5):
    print(f"\n🕗 Son {limit} Workday kayıtları:")
    stmt = (
        select(Workday)
        .order_by(Workday.work_date.desc(), Workday.id.desc())
        .limit(limit)
    )
    for w in session.scalars(stmt):
        emp = session.get(Employee, w.employee_id)
        print(f"- {w.work_date} | {emp.full_name} | IN: {w.check_in} OUT: {w.check_out} | {w.source or ''}")

# main() içinde en alta ekleyebilirsin:
# list_recent_workdays(session, 5)