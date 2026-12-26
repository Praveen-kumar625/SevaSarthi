"""
Government services API endpoints.

Provides application status lookup, appointment booking,
document requests, and service catalog.

Primary language: English (Indian English). Hindi (hi) is the
secondary Indian language. Fees are denominated in INR (₹).
"""

# Author: Praveen Kumar Jayswal

import hmac
import os
import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from agent.logging_config import get_logger
from api.models import Application, Appointment, Citizen, DocumentRequest, Office, get_db

logger = get_logger(__name__)

router = APIRouter(tags=["services"])


def require_citizen_access(x_sevasarthi_trusted: str = Header(default="")):
    """Authorisation for endpoints that read/write one citizen's data.

    Same trusted-secret pattern as DELETE /citizens/{id} and the chat
    endpoint: only a server-side caller (the agent backend, or the
    voice provider) holding TRUSTED_CLIENT_SECRET may use a bare
    citizen_id. A public browser must never guess sequential ids.

    Fail closed: if the secret is set, the X-SevaSarthi-Trusted header
    must match it. If it is unset, access is allowed only in explicit
    local demo mode (SEVASARTHI_DEMO_MODE=true, fictional seed data);
    otherwise 403. Data erasure stays stricter: demo mode never
    authorises DELETE /citizens/{id}.
    """
    secret = os.getenv("TRUSTED_CLIENT_SECRET", "")
    if secret:
        if hmac.compare_digest(x_sevasarthi_trusted, secret):
            return
        raise HTTPException(status_code=403, detail="Forbidden")
    if os.getenv("SEVASARTHI_DEMO_MODE", "").lower() == "true":
        return
    raise HTTPException(status_code=403, detail="Forbidden")


# --- Response models ---

class ApplicationStatusResponse(BaseModel):
    application_ref: str
    service_type: str
    status: str
    citizen_id: int | None = None
    first_name: str
    last_name_initial: str
    estimated_completion: str | None = None
    notes: str | None = None
    submitted_date: str | None = None
    last_updated: str | None = None
    office: str | None = None


class AppointmentRequest(BaseModel):
    citizen_id: int
    service_type: str
    preferred_date: str  # YYYY-MM-DD


class AppointmentResponse(BaseModel):
    id: int
    service_type: str
    appointment_date: str
    appointment_time: str
    office: str
    status: str


class DocumentRequestCreate(BaseModel):
    citizen_id: int
    document_type: str


class DocumentRequestResponse(BaseModel):
    request_ref: str
    document_type: str
    status: str
    estimated_days: int


class ServiceInfo(BaseModel):
    id: str
    name_hi: str
    name_en: str
    description_hi: str
    description_en: str
    requires_auth: bool
    fee_inr: int | None = None


# --- Available services catalog ---

SERVICES_CATALOG = [
    ServiceInfo(
        id="passport", name_hi="पासपोर्ट सेवाएं", name_en="Passport Services",
        description_hi="नया पासपोर्ट, नवीनीकरण, खोए हुए पासपोर्ट की सेवाएं",
        description_en="New passport, renewal, lost passport services",
        requires_auth=True,
        fee_inr=1500,
    ),
    ServiceInfo(
        id="id_card", name_hi="आधार कार्ड सेवाएं", name_en="ID Card Services",
        description_hi="नया आधार कार्ड, नवीनीकरण, खोए हुए कार्ड की सेवाएं",
        description_en="New Aadhaar card, renewal, lost card services",
        requires_auth=True,
        fee_inr=100,
    ),
    ServiceInfo(
        id="driver_license", name_hi="ड्राइविंग लाइसेंस सेवाएं", name_en="Driver's License Services",
        description_hi="नया लाइसेंस, नवीनीकरण, श्रेणी उन्नयन सेवाएं",
        description_en="New license, renewal, class upgrade services",
        requires_auth=True,
        fee_inr=500,
    ),
    ServiceInfo(
        id="civil_registry", name_hi="नागरिक पंजीकरण सेवाएं", name_en="Civil Registry Services",
        description_hi="जन्म प्रमाण पत्र, निवास, विवाह सेवाएं",
        description_en="Birth certificate, residence, marriage services",
        requires_auth=True,
        fee_inr=200,
    ),
    ServiceInfo(
        id="general_inquiry", name_hi="सामान्य जानकारी", name_en="General Information",
        description_hi="काम के घंटे, शुल्क, आवश्यक दस्तावेजों के बारे में जानकारी",
        description_en="Working hours, fees, required documents information",
        requires_auth=False,
        fee_inr=None,
    ),
]

