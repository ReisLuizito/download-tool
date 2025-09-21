
import instaloader
import logging
import os
from pathlib import Path
from typing import List
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(__file__), '../../.env'))

IG_USERNAME = os.getenv('IG_USERNAME')
IG_PASSWORD = os.getenv('IG_PASSWORD')


logging.getLogger("instaloader").setLevel(logging.ERROR)
logging.getLogger("instaloader.context").setLevel(logging.ERROR)
# Opcional: desligar completamente
# logging.getLogger("instaloader").disabled = True

__all__ = ['IG_USERNAME', 'IG_PASSWORD', 'SESSION_DIR', 'download_post', 'get_stories', 'get_highlights', 'AuthCheckpointRequired', 'AuthTwoFactorRequired', 'AuthFailed']


BASE_DIR = Path(__file__).resolve().parents[1]
DOWNLOAD_DIR = BASE_DIR / "downloads"
DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)

SESSION_DIR = os.path.join(os.path.dirname(__file__), '.sessions')
os.makedirs(SESSION_DIR, exist_ok=True)

class AuthCheckpointRequired(Exception):
    pass

class AuthTwoFactorRequired(Exception):
    pass

class AuthFailed(Exception):
    pass

def get_instaloader(logged=False):
    """
    Inicializa instaloader. Se logged=True, tenta autenticar e usar sessão persistida.
    """
    L = instaloader.Instaloader(dirname_pattern=str(DOWNLOAD_DIR), save_metadata=False, download_video_thumbnails=False, quiet=True)
    if logged:
        if not IG_USERNAME or not IG_PASSWORD:
            raise AuthFailed("Credenciais do Instagram não configuradas.")
        session_path = os.path.join(SESSION_DIR, f"session-{IG_USERNAME}")
        try:
            if os.path.exists(session_path):
                L.load_session_from_file(IG_USERNAME, session_path)
            else:
                try:
                    L.login(IG_USERNAME, IG_PASSWORD)
                except instaloader.exceptions.TwoFactorAuthRequiredException:
                    raise AuthTwoFactorRequired("Autenticação de dois fatores necessária.")
                except instaloader.exceptions.LoginException as e:
                    if "Checkpoint required" in str(e):
                        raise AuthCheckpointRequired("Instagram pediu verificação de segurança. Faça o desafio no app/site e tente novamente.")
                    raise AuthFailed(f"Falha ao autenticar: {e}")
                except instaloader.exceptions.BadCredentialsException:
                    raise AuthFailed("Credenciais do Instagram inválidas.")
                except Exception as e:
                    raise AuthFailed(f"Erro ao autenticar: {e}")
                L.save_session_to_file(session_path)
        except Exception as e:
            raise AuthFailed(f"Erro ao carregar/autenticar sessão: {e}")
    return L


