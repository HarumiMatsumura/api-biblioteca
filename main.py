import logging
from typing import Annotated

from fastapi import FastAPI, HTTPException, Query, Response, status

from datos import AlmacenLibros
from schemas import Libro, LibroCreate, LibroPatch, LibroUpdate

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("biblioteca.api")

app = FastAPI(title="API de la Biblioteca", version="1.0.0")
almacen = AlmacenLibros()


@app.get("/", summary="Mensaje de bienvenida")
def raiz() -> dict[str, str]:
    """Devuelve el mensaje inicial de la API."""
    logger.info("Consulta al endpoint raíz /")
    return {"mensaje": "API de la biblioteca"}


@app.get("/libros/buscar", response_model=list[Libro], summary="Buscar libros por texto")
def buscar_libros(
    texto: Annotated[str, Query(min_length=1, description="Texto a buscar en título o autor")],
) -> list[Libro]:
    """Busca libros cuyo título o autor contenga el texto indicado (insensible a mayúsculas)."""
    termino = texto.strip().lower()
    coincidencias = [
        libro
        for libro in almacen.obtener_todos()
        if termino in libro["titulo"].lower() or termino in libro["autor"].lower()
    ]
    logger.info("Búsqueda con texto='%s': %d resultados", texto, len(coincidencias))
    return [Libro(**libro) for libro in coincidencias]


@app.get("/libros/estadisticas", summary="Estadísticas de libros")
def obtener_estadisticas() -> dict[str, int]:
    """Devuelve el total de libros, cuántos están disponibles y cuántos prestados."""
    libros = almacen.obtener_todos()
    total = len(libros)
    disponibles = sum(1 for libro in libros if libro["disponible"] is True)
    prestados = total - disponibles
    logger.info(
        "Estadísticas solicitadas: total=%d, disponibles=%d, prestados=%d",
        total,
        disponibles,
        prestados,
    )
    return {
        "total": total,
        "disponibles": disponibles,
        "prestados": prestados,
    }


@app.get("/libros", response_model=list[Libro], summary="Listar libros con filtros y paginación")
def listar_libros(
    autor: str | None = Query(default=None, description="Filtrar por autor exacto (sin mayúsculas)"),
    disponible: bool | None = Query(default=None, description="Filtrar por disponibilidad"),
    desde: int = Query(default=0, ge=0, description="Cantidad de libros a saltear"),
    limite: int = Query(default=100, ge=1, description="Cantidad máxima de libros a devolver"),
) -> list[Libro]:
    """Lista los libros ordenados por id, aplicando filtros y luego paginación."""
    resultados = almacen.obtener_todos()

    if autor is not None:
        autor_buscado = autor.strip().lower()
        resultados = [
            libro for libro in resultados if libro["autor"].strip().lower() == autor_buscado
        ]

    if disponible is not None:
        resultados = [libro for libro in resultados if libro["disponible"] is disponible]

    paginados = resultados[desde : desde + limite]
    return [Libro(**libro) for libro in paginados]


@app.post(
    "/libros",
    response_model=Libro,
    status_code=status.HTTP_201_CREATED,
    summary="Crear un libro",
)
def crear_libro(payload: LibroCreate) -> Libro:
    """Crea un nuevo libro y lo persiste en disco. Devuelve 409 si ya existe título + autor."""
    if almacen.existe_duplicado(payload.titulo, payload.autor):
        logger.warning(
            "Intento de crear libro duplicado: titulo='%s', autor='%s'",
            payload.titulo,
            payload.autor,
        )
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ya existe un libro con el mismo título y autor.",
        )

    creado = almacen.crear(payload.model_dump())
    logger.info("Libro creado con id=%d", creado["id"])
    return Libro(**creado)


@app.get("/libros/{libro_id}", response_model=Libro, summary="Obtener un libro por ID")
def obtener_libro(libro_id: int) -> Libro:
    """Devuelve un libro por su ID o 404 si no existe."""
    libro = almacen.buscar_por_id(libro_id)
    if libro is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Libro no encontrado.",
        )
    return Libro(**libro)


@app.put("/libros/{libro_id}", response_model=Libro, summary="Reemplazar un libro por ID")
def reemplazar_libro(libro_id: int, payload: LibroUpdate) -> Libro:
    """Reemplaza todos los campos de un libro existente."""
    if almacen.buscar_por_id(libro_id) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Libro no encontrado.",
        )

    actualizado = almacen.reemplazar(libro_id, payload.model_dump())
    assert actualizado is not None
    logger.info("Libro reemplazado con id=%d", libro_id)
    return Libro(**actualizado)


@app.patch("/libros/{libro_id}", response_model=Libro, summary="Actualizar parcialmente un libro")
def actualizar_libro(libro_id: int, payload: LibroPatch) -> Libro:
    """Actualiza solo los campos enviados en el cuerpo de la petición."""
    libro_existente = almacen.buscar_por_id(libro_id)
    if libro_existente is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Libro no encontrado.",
        )

    cambios = payload.model_dump(exclude_unset=True)
    actualizado = almacen.actualizar_parcial(libro_id, cambios)
    assert actualizado is not None
    logger.info("Libro actualizado parcialmente con id=%d", libro_id)
    return Libro(**actualizado)


@app.delete(
    "/libros/{libro_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Eliminar un libro por ID",
)
def eliminar_libro(libro_id: int) -> Response:
    """Elimina un libro existente y devuelve 204 sin cuerpo."""
    eliminado = almacen.eliminar(libro_id)
    if not eliminado:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Libro no encontrado.",
        )
    logger.info("Libro eliminado con id=%d", libro_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@app.post("/libros/{libro_id}/prestar", response_model=Libro, summary="Prestar un libro")
def prestar_libro(libro_id: int) -> Libro:
    """Marca un libro como no disponible (disponible=False). Devuelve 409 si ya estaba prestado."""
    libro = almacen.buscar_por_id(libro_id)
    if libro is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Libro no encontrado.",
        )
    if libro["disponible"] is False:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="El libro ya se encuentra prestado.",
        )

    actualizado = almacen.actualizar_parcial(libro_id, {"disponible": False})
    assert actualizado is not None
    logger.info("Libro prestado con id=%d", libro_id)
    return Libro(**actualizado)


@app.post("/libros/{libro_id}/devolver", response_model=Libro, summary="Devolver un libro")
def devolver_libro(libro_id: int) -> Libro:
    """Marca un libro como disponible (disponible=True). Devuelve 409 si ya estaba disponible."""
    libro = almacen.buscar_por_id(libro_id)
    if libro is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Libro no encontrado.",
        )
    if libro["disponible"] is True:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="El libro ya se encuentra disponible.",
        )

    actualizado = almacen.actualizar_parcial(libro_id, {"disponible": True})
    assert actualizado is not None
    logger.info("Libro devuelto con id=%d", libro_id)
    return Libro(**actualizado)