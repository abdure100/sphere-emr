"""Template page routes for the SphereEMR UI."""

from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.templating import Jinja2Templates

from sphere_auth.config import auth_settings
from sphere_auth.services import fm_auth

_TEMPLATES_DIR = Path(__file__).parent.parent / "templates"
templates = Jinja2Templates(directory=str(_TEMPLATES_DIR))

router = APIRouter(tags=["pages"])


@router.get("/", response_class=HTMLResponse)
async def home(request: Request) -> HTMLResponse:
    return templates.TemplateResponse("landing.html", {"request": request})


@router.get("/chat", response_class=HTMLResponse)
async def chat(request: Request) -> HTMLResponse:
    return templates.TemplateResponse("chat.html", {"request": request})


@router.get("/runs", response_class=HTMLResponse)
async def runs(request: Request) -> HTMLResponse:
    return templates.TemplateResponse("runs.html", {"request": request})


@router.get("/tools", response_class=HTMLResponse)
async def tools(request: Request) -> HTMLResponse:
    return templates.TemplateResponse("tools.html", {"request": request})


@router.get("/models", response_class=HTMLResponse)
async def models(request: Request) -> HTMLResponse:
    return templates.TemplateResponse("models.html", {"request": request})


@router.get("/memory", response_class=HTMLResponse)
async def memory(request: Request) -> HTMLResponse:
    return templates.TemplateResponse("memory.html", {"request": request})


@router.get("/login", response_class=HTMLResponse)
async def login_page(request: Request) -> HTMLResponse:
    return templates.TemplateResponse("login.html", {"request": request})


@router.get("/signup", response_class=HTMLResponse)
async def signup_page(request: Request) -> HTMLResponse:
    return templates.TemplateResponse("signup.html", {"request": request})


@router.get("/recover", response_class=HTMLResponse)
async def recover(request: Request) -> HTMLResponse:
    return templates.TemplateResponse("recover.html", {"request": request})


@router.post("/signup", response_model=None)
async def handle_signup(request: Request) -> Response:
    """Handle signup form submission from the UI."""
    from werkzeug.security import generate_password_hash

    form_data = await request.form()

    signup_data = {
        "firstName": form_data.get("firstName", ""),
        "lastName": form_data.get("lastName", ""),
        "email": form_data.get("email", ""),
        "password": generate_password_hash(str(form_data.get("password", ""))),
    }

    result = await fm_auth.store_user(signup_data, auth_settings.fm_layout_signup)

    if result.get("success"):
        return RedirectResponse(url="/login", status_code=303)

    return templates.TemplateResponse(
        "signup.html",
        {"request": request, "error": "Registration failed"},
    )


@router.post("/login", response_model=None)
async def handle_login(request: Request) -> Response:
    """Handle login form submission from the UI."""
    form_data = await request.form()
    email = str(form_data.get("email", ""))
    password = str(form_data.get("password", ""))

    result = await fm_auth.validate_user(email, password, auth_settings.fm_layout_login)

    if result.get("authenticated"):
        return RedirectResponse(url="/", status_code=303)

    return templates.TemplateResponse(
        "login.html",
        {"request": request, "error": "Invalid credentials"},
    )
