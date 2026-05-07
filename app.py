# app.py
import os
from datetime import date
import pandas as pd
import streamlit as st
from sqlalchemy.orm import sessionmaker
from sqlalchemy import select, func

import datetime as dt

from models import Workday, Attendance  # Workday tablosu + (opsiyonel) yoklama

from models import (
    get_engine, init_db,
    Department, Position, Employee, Compensation, EmploymentHistory,Attendance, PayrollAdjustment
)


# ────────────────────────────────────────────────────────────────────────────────
# Genel ayarlar
# ────────────────────────────────────────────────────────────────────────────────
st.set_page_config(page_title="Fabrika Çalışan Yönetimi", page_icon="🏭", layout="wide")

# DB yolunu sabitle
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "fabrika.db")
DB_URL = f"sqlite:///{DB_PATH}"

# Tabloları garanti et ve session hazırla
engine = init_db(DB_URL)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)

# Stil dokunuşu (opsiyonel)
st.markdown("""
<style>
/* KPI kart yazıları */
.big-metric { font-size: 32px; font-weight: 700; margin-top: -10px; }
.small-label { color: #666; font-size: 13px; margin-bottom: -10px; }
/* Tablo başlıkları */
thead tr th { font-weight: 700 !important; }
</style>
""", unsafe_allow_html=True)

st.title("🏭 Fabrika Çalışan Yönetimi")
st.caption(f"DB dosyası: `{DB_PATH}`")


# ────────────────────────────────────────────────────────────────────────────────
# Yardımcı fonksiyonlar
# ────────────────────────────────────────────────────────────────────────────────
def load_refs(session):
    deps = list(session.scalars(select(Department).order_by(Department.name)))
    poss = list(session.scalars(select(Position).order_by(Position.name)))
    return deps, poss

def active_compensation(session, emp_id: int):
    return session.scalar(
        select(Compensation)
        .where(Compensation.employee_id == emp_id, Compensation.effective_to.is_(None))
    )

def employees_base_query(dept_id=None, pos_id=None, status=None, q=None):
    stmt = select(Employee)
    if dept_id:
        stmt = stmt.where(Employee.department_id == dept_id)
    if pos_id:
        stmt = stmt.where(Employee.position_id == pos_id)
    if status and status != "Hepsi":
        stmt = stmt.where(Employee.status == status)
    if q:
        like = f"%{q}%"
        stmt = stmt.where(
            func.lower(Employee.first_name + " " + Employee.last_name).like(func.lower(like))
        )
    return stmt.order_by(Employee.last_name)

def dataframe_for(employees, session):
    rows = []
    for e in employees:
        comp = active_compensation(session, e.id)
        rows.append({
            "ID": e.id,
            "Ad Soyad": f"{e.first_name} {e.last_name}",
            "Departman": e.department.name,
            "Pozisyon": e.position.name,
            "Durum": e.status,
            "İşe Giriş": e.hire_date,
            "Maaş (aktif)": float(comp.base_salary) if comp else None,
        })
    return pd.DataFrame(rows)

def kpis(session):
    total = session.scalar(select(func.count()).select_from(Employee)) or 0
    active = session.scalar(
        select(func.count()).select_from(Employee).where(Employee.status == "active")
    ) or 0

    # Aktif maaşlar için SUM ve AVG birlikte alalım
    sum_avg_stmt = (
        select(func.sum(Compensation.base_salary), func.avg(Compensation.base_salary))
        .join(Employee, Employee.id == Compensation.employee_id)
        .where(Employee.status == "active", Compensation.effective_to.is_(None))
    )
    sum_salary, avg_salary = session.execute(sum_avg_stmt).one()

    total_salary = float(sum_salary) if sum_salary else 0.0
    avg_salary = float(avg_salary) if avg_salary else 0.0
    return total, active, total_salary, avg_salary

def get_active_salary(session, emp_id: int):
    comp = session.scalar(
        select(Compensation).where(
            Compensation.employee_id == emp_id,
            Compensation.effective_to.is_(None)
        )
    )
    return float(comp.base_salary) if comp else 0.0

