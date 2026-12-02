from pydantic import BaseModel, Field


class LibroBase(BaseModel):
    titulo: str = Field(..., min_length=3, max_length=100)
    autor: str = Field(..., min_length=3, max_length=60)
    anio: int = Field(..., ge=1000, le=2100)
    disponible: bool = True


class LibroCreate(LibroBase):
    pass


class LibroUpdate(LibroBase):
    pass


class LibroPatch(BaseModel):
    titulo: str | None = Field(default=None, min_length=3, max_length=100)
    autor: str | None = Field(default=None, min_length=3, max_length=60)
    anio: int | None = Field(default=None, ge=1000, le=2100)
    disponible: bool | None = Field(default=None)


class Libro(LibroBase):
    id: int