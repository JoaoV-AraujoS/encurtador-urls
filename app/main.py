import logging
from contextlib import asynccontextmanager
from pathlib import Path
from time import perf_counter
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import sessionmaker

from app.config import Settings
from app.database import build_engine
from app.errors import CodeGenerationExhausted, LinkInactive, LinkNotFound
from app.logging_config import configure_logging
from app.routes import health, links, public

logger = logging.getLogger("shortener")


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    engine = build_engine(settings)
    configure_logging()

    @asynccontextmanager
    async def lifespan(application: FastAPI):
        yield
        engine.dispose()

    application = FastAPI(
        title="Encurtador de URLs — backend local",
        version="0.1.0",
        description=(
            "Etapa local sem autenticação. Criação, redirecionamento, eventos e estatísticas. "
            "Não publicar esta versão na internet."
        ),
        lifespan=lifespan,
    )
    # CORS middleware – permissivo para desenvolvimento local
    from fastapi.middleware.cors import CORSMiddleware
    application.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],  # ajuste em produção
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
        title="Encurtador de URLs — backend local",
        version="0.1.0",
        description=(
            "Etapa local sem autenticação. Criação, redirecionamento, eventos e estatísticas. "
            "Não publicar esta versão na internet."
        ),
        lifespan=lifespan,
    )
    application.state.settings = settings
    application.state.engine = engine
    application.state.session_factory = sessionmaker(bind=engine, expire_on_commit=False)

    @application.middleware("http")
    async def request_logging(request: Request, call_next):
        started = perf_counter()
        request_id = str(uuid4())
        status = 500
        try:
            response = await call_next(request)
            status = response.status_code
            response.headers["X-Request-ID"] = request_id
            # Evita cache também nas respostas de erro ou gestão.
            response.headers["Cache-Control"] = "no-store"
            return response
        finally:
            route = getattr(request.scope.get("route"), "path", "unmatched")
            logger.info(
                "http_request",
                extra={
                    "request_id": request_id,
                    "method": request.method,
                    "route": route,
                    "status": status,
                    "duration_ms": round((perf_counter() - started) * 1000, 3),
                },
            )

    @application.exception_handler(LinkNotFound)
    async def link_not_found(request: Request, error: LinkNotFound):
        return JSONResponse(status_code=404, content={"detail": "Link não encontrado."})

    @application.exception_handler(LinkInactive)
    async def link_inactive(request: Request, error: LinkInactive):
        return JSONResponse(status_code=410, content={"detail": "Link desativado."})

    @application.exception_handler(CodeGenerationExhausted)
    async def code_generation_error(request: Request, error: CodeGenerationExhausted):
        return JSONResponse(status_code=503, content={"detail": "Tente criar o link novamente."})

    @application.exception_handler(SQLAlchemyError)
    async def database_error(request: Request, error: SQLAlchemyError):
        # A mensagem original de um driver pode conter parâmetros ou credenciais.
        logger.error("database_error", extra={"error_type": type(error).__name__})
        return JSONResponse(
            status_code=503, content={"detail": "Banco de dados indisponível. Tente novamente."}
        )

    application.include_router(health)
    application.include_router(links)
    application.include_router(public)

    static_dir = Path(__file__).resolve().parent / "static"
    if static_dir.is_dir():
        application.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

    return application
