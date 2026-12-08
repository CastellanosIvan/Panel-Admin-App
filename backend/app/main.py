from pydantic import BaseModel, Field
import httpx
import re
import base64
import binascii
from typing import Any, Optional
from datetime import datetime
import hashlib
import secrets

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic_settings import BaseSettings, SettingsConfigDict

from sqlalchemy import text, func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import selectinload

from app.database.connection import engine, SessionLocal
from app.models import (
    Movie,
    Series,
    Season,
    Episode,
    Channel,
    Subscription,
    Category,
    User,
    EPGProgram
)
from app.schemas.movie import MovieCreate, MovieUpdate, MovieResponse
from app.schemas.series import (
    SeriesCreate,
    SeriesUpdate,
    SeriesResponse,
    SeasonResponse,
    EpisodeResponse
)


# =========================================================
# CONFIGURACION
# =========================================================

class Settings(BaseSettings):
    app_name: str = "Alpha+ Admin API"
    frontend_origin: str = "http://localhost:5173"

    xtream_base_url: str = ""
    xtream_username: str = ""
    xtream_password: str = ""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )


settings = Settings()

# Crear tablas faltantes de los mÃ³dulos administrativos sin alterar las existentes.
from app.database.connection import Base
Base.metadata.create_all(bind=engine)



# =========================================================
# APLICACION FASTAPI
# =========================================================

app = FastAPI(
    title=settings.app_name,
    description="API de administracion e integracion de Alpha+",
    version="0.6.1"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        settings.frontend_origin,
        "http://127.0.0.1:5173"
    ],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)


# =========================================================
# CONEXION CON XTREAM CODES
# =========================================================

async def xtream_request(
    action: str = "",
    extra_params: dict | None = None
) -> Any:

    if not all([
        settings.xtream_base_url,
        settings.xtream_username,
        settings.xtream_password
    ]):
        raise HTTPException(
            status_code=503,
            detail="La conexion con el proveedor no esta configurada."
        )

    base_url = settings.xtream_base_url.rstrip("/") + "/"
    url = base_url + "player_api.php"

    params = {
        "username": settings.xtream_username,
        "password": settings.xtream_password
    }

    if action:
        params["action"] = action

    if extra_params:
        params.update(extra_params)

    timeout = httpx.Timeout(60.0, connect=10.0)

    try:
        async with httpx.AsyncClient(
            timeout=timeout,
            follow_redirects=False
        ) as client:

            response = await client.get(
                url,
                params=params
            )

            response.raise_for_status()

            try:
                return response.json()
            except ValueError:
                raise HTTPException(
                    status_code=502,
                    detail="El proveedor devolvio una respuesta no valida."
                )

    except httpx.HTTPStatusError:
        raise HTTPException(
            status_code=502,
            detail="El proveedor respondio con un error HTTP."
        )

    except httpx.TimeoutException:
        raise HTTPException(
            status_code=504,
            detail="El proveedor tardo demasiado en responder."
        )

    except httpx.RequestError:
        raise HTTPException(
            status_code=502,
            detail="No fue posible comunicarse con el servidor del proveedor."
        )


# =========================================================
# FUNCIONES AUXILIARES
# =========================================================

def extract_year(*values):
    """Extrae un aÃƒÂ±o valido de los datos recibidos."""

    for value in values:
        if value is None:
            continue

        match = re.search(r"(19|20)\d{2}", str(value))

        if match:
            year = int(match.group())

            if 1900 <= year <= 2100:
                return year

    return None


def extract_rating(*values):
    """Convierte una calificacion a float cuando es valida."""

    for value in values:
        if value in (None, ""):
            continue

        try:
            rating = float(value)

            if 0 <= rating <= 10:
                return rating

        except (ValueError, TypeError):
            continue

    return None


def decode_base64_text(value):
    """Decodifica texto Base64 UTF-8 cuando es valido."""

    if not isinstance(value, str) or not value:
        return value

    try:
        return base64.b64decode(
            value,
            validate=True
        ).decode("utf-8")

    except (binascii.Error, UnicodeDecodeError, ValueError):
        return value


def sanitize_provider_data(data):
    """
    Elimina recursivamente campos sensibles del proveedor.
    Protege diccionarios y listas anidadas.
    """

    sensitive_fields = {
        "direct_source",
        "custom_sid"
    }

    if isinstance(data, dict):
        return {
            key: sanitize_provider_data(value)
            for key, value in data.items()
            if key not in sensitive_fields
        }

    if isinstance(data, list):
        return [
            sanitize_provider_data(item)
            for item in data
        ]

    return data


def repair_mojibake_text(value):
    """Intenta corregir texto UTF-8 interpretado como Latin-1."""

    if not isinstance(value, str) or not value:
        return value

    markers = (
        "ÃƒÆ’",
        "Ãƒâ€š",
        "ÃƒÂ¢Ã¢â€šÂ¬",
        "ÃƒÂ°Ã…Â¸"
    )

    repaired = value

    for _ in range(2):
        if not any(marker in repaired for marker in markers):
            break

        try:
            candidate = repaired.encode("latin-1").decode("utf-8")

            if candidate == repaired:
                break

            repaired = candidate

        except (UnicodeEncodeError, UnicodeDecodeError):
            break

    return repaired


def parse_duration_seconds(value):
    """Convierte duraciones HH:MM:SS o MM:SS a segundos."""

    if value in (None, ""):
        return None

    if isinstance(value, (int, float)):
        seconds = int(value)
        return seconds if seconds > 0 else None

    value = str(value).strip()

    if not value or value == "00:00:00":
        return None

    if value.isdigit():
        seconds = int(value)
        return seconds if seconds > 0 else None

    parts = value.split(":")

    try:
        numbers = [int(part) for part in parts]

        if len(numbers) == 3:
            hours, minutes, seconds = numbers
            total = hours * 3600 + minutes * 60 + seconds
            return total if total > 0 else None

        if len(numbers) == 2:
            minutes, seconds = numbers
            total = minutes * 60 + seconds
            return total if total > 0 else None

    except (ValueError, TypeError):
        return None

    return None


def safe_int(value, default=None):
    """Convierte un valor a entero sin provocar errores."""

    try:
        if value in (None, ""):
            return default

        return int(value)

    except (ValueError, TypeError):
        return default


# =========================================================
# SISTEMA
# =========================================================

@app.get("/api/health", tags=["Sistema"])
def health_check():
    return {
        "status": "ok",
        "application": "Alpha+ Admin",
        "version": "0.6.1"
    }


# =========================================================
# BASE DE DATOS ALPHA+
# =========================================================

@app.get("/api/database/status", tags=["Base de datos"])
def database_status():

    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))

        return {
            "connected": True,
            "database": "Alpha+ SQLite",
            "message": "Base de datos conectada correctamente"
        }

    except SQLAlchemyError:
        raise HTTPException(
            status_code=503,
            detail="No fue posible conectar con la base de datos Alpha+."
        )


# =========================================================
# PROVEEDOR
# =========================================================

