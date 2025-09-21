from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
import os
from app.services.downloader import IG_USERNAME, IG_PASSWORD, SESSION_DIR
import instaloader

router = APIRouter(prefix="/auth", tags=["auth"])

SESSION_PATH = os.path.join(SESSION_DIR, f"session-{IG_USERNAME}") if IG_USERNAME else None

pending_loader = {}

@router.get("/status")
def auth_status():
    if not IG_USERNAME:
        return {"logged_in": False, "username": None}
    if SESSION_PATH and os.path.exists(SESSION_PATH):
        try:
            L = instaloader.Instaloader()
            L.load_session_from_file(IG_USERNAME, SESSION_PATH)
            logged = L.test_login()
            return {"logged_in": logged, "username": IG_USERNAME}
        except Exception:
            return {"logged_in": False, "username": IG_USERNAME}
    return {"logged_in": False, "username": IG_USERNAME}

class TwoFACode(BaseModel):
    code: str

@router.post("/2fa")
def auth_2fa(data: TwoFACode):
    if not IG_USERNAME or not IG_PASSWORD:
        raise HTTPException(status_code=400, detail="Credenciais não configuradas.")
    L = pending_loader.get(IG_USERNAME)
    if not L:
        raise HTTPException(status_code=400, detail="Não há autenticação 2FA pendente.")
    try:
        L.two_factor_login(data.code)
        L.save_session_to_file(SESSION_PATH)
        del pending_loader[IG_USERNAME]
        return {"success": True}
    except Exception as e:
        raise HTTPException(status_code=401, detail=f"Falha no 2FA: {e}")

@router.post("/clear")
def auth_clear():
    if SESSION_PATH and os.path.exists(SESSION_PATH):
        os.remove(SESSION_PATH)
    return {"cleared": True}
