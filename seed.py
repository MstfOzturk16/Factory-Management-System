# seed.py
from datetime import date
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy import select
from models import (
    init_db, get_engine,
    Department, Position, Employee, Compensation, EmploymentHistory
)

# -------------------------
# Helper functions
# -------------------------
def get_or_create(session: Session, model, defaults=None, **kwargs):
    """
    Basit get_or_create: kwargs ile model arar, yoksa oluşturur.
    """
    stmt = select(model).filter_by(**kwargs)
    obj = session.scalar(stmt)
    if obj:
        return obj, False
    params = {**kwargs, **(defaults or {})}
    obj = model(**params)
    session.add(obj)
    session.flush()  # id üretimi için (defaults verdiğimiz için güvenli)
    return obj, True


def seed_departments(session: Session):
    records = [
        {"name": "İmalat", "code": "IML"},
        {"name": "Bakım", "code": "BKM"},
        {"name": "İnsan Kaynakları", "code": "IK"},
        {"name": "Lojistik", "code": "LOJ"},
        {"name": "Finans", "code": "FIN"},
    ]
    for r in records:
        get_or_create(session, Department, **r)

def seed_positions(session: Session):
    names = [
        "Operatör", "Teknisyen", "Mühendis", "Usta Başı",
        "Şef", "Yönetici", "Memur", "Stajyer"
    ]
    for n in names:
        get_or_create(session, Position, name=n)

def find_dep(session: Session, name: str) -> Department:
    return session.scalar(select(Department).where(Department.name == name))

def find_pos(session: Session, name: str) -> Position:
    return session.scalar(select(Position).where(Position.name == name))