@app.get("/api/provider/status", tags=["Proveedor"])
async def provider_status():

    data = await xtream_request()

    if not isinstance(data, dict):
        raise HTTPException(
            status_code=502,
            detail="Respuesta inesperada del proveedor."
        )

    user_info = data.get("user_info", {})

    if not isinstance(user_info, dict):
        raise HTTPException(
            status_code=502,
            detail="No se recibio informacion de autenticacion."
        )

    auth = user_info.get("auth")

    if auth is None or str(auth) == "0":
        raise HTTPException(
            status_code=502,
            detail="El proveedor no confirmo la autenticacion."
        )

    return {
        "connected": True,
        "provider": "Xtream Codes",
        "authenticated": True
    }


# =========================================================
# DASHBOARD
# =========================================================

@app.get("/api/dashboard/summary", tags=["Dashboard"])
def dashboard_summary():

    db = SessionLocal()

    try:
        movies = db.scalar(
            select(func.count()).select_from(Movie)
        )

        series = db.scalar(
            select(func.count()).select_from(Series)
        )

        channels = db.scalar(
            select(func.count()).select_from(Channel)
        )

        active_subscriptions = db.scalar(
            select(func.count()).select_from(Subscription).where(
                Subscription.status == "activa"
            )
        )

        return {
            "movies": movies or 0,
            "series": series or 0,
            "channels": channels or 0,
            "active_subscriptions": active_subscriptions or 0,
            "source": "alpha_plus_database"
        }

    except SQLAlchemyError:
        raise HTTPException(
            status_code=500,
            detail="No fue posible consultar el resumen de Alpha+."
        )

    finally:
        db.close()
# =========================================================
# HU-13: CRUD DE PELICULAS PROPIAS DE ALPHA+
# =========================================================

# REGISTRAR PELICULA PROPIA

@app.post(
    "/api/admin/movies",
    response_model=MovieResponse,
    status_code=201,
    tags=["Administracion de peliculas"]
)
def create_admin_movie(movie_data: MovieCreate):

    db = SessionLocal()

    try:
        data = movie_data.model_dump()

        data["source_type"] = "own"
        data["provider_id"] = None

        new_movie = Movie(**data)

        db.add(new_movie)
        db.commit()
        db.refresh(new_movie)

        return new_movie

    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="No fue posible registrar la pelicula. Verifica los datos."
        )

    finally:
        db.close()


# CONSULTAR PELICULAS PROPIAS

@app.get(
    "/api/admin/movies",
    response_model=list[MovieResponse],
    tags=["Administracion de peliculas"]
)
def list_admin_movies(
    page: int = Query(default=1, ge=1),
    per_page: int = Query(default=20, ge=1, le=100),
    search: str | None = Query(default=None, max_length=100),
    active: bool | None = Query(default=None)
):

    db = SessionLocal()

    try:
        statement = select(Movie).where(
            Movie.source_type.in_(["own", "external"])
        )

        if search and search.strip():
            statement = statement.where(
                Movie.title.ilike(f"%{search.strip()}%")
            )

        if active is not None:
            statement = statement.where(
                Movie.is_active == active
            )

        statement = statement.order_by(Movie.id.desc())

        statement = statement.offset(
            (page - 1) * per_page
        ).limit(per_page)

        return db.scalars(statement).all()

    except SQLAlchemyError:
        raise HTTPException(
            status_code=500,
            detail="No fue posible consultar las peliculas."
        )

    finally:
        db.close()


# CONSULTAR UNA PELICULA PROPIA

@app.get(
    "/api/admin/movies/{movie_id}",
    response_model=MovieResponse,
    tags=["Administracion de peliculas"]
)
def get_admin_movie(movie_id: int):

    db = SessionLocal()

    try:
        movie = db.scalar(
            select(Movie).where(
                Movie.id == movie_id
            )
        )

        if movie is None:
            raise HTTPException(
                status_code=404,
                detail="Pelicula no encontrada."
            )

        return movie

    finally:
        db.close()


# ACTUALIZAR PELICULA PROPIA

@app.put(
    "/api/admin/movies/{movie_id}",
    response_model=MovieResponse,
    tags=["Administracion de peliculas"]
)
def update_admin_movie(
    movie_id: int,
    movie_data: MovieUpdate
):

    db = SessionLocal()

    try:
        movie = db.scalar(
            select(Movie).where(
                Movie.id == movie_id
            )
        )

        if movie is None:
            raise HTTPException(
                status_code=404,
                detail="Pelicula no encontrada."
            )

        changes = movie_data.model_dump(
            exclude_unset=True
        )

        for key, value in changes.items():
            setattr(movie, key, value)


        db.commit()
        db.refresh(movie)

        return movie

    except HTTPException:
        db.rollback()
        raise

    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="No fue posible actualizar la pelicula."
        )

    finally:
        db.close()


# ELIMINAR PELICULA PROPIA

@app.delete(
    "/api/admin/movies/{movie_id}",
    tags=["Administracion de peliculas"]
)
def delete_admin_movie(movie_id: int):

    db = SessionLocal()

    try:
        movie = db.scalar(
            select(Movie).where(
                Movie.id == movie_id
            )
        )

        if movie is None:
            raise HTTPException(
                status_code=404,
                detail="Pelicula no encontrada."
            )

        db.delete(movie)
        db.commit()

        return {
            "success": True,
            "message": "Pelicula eliminada correctamente.",
            "movie_id": movie_id
        }

    except HTTPException:
        db.rollback()
        raise

    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="No fue posible eliminar la pelicula."
        )

    finally:
        db.close()


# ACTIVAR O DESACTIVAR PELICULA PROPIA

@app.patch(
    "/api/admin/movies/{movie_id}/status",
    response_model=MovieResponse,
    tags=["Administracion de peliculas"]
)
def toggle_admin_movie_status(movie_id: int):

    db = SessionLocal()

    try:
        movie = db.scalar(
            select(Movie).where(
                Movie.id == movie_id
            )
        )

        if movie is None:
            raise HTTPException(
                status_code=404,
                detail="Pelicula no encontrada."
            )

        movie.is_active = not movie.is_active

        db.commit()
        db.refresh(movie)

        return movie

    except HTTPException:
        db.rollback()
        raise

    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="No fue posible cambiar el estado de la pelicula."
        )

    finally:
        db.close()


# =========================================================
# HU-13: CATALOGO DE PELICULAS FLASH TV
# =========================================================

@app.get("/api/catalog/movies", tags=["Peliculas"])
async def get_movies(
    page: int = Query(default=1, ge=1),
    per_page: int = Query(default=50, ge=1, le=100),
    search: str | None = Query(default=None, max_length=100),
    category_id: int | None = Query(default=None),
    year: int | None = Query(default=None, ge=1900, le=2100)
):

    movies = await xtream_request("get_vod_streams")

    if not isinstance(movies, list):
        raise HTTPException(
            status_code=502,
            detail="El proveedor devolvio un catalogo inesperado."
        )

    if search:
        term = search.strip().casefold()

        movies = [
            movie for movie in movies
            if term in str(movie.get("name", "")).casefold()
            or term in str(movie.get("title", "")).casefold()
        ]

    if category_id is not None:
        filtered_movies = []

        for movie in movies:
            category_ids = movie.get("category_ids")

            if not isinstance(category_ids, list):
                category_ids = [movie.get("category_id")]

            valid_ids = [
                int(value)
                for value in category_ids
                if str(value).isdigit()
            ]

            if category_id in valid_ids:
                filtered_movies.append(movie)

        movies = filtered_movies

    if year is not None:
        movies = [
            movie for movie in movies
            if str(movie.get("year", "")) == str(year)
        ]

    total = len(movies)
    total_pages = (total + per_page - 1) // per_page

    start = (page - 1) * per_page
    end = start + per_page

    paginated_movies = movies[start:end]

    safe_movies = sanitize_provider_data(paginated_movies)

    return {
        "page": page,
        "per_page": per_page,
        "total": total,
        "total_pages": total_pages,
        "data": safe_movies
    }


