from pathlib import Path

from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.templating import Jinja2Templates

from linkharbor.admin.auth import admin_is_authenticated, log_in_admin, log_out_admin, verify_admin_password


templates = Jinja2Templates(
    directory=str(Path(__file__).resolve().parents[1] / "templates")
)
router = APIRouter()


@router.get("/admin/login", response_class=HTMLResponse)
def admin_login_page(request: Request) -> HTMLResponse:
    if admin_is_authenticated(request):
        return RedirectResponse(url="/admin/entries", status_code=303)
    return templates.TemplateResponse(request, "admin_login.html", {"error": None})


@router.post("/admin/login")
def admin_login(
    request: Request,
    username: str = Form(),
    password: str = Form(),
) -> Response:
    settings = request.app.state.settings
    if (
        settings.admin_username is not None
        and settings.admin_password_hash is not None
        and username == settings.admin_username
        and verify_admin_password(password, settings.admin_password_hash)
    ):
        log_in_admin(request, username)
        return RedirectResponse(url="/admin/entries", status_code=303)
    return templates.TemplateResponse(
        request,
        "admin_login.html",
        {"error": "Invalid credentials"},
        status_code=400,
    )


@router.post("/admin/logout")
def admin_logout(request: Request) -> RedirectResponse:
    log_out_admin(request)
    return RedirectResponse(url="/admin/login", status_code=303)


@router.get("/admin/entries", response_class=HTMLResponse)
def admin_entries(request: Request) -> Response:
    if not admin_is_authenticated(request):
        return RedirectResponse(url="/admin/login", status_code=303)
    return templates.TemplateResponse(request, "admin_entries.html", {"entries": []})
