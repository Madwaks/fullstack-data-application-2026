from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from app.api_client import ApiError
from app.routers import auth, items, reservations
from app.auth import COOKIE_SECURE, COOKIE_TOKEN, local_path
from urllib.parse import urlencode
from app.templating import BASE_DIR, templates

app = FastAPI(title="GearShare — frontend")
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
app.include_router(auth.router)
app.include_router(items.router)
app.include_router(reservations.router)


@app.get("/")
def home() -> RedirectResponse:
    return RedirectResponse("/items", status_code=303)


@app.exception_handler(ApiError)
def api_error_page(request: Request, exc: ApiError):
    if exc.status_code == 401:
        target = request.url.path if request.method == "GET" else "/items"
        if request.method == "POST" and request.url.path == "/items":
            target = "/items/new"
        elif request.method == "POST" and request.url.path.startswith("/items/") and request.url.path.endswith("/reservations"):
            target = request.url.path.rsplit("/reservations", 1)[0]
        response = RedirectResponse("/connexion?" + urlencode({"suivant": local_path(target)}), status_code=303)
        response.delete_cookie(COOKIE_TOKEN, path="/", httponly=True, secure=COOKIE_SECURE, samesite="lax")
        return response
    messages = {
        403: "Vous ne disposez pas des droits nécessaires.",
        404: "Cette page n'existe pas ou plus.",
        503: "Le service est momentanément indisponible. Réessayez dans un instant.",
    }
    message = messages.get(exc.status_code, "Une erreur est survenue.")
    return templates.TemplateResponse(
        request, "erreur.html", {"message": message}, status_code=exc.status_code
    )