@app.get("/api/catalog/movies/categories", tags=["Peliculas"])
async def get_movie_categories():
    return sanitize_provider_data(
        await xtream_request("get_vod_categories")
    )


@app.get("/api/catalog/movies/{vod_id}", tags=["Peliculas"])
async def get_movie_details(vod_id: int):

    data = await xtream_request(
        "get_vod_info",
        {"vod_id": vod_id}
    )

    return sanitize_provider_data(data)


# =========================================================
# HU-13: IMPORTAR PELICULAS DE FLASH TV A ALPHA+
# =========================================================

@app.post(
    "/api/admin/movies/import/{vod_id}",
    response_model=MovieResponse,
    status_code=201,
    tags=["Importacion de peliculas"]
)
async def import_external_movie(vod_id: int):

    db = SessionLocal()

    try:
        existing_movie = db.scalar(
            select(Movie).where(
                Movie.provider_id == str(vod_id),
                Movie.source_type == "external"
            )
        )

        if existing_movie:
            raise HTTPException(
                status_code=409,
                detail="Esta pelicula ya fue importada a Alpha+."
            )

        catalog = await xtream_request("get_vod_streams")

        if not isinstance(catalog, list):
            raise HTTPException(
                status_code=502,
                detail="El proveedor devolvio un catalogo no valido."
            )

        provider_movie = next(
            (
                item for item in catalog
                if str(item.get("stream_id")) == str(vod_id)
                and item.get("stream_type") == "movie"
            ),
            None
        )

        if not provider_movie:
            raise HTTPException(
                status_code=404,
                detail="No se encontro la pelicula en el catalogo FlashTV."
            )

        title = (
            provider_movie.get("title")
            or provider_movie.get("name")
        )

        if not title:
            raise HTTPException(
                status_code=502,
                detail="La pelicula del proveedor no tiene un titulo valido."
            )

        category_id = safe_int(
            provider_movie.get("category_id")
        )

        new_movie = Movie(
            provider_id=str(vod_id),
            title=str(title)[:255],
            description=provider_movie.get("plot"),
            poster_url=(
                provider_movie.get("stream_icon")
                or provider_movie.get("cover")
            ),
            year=extract_year(
                provider_movie.get("year"),
                provider_movie.get("releaseDate"),
                title
            ),
            rating=extract_rating(
                provider_movie.get("rating"),
                provider_movie.get("rating_5based")
            ),
            category_id=category_id,
            source_url=None,
            source_type="external",
            is_active=True
        )

        db.add(new_movie)
        db.commit()
        db.refresh(new_movie)

        return new_movie

    except HTTPException:
        db.rollback()
        raise

    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="No fue posible importar la pelicula a Alpha+."
        )

    finally:
        db.close()


# =========================================================
# HU-13: CONSULTAR PELICULAS IMPORTADAS
# =========================================================

@app.get(
    "/api/admin/imported-movies",
    response_model=list[MovieResponse],
    tags=["Importacion de peliculas"]
)
def list_imported_movies(
    page: int = Query(default=1, ge=1),
    per_page: int = Query(default=20, ge=1, le=100),
    search: str | None = Query(default=None, max_length=100),
    active: bool | None = Query(default=None)
):

    db = SessionLocal()

    try:
        statement = select(Movie).where(
            Movie.source_type == "external"
        )

        if search and search.strip():
            statement = statement.where(
                Movie.title.ilike(f"%{search.strip()}%")
            )

        if active is not None:
            statement = statement.where(
                Movie.is_active == active
            )

        statement = statement.order_by(Movie.id.desc())

        statement = statement.offset(
            (page - 1) * per_page
        ).limit(per_page)

        return db.scalars(statement).all()

    except SQLAlchemyError:
        raise HTTPException(
            status_code=500,
            detail="No fue posible consultar las peliculas importadas."
        )

    finally:
        db.close()


# =========================================================
# HU-13: ACTIVAR O DESACTIVAR PELICULA IMPORTADA
# =========================================================

@app.patch(
    "/api/admin/imported-movies/{movie_id}/status",
    response_model=MovieResponse,
    tags=["Importacion de peliculas"]
)
def toggle_imported_movie_status(movie_id: int):

    db = SessionLocal()

    try:
        imported_movie = db.scalar(
            select(Movie).where(
                Movie.id == movie_id,
                Movie.source_type == "external"
            )
        )

        if imported_movie is None:
            raise HTTPException(
                status_code=404,
                detail="Pelicula importada no encontrada."
            )

        imported_movie.is_active = not imported_movie.is_active

        db.commit()
        db.refresh(imported_movie)

        return imported_movie

    except HTTPException:
        db.rollback()
        raise

    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="No fue posible cambiar el estado de la pelicula importada."
        )

    finally:
        db.close()
# =========================================================
# HU-14: CATALOGO DE SERIES FLASH TV
# =========================================================

@app.get("/api/catalog/series", tags=["Series"])
async def get_series():

    data = await xtream_request("get_series")

    if not isinstance(data, list):
        raise HTTPException(
            status_code=502,
            detail="El proveedor devolvio un catalogo de series no valido."
        )

    return sanitize_provider_data(data)


@app.get("/api/catalog/series/categories", tags=["Series"])
async def get_series_categories():

    data = await xtream_request("get_series_categories")

    return sanitize_provider_data(data)


@app.get("/api/catalog/series/{series_id}", tags=["Series"])
async def get_series_details(series_id: int):

    data = await xtream_request(
        "get_series_info",
        {"series_id": series_id}
    )

    if not isinstance(data, dict):
        raise HTTPException(
            status_code=502,
            detail="El proveedor devolvio un detalle de serie no valido."
        )

    return sanitize_provider_data(data)


# =========================================================
# HU-14: CRUD DE SERIES PROPIAS DE ALPHA+
# =========================================================


# REGISTRAR SERIE PROPIA

@app.post(
    "/api/admin/series",
    response_model=SeriesResponse,
    status_code=201,
    tags=["Administracion de series"]
)
def create_admin_series(series_data: SeriesCreate):

    db = SessionLocal()

    try:
        data = series_data.model_dump()

        # Las series creadas manualmente siempre son propias.
        data["source_type"] = "own"
        data["provider_id"] = None

        new_series = Series(**data)

        db.add(new_series)
        db.commit()
        db.refresh(new_series)

        return new_series

    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="No fue posible registrar la serie. Verifica los datos."
        )

    finally:
        db.close()


# CONSULTAR SERIES PROPIAS

