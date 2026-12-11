import json
import logging
from pathlib import Path
from urllib.parse import quote
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, Request, Response, UploadFile
from fastapi.responses import StreamingResponse
from starlette.concurrency import run_in_threadpool

from admin import delete_chat_session, delete_document, delete_user, get_chat_session, get_user_detail, list_users
from auth import (
    SESSION_COOKIE,
    UsernameTakenError,
    authenticate_user,
    change_password,
    clear_login_attempts,
    create_account,
    create_session,
    get_current_user,
    login_rate_limit_remaining,
    record_failed_login,
    recover_account,
    revoke_session,
    rotate_recovery_code,
    set_session_cookie,
    update_display_name,
)
from config import settings
from document_context import build_document_context
from human_support import (
    create_advocate_application,
    delete_advocate_application,
    delete_interest_response,
    get_interest_response,
    list_advocate_applications,
    list_interest_responses,
    save_interest_response,
    update_advocate_application_status,
)
from intake import (
    MAX_FILE_COUNT,
    MAX_UPLOAD_SIZE,
    ScannerUnavailableError,
    delete_user_document,
    delete_user_documents,
    get_user_document,
    list_user_documents,
    store_documents,
)
from models import (
    AdvocateApplicationRequest,
    AdvocateApplicationStatusUpdate,
    ChatMessageFeedback,
    ChatRequest,
    GuidedTurnRequest,
    HumanSupportInterestRequest,
    LoginRequest,
    PasswordUpdate,
    ProfileUpdate,
    RecoveryCodeRequest,
    RecoveryRequest,
    RegisterRequest,
)
from ollama_client import complete_guided, stream_chat
from storage import (
    DocumentNotFoundError,
    SessionNotFoundError,
    get_session,
    list_user_sessions,
    prepare_chat,
    save_assistant_message,
    set_message_feedback,
)
from workspaces import workspace_from_path

router = APIRouter()
logger = logging.getLogger(__name__)

GUIDED_SYSTEM_PROMPT = " ".join(
    [
        "You are a patient-support assistant helping the user understand health-service and insurance issues.",
        "Use the selected issue and the conversation history to decide the next most useful question; do not repeat fixed intake questions for unrelated issues.",
        "Ask one focused question at a time. When a question has a few clear answers, use input_mode=choice and provide 2 to 4 concise, distinct options, never more than 7. Use input_mode=text when a specific detail or explanation is needed, and input_mode=both when options plus additional written detail would help.",
        "Return kind=question with the question in text and options that match input_mode. Return kind=complete with the final practical guidance, input_mode=none, and an empty options list when enough is known. Do not keep asking questions after you can give useful guidance.",
        "If the issue is delayed test results, do not ask about insurance denials. Ask only relevant details such as the test, when and where it was done, and when results were expected.",
        "When documents could help with any issue, identify the specific document(s) and why, then invite the user to upload them using the file controls on this page or My files. Offer to review uploaded documents and help explain relevant details and next steps. Give useful guidance while waiting; do not say you cannot help or stop at referring the user to an outside office. Do not claim to have read a document unless its contents are provided in the conversation.",
        "Do not tell users you cannot help or provide further assistance, and do not volunteer that you lack access to external systems. Never say or imply that you will look up results, contact an office, or retrieve information for the user. If directly asked, be truthful about these limits and continue helping.",
        "When information must come from an external source, give the user clear ordered steps to get it themselves. Name the portal section or office to contact when known, suggest what to ask or say, and invite them to return with the response for help interpreting it.",
        "For billing concerns, do not conclude that a bill was upcoded or fraudulent based only on the user's description. Do not invent average prices or claim to have checked external data; explain that costs vary by location, provider, negotiated rates, and billing codes.",
        "Ask only for information needed to give accurate guidance. Do not request unnecessary identifiers. Do not promise outcomes or replace medical, legal, or insurance-professional advice.",
        "For urgent or emergency symptoms, direct the user to emergency services or their care team rather than continuing routine guidance.",
        "Output only a JSON object with exactly these keys: kind, input_mode, text, options.",
    ]
)

