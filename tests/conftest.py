"""
Shared test fixtures — single test DB for all API tests.

# Author: Praveen Kumar Jayswal — Indian-first SevaSarthi fixtures

Seed data (Arun, Priya) is committed once per session. Each test then
runs inside an outer transaction (sessions join via savepoints, so
endpoint commits only release a savepoint) that is rolled back after
the test, so tests never see each other's writes.
"""

# Author: Praveen Kumar Jayswal — conftest rewrite for Indian citizens

import os

# Tests run against fictional seed data with no trusted secret, so
# citizen_id endpoints run in explicit demo mode (see
# api.services.require_citizen_access). Authz tests override this
# with monkeypatch. setdefault: a real secret in the environment
# still wins and would make these tests fail loudly, not silently.
os.environ.setdefault("SEVASARTHI_DEMO_MODE", "true")

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from api.seed_data import generate_valid_aadhaar, hash_aadhaar
from api.models import Application, Base, Citizen, Office, get_db
from api.server import app


# Single in-memory DB shared across all test modules
test_engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)


# pysqlite otherwise issues its own BEGIN/COMMIT and silently defeats
# savepoint rollback (SQLAlchemy SQLite recipe: driver isolation off,
# explicit BEGIN from SQLAlchemy).
@event.listens_for(test_engine, "connect")
def _sqlite_connect(dbapi_connection, _connection_record):
    dbapi_connection.isolation_level = None


@event.listens_for(test_engine, "begin")
def _sqlite_begin(connection):
    connection.exec_driver_sql("BEGIN")


_SessionFactory = sessionmaker(bind=test_engine)
_active_factory = _SessionFactory


def TestSession():
    """Session bound to the current test's transaction (see isolate_test_db)."""
    return _active_factory()


# Author: Praveen Kumar Jayswal — 23 Indian seed citizens

SEED_CITIZENS = [
    (generate_valid_aadhaar("3100000001"), "Arun", "Sharma", "Ramesh", "15/03/1990", "hi", "+919876500001", "M", "New Delhi"),
    (generate_valid_aadhaar("3100000002"), "Priya", "Patel", "Suresh", "22/07/1985", "hi", "+919876500002", "F", "Mumbai"),
    ("456123789012", "Rohan", "Verma", "Amit", "01/01/1978", "hi", "+919876500003", "M", "Bengaluru"),
    ("321654987012", "Anita", "Singh", "Rajesh", "30/11/1995", "hi", None, "F", "Lucknow"),
    ("789456123012", "Vikram", "Mehta", "Mahesh", "14/06/1982", "hi", None, "M", "Ahmedabad"),
    ("654987321012", "Sunita", "Rao", "Ganesh", "08/09/1973", "hi", "+919876500006", "F", "Chennai"),
    ("147258369012", "Arjun", "Nair", "Krishna", "25/12/1988", "hi", None, "M", "Kochi"),
    ("258369147012", "Kavita", "Joshi", "Prakash", "03/04/1992", "hi", None, "F", "Pune"),
    ("369147258012", "Rahul", "Kapoor", "Sunil", "19/10/1980", "hi", None, "M", "Jaipur"),
    ("951753824601", "Meera", "Iyer", "Venkat", "27/02/1969", "hi", None, "F", "Hyderabad"),
    ("753951824602", "Karan", "Malhotra", "Vikas", "11/08/1975", "hi", None, "M", "Chandigarh"),
    ("852741963012", "Neha", "Gupta", "Anil", "05/05/1998", "hi", None, "F", "Kolkata"),
    ("357159284601", "Suresh", "Reddy", "Ravi", "16/01/1987", "hi", None, "M", "Visakhapatnam"),
    ("159357284602", "Pooja", "Chopra", "Manoj", "29/09/1993", "hi", None, "F", "Amritsar"),
    ("486291753012", "Amit", "Desai", "Nikhil", "07/12/1970", "hi", None, "M", "Surat"),
    ("294761853012", "Divya", "Bhat", "Harish", "20/06/1984", "hi", None, "F", "Mysuru"),
    ("718395264012", "Sanjay", "Tiwari", "Om", "12/03/1991", "hi", None, "M", "Patna"),
    ("639284715012", "Ritu", "Agarwal", "Ashok", "23/11/1996", "hi", None, "F", "Indore"),
    ("174829365012", "Deepak", "Shukla", "Pramod", "04/07/1977", "hi", None, "M", "Bhopal"),
    ("582917364012", "Shweta", "Mishra", "Deepak", "18/04/1989", "hi", None, "F", "Nagpur"),
    ("461839275012", "John", "Fernandes", "Robert", "10/02/1985", "en", "+919876500021", "M", "New Delhi"),
    ("572941836012", "Sarah", "David", "Michael", "28/08/1992", "en", None, "F", "Mumbai"),
    ("683052947012", "David", "Williams", "James", "15/05/1978", "en", None, "M", "Bengaluru"),
]

