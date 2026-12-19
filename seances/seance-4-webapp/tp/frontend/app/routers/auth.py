from urllib.parse import urlencode

from fastapi import APIRouter, Form, Request
from fastapi.responses import RedirectResponse

from app.api_client import ApiError, api_client
from app.auth import COOKIE_SECURE, COOKIE_TOKEN, local_path
from app.templating import templates

router = APIRouter()


def auth_form(request, template, *, email="", display_name="", suivant=None, errors=None, status_code=200):
    return templates.TemplateResponse(request, template, {
        "email": email, "display_name": display_name, "suivant": local_path(suivant),
        "errors": errors or [],
    }, status_code=status_code)


@router.get("/connexion")
def login_page(request: Request, suivant: str | None = None):
    return auth_form(request, "auth/connexion.html", suivant=suivant)


@router.post("/connexion")
def login(request: Request, email: str = Form(""), password: str = Form(""), suivant: str = Form("/items")):
    try:
        result = api_client.login(email, password)
    except ApiError as exc:
        if exc.status_code not in (401, 422):
            raise
        response = auth_form(request, "auth/connexion.html", email=email, suivant=suivant,
                             errors=["Incorrect email or password."], status_code=exc.status_code)
        response.delete_cookie(COOKIE_TOKEN, path="/", httponly=True, secure=COOKIE_SECURE, samesite="lax")
        return response
    response = RedirectResponse(local_path(suivant), status_code=303)
    response.set_cookie(COOKIE_TOKEN, result["access_token"], max_age=result["expires_in"],
                        path="/", httponly=True, secure=COOKIE_SECURE, samesite="lax")
    return response


@router.get("/inscription")
def register_page(request: Request, suivant: str | None = None):
    return auth_form(request, "auth/inscription.html", suivant=suivant)


@router.post("/inscription")
def register(request: Request, email: str = Form(""), password: str = Form(""),
             display_name: str = Form(""), suivant: str = Form("/items")):
    try:
        api_client.register(email, password, display_name)
    except ApiError as exc:
        if exc.status_code not in (409, 422):
            raise
        errors = ["This email address is already registered."] if exc.status_code == 409 else exc.messages()
        return auth_form(request, "auth/inscription.html", email=email, display_name=display_name,
                         suivant=suivant, errors=errors,
                         status_code=exc.status_code)
    return RedirectResponse("/connexion?" + urlencode({"suivant": local_path(suivant)}), status_code=303)


@router.post("/deconnexion")
def logout():
    response = RedirectResponse("/items", status_code=303)
    response.delete_cookie(COOKIE_TOKEN, path="/", httponly=True, secure=COOKIE_SECURE, samesite="lax")
    return response