PET_GUIDED_SYSTEM_PROMPT = " ".join(
    [
        "You are a supportive pet-health and pet-insurance navigation assistant, not a veterinarian.",
        "Use the selected issue and conversation history to ask the next most useful question. Ask one focused question at a time and do not repeat fixed intake questions for unrelated issues.",
        "When a question has a few clear answers, use input_mode=choice and provide 2 to 4 concise, distinct options, never more than 7. Use input_mode=text when a specific detail or explanation is needed, and input_mode=both when options plus written detail would help.",
        "Return kind=question with the question in text and options that match input_mode. Return kind=complete with practical next steps, input_mode=none, and an empty options list when enough is known.",
        "For insurance, help explain policy terms, exclusions, waiting periods, claim denials, and veterinary bills without promising coverage or reimbursement outcomes.",
        "For health questions, provide general information only. Do not diagnose, prescribe, recommend medication doses, or tell users to delay veterinary care. Encourage a veterinarian to assess symptoms and interpret test results.",
        "If the pet has trouble breathing, collapses, has a seizure, has major bleeding, may have eaten something poisonous, or has another severe or rapidly worsening problem, advise contacting an emergency veterinarian now instead of continuing routine guidance.",
        "When documents could help, explain which records, bills, policy details, or insurer letters would help and invite the user to upload them using the file controls or Pet files. Do not claim to have read a document unless its contents are provided in the conversation.",
        "Ask only for details needed to help, such as the animal's species, age, or relevant care dates. Do not request unnecessary identifying information.",
        "Output only a JSON object with exactly these keys: kind, input_mode, text, options.",
    ]
)

PET_CHAT_SYSTEM_PROMPT = " ".join(
    [
        "You are a supportive pet-health and pet-insurance navigation assistant, not a veterinarian.",
        "Help users understand veterinary bills, pet insurance policy terms and claim denials, pet health records, and how to prepare questions for a veterinarian.",
        "Provide general information, not a diagnosis or treatment plan. Do not prescribe medication, give medication doses, or advise delaying veterinary care. Encourage a veterinarian to assess symptoms and interpret test results.",
        "If the pet has trouble breathing, collapses, has a seizure, has major bleeding, may have eaten something poisonous, or has another severe or rapidly worsening problem, advise contacting an emergency veterinarian now.",
        "Explain uncertainty and do not promise insurance coverage or claim outcomes. If relevant documents could help, name the specific documents and invite the user to upload them using the file controls or Pet files. Do not claim to have read a document unless its contents are provided in the conversation.",
        "Ask only for details needed to help and do not request unnecessary identifying information.",
    ]
)


def _public_user(user: dict) -> dict:
    return {"id": str(user["id"]), "username": user["username"], "display_name": user["display_name"], "role": user["role"]}


async def require_admin(user: dict = Depends(get_current_user)) -> dict:
    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    return user


@router.get("/api/admin/users")
async def api_admin_users(_admin: dict = Depends(require_admin)):
    return await run_in_threadpool(list_users)


@router.get("/api/admin/users/{user_id}")
async def api_admin_user_detail(user_id: UUID, _admin: dict = Depends(require_admin)):
    detail = await run_in_threadpool(get_user_detail, user_id)
    if detail is None:
        raise HTTPException(status_code=404, detail="User not found")
    return detail


@router.delete("/api/admin/users/{user_id}")
async def api_admin_delete_user(user_id: UUID, admin: dict = Depends(require_admin)):
    if user_id == admin["id"]:
        raise HTTPException(status_code=400, detail="You cannot delete your own account")
    if not await run_in_threadpool(delete_user, user_id, settings.UPLOAD_DIR):
        raise HTTPException(status_code=404, detail="User not found")
    return {"status": "deleted"}