@app.get(
    "/api/admin/series",
    response_model=list[SeriesResponse],
    tags=["Administracion de series"]
)
def list_admin_series(
    page: int = Query(default=1, ge=1),
    per_page: int = Query(default=20, ge=1, le=100),
    search: str | None = Query(default=None, max_length=100),
    active: bool | None = Query(default=None)
):

    db = SessionLocal()

    try:
        statement = select(Series).where(
            Series.source_type.in_(["own", "external"])
        )

        if search and search.strip():
            statement = statement.where(
                Series.title.ilike(f"%{search.strip()}%")
            )

        if active is not None:
            statement = statement.where(
                Series.is_active == active
            )

        statement = statement.order_by(Series.id.desc())

        statement = statement.offset(
            (page - 1) * per_page
        ).limit(per_page)

        return db.scalars(statement).all()

    except SQLAlchemyError:
        raise HTTPException(
            status_code=500,
            detail="No fue posible consultar las series propias."
        )

    finally:
        db.close()


# CONSULTAR UNA SERIE PROPIA

@app.get(
    "/api/admin/series/{series_id}",
    response_model=SeriesResponse,
    tags=["Administracion de series"]
)
def get_admin_series(series_id: int):

    db = SessionLocal()

    try:
        series = db.scalar(
            select(Series).where(
                Series.id == series_id,
                Series.source_type.in_(["own", "external"])
            )
        )

        if series is None:
            raise HTTPException(
                status_code=404,
                detail="Serie propia no encontrada."
            )

        return series

    finally:
        db.close()


# ACTUALIZAR SERIE PROPIA

@app.put(
    "/api/admin/series/{series_id}",
    response_model=SeriesResponse,
    tags=["Administracion de series"]
)
def update_admin_series(
    series_id: int,
    series_data: SeriesUpdate
):

    db = SessionLocal()

    try:
        series = db.scalar(
            select(Series).where(
                Series.id == series_id,
                Series.source_type.in_(["own", "external"])
            )
        )

        if series is None:
            raise HTTPException(
                status_code=404,
                detail="Serie propia no encontrada."
            )

        changes = series_data.model_dump(
            exclude_unset=True
        )

        for key, value in changes.items():
            setattr(series, key, value)

        # Se conservan las propiedades de una serie propia.

        db.commit()
        db.refresh(series)

        return series

    except HTTPException:
        db.rollback()
        raise

    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="No fue posible actualizar la serie."
        )

    finally:
        db.close()


# ELIMINAR SERIE PROPIA

@app.delete(
    "/api/admin/series/{series_id}",
    tags=["Administracion de series"]
)
def delete_admin_series(series_id: int):

    db = SessionLocal()

    try:
        series = db.scalar(
            select(Series).where(
                Series.id == series_id,
                Series.source_type.in_(["own", "external"])
            )
        )

        if series is None:
            raise HTTPException(
                status_code=404,
                detail="Serie propia no encontrada."
            )

        db.delete(series)
        db.commit()

        return {
            "success": True,
            "message": "Serie eliminada correctamente.",
            "series_id": series_id
        }

    except HTTPException:
        db.rollback()
        raise

    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="No fue posible eliminar la serie."
        )

    finally:
        db.close()


# ACTIVAR O DESACTIVAR SERIE PROPIA

@app.patch(
    "/api/admin/series/{series_id}/status",
    response_model=SeriesResponse,
    tags=["Administracion de series"]
)
def toggle_admin_series_status(series_id: int):

    db = SessionLocal()

    try:
        series = db.scalar(
            select(Series).where(
                Series.id == series_id,
                Series.source_type.in_(["own", "external"])
            )
        )

        if series is None:
            raise HTTPException(
                status_code=404,
                detail="Serie propia no encontrada."
            )

        series.is_active = not series.is_active

        db.commit()
        db.refresh(series)

        return series

    except HTTPException:
        db.rollback()
        raise

    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="No fue posible cambiar el estado de la serie."
        )

    finally:
        db.close()


# =========================================================
# HU-14: IMPORTAR SERIES DE FLASH TV A ALPHA+
# =========================================================

@app.post(
    "/api/admin/series/import/{provider_series_id}",
    status_code=201,
    tags=["Importacion de series"]
)
async def import_external_series(provider_series_id: int):

    db = SessionLocal()

    try:
        existing_series = db.scalar(
            select(Series).where(
                Series.provider_id == str(provider_series_id),
                Series.source_type == "external"
            )
        )

        if existing_series:
            raise HTTPException(
                status_code=409,
                detail="Esta serie ya fue importada a Alpha+."
            )

        data = await xtream_request(
            "get_series_info",
            {"series_id": provider_series_id}
        )

        if not isinstance(data, dict):
            raise HTTPException(
                status_code=502,
                detail="El proveedor devolvio un detalle de serie no valido."
            )

        info = data.get("info", {})

        if not isinstance(info, dict):
            info = {}

        provider_series = data.get("info", {})

        title = (
            provider_series.get("name")
            or provider_series.get("title")
        )

        if not title:
            raise HTTPException(
                status_code=502,
                detail="La serie del proveedor no tiene un titulo valido."
            )

        category_id = safe_int(
            provider_series.get("category_id")
        )

        new_series = Series(
            provider_id=str(provider_series_id),
            title=repair_mojibake_text(str(title))[:255],
            description=repair_mojibake_text(
                provider_series.get("plot")
            ),
            poster_url=(
                provider_series.get("cover")
                or provider_series.get("movie_image")
            ),
            year=extract_year(
                provider_series.get("releaseDate"),
                provider_series.get("year"),
                title
            ),
            rating=extract_rating(
                provider_series.get("rating"),
                provider_series.get("rating_5based")
            ),
            category_id=category_id,
            source_type="external",
            is_active=True
        )

        db.add(new_series)
        db.flush()

        seasons_data = data.get("episodes", {})

        if not isinstance(seasons_data, dict):
            seasons_data = {}

        seasons_by_number = {}
        imported_episodes = 0

        for season_key, episodes in seasons_data.items():

            season_number = safe_int(season_key)

            if season_number is None:
                continue

            if not isinstance(episodes, list):
                continue

            season = Season(
                provider_id=None,
                series_id=new_series.id,
                season_number=season_number,
                title=f"Temporada {season_number}"
            )

            db.add(season)
            db.flush()

            seasons_by_number[season_number] = season

            for episode_data in episodes:

                if not isinstance(episode_data, dict):
                    continue

                episode_title = (
                    episode_data.get("title")
                    or episode_data.get("name")
                )

                if not episode_title:
                    episode_title = (
                        f"Episodio {episode_data.get('episode_num', '')}"
                    ).strip()

                episode_info = episode_data.get("info", {})

                if not isinstance(episode_info, dict):
                    episode_info = {}

                duration = parse_duration_seconds(
                    episode_info.get("duration_secs")
                    or episode_info.get("duration")
                    or episode_data.get("duration")
                )

                episode_number = safe_int(
                    episode_data.get("episode_num"),
                    imported_episodes + 1
                )

                episode = Episode(
                    provider_id=(
                        str(episode_data.get("id"))
                        if episode_data.get("id") is not None
                        else None
                    ),
                    season_id=season.id,
                    title=repair_mojibake_text(
                        str(episode_title)
                    )[:255],
                    episode_number=episode_number,
                    description=repair_mojibake_text(
                        episode_info.get("plot")
                    ),
                    duration=duration,
                    source_url=None,
                    is_active=True
                )

                db.add(episode)
                imported_episodes += 1

        db.commit()
        db.refresh(new_series)

        return {
            "success": True,
            "message": "Serie importada correctamente a Alpha+.",
            "series": {
                "id": new_series.id,
                "provider_id": new_series.provider_id,
                "title": new_series.title,
                "description": new_series.description,
                "poster_url": new_series.poster_url,
                "year": new_series.year,
                "rating": new_series.rating,
                "category_id": new_series.category_id,
                "source_type": new_series.source_type,
                "is_active": new_series.is_active
            },
            "seasons_imported": len(seasons_by_number),
            "episodes_imported": imported_episodes
        }

    except HTTPException:
        db.rollback()
        raise

    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="No fue posible guardar la serie y sus episodios en Alpha+."
        )

    finally:
        db.close()
