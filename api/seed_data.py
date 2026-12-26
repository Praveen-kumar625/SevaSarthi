"""
Seed the citizen database with Indian sample records.

Usage:
    python -m api.seed_data          # Seed the database
    python -m api.seed_data --reset  # Drop and recreate tables, then seed

Aadhaar numbers are 12 digits with no public checksum. All PII is fictional.
Primary language: English (Indian English); Hindi (hi) is the secondary
Indian language. Fees are denominated in INR (₹).
"""

# Author: Praveen Kumar Jayswal

import argparse
import hashlib

from api.models import Citizen, Application, Appointment, DocumentRequest, Office, SessionLocal, init_db


def hash_aadhaar(aadhaar: str) -> str:
    """SHA-256 hash an Aadhaar number for storage."""
    return hashlib.sha256(aadhaar.encode()).hexdigest()


def generate_valid_aadhaar(first_10: str) -> str:
    """Generate a deterministic 12-digit Aadhaar from the first 10 digits.

    Aadhaar has no public checksum, so the last two digits are produced
    deterministically (not validated). Result is always 12 digits.
    """
    digits = [int(d) for d in first_10]
    d11 = (sum(digits[i] for i in range(0, 10, 2)) * 3 + sum(digits[i] for i in range(1, 10, 2))) % 10
    d12 = (sum(digits) + d11) % 10
    return first_10 + str(d11) + str(d12)


# Fee schedule in INR (₹), referenced in application notes where applicable.
FEE_SCHEDULE_INR = {
    "passport": 1500,
    "id_card": 100,
    "driver_license": 500,
    "civil_registry": 200,
}

# Author: Praveen Kumar Jayswal — Indian citizen seed data (23 citizens, 12-digit Aadhaar)
# (first_10_digits, first_name, last_name, father_name, dob, lang, phone, gender)
# phone=None means no registered phone number (full KBA required)
SEED_CITIZENS = [
    ("3100000001", "Rajesh", "Sharma", "Ramesh", "15/03/1990", "hi", "+919876500001", "M"),
    ("3100000002", "Priya", "Patel", "Suresh", "22/07/1985", "hi", "+919876500002", "F"),
    ("3100000003", "Amit", "Singh", "Rajendra", "01/01/1978", "hi", "+919876500003", "M"),
    ("3100000004", "Kavita", "Nair", "Mohan", "30/11/1995", "en", None, "F"),
    ("3100000005", "Vijay", "Kumar", "Prakash", "14/06/1982", "hi", None, "M"),
    ("3100000006", "Sunita", "Reddy", "Venkat", "08/09/1973", "hi", "+919876500006", "F"),
    ("3100000007", "Arjun", "Joshi", "Dinesh", "25/12/1988", "hi", None, "M"),
    ("3100000008", "Ananya", "Desai", "Ashok", "03/04/1992", "en", None, "F"),
    ("3100000009", "Rohit", "Verma", "Sanjay", "19/10/1980", "hi", None, "M"),
    ("3100000010", "Meena", "Iyer", "Krishnan", "27/02/1969", "hi", None, "F"),
    ("3100000011", "Suresh", "Yadav", "Ram", "11/08/1975", "hi", None, "M"),
    ("3100000012", "Pooja", "Malhotra", "Rajiv", "05/05/1998", "en", None, "F"),
    ("3100000013", "Harish", "Gupta", "Satish", "16/01/1987", "hi", None, "M"),
    ("3100000014", "Neha", "Agarwal", "Vinod", "29/09/1993", "hi", None, "F"),
    ("3100000015", "Karthik", "Menon", "Balan", "07/12/1970", "en", None, "M"),
    ("3100000016", "Divya", "Rao", "Prabhakar", "20/06/1984", "hi", None, "F"),
    ("3100000017", "Sanjay", "Rao", "Venkatesh", "12/03/1991", "hi", None, "M"),
    ("3100000018", "Rekha", "Sinha", "Binod", "23/11/1996", "hi", None, "F"),
    ("3100000019", "Yusuf", "Khan", "Akbar", "04/07/1977", "hi", None, "M"),
    ("3100000020", "Fatima", "Begum", "Salim", "18/04/1989", "hi", None, "F"),
    ("3100000021", "John", "Fernandes", "Robert", "10/02/1985", "en", "+919876500021", "M"),
    ("3100000022", "Sarah", "David", "Michael", "28/08/1992", "en", None, "F"),
    ("3100000023", "David", "Williams", "James", "15/05/1978", "en", None, "M"),
]