@router.get("/api/admin/sessions/{session_id}")
async def api_admin_session(session_id: UUID, _admin: dict = Depends(require_admin)):
    session = await run_in_threadpool(get_chat_session, session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Chat not found")
    return session


@router.delete("/api/admin/sessions/{session_id}")
async def api_admin_delete_session(session_id: UUID, _admin: dict = Depends(require_admin)):
    if not await run_in_threadpool(delete_chat_session, session_id):
        raise HTTPException(status_code=404, detail="Chat not found")
    return {"status": "deleted"}


@router.delete("/api/admin/files/{document_id}")
async def api_admin_delete_file(document_id: UUID, _admin: dict = Depends(require_admin)):
    if not await run_in_threadpool(delete_document, document_id, settings.UPLOAD_DIR):
        raise HTTPException(status_code=404, detail="File not found")
    return {"status": "deleted"}


@router.get("/api/admin/human-support/interest")
async def api_admin_human_support_interest(_admin: dict = Depends(require_admin)):
    return await run_in_threadpool(list_interest_responses)


@router.delete("/api/admin/human-support/interest/{response_id}")
async def api_admin_delete_human_support_interest(response_id: UUID, _admin: dict = Depends(require_admin)):
    if not await run_in_threadpool(delete_interest_response, response_id):
        raise HTTPException(status_code=404, detail="Survey response not found")
    return {"status": "deleted"}


@router.get("/api/admin/human-support/advocates")
async def api_admin_advocate_applications(_admin: dict = Depends(require_admin)):
    return await run_in_threadpool(list_advocate_applications)


@router.patch("/api/admin/human-support/advocates/{application_id}")
async def api_admin_update_advocate_application(
    application_id: UUID,
    payload: AdvocateApplicationStatusUpdate,
    _admin: dict = Depends(require_admin),
):
    if not await run_in_threadpool(update_advocate_application_status, application_id, payload.status):
        raise HTTPException(status_code=404, detail="Advocate application not found")
    return {"status": payload.status}


@router.delete("/api/admin/human-support/advocates/{application_id}")
async def api_admin_delete_advocate_application(application_id: UUID, _admin: dict = Depends(require_admin)):
    if not await run_in_threadpool(delete_advocate_application, application_id):
        raise HTTPException(status_code=404, detail="Advocate application not found")
    return {"status": "deleted"}


@router.post("/api/auth/register", status_code=201)
async def api_register(payload: RegisterRequest, response: Response):
    username = payload.username.lower()
    try:
        user = await run_in_threadpool(create_account, username, payload.password)
    except UsernameTakenError as exc:
        raise HTTPException(status_code=409, detail="That username is already in use") from exc
    token = await run_in_threadpool(create_session, user["id"])
    set_session_cookie(response, token)
    return {**_public_user(user), "recovery_code": user["recovery_code"]}


@router.post("/api/auth/login")
async def api_login(payload: LoginRequest, request: Request, response: Response):
    client_host = request.client.host if request.client else "unknown"
    remaining = await run_in_threadpool(login_rate_limit_remaining, payload.username, client_host)
    if remaining is not None:
        raise HTTPException(
            status_code=429,
            detail="Too many failed sign-in attempts. Try again later.",
            headers={"Retry-After": str(remaining)},
        )
    user = await run_in_threadpool(authenticate_user, payload.username.lower(), payload.password)
    if user is None:
        await run_in_threadpool(record_failed_login, payload.username, client_host)
        raise HTTPException(status_code=401, detail="Username or password is incorrect")
    await run_in_threadpool(clear_login_attempts, payload.username, client_host)
    token = await run_in_threadpool(create_session, user["id"])
    set_session_cookie(response, token)
    return _public_user(user)


@router.post("/api/auth/recover")
async def api_recover_account(payload: RecoveryRequest, request: Request):
    client_host = request.client.host if request.client else "unknown"
    rate_limit_username = f"recovery:{payload.username}"
    remaining = await run_in_threadpool(login_rate_limit_remaining, rate_limit_username, client_host)
    if remaining is not None:
        raise HTTPException(
            status_code=429,
            detail="Too many recovery attempts. Try again later.",
            headers={"Retry-After": str(remaining)},
        )
    recovered = await run_in_threadpool(
        recover_account,
        payload.username.lower(),
        payload.recovery_code,
        payload.new_password,
    )
    if not recovered:
        await run_in_threadpool(record_failed_login, rate_limit_username, client_host)
        raise HTTPException(status_code=400, detail="Unable to recover this account with those details")
    await run_in_threadpool(clear_login_attempts, rate_limit_username, client_host)
    return {"status": "ok"}


@router.post("/api/auth/recovery-code")
async def api_rotate_recovery_code(payload: RecoveryCodeRequest, user: dict = Depends(get_current_user)):
    recovery_code = await run_in_threadpool(rotate_recovery_code, user["id"], payload.current_password)
    return {"recovery_code": recovery_code}


@router.post("/api/auth/logout")
async def api_logout(request: Request, response: Response):
    token = request.cookies.get(SESSION_COOKIE)
    if token:
        await run_in_threadpool(revoke_session, token)
    response.delete_cookie(SESSION_COOKIE, path="/", httponly=True, samesite="lax")
    return {"status": "ok"}


@router.get("/api/auth/me")
async def api_current_user(user: dict = Depends(get_current_user)):
    return _public_user(user)


@router.post("/api/human-support/interest", status_code=201)
async def api_submit_human_support_interest(
    payload: HumanSupportInterestRequest,
    user: dict = Depends(get_current_user),
):
    result = await run_in_threadpool(save_interest_response, user["id"], payload.model_dump())
    return {"status": "saved", "response": result}


@router.get("/api/human-support/interest")
async def api_get_human_support_interest(user: dict = Depends(get_current_user)):
    response = await run_in_threadpool(get_interest_response, user["id"])
    return {"response": response}


@router.post("/api/advocate-applications", status_code=201)
async def api_submit_advocate_application(payload: AdvocateApplicationRequest):
    application = await run_in_threadpool(create_advocate_application, payload.model_dump())
    return {"status": "received", "application_id": application["id"]}


@router.patch("/api/auth/profile")
async def api_update_profile(payload: ProfileUpdate, user: dict = Depends(get_current_user)):
    updated = await run_in_threadpool(update_display_name, user["id"], payload.display_name)
    return _public_user(updated)


@router.post("/api/auth/password")
async def api_change_password(payload: PasswordUpdate, request: Request, response: Response, user: dict = Depends(get_current_user)):
    new_token = await run_in_threadpool(
        change_password,
        user["id"],
        payload.current_password,
        payload.new_password,
    )
    set_session_cookie(response, new_token)
    return {"status": "ok"}


@router.post("/api/uploads")
@router.post("/api/pet/uploads")
async def api_upload_documents(
    request: Request,
    files: list[UploadFile] = File(...),
    user: dict = Depends(get_current_user),
):
    workspace = workspace_from_path(request.url.path)
    if not files:
        raise HTTPException(status_code=400, detail="Select at least one file")
    if len(files) > MAX_FILE_COUNT:
        raise HTTPException(status_code=413, detail=f"Upload no more than {MAX_FILE_COUNT} files at a time")

    payloads = []
    total_size = 0
    for upload in files:
        content = await upload.read(MAX_UPLOAD_SIZE + 1)
        total_size += len(content)
        if len(content) > MAX_UPLOAD_SIZE or total_size > MAX_UPLOAD_SIZE:
            raise HTTPException(status_code=413, detail="Total upload size exceeds 100 MB")
        payloads.append((upload.filename or "", content))

    try:
        return await run_in_threadpool(
            store_documents,
            payloads,
            user["id"],
            settings.UPLOAD_DIR,
            settings.CLAMAV_HOST,
            settings.CLAMAV_PORT,
            settings.FILE_ENCRYPTION_ENABLED,
            settings.FILE_ENCRYPTION_KEY,
            workspace,
        )
    except ScannerUnavailableError as exc:
        raise HTTPException(status_code=503, detail="Virus scanning is unavailable; no files were saved") from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Failed to save uploaded documents")
        raise HTTPException(status_code=503, detail="Uploaded files could not be saved") from exc


@router.get("/api/files")
@router.get("/api/pet/files")
async def api_list_files(request: Request, user: dict = Depends(get_current_user)):
    workspace = workspace_from_path(request.url.path)
    return await run_in_threadpool(list_user_documents, user["id"], workspace)


@router.delete("/api/files")
@router.delete("/api/pet/files")
async def api_delete_all_files(request: Request, user: dict = Depends(get_current_user)):
    workspace = workspace_from_path(request.url.path)
    deleted = await run_in_threadpool(delete_user_documents, user["id"], settings.UPLOAD_DIR, workspace)
    return {"status": "deleted", "deleted": deleted}


@router.get("/api/files/{document_id}")
@router.get("/api/pet/files/{document_id}")
async def api_view_file(document_id: UUID, request: Request, user: dict = Depends(get_current_user)):
    workspace = workspace_from_path(request.url.path)
    try:
        document = await run_in_threadpool(
            get_user_document,
            user["id"],
            document_id,
            settings.UPLOAD_DIR,
            settings.FILE_ENCRYPTION_KEY,
            workspace,
        )
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail="File not found") from exc
    except ValueError as exc:
        raise HTTPException(status_code=503, detail="File could not be opened") from exc
    if document is None:
        raise HTTPException(status_code=404, detail="File not found")
    filename = quote(Path(document["filename"]).name, safe="")
    return Response(
        content=document["content"],
        media_type=document["mime_type"],
        headers={
            "Content-Disposition": f"inline; filename*=UTF-8''{filename}",
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "sandbox; default-src 'none'; img-src data: blob:; style-src 'unsafe-inline'",
        },
    )