class SlotResponse(BaseModel):
    office: str
    date: str
    time: str


# Author: Praveen Kumar Jayswal — slot generation for Indian service offices
def _generate_slots_for_office(
    office: Office, service_type: str, booked: set[tuple[str, str, str]], days_ahead: int = 7,
) -> list[SlotResponse]:
    """Generate available slots for an office, excluding booked ones.

    Generates 1-hour slots within office working hours for the next N business days.
    Skips weekends and already-booked (office, date, time) combinations.
    """
    from datetime import date, timedelta

    if service_type not in office.services.split(","):
        return []

    open_h, open_m = map(int, office.open_time.split(":"))
    close_h, close_m = map(int, office.close_time.split(":"))
    duration = office.slot_duration_min

    slots = []
    current = date.today() + timedelta(days=1)
    days_counted = 0

    while days_counted < days_ahead:
        if current.weekday() < 5:  # Skip weekends
            days_counted += 1
            hour, minute = open_h, open_m
            while hour < close_h or (hour == close_h and minute < close_m):
                time_str = f"{hour:02d}:{minute:02d}"
                date_str = str(current)

                if (office.name, date_str, time_str) not in booked:
                    slots.append(SlotResponse(office=office.name, date=date_str, time=time_str))

                minute += duration
                if minute >= 60:
                    hour += minute // 60
                    minute = minute % 60

        current += timedelta(days=1)

    return slots


@router.get("/appointments/slots/{service_type}", response_model=list[SlotResponse])
def get_available_slots(service_type: str, db: Session = Depends(get_db)):
    """Return available appointment slots for a service type.

    Queries offices from DB, generates slots from working hours,
    filters out booked ones. Returns first 3 for voice-friendly output.
    """
    offices = db.query(Office).all()

    confirmed = db.query(Appointment).filter(Appointment.status == "confirmed").all()
    booked = {(a.office, a.appointment_date, a.appointment_time) for a in confirmed}

    all_slots = []
    for office in offices:
        all_slots.extend(_generate_slots_for_office(office, service_type, booked))

    all_slots.sort(key=lambda s: (s.date, s.time))
    return all_slots[:3]


ESTIMATED_COMPLETION = {
    "pending": "15-20 business days",
    "in_review": "5-10 business days",
    "approved": "Completed",
    "rejected": "Rejected",
    "additional_docs_needed": "Awaiting additional documents",
}


# --- Endpoints ---

@router.get("/applications/{ref_number}", response_model=ApplicationStatusResponse, dependencies=[Depends(require_citizen_access)])
def get_application_status(ref_number: str, db: Session = Depends(get_db)):
    """Look up application status by reference number."""
    application = db.query(Application).filter(
        Application.application_ref == ref_number.strip().upper()
    ).first()

    if not application:
        raise HTTPException(status_code=404, detail="Application not found")

    citizen = db.query(Citizen).filter(Citizen.id == application.citizen_id).first()

    logger.info(f"Application lookup | ref={ref_number}")

    return ApplicationStatusResponse(
        application_ref=application.application_ref,
        service_type=application.service_type,
        status=application.status,
        citizen_id=application.citizen_id,
        first_name=citizen.first_name if citizen else "Unknown",
        last_name_initial=(citizen.last_name[0] + "***") if citizen else "?***",
        estimated_completion=ESTIMATED_COMPLETION.get(application.status),
        notes=application.notes,
        submitted_date=application.submitted_date,
        last_updated=application.last_updated,
        office=application.office,
    )


