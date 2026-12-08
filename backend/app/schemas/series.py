from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


# =========================================================
# SERIES
# =========================================================

class SeriesCreate(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    description: Optional[str] = None
    poster_url: Optional[str] = None
    year: Optional[int] = Field(default=None, ge=1900, le=2100)
    rating: Optional[float] = Field(default=None, ge=0, le=10)
    category_id: Optional[int] = None
    source_type: str = "own"


class SeriesUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=255)
    description: Optional[str] = None
    poster_url: Optional[str] = None
    year: Optional[int] = Field(default=None, ge=1900, le=2100)
    rating: Optional[float] = Field(default=None, ge=0, le=10)
    category_id: Optional[int] = None
    is_active: Optional[bool] = None

    model_config = ConfigDict(extra="forbid")


class SeriesResponse(BaseModel):
    id: int
    provider_id: Optional[str]
    title: str
    description: Optional[str]
    poster_url: Optional[str]
    year: Optional[int]
    rating: Optional[float]
    category_id: Optional[int]
    source_type: str
    is_active: bool

    model_config = ConfigDict(from_attributes=True)


# =========================================================
# TEMPORADAS
# =========================================================

class SeasonResponse(BaseModel):
    id: int
    provider_id: Optional[str]
    series_id: int
    season_number: int
    title: Optional[str]

    model_config = ConfigDict(from_attributes=True)


# =========================================================
# EPISODIOS
# =========================================================

class EpisodeResponse(BaseModel):
    id: int
    provider_id: Optional[str]
    season_id: int
    title: str
    episode_number: int
    description: Optional[str]
    duration: Optional[int]
    is_active: bool

    model_config = ConfigDict(from_attributes=True)