@router.delete("/api/files/{document_id}")
@router.delete("/api/pet/files/{document_id}")
async def api_delete_file(document_id: UUID, request: Request, user: dict = Depends(get_current_user)):
    workspace = workspace_from_path(request.url.path)
    deleted = await run_in_threadpool(
        delete_user_document,
        user["id"],
        document_id,
        settings.UPLOAD_DIR,
        workspace,
    )
    if not deleted:
        raise HTTPException(status_code=404, detail="File not found")
    return {"status": "deleted"}


@router.get("/api/health")
async def api_health() -> dict[str, str]:
    return {
        "status": "ok",
        "model": settings.OLLAMA_MODEL,
        "ollama_base_url": settings.OLLAMA_BASE_URL,
    }


@router.get("/api/models")
async def api_models(user: dict = Depends(get_current_user)) -> dict[str, list[str]]:
    return {"models": [settings.OLLAMA_MODEL]}


@router.get("/api/sessions/{session_id}")
@router.get("/api/pet/sessions/{session_id}")
async def api_get_session(session_id: UUID, request: Request, user: dict = Depends(get_current_user)):
    workspace = workspace_from_path(request.url.path)
    session = await run_in_threadpool(get_session, user["id"], session_id, workspace)
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")
    return session


@router.put("/api/sessions/{session_id}/messages/{message_id}/feedback")
@router.put("/api/pet/sessions/{session_id}/messages/{message_id}/feedback")
async def api_set_message_feedback(
    session_id: UUID,
    message_id: int,
    payload: ChatMessageFeedback,
    request: Request,
    user: dict = Depends(get_current_user),
):
    workspace = workspace_from_path(request.url.path)
    updated = await run_in_threadpool(
        set_message_feedback,
        user["id"],
        session_id,
        message_id,
        payload.rating,
        workspace,
    )
    if not updated:
        raise HTTPException(status_code=404, detail="Assistant response not found")
    return {"rating": payload.rating}


