import httpx
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from app.core.config import settings
from app.core.deps import get_current_user
from app.models.user import User

router = APIRouter(prefix="/assistant", tags=["Assistant"])


class ChatTurn(BaseModel):
    role: str = Field(pattern="^(user|assistant)$")
    content: str = Field(min_length=1, max_length=2000)


class AssistantChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    history: list[ChatTurn] = Field(default_factory=list)
    current_tab: str | None = None


_ROLE_SUGGESTIONS: dict[str, list[str]] = {
    "institution_admin": [
        "How do I delegate course allocation to HODs?",
        "How do staff (HOD, Lecturer, Exam Officer) sign in?",
        "How do I edit or fix a course code?",
        "How does the result approval workflow work?",
    ],
    "hod": [
        "How do I allocate a course to a lecturer?",
        "How do I create a lecturer account?",
        "How do I review submitted results?",
    ],
    "registrar": [
        "How do I approve and publish results?",
        "How do I issue an official transcript?",
        "How do I create an HOD account?",
    ],
    "exam_officer": [
        "How do I review submitted results?",
        "How do I check missing score anomalies?",
    ],
    "lecturer": [
        "How do I enter or bulk-upload student scores?",
        "How do I submit results for review?",
    ],
    "student": [
        "How do I share my transcript with an employer?",
        "How do I link a parent or guardian?",
    ],
    "parent": [
        "How do I link my ward's account?",
        "Why can't I download a ward's report?",
    ],
    "employer": [
        "How do I request verification of a candidate's credential?",
        "How does public QR/PDF verification work?",
    ],
}


def _builtin_assistant_reply(message: str, role: str, current_tab: str | None) -> str:
    """Deterministic, zero-PII role-aware EDUVAULT workflow assistant."""
    q = message.lower()

    if any(k in q for k in ("delegate", "delegation", "permission", "allocate", "allocation", "hod")):
        return (
            "To configure delegation:\n"
            "1. Open **Settings & Security** → **Delegation & Role Permissions** (available to Institution Admins).\n"
            "2. Choose which roles can allocate courses/subjects to lecturers (`Institution Admin`, `HOD`, `Exam Officer / Deputy Principal`, `Registrar`).\n"
            "3. Toggle whether Registrars, HODs, or Exam Officers can create staff accounts and review results, then click **Save Delegation Policy**."
        )

    if any(k in q for k in ("sign in", "login", "staff", "password", "create lecturer", "create hod", "add staff")):
        return (
            "Staff members (**HOD**, **Lecturer / Teacher**, **Exam Officer**, **Registrar**) cannot self-register on `/register`:\n"
            "1. An authorized admin/delegated role opens **Staff & Roles** and adds the staff member's name, email, and role.\n"
            "2. EDUVAULT generates a **temporary password** shown in the notification banner.\n"
            "3. The staff member signs in at `/login` using their email and temporary password, and can update it in **Settings & Security**."
        )

    if any(k in q for k in ("course code", "edit course", "amend", "delete course", "courses")):
        return (
            "To edit or delete a course:\n"
            "1. Go to **Academic Structure** → **Courses**.\n"
            "2. Click the **Edit (pencil)** icon on the course row to update the `Code` (e.g. `CSC 101`), `Title`, `Department`, `Units`, or `Level`, then click the green **Check** icon to save.\n"
            "3. Click the **Trash** icon to delete an unneeded course."
        )

    if any(k in q for k in ("result", "score", "approve", "publish", "submit", "anomal")):
        return (
            "EDUVAULT uses a multi-stage result workflow:\n"
            "1. **Lecturer / Teacher** enters CA & Exam scores (or uploads CSV/XLSX) and clicks **Submit** (`draft` → `submitted`).\n"
            "2. **HOD / Exam Officer** reviews submitted scores and checks anomalies (`submitted` → `exam_officer_approved`).\n"
            "3. **Registrar / Institution Admin** gives final approval (`registrar_approved`) and clicks **Publish** so students can view results and request transcripts."
        )

    if any(k in q for k in ("transcript", "pdf", "verify", "qr", "share", "credential")):
        return (
            "Official transcripts are cryptographically signed with **Ed25519** and **SHA-256** hashes:\n"
            "- **Students** can create time-limited/view-limited **Share Links** from their portal.\n"
            "- **Institutions** can issue transcripts directly from the **Transcripts** tab.\n"
            "- **Anyone / Employers** can verify a transcript code, QR code, or uploaded PDF at `/verify`."
        )

    if any(k in q for k in ("guardian", "parent", "ward", "link")):
        return (
            "To link a Parent/Guardian:\n"
            "1. The **Student** generates an invitation code (`GRD-...`) from their portal and sets permission toggles (`view results`, `view attendance`, `download reports`).\n"
            "2. The **Parent** enters that code in the Parent Portal to view authorized ward records."
        )

    if any(k in q for k in ("bulk", "csv", "xlsx", "import", "excel")):
        return (
            "For bulk imports (Students or Scores):\n"
            "1. Download the CSV template from the **Students & Import** or **Lecturer** tab.\n"
            "2. Upload your filled `.csv` or `.xlsx` file to preview row-level validation before committing."
        )

    tab_hint = f" (you are currently on the **{current_tab}** tab)" if current_tab else ""
    return (
        f"I'm the EDUVAULT Assistant for your **{role.replace('_', ' ')}** portal{tab_hint}. "
        "I can help with course setup & editing, delegation policies, staff onboarding, bulk CSV/XLSX imports, "
        "result approval workflows, or transcript sharing & verification. Try one of the quick questions below!"
    )