# Applications: (citizen_index, ref, service_type, status, notes, submitted_date, last_updated, office)
# citizen_index is 0-based index into SEED_CITIZENS. Ref format: 2024-IN-NNNN (India).
SEED_APPLICATIONS = [
    # Rajesh — 2 applications
    (0, "2024-IN-0001", "passport", "additional_docs_needed",
     "Missing Aadhaar copy and a recent photograph. Processing fee ₹1,500 paid.",
     "2024-11-15", "2025-03-20", "Aadhaar Seva Kendra, Delhi"),
    (0, "2024-IN-0024", "id_card", "approved",
     "Aadhaar card printed. Please visit the office for pickup.",
     "2024-09-10", "2025-02-28", "Aadhaar Seva Kendra, Delhi"),
    # Priya — 1 application
    (1, "2024-IN-0002", "id_card", "approved",
     "Aadhaar card ready. Available for pickup at the registrar office.",
     "2024-10-05", "2025-01-15", "Registrar Office, Chennai"),
    # Amit — 2 applications
    (2, "2024-IN-0003", "driver_license", "pending",
     "Application received. Driving test date not yet scheduled. Fee ₹500.",
     "2025-03-01", "2025-03-01", "Transport Office, Bengaluru"),
    (2, "2024-IN-0025", "passport", "rejected",
     "Photograph requirements not met. You may reapply. Fee ₹1,500.",
     "2024-08-20", "2025-01-10", "Passport Seva Kendra, Mumbai"),
    # Kavita — 1 application
    (3, "2024-IN-0004", "civil_registry", "rejected",
     "Rejected due to missing documents. You have thirty days to appeal. Fee ₹200.",
     "2024-07-15", "2025-02-01", "Registrar Office, Chennai"),
    # Vijay — 1 application
    (4, "2024-IN-0005", "passport", "in_review",
     "Security verification in progress. Fee ₹1,500.",
     "2025-01-20", "2025-03-15", "Passport Seva Kendra, Mumbai"),
    # Sunita — 2 applications
    (5, "2024-IN-0006", "id_card", "approved",
     "Aadhaar card ready. Available for pickup at your nearest registrar office.",
     "2024-06-10", "2024-12-20", "Registrar Office, Chennai"),
    (5, "2024-IN-0026", "civil_registry", "pending",
     "Birth certificate application is being processed. Fee ₹200.",
     "2025-03-10", "2025-03-10", "Registrar Office, Chennai"),
    # Arjun — 1 application
    (6, "2024-IN-0007", "passport", "additional_docs_needed",
     "Missing Aadhaar copy and a recent photograph. Fee ₹1,500.",
     "2024-12-01", "2025-03-25", "Aadhaar Seva Kendra, Delhi"),
    # Ananya — 1 application
    (7, "2024-IN-0008", "driver_license", "pending",
     "Driving licence test application received. Waiting for test schedule. Fee ₹500.",
     "2025-02-15", "2025-02-15", "Transport Office, Bengaluru"),
    # Rohit — 1 application
    (8, "2024-IN-0009", "id_card", "in_review",
     "Aadhaar card renewal application under review. Fee ₹100.",
     "2025-02-01", "2025-03-18", "Aadhaar Seva Kendra, Delhi"),
    # Meena — 1 application
    (9, "2024-IN-0010", "passport", "approved",
     "Passport printed. Available for pickup at Aadhaar Seva Kendra, Delhi.",
     "2024-05-20", "2024-11-30", "Aadhaar Seva Kendra, Delhi"),
    # Suresh — 1 application
    (10, "2024-IN-0011", "civil_registry", "pending",
     "Residence certificate application is being processed. Fee ₹200.",
     "2025-03-20", "2025-03-20", "Registrar Office, Chennai"),
    # Pooja — 1 application
    (11, "2024-IN-0012", "driver_license", "in_review",
     "Driving licence test results are being evaluated. Fee ₹500.",
     "2025-01-10", "2025-03-22", "Transport Office, Bengaluru"),
    # Harish — 1 application
    (12, "2024-IN-0013", "id_card", "approved",
     "Aadhaar card ready. Available for pickup at Transport Office, Bengaluru.",
     "2024-08-15", "2025-01-05", "Transport Office, Bengaluru"),
    # Neha — 1 application
    (13, "2024-IN-0014", "passport", "rejected",
     "Processing fee not completed. You may reapply after payment of ₹1,500.",
     "2024-09-25", "2025-02-10", "Passport Seva Kendra, Mumbai"),
    # Karthik — 1 application
    (14, "2024-IN-0015", "driver_license", "additional_docs_needed",
     "Missing medical fitness certificate. A certified report from an authorized medical practitioner is required.",
     "2024-11-05", "2025-03-28", "Transport Office, Bengaluru"),
    # Divya — 1 application
    (15, "2024-IN-0016", "civil_registry", "pending",
     "Marriage certificate application received. Fee ₹200.",
     "2025-03-05", "2025-03-05", "Registrar Office, Chennai"),
    # Sanjay — 1 application
    (16, "2024-IN-0017", "passport", "in_review",
     "Application is being evaluated. Additional information may be requested. Fee ₹1,500.",
     "2025-02-20", "2025-03-30", "Passport Seva Kendra, Mumbai"),
    # Rekha — 1 application
    (17, "2024-IN-0018", "id_card", "approved",
     "Aadhaar card ready. Available for pickup at Registrar Office, Chennai.",
     "2024-10-15", "2025-02-25", "Registrar Office, Chennai"),
    # Yusuf — 1 application
    (18, "2024-IN-0019", "driver_license", "pending",
     "Driving licence application received. Document review pending.",
     "2025-03-15", "2025-03-15", "Transport Office, Bengaluru"),
    # Fatima — 1 application
    (19, "2024-IN-0020", "passport", "in_review",
     "Passport application under review.",
     "2025-01-25", "2025-03-12", "Aadhaar Seva Kendra, Hyderabad"),
    # John — 1 application
    (20, "2024-IN-0021", "passport", "approved",
     "Passport printed. Available for pickup at Passport Seva Kendra, Mumbai.",
     "2024-07-10", "2025-01-20", "Passport Seva Kendra, Mumbai"),
    # Sarah — 1 application
    (21, "2024-IN-0022", "id_card", "in_review",
     "Aadhaar card renewal application under review. Fee ₹100.",
     "2025-02-05", "2025-03-19", "Transport Office, Bengaluru"),
    # David — 1 application
    (22, "2024-IN-0023", "driver_license", "pending",
     "Driving licence application received. Awaiting test schedule.",
     "2025-03-18", "2025-03-18", "Registrar Office, Chennai"),
]

