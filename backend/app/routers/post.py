
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, HttpUrl
from app.services.downloader import download_post
import instaloader

router = APIRouter(prefix="/download", tags=["post"])

class DownloadPostIn(BaseModel):
	url: str

@router.post("/post", summary="Baixa um post do Instagram")
async def download_post_endpoint(payload: DownloadPostIn):
	url = payload.url.strip()
	if not url or not url.startswith("https://www.instagram.com/"):
		raise HTTPException(status_code=400, detail="URL inválida")
	try:
		file_url = download_post(url)
		return {"file_url": file_url}
	except Exception as e:
		msg = str(e)
		if msg.startswith("DOWNLOAD_FAILED"):
			raise HTTPException(status_code=502, detail=f"Erro ao baixar do Instagram: {msg}")
		else:
			raise HTTPException(status_code=400, detail=f"Erro ao baixar post: {msg}")