async def _call_llm_if_configured(req: AssistantChatRequest, role: str) -> str | None:
    api_key = settings.ASSISTANT_API_KEY.strip()
    provider = settings.ASSISTANT_LLM_PROVIDER.strip().lower()
    if not api_key or provider not in {"gemini", "openai"}:
        return None

    system_prompt = (
        "You are the EDUVAULT Assistant, a concise, helpful in-app guide for an academic records and "
        "credential verification platform. "
        f"The user's role is '{role}' and current dashboard tab is '{req.current_tab or 'overview'}'. "
        "Only explain EDUVAULT workflows (onboarding, academic structure, delegation policy, staff creation, "
        "results workflow, transcripts, verification, guardian linking). Never invent student data or grades."
    )

    try:
        async with httpx.AsyncClient(timeout=12.0) as client:
            if provider == "openai":
                model = settings.ASSISTANT_MODEL.strip() or "gpt-4o-mini"
                messages = [{"role": "system", "content": system_prompt}]
                for turn in req.history[-6:]:
                    messages.append({"role": turn.role, "content": turn.content})
                messages.append({"role": "user", "content": req.message})
                res = await client.post(
                    "https://api.openai.com/v1/chat/completions",
                    headers={"Authorization": f"Bearer {api_key}"},
                    json={"model": model, "messages": messages, "temperature": 0.3, "max_tokens": 350},
                )
                if res.status_code == 200:
                    return res.json()["choices"][0]["message"]["content"].strip()

            elif provider == "gemini":
                model = settings.ASSISTANT_MODEL.strip() or "gemini-2.5-flash"
                contents = []
                for turn in req.history[-6:]:
                    contents.append(
                        {"role": "model" if turn.role == "assistant" else "user", "parts": [{"text": turn.content}]}
                    )
                contents.append({"role": "user", "parts": [{"text": req.message}]})
                res = await client.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                    params={"key": api_key},
                    json={
                        "systemInstruction": {"parts": [{"text": system_prompt}]},
                        "contents": contents,
                        "generationConfig": {"temperature": 0.3, "maxOutputTokens": 350},
                    },
                )
                if res.status_code == 200:
                    candidates = res.json().get("candidates") or []
                    if candidates:
                        parts = candidates[0].get("content", {}).get("parts") or []
                        if parts and "text" in parts[0]:
                            return parts[0]["text"].strip()
    except Exception:
        return None
    return None


@router.post("/chat")
async def assistant_chat(payload: AssistantChatRequest, user: User = Depends(get_current_user)):
    llm_reply = await _call_llm_if_configured(payload, user.role)
    if llm_reply:
        reply = llm_reply
        mode = "llm"
    else:
        reply = _builtin_assistant_reply(payload.message, user.role, payload.current_tab)
        mode = "builtin"

    suggestions = _ROLE_SUGGESTIONS.get(
        user.role,
        ["How do I use EDUVAULT?", "How does transcript verification work?"],
    )
    return {"reply": reply, "mode": mode, "suggestions": suggestions}
