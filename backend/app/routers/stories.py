

from fastapi import APIRouter, HTTPException
from app.services.downloader import get_stories, AuthCheckpointRequired, AuthTwoFactorRequired, AuthFailed

router = APIRouter(prefix="/download", tags=["stories"])

@router.get("/stories/{username}", summary="Lista stories públicos vigentes de um usuário")
async def list_stories(username: str):
	username = username.strip()
	if not username:
		raise HTTPException(status_code=400, detail="Username não pode ser vazio.")
	try:
		urls = get_stories(username)
		return {"username": username, "stories": urls, "count": len(urls)}
	except AuthCheckpointRequired:
		raise HTTPException(status_code=401, detail="Instagram pediu verificação de segurança. Faça o desafio no app/site e tente novamente.")
	except AuthTwoFactorRequired:
		raise HTTPException(status_code=401, detail="Autenticação de 2 fatores necessária. Envie o código via endpoint /auth/2fa.")
	except AuthFailed:
		raise HTTPException(status_code=401, detail="Falha ao autenticar no Instagram.")
	except RuntimeError as e:
		raise HTTPException(status_code=502, detail=str(e))
	except Exception:
		raise HTTPException(status_code=500, detail="Erro inesperado ao buscar stories.")
