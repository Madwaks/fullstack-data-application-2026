from urllib.parse import quote, urlparse

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from app.api_client import ApiError
from app.deps import safe_redirect_target
from app.routers import auth, items, reservations
from app.templating import BASE_DIR, templates

app = FastAPI(title="GearShare — Frontend")

app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
app.include_router(items.router)
app.include_router(reservations.router)
app.include_router(auth.router)


@app.get("/")
def home():
    return RedirectResponse(url="/items", status_code=303)


@app.exception_handler(ApiError)
def api_error_page(request: Request, exc: ApiError) -> HTMLResponse:
    if exc.status_code == 401:
        if request.method == "GET":
            retour = request.url.path
        else:
            referer = request.headers.get("referer")
            retour = urlparse(referer).path if referer else "/items"
        retour = safe_redirect_target(retour, default="/items")
        response = RedirectResponse(
            url=f"/connexion?suivant={quote(retour)}",
            status_code=303,
        )
        response.delete_cookie(key="access_token", path="/")
        return response

    messages = {
        403: "Vous n'êtes pas autorisé à effectuer cette action.",
        404: "Cette ressource n'existe pas ou plus.",
        503: "Le service est momentanément indisponible. Réessayez dans un instant.",
    }
    msg = messages.get(
        exc.status_code,
        "Une erreur est survenue lors de la communication avec l'API.",
    )
    return templates.TemplateResponse(
        request, "erreur.html", {"message": msg}, status_code=exc.status_code
    )