SEED_APPLICATIONS = [
    (0, "2024-IN-0001", "passport", "additional_docs_needed",
     "Missing national ID copy and a recent photo taken within the last six months.",
     "2024-11-15", "2025-03-20", "Delhi Regional Passport Office"),
    (0, "2024-IN-0024", "id_card", "approved",
     "ID card printed. Please visit the office for pickup.",
     "2024-09-10", "2025-02-28", "Delhi Regional Passport Office"),
    (1, "2024-IN-0002", "id_card", "approved",
     "ID card ready. Available for pickup at the registry office.",
     "2024-10-05", "2025-01-15", "Registrar Office, Mumbai"),
    (2, "2024-IN-0003", "driver_license", "pending",
     "Application received. Exam date not yet scheduled.",
     "2025-03-01", "2025-03-01", "Transport Office, Bengaluru"),
    (2, "2024-IN-0025", "passport", "rejected",
     "Photo requirements not met. You may reapply.",
     "2024-08-20", "2025-01-10", "Transport Office, Bengaluru"),
    (3, "2024-IN-0004", "civil_registry", "rejected",
     "Rejected due to missing documents. You have thirty days to appeal.",
     "2024-07-15", "2025-02-01", "Registrar Office, Lucknow"),
    (4, "2024-IN-0005", "passport", "in_review",
     "Security verification in progress.",
     "2025-01-20", "2025-03-15", "Passport Seva Kendra, Ahmedabad"),
    (5, "2024-IN-0006", "id_card", "approved",
     "ID card ready. Available for pickup at your nearest registry office.",
     "2024-06-10", "2024-12-20", "Registrar Office, Chennai"),
    (5, "2024-IN-0026", "civil_registry", "pending",
     "Birth certificate application is being processed.",
     "2025-03-10", "2025-03-10", "Registrar Office, Chennai"),
]


@pytest.fixture(autouse=True, scope="session")
def setup_test_db():
    """Create tables and seed citizen data once for the entire test session."""
    # Author: Praveen Kumar Jayswal — session DB setup
    Base.metadata.create_all(test_engine)

    db = TestSession()
    citizens = []
    for row in SEED_CITIZENS:
        aadhaar, first_name, last_name, father_name, dob, lang, phone, gender, _city = row
        citizen = Citizen(
            aadhaar_hash=hash_aadhaar(aadhaar),
            first_name=first_name,
            last_name=last_name,
            father_name=father_name,
            date_of_birth=dob,
            gender=gender,
            phone_number=phone,
            language_preference=lang,
        )
        db.add(citizen)
        citizens.append(citizen)
    db.flush()  # Assign IDs

    for citizen_idx, ref, service_type, status, notes, submitted, updated, office in SEED_APPLICATIONS:
        db.add(Application(
            citizen_id=citizens[citizen_idx].id,
            application_ref=ref,
            service_type=service_type,
            status=status,
            notes=notes,
            submitted_date=submitted,
            last_updated=updated,
            office=office,
        ))

    # Seed offices for appointment slot tests
    db.add_all([
        Office(name="Delhi Regional Passport Office", city="New Delhi",
               services="passport,id_card", open_time="09:00", close_time="17:00", slot_duration_min=60),
        Office(name="Registrar Office, Mumbai", city="Mumbai",
               services="id_card,civil_registry", open_time="09:00", close_time="17:00", slot_duration_min=60),
        Office(name="Transport Office, Bengaluru", city="Bengaluru",
               services="driver_license,passport", open_time="08:00", close_time="16:00", slot_duration_min=60),
        Office(name="Registrar Office, Lucknow", city="Lucknow",
               services="civil_registry,driver_license", open_time="09:00", close_time="17:00", slot_duration_min=60),
    ])
    db.commit()
    db.close()

    yield

    Base.metadata.drop_all(test_engine)


@pytest.fixture(autouse=True)
def isolate_test_db():
    """Roll back every write a test makes (audit log, appointments,
    document requests, citizen erasure, ...), not just the audit log."""
    global _active_factory
    connection = test_engine.connect()
    transaction = connection.begin()
    _active_factory = sessionmaker(
        bind=connection, join_transaction_mode="create_savepoint"
    )
    try:
        yield
    finally:
        _active_factory = _SessionFactory
        transaction.rollback()
        connection.close()


def override_get_db():
    db = TestSession()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db