def download_post(url: str) -> str:
    """
    Baixa uma postagem do Instagram (foto, vídeo ou reels) e retorna o caminho relativo do arquivo baixado.
    Preferencialmente usa yt-dlp, fallback para Instaloader.
    """
    try:
        from yt_dlp import YoutubeDL
        ydl_opts = {
            "outtmpl": str(DOWNLOAD_DIR / "%(title)s.%(ext)s"),
            "restrictfilenames": True,
            "noplaylist": True,
            "quiet": True,
            "no_warnings": True,
            "format": "mp4/best"
        }
        with YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            filepath = Path(ydl.prepare_filename(info))
            if filepath.exists():
                return f"downloads/{filepath.name}"
            if 'thumbnails' in info and info['thumbnails']:
                thumb_url = info['thumbnails'][-1]['url']
                import requests
                img_data = requests.get(thumb_url).content
                img_name = filepath.stem + ".jpg"
                img_path = DOWNLOAD_DIR / img_name
                with open(img_path, "wb") as f:
                    f.write(img_data)
                return f"downloads/{img_name}"
        raise Exception("yt-dlp não conseguiu baixar o arquivo.")
    except Exception as ytdlp_error:
        try:
            shortcode = url.rstrip('/').split('/')[-1] or url.rstrip('/').split('/')[-2]
            L = get_instaloader(logged=False)
            post = instaloader.Post.from_shortcode(L.context, shortcode)
            L.download_post(post, target=str(DOWNLOAD_DIR))
            post_dir = DOWNLOAD_DIR / post.shortcode
            files = [f for f in os.listdir(post_dir) if f.endswith(('.jpg', '.mp4'))]
            if not files:
                raise Exception("DOWNLOAD_FAILED: Nenhum arquivo de mídia encontrado no post.")
            return f"downloads/{post.shortcode}/{files[0]}"
        except instaloader.exceptions.LoginRequiredException as e:
            try:
                L = get_instaloader(logged=True)
                post = instaloader.Post.from_shortcode(L.context, shortcode)
                L.download_post(post, target=str(DOWNLOAD_DIR))
                post_dir = DOWNLOAD_DIR / post.shortcode
                files = [f for f in os.listdir(post_dir) if f.endswith(('.jpg', '.mp4'))]
                if not files:
                    raise Exception("DOWNLOAD_FAILED: Nenhum arquivo de mídia encontrado no post.")
                return f"downloads/{post.shortcode}/{files[0]}"
            except instaloader.exceptions.LoginRequiredException as e2:
                raise Exception(f"PERMISSION_DENIED: {e2}")
            except Exception as e2:
                raise Exception(f"DOWNLOAD_FAILED: {e2}")
        except Exception as e:
            raise Exception(f"DOWNLOAD_FAILED: {ytdlp_error} | {e}")


def get_stories(username: str) -> List[str]:
    """
    Lista URLs dos stories vigentes de um usuário público. Exige login.
    """
    L = get_instaloader(logged=True)
    try:
        profile = instaloader.Profile.from_username(L.context, username)
        try:
            stories = L.get_stories(userids=[profile.userid])
        except instaloader.exceptions.QueryReturnedNotFoundException as e:
            if "JSON Query to graphql/query: 403" in str(e):
                stories = []
        urls = []
        for story in stories:
            for item in story.get_items():
                urls.append(item.url)
        return urls
    except AuthCheckpointRequired as e:
        raise
    except AuthTwoFactorRequired as e:
        raise
    except AuthFailed as e:
        raise
    except instaloader.exceptions.BadCredentialsException:
        raise AuthFailed("Credenciais do Instagram inválidas.")
    except instaloader.exceptions.ConnectionException:
        raise RuntimeError("Falha de conexão com o Instagram.")
    except Exception as e:
        if "JSON Query to graphql/query: 403" in str(e):
            return []
        raise RuntimeError(f"Erro ao obter stories: {e}")


def get_highlights(username: str) -> List[str]:
    """
    Lista URLs dos highlights (destaques) de um usuário público. Exige login.
    """
    L = get_instaloader(logged=True)
    try:
        profile = instaloader.Profile.from_username(L.context, username)
        try:
            highlights = profile.get_highlights()
        except instaloader.exceptions.QueryReturnedNotFoundException as e:
            if "JSON Query to graphql/query: 403" in str(e):
                highlights = []
        urls = []
        for highlight in highlights:
            for item in highlight.get_items():
                urls.append(item.url)
        return urls
    except AuthCheckpointRequired as e:
        raise
    except AuthTwoFactorRequired as e:
        raise
    except AuthFailed as e:
        raise
    except instaloader.exceptions.BadCredentialsException:
        raise AuthFailed("Credenciais do Instagram inválidas.")
    except instaloader.exceptions.ConnectionException:
        raise RuntimeError("Falha de conexão com o Instagram.")
    except Exception as e:
        if "JSON Query to graphql/query: 403" in str(e):
            return []
        raise RuntimeError(f"Erro ao obter highlights: {e}")