# Author: Praveen Kumar Jayswal — Indian service offices (city defaults to Indian cities)
# Demo hours: canonical unverified value 09:00-17:00 Mon-Fri in
# data/canonical_facts.json; Bengaluru 08:00-16:00 is the named
# seed-only exception recorded there, not a general claim.
SEED_OFFICES = [
    Office(name="Aadhaar Seva Kendra, Delhi", city="Delhi",
           services="passport,id_card", open_time="09:00", close_time="17:00", slot_duration_min=60),
    Office(name="Passport Seva Kendra, Mumbai", city="Mumbai",
           services="id_card,civil_registry", open_time="09:00", close_time="17:00", slot_duration_min=60),
    Office(name="Transport Office, Bengaluru", city="Bengaluru",
           services="driver_license,passport", open_time="08:00", close_time="16:00", slot_duration_min=60),
    Office(name="Registrar Office, Chennai", city="Chennai",
           services="civil_registry,driver_license", open_time="09:00", close_time="17:00", slot_duration_min=60),
    Office(name="Aadhaar Seva Kendra, Hyderabad", city="Hyderabad",
           services="passport,id_card", open_time="09:00", close_time="17:00", slot_duration_min=60),
    Office(name="Passport Seva Kendra, Kolkata", city="Kolkata",
           services="id_card,civil_registry", open_time="09:00", close_time="17:00", slot_duration_min=60),
]

# Appointments: (citizen_index, service_type, day_offset_from_today, time, office, status or None)
SEED_APPOINTMENTS = [
    (0, "passport", 1, "10:00", "Aadhaar Seva Kendra, Delhi", None),
    (1, "id_card", 2, "14:00", "Registrar Office, Chennai", None),
    (2, "driver_license", 3, "09:00", "Transport Office, Bengaluru", None),
    (0, "id_card", -30, "11:00", "Aadhaar Seva Kendra, Delhi", "completed"),
    (4, "passport", 4, "15:00", "Passport Seva Kendra, Mumbai", None),
]