# =========================================================
# HU-14: CONSULTAR SERIES IMPORTADAS
# =========================================================

@app.get(
    "/api/admin/imported-series",
    response_model=list[SeriesResponse],
    tags=["Importacion de series"]
)
def list_imported_series(
    page: int = Query(default=1, ge=1),
    per_page: int = Query(default=20, ge=1, le=100),
    search: str | None = Query(default=None, max_length=100),
    active: bool | None = Query(default=None)
):

    db = SessionLocal()

    try:
        statement = select(Series).where(
            Series.source_type == "external"
        )

        if search and search.strip():
            statement = statement.where(
                Series.title.ilike(f"%{search.strip()}%")
            )

        if active is not None:
            statement = statement.where(
                Series.is_active == active
            )

        statement = statement.order_by(Series.id.desc())

        statement = statement.offset(
            (page - 1) * per_page
        ).limit(per_page)

        return db.scalars(statement).all()

    except SQLAlchemyError:
        raise HTTPException(
            status_code=500,
            detail="No fue posible consultar las series importadas."
        )

    finally:
        db.close()


# =========================================================
# HU-14: CONSULTAR DETALLE DE SERIE IMPORTADA
# =========================================================

@app.get(
    "/api/admin/imported-series/{series_id}",
    tags=["Importacion de series"]
)
def get_imported_series_details(series_id: int):

    db = SessionLocal()

    try:
        imported_series = db.scalar(
            select(Series)
            .options(
                selectinload(Series.seasons).selectinload(Season.episodes)
            )
            .where(
                Series.id == series_id,
                Series.source_type == "external"
            )
        )

        if imported_series is None:
            raise HTTPException(
                status_code=404,
                detail="Serie importada no encontrada."
            )

        return {
            "id": imported_series.id,
            "provider_id": imported_series.provider_id,
            "title": imported_series.title,
            "description": imported_series.description,
            "poster_url": imported_series.poster_url,
            "year": imported_series.year,
            "rating": imported_series.rating,
            "category_id": imported_series.category_id,
            "source_type": imported_series.source_type,
            "is_active": imported_series.is_active,
            "seasons": [
                {
                    "id": season.id,
                    "provider_id": season.provider_id,
                    "season_number": season.season_number,
                    "title": season.title,
                    "episodes": [
                        {
                            "id": episode.id,
                            "provider_id": episode.provider_id,
                            "title": episode.title,
                            "episode_number": episode.episode_number,
                            "description": episode.description,
                            "duration": episode.duration,
                            "is_active": episode.is_active
                        }
                        for episode in sorted(
                            season.episodes,
                            key=lambda item: item.episode_number
                        )
                    ]
                }
                for season in sorted(
                    imported_series.seasons,
                    key=lambda item: item.season_number
                )
            ]
        }

    except HTTPException:
        raise

    except SQLAlchemyError:
        raise HTTPException(
            status_code=500,
            detail="No fue posible consultar el detalle de la serie importada."
        )

    finally:
        db.close()


# =========================================================
# HU-14: ACTIVAR O DESACTIVAR SERIE IMPORTADA
# =========================================================

@app.patch(
    "/api/admin/imported-series/{series_id}/status",
    response_model=SeriesResponse,
    tags=["Importacion de series"]
)
def toggle_imported_series_status(series_id: int):

    db = SessionLocal()

    try:
        imported_series = db.scalar(
            select(Series).where(
                Series.id == series_id,
                Series.source_type == "external"
            )
        )

        if imported_series is None:
            raise HTTPException(
                status_code=404,
                detail="Serie importada no encontrada."
            )

        imported_series.is_active = not imported_series.is_active

        db.commit()
        db.refresh(imported_series)

        return imported_series

    except HTTPException:
        db.rollback()
        raise

    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="No fue posible cambiar el estado de la serie."
        )

    finally:
        db.close()


# =========================================================
# HU-15: CANALES - CATALOGO EXTERNO
# =========================================================

@app.get("/api/catalog/channels", tags=["Canales"])
async def get_channels():

    data = await xtream_request("get_live_streams")

    if not isinstance(data, list):
        raise HTTPException(
            status_code=502,
            detail="El proveedor devolvio un catalogo de canales no valido."
        )

    return sanitize_provider_data(data)


@app.get("/api/catalog/channels/categories", tags=["Canales"])
async def get_channel_categories():

    data = await xtream_request("get_live_categories")

    return sanitize_provider_data(data)


# =========================================================
# HU-17: PROGRAMACION EPG - CATALOGO EXTERNO
# =========================================================

@app.get(
    "/api/catalog/channels/{stream_id}/epg",
    tags=["Programacion EPG"]
)
async def get_channel_epg(
    stream_id: int,
    limit: int = Query(default=4, ge=1, le=20)
):

    data = await xtream_request(
        "get_short_epg",
        {
            "stream_id": stream_id,
            "limit": limit
        }
    )

    if not isinstance(data, dict):
        raise HTTPException(
            status_code=502,
            detail="El proveedor devolvio una respuesta EPG no valida."
        )

    listings = data.get("epg_listings", [])

    if not isinstance(listings, list):
        raise HTTPException(
            status_code=502,
            detail="La lista de programacion EPG no es valida."
        )

    for program in listings:

        if isinstance(program, dict):

            program["title"] = decode_base64_text(
                program.get("title")
            )

            program["description"] = decode_base64_text(
                program.get("description")
            )

    return {
        "epg_listings": listings
    }

# =========================================================
# HU-14: ADMINISTRACION DE TEMPORADAS Y EPISODIOS
# =========================================================

class SeasonCreate(BaseModel):
    season_number: int = Field(ge=1)
    title: str | None = Field(default=None, max_length=255)


class SeasonUpdate(BaseModel):
    season_number: int | None = Field(default=None, ge=1)
    title: str | None = Field(default=None, max_length=255)


