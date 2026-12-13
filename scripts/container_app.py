from fastapi.staticfiles import StaticFiles

from app.main import create_app

app = create_app()
app.mount("/", StaticFiles(directory="static", html=True))