# Document requests: (citizen_index, document_type, status, estimated_days, request_ref)
SEED_DOC_REQUESTS = [
    (0, "birth_certificate", "ready", 3, "DOC-2026-0001"),
    (1, "residence_cert", "processing", 5, "DOC-2026-0002"),
    (5, "marriage_cert", "delivered", 3, "DOC-2026-0003"),
]


# Author: Praveen Kumar Jayswal — DB seeding logic (citizens, applications, offices, appointments, docs)
def seed(reset: bool = False):
    """Populate the database with sample citizen records.

    --reset only clears seed data tables (Citizen, Application, Appointment,
    DocumentRequest). Analytics tables (ConversationLog, AuthAuditLog) are
    preserved to retain conversation history and dashboard data.
    """
    if reset:
        db = SessionLocal()
        db.query(DocumentRequest).delete()
        db.query(Appointment).delete()
        db.query(Application).delete()
        db.query(Citizen).delete()
        db.query(Office).delete()
        db.commit()
        db.close()
        print("Cleared seed data tables (citizens, applications, appointments, document_requests, offices).")
        print("Analytics tables (conversation_logs, auth_audit_log) preserved.")

    init_db()
    print("Tables created.")

    db = SessionLocal()
    try:
        existing = db.query(Citizen).count()
        if existing > 0 and not reset:
            print(f"Database already has {existing} records. Use --reset to recreate.")
            return

        # Seed citizens
        citizens = []
        for row in SEED_CITIZENS:
            first_10, first_name, last_name, father_name, dob, lang, phone, gender = row
            aadhaar = generate_valid_aadhaar(first_10)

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

        db.flush()  # Assign IDs before creating applications
        print(f"Seeded {len(SEED_CITIZENS)} citizen records.")

        # Seed applications (1:N with citizens)
        for citizen_idx, ref, service_type, status, notes, submitted, updated, office in SEED_APPLICATIONS:
            app = Application(
                citizen_id=citizens[citizen_idx].id,
                application_ref=ref,
                service_type=service_type,
                status=status,
                notes=notes,
                submitted_date=submitted,
                last_updated=updated,
                office=office,
            )
            db.add(app)

        print(f"Seeded {len(SEED_APPLICATIONS)} applications ({len([a for a in SEED_APPLICATIONS if a[0] in (0, 2, 5)])} citizens with multiple).")

        # Seed offices (Indian cities)
        db.add_all(SEED_OFFICES)
        db.flush()
        print(f"Seeded {len(SEED_OFFICES)} offices.")

        # Seed sample appointments — dynamic dates (always relative to today)
        from datetime import date, timedelta
        base = date.today()
        appointments = []
        for citizen_idx, service_type, day_offset, appt_time, office, status in SEED_APPOINTMENTS:
            appt_date = str(base + timedelta(days=day_offset))
            appointments.append(
                Appointment(citizen_id=citizens[citizen_idx].id, service_type=service_type,
                            appointment_date=appt_date, appointment_time=appt_time,
                            office=office, status=status or "confirmed")
            )
        db.add_all(appointments)

        # Seed sample document requests
        doc_requests = []
        for citizen_idx, document_type, status, estimated_days, ref in SEED_DOC_REQUESTS:
            doc_requests.append(
                DocumentRequest(citizen_id=citizens[citizen_idx].id, document_type=document_type,
                                request_ref=ref, status=status, estimated_days=estimated_days)
            )
        db.add_all(doc_requests)

        db.commit()
        print(f"Seeded {len(appointments)} appointments, {len(doc_requests)} document requests.")

        # Print sample for verification (no raw Aadhaar)
        print("\nSample records:")
        for c in db.query(Citizen).limit(3):
            apps = db.query(Application).filter(Application.citizen_id == c.id).all()
            app_strs = [f"{a.application_ref}({a.service_type}:{a.status})" for a in apps]
            print(f"  {c.first_name} {c.last_name} | apps: {', '.join(app_strs)}")

    finally:
        db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Seed citizen database")
    parser.add_argument("--reset", action="store_true", help="Drop and recreate tables")
    args = parser.parse_args()
    seed(reset=args.reset)