class EpisodeCreate(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    episode_number: int = Field(ge=1)
    description: str | None = None
    duration: int | None = Field(default=None, ge=1)
    source_url: str | None = None


class EpisodeUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    episode_number: int | None = Field(default=None, ge=1)
    description: str | None = None
    duration: int | None = Field(default=None, ge=1)
    source_url: str | None = None
    is_active: bool | None = None


def get_own_series_or_404(db, series_id: int):
    series = db.scalar(
        select(Series).where(
            Series.id == series_id,
            Series.source_type.in_(["own", "external"])
        )
    )

    if series is None:
        raise HTTPException(
            status_code=404,
            detail="Serie propia no encontrada."
        )

    return series


def get_season_or_404(db, season_id: int):
    season = db.get(Season, season_id)

    if season is None:
        raise HTTPException(
            status_code=404,
            detail="Temporada no encontrada."
        )

    get_own_series_or_404(db, season.series_id)
    return season


def get_episode_or_404(db, episode_id: int):
    episode = db.get(Episode, episode_id)

    if episode is None:
        raise HTTPException(
            status_code=404,
            detail="Episodio no encontrado."
        )

    get_season_or_404(db, episode.season_id)
    return episode


# =========================================================
# CREAR TEMPORADA
# =========================================================

@app.post(
    "/api/admin/series/{series_id}/seasons",
    response_model=SeasonResponse,
    status_code=201,
    tags=["Administracion de temporadas"]
)
def create_admin_season(series_id: int, payload: SeasonCreate):
    db = SessionLocal()

    try:
        get_own_series_or_404(db, series_id)

        existing = db.scalar(
            select(Season).where(
                Season.series_id == series_id,
                Season.season_number == payload.season_number
            )
        )

        if existing:
            raise HTTPException(
                status_code=409,
                detail="Esta temporada ya existe en la serie."
            )

        season = Season(
            series_id=series_id,
            season_number=payload.season_number,
            title=payload.title,
            provider_id=None
        )

        db.add(season)
        db.commit()
        db.refresh(season)

        return season

    except HTTPException:
        db.rollback()
        raise

    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="No fue posible crear la temporada."
        )

    finally:
        db.close()


# =========================================================
# LISTAR TEMPORADAS DE UNA SERIE
# =========================================================

@app.get(
    "/api/admin/series/{series_id}/seasons",
    response_model=list[SeasonResponse],
    tags=["Administracion de temporadas"]
)
def list_admin_seasons(series_id: int):
    db = SessionLocal()

    try:
        get_own_series_or_404(db, series_id)

        return db.scalars(
            select(Season)
            .where(Season.series_id == series_id)
            .order_by(Season.season_number)
        ).all()

    finally:
        db.close()


# =========================================================
# ACTUALIZAR TEMPORADA
# =========================================================

@app.put(
    "/api/admin/seasons/{season_id}",
    response_model=SeasonResponse,
    tags=["Administracion de temporadas"]
)
def update_admin_season(season_id: int, payload: SeasonUpdate):
    db = SessionLocal()

    try:
        season = get_season_or_404(db, season_id)
        changes = payload.model_dump(exclude_unset=True)

        if "season_number" in changes and changes["season_number"] is None:
            raise HTTPException(
                status_code=422,
                detail="El numero de temporada no puede ser nulo."
            )

        new_number = changes.get(
            "season_number",
            season.season_number
        )

        duplicate = db.scalar(
            select(Season).where(
                Season.series_id == season.series_id,
                Season.season_number == new_number,
                Season.id != season_id
            )
        )

        if duplicate:
            raise HTTPException(
                status_code=409,
                detail="Ya existe otra temporada con ese numero."
            )

        for key, value in changes.items():
            setattr(season, key, value)

        db.commit()
        db.refresh(season)

        return season

    except HTTPException:
        db.rollback()
        raise

    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="No fue posible actualizar la temporada."
        )

    finally:
        db.close()


# =========================================================
# ELIMINAR TEMPORADA
# =========================================================

@app.delete(
    "/api/admin/seasons/{season_id}",
    tags=["Administracion de temporadas"]
)
def delete_admin_season(season_id: int):
    db = SessionLocal()

    try:
        season = get_season_or_404(db, season_id)

        db.delete(season)
        db.commit()

        return {
            "success": True,
            "message": "Temporada eliminada correctamente.",
            "season_id": season_id
        }

    except HTTPException:
        db.rollback()
        raise

    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="No fue posible eliminar la temporada."
        )

    finally:
        db.close()


# =========================================================
# CREAR EPISODIO
# =========================================================

@app.post(
    "/api/admin/seasons/{season_id}/episodes",
    response_model=EpisodeResponse,
    status_code=201,
    tags=["Administracion de episodios"]
)
def create_admin_episode(season_id: int, payload: EpisodeCreate):
    db = SessionLocal()

    try:
        get_season_or_404(db, season_id)

        existing = db.scalar(
            select(Episode).where(
                Episode.season_id == season_id,
                Episode.episode_number == payload.episode_number
            )
        )

        if existing:
            raise HTTPException(
                status_code=409,
                detail="Este episodio ya existe en la temporada."
            )

        episode = Episode(
            provider_id=None,
            season_id=season_id,
            title=payload.title,
            episode_number=payload.episode_number,
            description=payload.description,
            duration=payload.duration,
            source_url=payload.source_url,
            is_active=True
        )

        db.add(episode)
        db.commit()
        db.refresh(episode)

        return episode

    except HTTPException:
        db.rollback()
        raise

    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="No fue posible crear el episodio."
        )

    finally:
        db.close()


# =========================================================
# LISTAR EPISODIOS DE UNA TEMPORADA
# =========================================================

@app.get(
    "/api/admin/seasons/{season_id}/episodes",
    response_model=list[EpisodeResponse],
    tags=["Administracion de episodios"]
)
def list_admin_episodes(season_id: int):
    db = SessionLocal()

    try:
        get_season_or_404(db, season_id)

        return db.scalars(
            select(Episode)
            .where(Episode.season_id == season_id)
            .order_by(Episode.episode_number)
        ).all()

    finally:
        db.close()


# =========================================================
# ACTUALIZAR EPISODIO
# =========================================================

@app.put(
    "/api/admin/episodes/{episode_id}",
    response_model=EpisodeResponse,
    tags=["Administracion de episodios"]
)
def update_admin_episode(episode_id: int, payload: EpisodeUpdate):
    db = SessionLocal()

    try:
        episode = get_episode_or_404(db, episode_id)
        changes = payload.model_dump(exclude_unset=True)

        if "title" in changes and changes["title"] is None:
            raise HTTPException(
                status_code=422,
                detail="El titulo no puede ser nulo."
            )

        if "episode_number" in changes and changes["episode_number"] is None:
            raise HTTPException(
                status_code=422,
                detail="El numero de episodio no puede ser nulo."
            )

        new_number = changes.get(
            "episode_number",
            episode.episode_number
        )

        duplicate = db.scalar(
            select(Episode).where(
                Episode.season_id == episode.season_id,
                Episode.episode_number == new_number,
                Episode.id != episode_id
            )
        )

        if duplicate:
            raise HTTPException(
                status_code=409,
                detail="Ya existe otro episodio con ese numero."
            )

        for key, value in changes.items():
            setattr(episode, key, value)

        db.commit()
        db.refresh(episode)

        return episode

    except HTTPException:
        db.rollback()
        raise

    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="No fue posible actualizar el episodio."
        )

    finally:
        db.close()


# =========================================================
# ELIMINAR EPISODIO
# =========================================================