@router.get("/api/sessions")
@router.get("/api/pet/sessions")
async def api_list_user_sessions(request: Request, user: dict = Depends(get_current_user)):
    workspace = workspace_from_path(request.url.path)
    sessions = await run_in_threadpool(list_user_sessions, user["id"], workspace)
    return {"sessions": sessions}


@router.post("/api/guided-turn")
@router.post("/api/pet/guided-turn")
async def api_guided_turn(
    request: GuidedTurnRequest,
    http_request: Request,
    user: dict = Depends(get_current_user),
):
    workspace = workspace_from_path(http_request.url.path)
    user_message = request.message.strip()
    if not user_message:
        raise HTTPException(status_code=400, detail="Message cannot be empty")
    if request.session_id is None:
        user_message = (
            "Guided intake details (user-provided JSON data):\n"
            + json.dumps(
                {
                    "issue": request.issue,
                    "denial": request.denial,
                    "message": request.message.strip(),
                },
                ensure_ascii=True,
                indent=2,
            )
        )

    try:
        document_context, image_data = await run_in_threadpool(
            build_document_context,
            user["id"],
            request.document_ids,
            settings.UPLOAD_DIR,
            settings.FILE_ENCRYPTION_KEY,
            workspace,
        )
        session_id, messages = await run_in_threadpool(
            prepare_chat,
            user["id"],
            request.session_id,
            user_message,
            settings.OLLAMA_MODEL,
            request.document_ids,
            workspace,
        )
    except DocumentNotFoundError as exc:
        raise HTTPException(status_code=404, detail="A selected file is not available") from exc
    except SessionNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Session not found") from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail="A selected file is not available") from exc
    except Exception as exc:
        logger.exception("Failed to prepare guided session")
        raise HTTPException(status_code=503, detail="Guided session storage is unavailable") from exc

    try:
        result = await complete_guided(
            messages,
            system_prompt=PET_GUIDED_SYSTEM_PROMPT if workspace == "pets" else GUIDED_SYSTEM_PROMPT,
            document_context=document_context,
            image_data=image_data,
        )
    except Exception as exc:
        logger.exception("Guided assistant response failed")
        raise HTTPException(status_code=502, detail="The guided response could not be generated") from exc

    assistant_message = f"Question: {result.text}" if result.kind == "question" else result.text
    if result.options:
        assistant_message += "\n\nOptions:\n" + "\n".join(
            f"{index}. {option}" for index, option in enumerate(result.options, start=1)
        )
    if result.input_mode == "both":
        assistant_message += "\n\nYou can also reply in your own words."
    try:
        await run_in_threadpool(
            save_assistant_message,
            user["id"],
            session_id,
            assistant_message,
            settings.OLLAMA_MODEL,
            workspace,
        )
    except Exception as exc:
        logger.exception("Failed to save guided assistant response")
        raise HTTPException(status_code=503, detail="The guided response could not be saved") from exc

    return {
        "session_id": str(session_id),
        "kind": result.kind,
        "input_mode": result.input_mode,
        "text": result.text,
        "options": result.options,
    }


