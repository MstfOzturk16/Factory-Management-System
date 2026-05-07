# models.py
from __future__ import annotations
from datetime import datetime, date
from typing import Optional, List

from sqlalchemy import (
    create_engine, String, Integer, Boolean, Date, DateTime, ForeignKey,
    Numeric, Text, CheckConstraint, Index
)
from sqlalchemy.orm import (
    DeclarativeBase, Mapped, mapped_column, relationship
)

from sqlalchemy import Time, UniqueConstraint



# ---------------------------------------------------------------------
# Base & Mixins
# ---------------------------------------------------------------------
class Base(DeclarativeBase):
    pass

class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )

# ---------------------------------------------------------------------
# Core Entities
# ---------------------------------------------------------------------
class Department(TimestampMixin, Base):
    __tablename__ = "departments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    code: Mapped[str] = mapped_column(String(16), unique=True, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    employees: Mapped[List["Employee"]] = relationship(back_populates="department")

    def __repr__(self) -> str:
        return f"<Department {self.code} - {self.name}>"

class Position(TimestampMixin, Base):
    __tablename__ = "positions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    employees: Mapped[List["Employee"]] = relationship(back_populates="position")

    def __repr__(self) -> str:
        return f"<Position {self.name}>"

class Employee(TimestampMixin, Base):
    __tablename__ = "employees"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    national_id: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)

    first_name: Mapped[str] = mapped_column(String(120), nullable=False)
    last_name: Mapped[str]  = mapped_column(String(120), nullable=False)
    birth_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    gender: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)

    email: Mapped[Optional[str]] = mapped_column(String(255), unique=False, nullable=True)
    phone: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    address: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    hire_date: Mapped[date] = mapped_column(Date, nullable=False)
    termination_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)

    status: Mapped[str] = mapped_column(
        String(32),
        CheckConstraint("status IN ('active','on_leave','terminated')", name="ck_employee_status"),
        default="active",
        nullable=False,
    )

    department_id: Mapped[int] = mapped_column(ForeignKey("departments.id"), nullable=False)
    position_id: Mapped[int] = mapped_column(ForeignKey("positions.id"), nullable=False)

    department: Mapped["Department"] = relationship(back_populates="employees")
    position: Mapped["Position"] = relationship(back_populates="employees")

    compensations: Mapped[List["Compensation"]] = relationship(
        back_populates="employee", cascade="all, delete-orphan"
    )
    histories: Mapped[List["EmploymentHistory"]] = relationship(
        back_populates="employee", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<Employee {self.first_name} {self.last_name} ({self.status})>"

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}"

class Compensation(TimestampMixin, Base):
    __tablename__ = "compensations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=False)

    base_salary: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(8), default="TRY", nullable=False)

    effective_from: Mapped[date] = mapped_column(Date, nullable=False)
    effective_to: Mapped[Optional[date]] = mapped_column(Date, nullable=True)

    employee: Mapped["Employee"] = relationship(back_populates="compensations")

    __table_args__ = (
        Index("ix_comp_emp_from", "employee_id", "effective_from"),
    )

class EmploymentHistory(TimestampMixin, Base):
    __tablename__ = "employment_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=False)
    department_id: Mapped[int] = mapped_column(ForeignKey("departments.id"), nullable=False)
    position_id: Mapped[int] = mapped_column(ForeignKey("positions.id"), nullable=False)

    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    reason: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)

    employee: Mapped["Employee"] = relationship(back_populates="histories")
    department: Mapped["Department"] = relationship()
    position: Mapped["Position"] = relationship()

    __table_args__ = (
        Index("ix_hist_emp_start", "employee_id", "start_date"),
    )

# ---------------------------------------------------------------------
# NEW: Attendance & PayrollAdjustment
# ---------------------------------------------------------------------
class Attendance(TimestampMixin, Base):
    __tablename__ = "attendance"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=False)
    work_date: Mapped[date] = mapped_column(Date, nullable=False)

    # present: normal, late: geç, absent: gelmedi, excused: izinli/raporlu
    status: Mapped[str] = mapped_column(
        String(16),
        CheckConstraint("status IN ('present','late','absent','excused')", name="ck_att_status"),
        default="present",
        nullable=False,
    )
    minutes_late: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    reported: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    employee: Mapped["Employee"] = relationship()

    __table_args__ = (
        Index("ix_attendance_emp_date", "employee_id", "work_date", unique=True),
    )

class PayrollAdjustment(TimestampMixin, Base):
    __tablename__ = "payroll_adjustments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=False)
    adj_date: Mapped[date] = mapped_column(Date, nullable=False)

    # negatif = kesinti, pozitif = ek ödeme
    amount: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False)
    reason: Mapped[str] = mapped_column(String(160), nullable=False)
    resolved: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    employee: Mapped["Employee"] = relationship()

    __table_args__ = (
        Index("ix_adj_emp_date", "employee_id", "adj_date"),
    )

class Workday(TimestampMixin, Base):
    """
    Her çalışan için bir güne ait geliş/gidiş saatleri.
    - employee_id + work_date benzersiz: günde tek kayıt
    """
    __tablename__ = "workdays"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=False)
    work_date: Mapped[date] = mapped_column(Date, nullable=False)

    check_in: Mapped[Optional[datetime.time]] = mapped_column(Time, nullable=True)   # örn. 08:15
    check_out: Mapped[Optional[datetime.time]] = mapped_column(Time, nullable=True)  # örn. 17:30

    source: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)  # "manual", "turnike", "rfid" gibi
    note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    employee: Mapped["Employee"] = relationship()

    __table_args__ = (
        UniqueConstraint("employee_id", "work_date", name="uq_workday_emp_date"),
        Index("ix_workday_emp_date", "employee_id", "work_date"),
    )

# ---------------------------------------------------------------------
# Engine helpers
# ---------------------------------------------------------------------
def get_engine(db_url: str = "sqlite:///fabrika.db"):
    """
    Yalnızca engine döndürür. Tabloların varlığını garanti etmez.
    """
    return create_engine(db_url, echo=False, future=True)

def init_db(db_url: str = "sqlite:///fabrika.db"):
    """
    Engine oluşturur ve tüm tabloları (yukarıdaki modeller) create_all ile kurar.
    """
    engine = get_engine(db_url)
    Base.metadata.create_all(engine)
    return engine