@app.delete(
    "/api/admin/episodes/{episode_id}",
    tags=["Administracion de episodios"]
)
def delete_admin_episode(episode_id: int):
    db = SessionLocal()

    try:
        episode = get_episode_or_404(db, episode_id)

        db.delete(episode)
        db.commit()

        return {
            "success": True,
            "message": "Episodio eliminado correctamente.",
            "episode_id": episode_id
        }

    except HTTPException:
        db.rollback()
        raise

    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="No fue posible eliminar el episodio."
        )

    finally:
        db.close()



# =========================================================
# HU-15: ADMINISTRACION DE CANALES PROPIOS
# =========================================================
from pydantic import BaseModel, Field, ConfigDict

class ChannelCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    logo_url: Optional[str] = None
    category_id: Optional[int] = None
    source_url: Optional[str] = None

class ChannelUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=255)
    logo_url: Optional[str] = None
    category_id: Optional[int] = None
    source_url: Optional[str] = None
    is_active: Optional[bool] = None
    model_config = ConfigDict(extra="forbid")

class ChannelResponse(BaseModel):
    id: int
    provider_id: Optional[str]
    name: str
    logo_url: Optional[str]
    category_id: Optional[int]
    source_type: str
    is_active: bool
    model_config = ConfigDict(from_attributes=True)

@app.get("/api/admin/channels", tags=["Administracion de canales"])
def admin_channels(search: str = "", status: Optional[str] = None):
    db = SessionLocal()
    try:
        q = select(Channel).where(Channel.source_type == "own")
        if search.strip(): q = q.where(Channel.name.ilike(f"%{search.strip()}%"))
        if status == "active": q = q.where(Channel.is_active.is_(True))
        if status == "inactive": q = q.where(Channel.is_active.is_(False))
        return db.scalars(q.order_by(Channel.name)).all()
    finally: db.close()

@app.post("/api/admin/channels", response_model=ChannelResponse, status_code=201, tags=["Administracion de canales"])
def create_admin_channel(payload: ChannelCreate):
    db = SessionLocal()
    try:
        item = Channel(**payload.model_dump(), source_type="own", provider_id=None, is_active=True)
        db.add(item); db.commit(); db.refresh(item); return item
    except Exception:
        db.rollback(); raise
    finally: db.close()

@app.put("/api/admin/channels/{channel_id}", response_model=ChannelResponse, tags=["Administracion de canales"])
def update_admin_channel(channel_id: int, payload: ChannelUpdate):
    db = SessionLocal()
    try:
        item = db.scalar(select(Channel).where(Channel.id == channel_id, Channel.source_type == "own"))
        if not item: raise HTTPException(404, "Canal propio no encontrado")
        for key, value in payload.model_dump(exclude_unset=True).items(): setattr(item, key, value)
        db.commit(); db.refresh(item); return item
    finally: db.close()

@app.delete("/api/admin/channels/{channel_id}", status_code=204, tags=["Administracion de canales"])
def delete_admin_channel(channel_id: int):
    db = SessionLocal()
    try:
        item = db.scalar(select(Channel).where(Channel.id == channel_id, Channel.source_type == "own"))
        if not item: raise HTTPException(404, "Canal propio no encontrado")
        # Evitar borrar programas EPG relacionados silenciosamente.
        if db.scalar(select(func.count()).select_from(EPGProgram).where(EPGProgram.channel_id == channel_id)):
            raise HTTPException(409, "El canal tiene programaciÃ³n EPG; elimine primero sus programas")
        db.delete(item); db.commit(); return None
    finally: db.close()

@app.patch("/api/admin/channels/{channel_id}/status", response_model=ChannelResponse, tags=["Administracion de canales"])
def toggle_admin_channel(channel_id: int):
    db = SessionLocal()
    try:
        item = db.scalar(select(Channel).where(Channel.id == channel_id, Channel.source_type == "own"))
        if not item: raise HTTPException(404, "Canal propio no encontrado")
        item.is_active = not item.is_active; db.commit(); db.refresh(item); return item
    finally: db.close()