@router.get("/applications", response_model=list[ApplicationStatusResponse], dependencies=[Depends(require_citizen_access)])
def list_citizen_applications(citizen_id: int, db: Session = Depends(get_db)):
    """List all applications for a citizen."""
    citizen = db.query(Citizen).filter(Citizen.id == citizen_id).first()
    if not citizen:
        raise HTTPException(status_code=404, detail="Citizen not found")

    applications = db.query(Application).filter(
        Application.citizen_id == citizen_id
    ).order_by(Application.id.desc()).all()

    logger.info(f"Applications list | citizen_id={citizen_id} | count={len(applications)}")

    return [
        ApplicationStatusResponse(
            application_ref=app.application_ref,
            service_type=app.service_type,
            status=app.status,
            first_name=citizen.first_name,
            last_name_initial=citizen.last_name[0] + "***",
            estimated_completion=ESTIMATED_COMPLETION.get(app.status),
            notes=app.notes,
            submitted_date=app.submitted_date,
            last_updated=app.last_updated,
            office=app.office,
        )
        for app in applications
    ]


# Author: Praveen Kumar Jayswal — appointment booking via Indian service offices
@router.post("/appointments", response_model=AppointmentResponse, dependencies=[Depends(require_citizen_access)])
def book_appointment(request: AppointmentRequest, db: Session = Depends(get_db)):
    """Book a new appointment with edge case handling."""
    citizen = db.query(Citizen).filter(Citizen.id == request.citizen_id).first()
    if not citizen:
        raise HTTPException(status_code=404, detail="Citizen not found")

    # Edge case: past date
    if request.preferred_date:
        from datetime import date as date_type
        try:
            preferred = date_type.fromisoformat(request.preferred_date)
            if preferred < date_type.today():
                raise HTTPException(
                    status_code=400,
                    detail="Cannot book an appointment in the past. Please choose a future date."
                )
        except ValueError:
            pass  # Invalid date format — let it fall through to slot matching

    # Edge case: duplicate appointment (same citizen, same service, same date)
    if request.preferred_date:
        existing = db.query(Appointment).filter(
            Appointment.citizen_id == request.citizen_id,
            Appointment.service_type == request.service_type,
            Appointment.appointment_date == request.preferred_date,
            Appointment.status == "confirmed",
        ).first()
        if existing:
            raise HTTPException(
                status_code=409,
                detail=f"You already have a {request.service_type} appointment on {request.preferred_date} at {existing.appointment_time}."
            )

    # Find first available slot from DB offices
    confirmed = db.query(Appointment).filter(Appointment.status == "confirmed").all()
    booked = {(a.office, a.appointment_date, a.appointment_time) for a in confirmed}

    offices = db.query(Office).all()
    all_slots = []
    for ofc in offices:
        all_slots.extend(_generate_slots_for_office(ofc, request.service_type, booked))
    all_slots.sort(key=lambda s: (s.date, s.time))

    # Filter by preferred date if specified
    if request.preferred_date:
        all_slots = [s for s in all_slots if s.date == request.preferred_date]

    if not all_slots:
        raise HTTPException(status_code=409, detail="No available appointment slots for the requested date. Please try a different date.")

    chosen = all_slots[0]
    office = chosen.office
    date = chosen.date
    time = chosen.time

    appointment = Appointment(
        citizen_id=request.citizen_id,
        service_type=request.service_type,
        appointment_date=date,
        appointment_time=time,
        office=office,
        status="confirmed",
    )
    db.add(appointment)
    db.commit()
    db.refresh(appointment)

    logger.info(f"Appointment booked | citizen={request.citizen_id} | {date} {time} @ {office}")

    return AppointmentResponse(
        id=appointment.id,
        service_type=appointment.service_type,
        appointment_date=appointment.appointment_date,
        appointment_time=appointment.appointment_time,
        office=appointment.office,
        status=appointment.status,
    )


@router.get("/appointments/{citizen_id}", response_model=list[AppointmentResponse], dependencies=[Depends(require_citizen_access)])
def get_appointments(citizen_id: int, db: Session = Depends(get_db)):
    """Get all appointments for a citizen."""
    appointments = db.query(Appointment).filter(Appointment.citizen_id == citizen_id).all()

    return [
        AppointmentResponse(
            id=a.id, service_type=a.service_type,
            appointment_date=a.appointment_date, appointment_time=a.appointment_time,
            office=a.office, status=a.status,
        )
        for a in appointments
    ]