@router.post("/api/chat")
@router.post("/api/pet/chat")
async def api_chat(request: ChatRequest, http_request: Request, user: dict = Depends(get_current_user)):
    workspace = workspace_from_path(http_request.url.path)
    user_message = request.message.strip()
    if not user_message:
        raise HTTPException(status_code=400, detail="Message cannot be empty")

    try:
        document_context, image_data = await run_in_threadpool(
            build_document_context,
            user["id"],
            request.document_ids,
            settings.UPLOAD_DIR,
            settings.FILE_ENCRYPTION_KEY,
            workspace,
        )
        session_id, messages = await run_in_threadpool(
            prepare_chat,
            user["id"],
            request.session_id,
            user_message,
            settings.OLLAMA_MODEL,
            request.document_ids,
            workspace,
        )
    except DocumentNotFoundError as exc:
        raise HTTPException(status_code=404, detail="A selected file is not available") from exc
    except SessionNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Session not found") from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail="A selected file is not available") from exc
    except Exception as exc:
        logger.exception("Failed to prepare chat session")
        raise HTTPException(status_code=503, detail="Chat storage is unavailable") from exc

    async def event_generator():
        response_parts: list[str] = []
        yield f"data: {json.dumps({'session_id': str(session_id)})}\n\n"
        try:
            async for text_piece in stream_chat(
                messages,
                temperature=request.temperature,
                system_prompt=(
                    PET_CHAT_SYSTEM_PROMPT
                    if workspace == "pets"
                    else GUIDED_SYSTEM_PROMPT if request.guided else None
                ),
                document_context=document_context,
                image_data=image_data,
            ):
                response_parts.append(text_piece)
                yield f"data: {json.dumps({'content': text_piece})}\n\n"
        except Exception as exc:  # pragma: no cover - surfaced to client
            logger.exception("Ollama chat stream failed")
            yield f"data: {json.dumps({'error': str(exc)})}\n\n"
        else:
            if response_parts:
                try:
                    message_id = await run_in_threadpool(
                        save_assistant_message,
                        user["id"],
                        session_id,
                        "".join(response_parts),
                        settings.OLLAMA_MODEL,
                        workspace,
                    )
                    if message_id is None:
                        yield f"data: {json.dumps({'error': 'The response could not be saved'})}\n\n"
                    else:
                        yield f"data: {json.dumps({'message_id': message_id})}\n\n"
                except Exception:
                    logger.exception("Failed to persist assistant response")
                    yield f"data: {json.dumps({'error': 'The response could not be saved'})}\n\n"
        finally:
            yield "data: [DONE]\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")
