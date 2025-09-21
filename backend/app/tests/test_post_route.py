from fastapi.testclient import TestClient
from fastapi import FastAPI
import pytest

from app.routers.post import router

# Mock do downloader
import app.routers.post as post_router

def mock_download_post(url):
    return "downloads/fake.mp4"

post_router.download_post = mock_download_post

app = FastAPI()
app.include_router(router)

client = TestClient(app)

def test_download_post():
    data = {"url": "https://www.instagram.com/reel/CG0UU3wJv2A/"}
    response = client.post("/download/post", json=data)
    assert response.status_code == 200
    json_data = response.json()
    assert "file_url" in json_data
    assert json_data["file_url"] == "downloads/fake.mp4"
