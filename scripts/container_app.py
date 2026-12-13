from fastapi.staticfiles import StaticFiles

from app.main import create_app

app = create_app()
@app.get("/public-config")
def public_config():
    return {"google_client_id": app.state.settings.google_client_id}


app.mount("/", StaticFiles(directory="static", html=True))