@router.delete("/appointments/{appointment_id}", dependencies=[Depends(require_citizen_access)])
def cancel_appointment(appointment_id: int, db: Session = Depends(get_db)):
    """Cancel a confirmed appointment."""
    appointment = db.query(Appointment).filter(Appointment.id == appointment_id).first()

    if not appointment:
        raise HTTPException(status_code=404, detail="Appointment not found")

    if appointment.status != "confirmed":
        raise HTTPException(status_code=409, detail=f"Cannot cancel appointment with status '{appointment.status}'")

    appointment.status = "cancelled"
    db.commit()

    logger.info(f"Appointment cancelled | id={appointment_id}")

    return {"message": "Appointment cancelled successfully", "appointment_id": appointment_id}


@router.get("/documents/{citizen_id}", response_model=list[DocumentRequestResponse], dependencies=[Depends(require_citizen_access)])
def get_document_requests(citizen_id: int, db: Session = Depends(get_db)):
    """Get all document requests for a citizen."""
    docs = db.query(DocumentRequest).filter(DocumentRequest.citizen_id == citizen_id).all()

    return [
        DocumentRequestResponse(
            request_ref=d.request_ref,
            document_type=d.document_type,
            status=d.status,
            estimated_days=d.estimated_days,
        )
        for d in docs
    ]


@router.post("/documents/request", response_model=DocumentRequestResponse, dependencies=[Depends(require_citizen_access)])
def request_document(request: DocumentRequestCreate, db: Session = Depends(get_db)):
    """Request preparation of an official document."""
    citizen = db.query(Citizen).filter(Citizen.id == request.citizen_id).first()
    if not citizen:
        raise HTTPException(status_code=404, detail="Citizen not found")

    estimated = {"birth_certificate": 3, "residence_cert": 5, "marriage_cert": 5,
                 "criminal_record": 7, "general": 5}

    doc_ref = f"DOC-2026-{uuid.uuid4().hex[:4].upper()}"

    doc_request = DocumentRequest(
        citizen_id=request.citizen_id,
        document_type=request.document_type,
        request_ref=doc_ref,
        status="processing",
        estimated_days=estimated.get(request.document_type, 5),
    )
    db.add(doc_request)
    db.commit()
    db.refresh(doc_request)

    logger.info(f"Document requested | citizen={request.citizen_id} | type={request.document_type} | ref={doc_ref}")

    return DocumentRequestResponse(
        request_ref=doc_request.request_ref,
        document_type=doc_request.document_type,
        status=doc_request.status,
        estimated_days=doc_request.estimated_days,
    )


@router.delete("/citizens/{citizen_id}")
def delete_citizen_data(
    citizen_id: int,
    db: Session = Depends(get_db),
    x_sevasarthi_trusted: str = Header(default=""),
):
    # Data erasure is destructive and irreversible. Fail closed:
    # only a server-side trusted secret may call it, never a public
    # browser guessing a sequential citizen_id.
    secret = os.getenv("TRUSTED_CLIENT_SECRET", "")
    if not secret or not hmac.compare_digest(x_sevasarthi_trusted, secret):
        raise HTTPException(status_code=403, detail="Forbidden")
    """Citizen data erasure, designed with the DPDP Act 2023 in mind.

    Deletes all data associated with a citizen: personal record,
    applications, appointments, document requests, and conversation logs.
    Auth audit logs are retained (they contain only hashed identifiers).
    """
    from api.models import ConversationLog

    citizen = db.query(Citizen).filter(Citizen.id == citizen_id).first()
    if not citizen:
        raise HTTPException(status_code=404, detail="Citizen not found")

    # Delete all related records
    deleted = {
        "document_requests": db.query(DocumentRequest).filter(DocumentRequest.citizen_id == citizen_id).delete(),
        "appointments": db.query(Appointment).filter(Appointment.citizen_id == citizen_id).delete(),
        "applications": db.query(Application).filter(Application.citizen_id == citizen_id).delete(),
        "conversation_logs": db.query(ConversationLog).filter(ConversationLog.citizen_id == citizen_id).delete(),
    }
    db.delete(citizen)
    db.commit()

    logger.info(f"Data erasure | citizen_id={citizen_id} | deleted={deleted}")

    return {
        "message": "All citizen data has been permanently deleted",
        "citizen_id": citizen_id,
        "deleted_records": deleted,
    }


# Author: Praveen Kumar Jayswal — service catalog endpoint (Indian English + Hindi, INR fees)
@router.get("/services", response_model=list[ServiceInfo])
def list_services():
    """Return catalog of available government services."""
    return SERVICES_CATALOG