# =========================================================
# HU-16: USUARIOS Y SUSCRIPCIONES
# =========================================================
class UserCreate(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    email: str = Field(min_length=5, max_length=255)
    password: str = Field(min_length=8, max_length=128)
    role: str = "cliente"

class UserUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    email: Optional[str] = None
    password: Optional[str] = Field(default=None, min_length=8, max_length=128)
    role: Optional[str] = None
    is_active: Optional[bool] = None
    model_config = ConfigDict(extra="forbid")

class SubscriptionCreate(BaseModel):
    plan_name: str = Field(min_length=2, max_length=100)
    start_date: datetime
    end_date: Optional[datetime] = None
    status: str = "activa"

class SubscriptionUpdate(BaseModel):
    plan_name: Optional[str] = None
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    status: Optional[str] = None
    model_config = ConfigDict(extra="forbid")

class SubscriptionResponse(BaseModel):
    id: int
    user_id: int
    plan_name: str
    start_date: datetime
    end_date: Optional[datetime]
    status: str
    model_config = ConfigDict(from_attributes=True)

class UserResponse(BaseModel):
    id: int
    name: str
    email: str
    role: str
    is_active: bool
    created_at: datetime
    subscriptions: list[SubscriptionResponse] = []
    model_config = ConfigDict(from_attributes=True)

ALLOWED_ROLES = {"administrador", "gerente", "empleado", "cliente"}
ALLOWED_SUBSCRIPTION_STATES = {"activa", "vencida", "cancelada", "pendiente"}
def password_digest(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 240000).hex()
    return f"pbkdf2_sha256$240000${salt}${digest}"

@app.get("/api/admin/users", response_model=list[UserResponse], tags=["Usuarios y suscripciones"])
def admin_users(search: str = "", role: Optional[str] = None, status: Optional[str] = None):
    db = SessionLocal()
    try:
        q = select(User).options(selectinload(User.subscriptions))
        if search.strip(): q = q.where((User.name.ilike(f"%{search.strip()}%")) | (User.email.ilike(f"%{search.strip()}%")))
        if role: q = q.where(User.role == role)
        if status == "active": q = q.where(User.is_active.is_(True))
        if status == "inactive": q = q.where(User.is_active.is_(False))
        return db.scalars(q.order_by(User.id.desc())).all()
    finally: db.close()

@app.post("/api/admin/users", response_model=UserResponse, status_code=201, tags=["Usuarios y suscripciones"])
def create_admin_user(payload: UserCreate):
    db = SessionLocal()
    try:
        if payload.role not in ALLOWED_ROLES: raise HTTPException(422, "Rol no permitido")
        if db.scalar(select(User).where(func.lower(User.email) == payload.email.lower())): raise HTTPException(409, "El correo ya estÃ¡ registrado")
        item = User(name=payload.name.strip(), email=payload.email.strip().lower(), password_hash=password_digest(payload.password), role=payload.role)
        db.add(item); db.commit(); db.refresh(item)
        return db.scalar(select(User).options(selectinload(User.subscriptions)).where(User.id == item.id))
    finally: db.close()

@app.put("/api/admin/users/{user_id}", response_model=UserResponse, tags=["Usuarios y suscripciones"])
def update_admin_user(user_id: int, payload: UserUpdate):
    db = SessionLocal()
    try:
        item = db.get(User, user_id)
        if not item: raise HTTPException(404, "Usuario no encontrado")
        changes = payload.model_dump(exclude_unset=True)
        if "role" in changes and changes["role"] not in ALLOWED_ROLES: raise HTTPException(422, "Rol no permitido")
        if "email" in changes and changes["email"]:
            changes["email"] = changes["email"].strip().lower()
            duplicate = db.scalar(select(User).where(func.lower(User.email) == changes["email"], User.id != user_id))
            if duplicate: raise HTTPException(409, "El correo ya estÃ¡ registrado")
        if changes.get("password"):
            changes["password_hash"] = password_digest(changes.pop("password"))
        else: changes.pop("password", None)
        for key, value in changes.items(): setattr(item, key, value)
        db.commit()
        return db.scalar(select(User).options(selectinload(User.subscriptions)).where(User.id == user_id))
    finally: db.close()

@app.delete("/api/admin/users/{user_id}", status_code=204, tags=["Usuarios y suscripciones"])
def delete_admin_user(user_id: int):
    db = SessionLocal()
    try:
        item = db.get(User, user_id)
        if not item: raise HTTPException(404, "Usuario no encontrado")
        db.delete(item); db.commit(); return None
    finally: db.close()

@app.patch("/api/admin/users/{user_id}/status", response_model=UserResponse, tags=["Usuarios y suscripciones"])
def toggle_admin_user(user_id: int):
    db = SessionLocal()
    try:
        item = db.scalar(select(User).options(selectinload(User.subscriptions)).where(User.id == user_id))
        if not item: raise HTTPException(404, "Usuario no encontrado")
        item.is_active = not item.is_active; db.commit(); db.refresh(item); return item
    finally: db.close()

@app.post("/api/admin/users/{user_id}/subscriptions", response_model=SubscriptionResponse, status_code=201, tags=["Usuarios y suscripciones"])
def create_subscription(user_id: int, payload: SubscriptionCreate):
    db = SessionLocal()
    try:
        if not db.get(User, user_id): raise HTTPException(404, "Usuario no encontrado")
        if payload.status not in ALLOWED_SUBSCRIPTION_STATES: raise HTTPException(422, "Estado de suscripciÃ³n no permitido")
        if payload.end_date and payload.end_date <= payload.start_date: raise HTTPException(422, "La fecha final debe ser posterior a la inicial")
        item = Subscription(user_id=user_id, **payload.model_dump()); db.add(item); db.commit(); db.refresh(item); return item
    finally: db.close()

@app.put("/api/admin/subscriptions/{subscription_id}", response_model=SubscriptionResponse, tags=["Usuarios y suscripciones"])
def update_subscription(subscription_id: int, payload: SubscriptionUpdate):
    db = SessionLocal()
    try:
        item = db.get(Subscription, subscription_id)
        if not item: raise HTTPException(404, "SuscripciÃ³n no encontrada")
        changes = payload.model_dump(exclude_unset=True)
        if changes.get("status") and changes["status"] not in ALLOWED_SUBSCRIPTION_STATES: raise HTTPException(422, "Estado no permitido")
        start = changes.get("start_date", item.start_date); end = changes.get("end_date", item.end_date)
        if end and end <= start: raise HTTPException(422, "La fecha final debe ser posterior a la inicial")
        for key, value in changes.items(): setattr(item, key, value)
        db.commit(); db.refresh(item); return item
    finally: db.close()

@app.delete("/api/admin/subscriptions/{subscription_id}", status_code=204, tags=["Usuarios y suscripciones"])
def delete_subscription(subscription_id: int):
    db = SessionLocal()
    try:
        item = db.get(Subscription, subscription_id)
        if not item: raise HTTPException(404, "SuscripciÃ³n no encontrada")
        db.delete(item); db.commit(); return None
    finally: db.close()


# =========================================================
# HU-17: ADMINISTRACION DE PROGRAMACION EPG
# =========================================================
class EPGCreate(BaseModel):
    channel_id: int
    title: str = Field(min_length=1, max_length=255)
    description: Optional[str] = None
    start_time: datetime
    end_time: datetime

class EPGUpdate(BaseModel):
    channel_id: Optional[int] = None
    title: Optional[str] = Field(default=None, min_length=1, max_length=255)
    description: Optional[str] = None
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    model_config = ConfigDict(extra="forbid")

class EPGResponse(BaseModel):
    id: int
    channel_id: int
    title: str
    description: Optional[str]
    start_time: datetime
    end_time: datetime
    model_config = ConfigDict(from_attributes=True)

def validate_epg(db, channel_id, start_time, end_time, current_id=None):
    channel = db.get(Channel, channel_id)
    if not channel or channel.source_type != "own": raise HTTPException(404, "Canal propio no encontrado")
    if end_time <= start_time: raise HTTPException(422, "La hora final debe ser posterior a la inicial")
    q = select(EPGProgram).where(EPGProgram.channel_id == channel_id, EPGProgram.start_time < end_time, EPGProgram.end_time > start_time)
    if current_id: q = q.where(EPGProgram.id != current_id)
    if db.scalar(q): raise HTTPException(409, "El horario se traslapa con otro programa del canal")

@app.get("/api/admin/epg", response_model=list[EPGResponse], tags=["Programacion EPG"])
def admin_epg(channel_id: Optional[int] = None, date: Optional[str] = None):
    db = SessionLocal()
    try:
        q = select(EPGProgram).join(Channel).where(Channel.source_type == "own")
        if channel_id: q = q.where(EPGProgram.channel_id == channel_id)
        if date:
            try: day = datetime.fromisoformat(date).date()
            except ValueError: raise HTTPException(422, "Fecha invÃ¡lida. Use YYYY-MM-DD")
            from datetime import time, timedelta
            q = q.where(EPGProgram.start_time < datetime.combine(day + timedelta(days=1), time.min), EPGProgram.end_time > datetime.combine(day, time.min))
        return db.scalars(q.order_by(EPGProgram.start_time)).all()
    finally: db.close()

@app.post("/api/admin/epg", response_model=EPGResponse, status_code=201, tags=["Programacion EPG"])
def create_epg(payload: EPGCreate):
    db = SessionLocal()
    try:
        validate_epg(db, payload.channel_id, payload.start_time, payload.end_time)
        item = EPGProgram(**payload.model_dump()); db.add(item); db.commit(); db.refresh(item); return item
    finally: db.close()

@app.put("/api/admin/epg/{program_id}", response_model=EPGResponse, tags=["Programacion EPG"])
def update_epg(program_id: int, payload: EPGUpdate):
    db = SessionLocal()
    try:
        item = db.get(EPGProgram, program_id)
        if not item: raise HTTPException(404, "Programa EPG no encontrado")
        changes = payload.model_dump(exclude_unset=True)
        channel_id = changes.get("channel_id", item.channel_id); start = changes.get("start_time", item.start_time); end = changes.get("end_time", item.end_time)
        validate_epg(db, channel_id, start, end, program_id)
        for key, value in changes.items(): setattr(item, key, value)
        db.commit(); db.refresh(item); return item
    finally: db.close()

@app.delete("/api/admin/epg/{program_id}", status_code=204, tags=["Programacion EPG"])
def delete_epg(program_id: int):
    db = SessionLocal()
    try:
        item = db.get(EPGProgram, program_id)
        if not item: raise HTTPException(404, "Programa EPG no encontrado")
        db.delete(item); db.commit(); return None
    finally: db.close()