def penalty_amount(session, emp_id: int, status: str, minutes_late: int = 0):
    monthly = get_active_salary(session, emp_id)
    if monthly <= 0:
        return 0.0
    daily = monthly / 30.0
    if status == "absent":
        return -daily  # 1 günlük kesinti
    if status == "late":
        per_minute = (daily / 8.0) / 60.0
        return -(per_minute * max(0, minutes_late))
    return 0.0  # present/excused

# ── Workday yardımcıları
LATE_THRESHOLD = dt.time(8, 30)  # 08:30'dan sonra giriş = geç

def infer_attendance_status(check_in: dt.time | None, threshold: dt.time = LATE_THRESHOLD):
    """
    check_in None ise 'absent', threshold'dan büyükse 'late', aksi halde 'present' döner.
    Ayrıca geç kalma dakikasını döndürür.
    """
    if check_in is None:
        return "absent", 0
    t0 = dt.datetime.combine(dt.date.today(), threshold)
    t1 = dt.datetime.combine(dt.date.today(), check_in)
    if t1 > t0:
        minutes = int((t1 - t0).total_seconds() // 60)
        return "late", minutes
    return "present", 0



# ────────────────────────────────────────────────────────────────────────────────
# Sidebar – filtreler
# ────────────────────────────────────────────────────────────────────────────────
with SessionLocal() as session:
    deps, poss = load_refs(session)

with st.sidebar:
    st.header("🔎 Filtreler")
    dep_opt = st.selectbox("Departman", ["Hepsi"] + [d.name for d in deps])
    pos_opt = st.selectbox("Pozisyon", ["Hepsi"] + [p.name for p in poss])
    status_opt = st.selectbox("Durum", ["Hepsi", "active", "on_leave", "terminated"])
    q = st.text_input("Ara (Ad Soyad)", placeholder="ör. Ahmet Yılmaz")

    # Sayfalama
    st.markdown("**Sayfalama**")
    page_size = st.selectbox("Sayfa boyutu", [10, 20, 50, 100], index=1)
    page = st.number_input("Sayfa", min_value=1, value=1, step=1)

# ID bul
dep_id = next((d.id for d in deps if d.name == dep_opt), None) if dep_opt != "Hepsi" else None
pos_id = next((p.id for p in poss if p.name == pos_opt), None) if pos_opt != "Hepsi" else None


# ────────────────────────────────────────────────────────────────────────────────
# KPI kartları
# ────────────────────────────────────────────────────────────────────────────────
with SessionLocal() as session:
    total, active_cnt, total_salary, avg_salary = kpis(session)

col1, col2, col3, col4 = st.columns(4)
with col1:
    st.markdown('<div class="small-label">Toplam Çalışan</div>', unsafe_allow_html=True)
    st.markdown(f'<div class="big-metric">{total}</div>', unsafe_allow_html=True)
with col2:
    st.markdown('<div class="small-label">Aktif Çalışan</div>', unsafe_allow_html=True)
    st.markdown(f'<div class="big-metric">{active_cnt}</div>', unsafe_allow_html=True)
with col3:
    st.markdown('<div class="small-label">Toplam Maaş (Aktif)</div>', unsafe_allow_html=True)
    st.markdown(f'<div class="big-metric">{total_salary:,.0f} TRY</div>', unsafe_allow_html=True)
with col4:
    st.markdown('<div class="small-label">Ortalama Maaş (Aktif)</div>', unsafe_allow_html=True)
    st.markdown(f'<div class="big-metric">{avg_salary:,.0f} TRY</div>', unsafe_allow_html=True)

st.markdown("---")


# ────────────────────────────────────────────────────────────────────────────────
# Sekmeler: Liste · Ekle · İşlemler · Raporlar
# ────────────────────────────────────────────────────────────────────────────────

tab_list, tab_add, tab_actions, tab_reports, tab_att, tab_workday = st.tabs(
    ["📋 Liste", "➕ Ekle", "⚙️ İşlemler", "📈 Raporlar", "⏱️ Puantaj", "🕗 Çalışma Saatleri"]
)



# ── 📋 LİSTE
with tab_list, SessionLocal() as session:
    stmt = employees_base_query(dep_id, pos_id, status_opt, q)

    # sayfalama
    count_total = session.scalar(select(func.count()).select_from(stmt.subquery()))
    offset = (page - 1) * page_size
    employees = list(session.scalars(stmt.limit(page_size).offset(offset)))

    st.write(f"{count_total} kayıt — sayfa {page} / {max(1, (count_total + page_size - 1)//page_size)}")

    df = dataframe_for(employees, session)
    st.dataframe(df, use_container_width=True, hide_index=True)

    # CSV indir
    if not df.empty:
        st.download_button(
            "⬇️ CSV indir",
            df.to_csv(index=False).encode("utf-8-sig"),
            file_name="calisan_listesi.csv",
            mime="text/csv",
        )

# ── ➕ EKLE
with tab_add, SessionLocal() as session:
    st.subheader("Yeni Çalışan Ekle")
    c1, c2, c3 = st.columns(3)
    with c1:
        national_id = st.text_input("TCKN/National ID *")
        first_name = st.text_input("Ad *")
        last_name = st.text_input("Soyad *")
        email = st.text_input("Email")
    with c2:
        dep_new = st.selectbox("Departman *", [d.name for d in deps])
        pos_new = st.selectbox("Pozisyon *", [p.name for p in poss])
        phone = st.text_input("Telefon")
    with c3:
        hire_date = st.date_input("İşe Giriş *", value=date.today())
        base_salary = st.number_input("Başlangıç Maaş (TRY) *", min_value=0, step=500, value=12000)
        address = st.text_input("Adres")

    if st.button("Ekle", type="primary"):
        if not national_id or not first_name or not last_name:
            st.error("Zorunlu alanlar: TCKN, Ad, Soyad")
        else:
            try:
                dep_obj = next(d for d in deps if d.name == dep_new)
                pos_obj = next(p for p in poss if p.name == pos_new)
                emp = Employee(
                    national_id=national_id,
                    first_name=first_name, last_name=last_name,
                    email=email or None, phone=phone or None, address=address or None,
                    hire_date=hire_date, status="active",
                    department_id=dep_obj.id, position_id=pos_obj.id
                )
                session.add(emp)
                session.flush()
                session.add(Compensation(
                    employee_id=emp.id, base_salary=base_salary, currency="TRY", effective_from=hire_date
                ))
                session.add(EmploymentHistory(
                    employee_id=emp.id, department_id=dep_obj.id, position_id=pos_obj.id,
                    start_date=hire_date, reason="Initial"
                ))
                session.commit()
                st.success(f"✅ {emp.first_name} {emp.last_name} eklendi.")
            except Exception as e:
                session.rollback()
                st.error(f"Hata: {e}")

# ── ⚙️ İŞLEMLER
with tab_actions, SessionLocal() as session:
    st.subheader("Çalışan İşlemleri")
    all_emps = list(session.scalars(select(Employee).order_by(Employee.last_name)))
    sel = st.selectbox("Çalışan seç", ["—"] + [f"{e.first_name} {e.last_name} (#{e.id})" for e in all_emps])

    if sel != "—":
        emp_id = int(sel.split("#")[-1].strip(")"))
        emp = session.get(Employee, emp_id)
        comp = active_compensation(session, emp.id)

        colA, colB = st.columns(2)
        with colA:
            st.write(f"**{emp.first_name} {emp.last_name}**")
            st.write(f"Departman: {emp.department.name} — Pozisyon: {emp.position.name}")
            st.write(f"Durum: `{emp.status}` — Giriş: {emp.hire_date}")
            st.write(f"Aktif maaş: {float(comp.base_salary) if comp else 0} TRY")

            # Transfer (Departman/Pozisyon değişimi)
            st.markdown("**Transfer (Departman/Pozisyon Değişimi)**")
            new_dep = st.selectbox("Yeni Departman", [d.name for d in deps], index=[d.name for d in deps].index(emp.department.name))
            new_pos = st.selectbox("Yeni Pozisyon", [p.name for p in poss], index=[p.name for p in poss].index(emp.position.name))
            if st.button("Transferi Uygula"):
                try:
                    dep_obj = next(d for d in deps if d.name == new_dep)
                    pos_obj = next(p for p in poss if p.name == new_pos)
                    # açık history kapat
                    open_hist = session.scalar(
                        select(EmploymentHistory).where(
                            EmploymentHistory.employee_id == emp.id,
                            EmploymentHistory.end_date.is_(None)
                        )
                    )
                    if open_hist:
                        open_hist.end_date = date.today()
                    # yeni history
                    session.add(EmploymentHistory(
                        employee_id=emp.id, department_id=dep_obj.id, position_id=pos_obj.id,
                        start_date=date.today(), reason="Transfer"
                    ))
                    # görünür alanlar
                    emp.department_id = dep_obj.id
                    emp.position_id = pos_obj.id
                    session.commit()
                    st.success("✅ Transfer tamamlandı.")
                except Exception as e:
                    session.rollback()
                    st.error(f"Hata: {e}")

        with colB:
            st.markdown("**Maaş Güncelle**")
            new_salary = st.number_input("Yeni maaş (TRY)", min_value=0, value=int(float(comp.base_salary)) if comp else 0, step=500)
            if st.button("Maaşı Güncelle"):
                try:
                    if comp:
                        comp.effective_to = date.today()
                        session.flush()
                    session.add(Compensation(
                        employee_id=emp.id, base_salary=new_salary, currency="TRY", effective_from=date.today()
                    ))
                    session.commit()
                    st.success("💸 Maaş güncellendi.")
                except Exception as e:
                    session.rollback()
                    st.error(f"Hata: {e}")

            st.markdown("**İşten Ayrılma**")
            term_date = st.date_input("Çıkış Tarihi", value=date.today())
            if st.button("İşten ayrıldı olarak işaretle"):
                try:
                    emp.status = "terminated"
                    emp.termination_date = term_date
                    # açık history kapat
                    open_hist = session.scalar(
                        select(EmploymentHistory).where(
                            EmploymentHistory.employee_id == emp.id,
                            EmploymentHistory.end_date.is_(None)
                        )
                    )
                    if open_hist:
                        open_hist.end_date = term_date
                    if comp:
                        comp.effective_to = term_date
                    session.commit()
                    st.success("🛑 Çalışan işten ayrıldı.")
                except Exception as e:
                    session.rollback()
                    st.error(f"Hata: {e}")

# ── 📈 RAPORLAR
with tab_reports, SessionLocal() as session:
    st.subheader("Raporlar")
    # Departman bazında headcount (aktif)
    headcount_stmt = (
        select(Department.name, func.count(Employee.id))
        .join(Employee, Employee.department_id == Department.id)
        .where(Employee.status == "active")
        .group_by(Department.name)
        .order_by(Department.name)
    )
    data = list(session.execute(headcount_stmt))
    if data:
        df_hc = pd.DataFrame(data, columns=["Departman", "Kişi Sayısı"])
        c1, c2 = st.columns([2, 1])
        with c1:
            st.bar_chart(df_hc.set_index("Departman"))
        with c2:
            st.dataframe(df_hc, hide_index=True, use_container_width=True)
    else:
        st.info("Aktif çalışan bulunamadı.")

# ── ⏱️ PUANTAJ
with tab_att, SessionLocal() as session:
    st.subheader("Puantaj Girişi ve Uyarılar")

    # 1) Günlük puantaj girişi formu
    st.markdown("### Günlük Kayıt Ekle")
    emps = list(session.scalars(select(Employee).order_by(Employee.last_name)))
    emp_opt = st.selectbox("Çalışan", [f"{e.first_name} {e.last_name} (#{e.id})" for e in emps])
    sel_emp_id = int(emp_opt.split("#")[-1].strip(")"))
    work_date = st.date_input("Tarih", value=date.today())
    status = st.selectbox("Durum", ["present", "late", "absent", "excused"], index=0)
    minutes_late = st.number_input("Geç Kalma (dk)", min_value=0, value=0, step=5, disabled=(status!="late"))
    note = st.text_input("Not (opsiyonel)")

    if st.button("Kaydı Ekle"):
        try:
            # tekil: employee + date
            exists = session.scalar(
                select(Attendance).where(Attendance.employee_id==sel_emp_id, Attendance.work_date==work_date)
            )
            if exists:
                st.warning("Bu kişi için bu tarihte kayıt zaten var.")
            else:
                att = Attendance(
                    employee_id=sel_emp_id, work_date=work_date, status=status,
                    minutes_late=minutes_late if status=="late" else 0,
                    reported=False, note=note or None
                )
                session.add(att)

                # otomatik kesinti oluştur (rapor edilmemişken)
                amt = penalty_amount(session, sel_emp_id, status, minutes_late)
                if amt != 0.0:
                    session.add(PayrollAdjustment(
                        employee_id=sel_emp_id,
                        adj_date=work_date,
                        amount=amt,   # negatif değer kesinti
                        reason="Geç kalma" if status=="late" else "Devamsızlık",
                        resolved=True   # anında işlenmiş sayıyoruz
                    ))

                session.commit()
                if amt != 0.0:
                    st.success(f"✅ Kayıt eklendi. Otomatik kesinti: {amt:,.2f} TRY")
                else:
                    st.success("✅ Kayıt eklendi.")
        except Exception as e:
            session.rollback()
            st.error(f"Hata: {e}")

    st.markdown("---")

    # 2) Rapor edilmemiş geç/gelmeme uyarı listesi
    st.markdown("### Rapor Edilmemiş Geç/Gelmeme Uyarıları")
    unreported = list(session.scalars(
        select(Attendance)
        .where(
            Attendance.reported == False,   # noqa: E712
            Attendance.status.in_(("late","absent"))
        )
        .order_by(Attendance.work_date.desc())
    ))

    if not unreported:
        st.info("Rapor edilmemiş geç/gelmeme kaydı yok.")
    else:
        import pandas as pd
        rows = []
        for a in unreported:
            emp = session.get(Employee, a.employee_id)
            rows.append({
                "ID": a.id,
                "Tarih": a.work_date,
                "Çalışan": f"{emp.first_name} {emp.last_name}",
                "Durum": a.status,
                "Geç (dk)": a.minutes_late if a.status=="late" else "",
                "Not": a.note or "",
                "Önerilen Kesinti": f"{penalty_amount(session, a.employee_id, a.status, a.minutes_late):,.2f} TRY"
            })
        df_un = pd.DataFrame(rows)
        st.dataframe(df_un, hide_index=True, use_container_width=True)

        # toplu işlemler
        c1, c2, c3 = st.columns(3)
        with c1:
            if st.button("Tümünü 'Rapor edildi' işaretle"):
                try:
                    for a in unreported:
                        a.reported = True
                    session.commit()
                    st.success("👍 Tümü rapor edildi.")
                except Exception as e:
                    session.rollback()
                    st.error(f"Hata: {e}")
        with c2:
            if st.button("Seçilen ID'ye Kesinti Uygula ve Rapor Et"):
                sel_id = st.number_input("Attendance ID", min_value=1, step=1)
                if sel_id:
                    a = session.get(Attendance, int(sel_id))
                    if not a:
                        st.warning("ID bulunamadı.")
                    else:
                        try:
                            amt = penalty_amount(session, a.employee_id, a.status, a.minutes_late)
                            if amt != 0.0:
                                session.add(PayrollAdjustment(
                                    employee_id=a.employee_id, adj_date=a.work_date,
                                    amount=amt,
                                    reason="Geç kalma" if a.status=="late" else "Devamsızlık",
                                    resolved=True
                                ))
                            a.reported = True
                            session.commit()
                            st.success(f"✅ Kesinti uygulandı: {amt:,.2f} TRY ve rapor edildi.")
                        except Exception as e:
                            session.rollback()
                            st.error(f"Hata: {e}")
        with c3:
            if st.button("Müdüre Bildir (simülasyon)"):
                st.success("📧 Bildirim gönderildi (simülasyon). (Gerçek e-posta entegrasyonu sonra eklenebilir.)")

# ── 🕗 ÇALIŞMA SAATLERİ (Workday)
with tab_workday, SessionLocal() as session:
    st.subheader("Günlük Giriş/Çıkış Saatleri")

    # Form: kayıt / güncelle (aynı kişi + gün için upsert mantığı)
    st.markdown("### Kayıt Ekle/Güncelle")
    emps = list(session.scalars(select(Employee).order_by(Employee.last_name)))
    emp_label = st.selectbox(
        "Çalışan",
        [f"{e.first_name} {e.last_name} (#{e.id})" for e in emps],
        key="wd_emp"
    )
    emp_id = int(emp_label.split("#")[-1].strip(")"))
    wdate = st.date_input("Tarih", value=date.today(), key="wd_date")

    col_a, col_b = st.columns(2)
    with col_a:
        is_absent = st.checkbox("Bugün gelmedi (absent)", value=False, key="wd_absent")
        check_in = None
        if not is_absent:
            check_in = st.time_input("Giriş Saati", value=dt.time(8, 30), key="wd_in")
    with col_b:
        check_out = None
        if not is_absent:
            check_out = st.time_input("Çıkış Saati", value=dt.time(17, 30), key="wd_out")

    source = st.selectbox("Kaynak", ["manual", "turnike", "rfid", "diğer"], index=0, key="wd_source")
    note = st.text_input("Not (opsiyonel)", key="wd_note")
    create_attendance = st.checkbox("Kaydederken Attendance da oluştur/güncelle", value=True, key="wd_att_toggle")

    if st.button("Kaydet", type="primary", key="wd_save"):
        try:
            # Var mı kontrol (aynı çalışan+gün)
            existing = session.scalar(
                select(Workday).where(Workday.employee_id == emp_id, Workday.work_date == wdate)
            )
            if existing:
                existing.check_in = check_in if not is_absent else None
                existing.check_out = check_out if not is_absent else None
                existing.source = source or None
                existing.note = note or None
                msg = "Güncellendi"
            else:
                wd = Workday(
                    employee_id=emp_id,
                    work_date=wdate,
                    check_in=None if is_absent else check_in,
                    check_out=None if is_absent else check_out,
                    source=source or None,
                    note=note or None,
                )
                session.add(wd)
                msg = "Eklendi"

            # İsteğe bağlı: Attendance eşle
            if create_attendance:
                status, minutes = infer_attendance_status(None if is_absent else check_in)
                att = session.scalar(
                    select(Attendance).where(Attendance.employee_id == emp_id, Attendance.work_date == wdate)
                )
                if att:
                    att.status = status
                    att.minutes_late = minutes
                    # att.reported = False  # istersen rapor sürecine sokma
                else:
                    session.add(Attendance(
                        employee_id=emp_id,
                        work_date=wdate,
                        status=status,
                        minutes_late=minutes,
                        reported=False,
                        note=note or None
                    ))

            session.commit()
            st.success(f"✅ Workday kaydı {msg}.")
        except Exception as e:
            session.rollback()
            st.error(f"Hata: {e}")

    st.markdown("---")

    # Son kayıtlar (filtre + tablo + CSV)
    st.markdown("### Son Kayıtlar")
    colf1, colf2, colf3 = st.columns(3)
    with colf1:
        days = st.selectbox("Kaç gün geriye bakılsın?", [7, 14, 30, 60, 90], index=2, key="wd_days")
    with colf2:
        show_emp = st.selectbox("Çalışan filtresi", ["Hepsi"] + [f"{e.first_name} {e.last_name}" for e in emps], index=0, key="wd_emp_filter")
    with colf3:
        late_cut = st.time_input("Geç sayılma eşiği", value=LATE_THRESHOLD, key="wd_threshold")

    date_from = date.today() - dt.timedelta(days=int(days))
    q = select(Workday).where(Workday.work_date >= date_from).order_by(Workday.work_date.desc(), Workday.id.desc())
    if show_emp != "Hepsi":
        # adı eşleyen ID'yi bulalım
        first, last = show_emp.split(" ", 1)
        emp_match = next((e for e in emps if e.first_name == first and e.last_name == last), None)
        if emp_match:
            q = q.where(Workday.employee_id == emp_match.id)

    items = list(session.scalars(q))
    rows = []
    for w in items:
        emp = session.get(Employee, w.employee_id)
        status, minutes = infer_attendance_status(w.check_in, late_cut)
        rows.append({
            "Tarih": w.work_date,
            "Çalışan": f"{emp.first_name} {emp.last_name}",
            "Giriş": w.check_in.strftime("%H:%M") if w.check_in else "",
            "Çıkış": w.check_out.strftime("%H:%M") if w.check_out else "",
            "Durum": status,
            "Geç (dk)": minutes if status == "late" else "",
            "Kaynak": w.source or "",
            "Not": w.note or ""
        })
    df_wd = pd.DataFrame(rows)
    st.dataframe(df_wd, hide_index=True, use_container_width=True)

    if not df_wd.empty:
        st.download_button(
            "⬇️ CSV indir (Workday)",
            df_wd.to_csv(index=False).encode("utf-8-sig"),
            file_name="workday_kayitlari.csv",
            mime="text/csv",
            key="wd_csv"
        )
