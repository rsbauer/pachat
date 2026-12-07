from __future__ import annotations

from uuid import UUID, uuid4

from database import get_db_connection


def save_interest_response(user_id: UUID, payload: dict) -> dict:
    response_id = uuid4()
    contact_email = payload["contact_email"] if payload["wants_contact"] else None
    with get_db_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO human_support_interest_responses (
                    id, user_id, support_level, preferred_format, price_band,
                    contact_email, contact_consent_at
                )
                VALUES (
                    %s, %s, %s, %s, %s, %s,
                    CASE WHEN %s THEN NOW() ELSE NULL END
                )
                ON CONFLICT (user_id) DO UPDATE SET
                    survey_version = EXCLUDED.survey_version,
                    support_level = EXCLUDED.support_level,
                    preferred_format = EXCLUDED.preferred_format,
                    price_band = EXCLUDED.price_band,
                    contact_email = EXCLUDED.contact_email,
                    contact_consent_at = EXCLUDED.contact_consent_at,
                    updated_at = NOW()
                RETURNING id, user_id, survey_version, support_level, preferred_format,
                    price_band, contact_email, contact_consent_at, created_at, updated_at
                """,
                (
                    response_id,
                    user_id,
                    payload["support_level"],
                    payload["preferred_format"],
                    payload["price_band"],
                    contact_email,
                    payload["wants_contact"],
                ),
            )
            row = cursor.fetchone()
    return _interest_response(row)


def get_interest_response(user_id: UUID) -> dict | None:
    with get_db_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT id, user_id, survey_version, support_level, preferred_format, price_band,
                    contact_email, contact_consent_at, created_at, updated_at
                FROM human_support_interest_responses
                WHERE user_id = %s
                """,
                (user_id,),
            )
            row = cursor.fetchone()
    return _interest_response(row) if row else None


def list_interest_responses() -> list[dict]:
    with get_db_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT responses.id, responses.user_id, users.username, responses.survey_version,
                    responses.support_level, responses.preferred_format, responses.price_band,
                    responses.contact_email, responses.contact_consent_at,
                    responses.created_at, responses.updated_at
                FROM human_support_interest_responses AS responses
                JOIN app_users AS users ON users.id = responses.user_id
                ORDER BY responses.updated_at DESC
                """
            )
            rows = cursor.fetchall()
    return [
        {
            "id": str(row[0]),
            "user_id": str(row[1]),
            "username": row[2],
            "survey_version": row[3],
            "support_level": row[4],
            "preferred_format": row[5],
            "price_band": row[6],
            "contact_email": row[7],
            "contact_consent_at": row[8],
            "created_at": row[9],
            "updated_at": row[10],
        }
        for row in rows
    ]


def delete_interest_response(response_id: UUID) -> bool:
    with get_db_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                "DELETE FROM human_support_interest_responses WHERE id = %s RETURNING id",
                (response_id,),
            )
            return cursor.fetchone() is not None


def create_advocate_application(payload: dict) -> dict:
    application_id = uuid4()
    with get_db_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO advocate_applications (
                    id, name, email, region, timezone, years_experience, credentials,
                    case_types, support_services, formats, availability_days, availability_times,
                    monthly_capacity, consultation_rate_usd, document_review_rate_usd,
                    experience_summary, contact_consent_at
                )
                VALUES (
                    %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, NOW()
                )
                RETURNING id, status, created_at
                """,
                (
                    application_id,
                    payload["name"],
                    payload["email"],
                    payload["region"],
                    payload["timezone"],
                    payload["years_experience"],
                    payload["credentials"],
                    payload["case_types"],
                    payload["support_services"],
                    payload["formats"],
                    payload["availability_days"],
                    payload["availability_times"],
                    payload["monthly_capacity"],
                    payload["consultation_rate_usd"],
                    payload["document_review_rate_usd"],
                    payload["experience_summary"],
                ),
            )
            row = cursor.fetchone()
    return {"id": str(row[0]), "status": row[1], "created_at": row[2]}


def list_advocate_applications() -> list[dict]:
    with get_db_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT id, name, email, region, timezone, years_experience, credentials,
                    case_types, support_services, formats, availability_days, availability_times,
                    monthly_capacity, consultation_rate_usd, document_review_rate_usd,
                    experience_summary, contact_consent_at, status, created_at, updated_at
                FROM advocate_applications
                ORDER BY created_at DESC
                """
            )
            rows = cursor.fetchall()
    return [
        {
            "id": str(row[0]),
            "name": row[1],
            "email": row[2],
            "region": row[3],
            "timezone": row[4],
            "years_experience": row[5],
            "credentials": row[6],
            "case_types": row[7],
            "support_services": row[8],
            "formats": row[9],
            "availability_days": row[10],
            "availability_times": row[11],
            "monthly_capacity": row[12],
            "consultation_rate_usd": row[13],
            "document_review_rate_usd": row[14],
            "experience_summary": row[15],
            "contact_consent_at": row[16],
            "status": row[17],
            "created_at": row[18],
            "updated_at": row[19],
        }
        for row in rows
    ]


def update_advocate_application_status(application_id: UUID, status: str) -> bool:
    with get_db_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                UPDATE advocate_applications
                SET status = %s, updated_at = NOW()
                WHERE id = %s
                RETURNING id
                """,
                (status, application_id),
            )
            return cursor.fetchone() is not None


def delete_advocate_application(application_id: UUID) -> bool:
    with get_db_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                "DELETE FROM advocate_applications WHERE id = %s RETURNING id",
                (application_id,),
            )
            return cursor.fetchone() is not None


def _interest_response(row: tuple) -> dict:
    return {
        "id": str(row[0]),
        "user_id": str(row[1]),
        "survey_version": row[2],
        "support_level": row[3],
        "preferred_format": row[4],
        "price_band": row[5],
        "contact_email": row[6],
        "contact_consent_at": row[7],
        "created_at": row[8],
        "updated_at": row[9],
    }