def seed_employees(session: Session):
    """
    20 çalışan örneği; terminated olanlarda termination_date veriyoruz.
    active olanlara Compensation ve EmploymentHistory ekliyoruz.
    """
    data = [
        # national_id, first_name, last_name, birth_date, gender, email, phone, hire_date, status, dept, pos, address, termination_date
        ("10000000001","Ahmet","Yılmaz", date(1985,3,12),"male","ahmet.yilmaz@fabrika.com","05001112233",date(2020,5,10),"active","İmalat","Operatör","İstanbul", None),
        ("10000000002","Ayşe","Kara",   date(1990,7,21),"female","ayse.kara@fabrika.com","05002223344",date(2019,9,15),"active","İmalat","Mühendis","Kocaeli", None),
        ("10000000003","Mehmet","Demir",date(1978,11,2),"male","mehmet.demir@fabrika.com","05003334455",date(2018,3,1),"active","Bakım","Teknisyen","Bursa", None),
        ("10000000004","Elif","Çetin",  date(1995,1,25),"female","elif.cetin@fabrika.com","05004445566",date(2021,7,5),"active","İnsan Kaynakları","Memur","İstanbul", None),
        ("10000000005","Can","Şahin",   date(1988,12,11),"male","can.sahin@fabrika.com","05005556677",date(2017,2,12),"terminated","İmalat","Usta Başı","Sakarya", date(2020,6,30)),
        ("10000000006","Zeynep","Aslan",date(1993,5,18),"female","zeynep.aslan@fabrika.com","05006667788",date(2022,1,10),"active","Lojistik","Şef","İzmit", None),
        ("10000000007","Burak","Koç",   date(1982,4,8),"male","burak.koc@fabrika.com","05007778899",date(2020,11,1),"active","Finans","Yönetici","İstanbul", None),
        ("10000000008","Fatma","Öztürk",date(1991,9,30),"female","fatma.ozturk@fabrika.com","05008889900",date(2019,6,12),"active","İmalat","Operatör","Kocaeli", None),
        ("10000000009","Ali","Kaplan",  date(1986,2,14),"male","ali.kaplan@fabrika.com","05009990011",date(2018,10,20),"active","Bakım","Teknisyen","İstanbul", None),
        ("10000000010","Ece","Arslan",  date(1994,3,27),"female","ece.arslan@fabrika.com","05001112200",date(2021,2,15),"active","İnsan Kaynakları","Memur","İstanbul", None),
        ("10000000011","Mert","Polat",  date(1987,8,17),"male","mert.polat@fabrika.com","05002223300",date(2019,12,1),"active","İmalat","Operatör","Kocaeli", None),
        ("10000000012","Selin","Aydın", date(1992,10,5),"female","selin.aydin@fabrika.com","05003334400",date(2020,8,20),"active","Lojistik","Stajyer","İstanbul", None),
        ("10000000013","Hakan","Güneş", date(1980,6,29),"male","hakan.gunes@fabrika.com","05004445500",date(2017,11,11),"active","Finans","Yönetici","Ankara", None),
        ("10000000014","Gizem","Erdoğan",date(1996,12,2),"female","gizem.erdogan@fabrika.com","05005556600",date(2022,4,25),"active","İnsan Kaynakları","Memur","İstanbul", None),
        ("10000000015","Emre","Taş",    date(1990,5,19),"male","emre.tas@fabrika.com","05006667700",date(2020,3,3),"active","İmalat","Usta Başı","Bursa", None),
        ("10000000016","Deniz","Yıldırım",date(1993,7,7),"female","deniz.yildirim@fabrika.com","05007778800",date(2019,1,30),"active","Bakım","Teknisyen","İstanbul", None),
        ("10000000017","Kerem","Acar",  date(1985,9,23),"male","kerem.acar@fabrika.com","05008889911",date(2018,8,8),"terminated","İmalat","Operatör","Kocaeli", date(2021,9,1)),
        ("10000000018","Nazlı","Özdemir",date(1997,2,12),"female","nazli.ozdemir@fabrika.com","05009990022",date(2021,9,14),"active","Lojistik","Şef","İzmit", None),
        ("10000000019","Onur","Çelik",  date(1984,11,20),"male","onur.celik@fabrika.com","05001112244",date(2017,4,18),"active","Finans","Yönetici","İstanbul", None),
        ("10000000020","Sevgi","Bal",   date(1995,1,1),"female","sevgi.bal@fabrika.com","05002223355",date(2020,12,12),"active","İnsan Kaynakları","Memur","İstanbul", None),
    ]

    for (
        national_id, first_name, last_name, birth_date, gender, email, phone,
        hire_date, status, dept_name, pos_name, address, termination_date
    ) in data:
        dep = find_dep(session, dept_name)
        pos = find_pos(session, pos_name)

        # Çalışanı (national_id benzersiz) ekle veya getir — tüm zorunlu alanları defaults ile veriyoruz
        emp, created = get_or_create(
            session, Employee,
            defaults=dict(
                first_name=first_name,
                last_name=last_name,
                birth_date=birth_date,
                gender=gender,
                email=email,
                phone=phone,
                address=address,
                hire_date=hire_date,
                status=status,
                department_id=dep.id,
                position_id=pos.id,
                termination_date=termination_date
            ),
            national_id=national_id
        )

        # Kayıt zaten varsa (created=False) alanları güncelle (idempotent)
        if not created:
            emp.first_name = first_name
            emp.last_name = last_name
            emp.birth_date = birth_date
            emp.gender = gender
            emp.email = email
            emp.phone = phone
            emp.address = address
            emp.hire_date = hire_date
            emp.status = status
            emp.department_id = dep.id
            emp.position_id = pos.id
            emp.termination_date = termination_date

        session.flush()  # emp.id kesinleşsin

        # Aktif çalışanlara Compensation ve History ekle (yoksa)
        if status == "active":
            # Autoflush istemiyoruz; yarım objeler flush edilmesin
            with session.no_autoflush:
                has_active_comp = session.scalar(
                    select(Compensation).where(
                        Compensation.employee_id == emp.id,
                        Compensation.effective_to.is_(None)
                    )
                )
            if not has_active_comp:
                base_map = {
                    "Operatör": 15000, "Teknisyen": 18000, "Mühendis": 22000,
                    "Usta Başı": 19000, "Şef": 16000, "Yönetici": 28000,
                    "Memur": 12000, "Stajyer": 8000
                }
                amount = base_map.get(pos.name, 14000)
                session.add(Compensation(
                    employee_id=emp.id,
                    base_salary=amount,
                    currency="TRY",
                    effective_from=hire_date
                ))

            with session.no_autoflush:
                has_open_hist = session.scalar(
                    select(EmploymentHistory).where(
                        EmploymentHistory.employee_id == emp.id,
                        EmploymentHistory.end_date.is_(None)
                    )
                )
            if not has_open_hist:
                session.add(EmploymentHistory(
                    employee_id=emp.id,
                    department_id=dep.id,
                    position_id=pos.id,
                    start_date=hire_date,
                    end_date=None,
                    reason="Initial"
                ))
        else:
            # terminated ise: açık maaş/geçmiş eklemiyoruz
            pass

def main(db_url: str = "sqlite:///fabrika.db"):
    # DB ve tabloları oluştur
    engine = init_db(db_url)
    SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)

    with SessionLocal() as session:
        # Seed adımları
        seed_departments(session)
        seed_positions(session)
        session.commit()

        seed_employees(session)
        session.commit()

    print("✅ Seed tamam: 5 departman, 8 pozisyon, 20 çalışan, aktifler için maaş & geçmiş.")

if __name__ == "__main__":
    main()

