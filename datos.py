import json
import logging
from pathlib import Path

logger = logging.getLogger("biblioteca.datos")

RUTA_DATOS = Path(__file__).resolve().parent / "datos" / "libros.json"


class AlmacenLibros:
    def __init__(self, ruta: Path = RUTA_DATOS) -> None:
        self.ruta = ruta
        self.libros: list[dict] = []
        self.siguiente_id: int = 1
        self.cargar()

    def cargar(self) -> None:
        if not self.ruta.exists():
            logger.info("Archivo de datos no encontrado en %s; iniciando vacío.", self.ruta)
            self.libros = []
            self.siguiente_id = 1
            return

        try:
            contenido = self.ruta.read_text(encoding="utf-8").strip()
            if not contenido:
                logger.warning("Archivo de datos vacío en %s; iniciando vacío.", self.ruta)
                self.libros = []
                self.siguiente_id = 1
                return

            data = json.loads(contenido)
            if not isinstance(data, list):
                logger.warning("Formato JSON inesperado en %s; iniciando vacío.", self.ruta)
                self.libros = []
                self.siguiente_id = 1
                return

            libros_validos: list[dict] = []
            for item in data:
                if isinstance(item, dict) and "id" in item:
                    libros_validos.append(item)

            libros_validos.sort(key=lambda x: x["id"])
            self.libros = libros_validos

            if self.libros:
                mayor_id = max(libro["id"] for libro in self.libros)
                self.siguiente_id = mayor_id + 1
            else:
                self.siguiente_id = 1

            logger.info("Cargados %d libros. Próximo ID: %d", len(self.libros), self.siguiente_id)
        except (OSError, json.JSONDecodeError, KeyError, TypeError) as exc:
            logger.error("Error al leer %s (%s); iniciando con lista vacía.", self.ruta, exc)
            self.libros = []
            self.siguiente_id = 1

    def guardar(self) -> None:
        self.ruta.parent.mkdir(parents=True, exist_ok=True)
        ordenados = sorted(self.libros, key=lambda x: x["id"])
        self.libros = ordenados
        self.ruta.write_text(
            json.dumps(self.libros, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        logger.info("Guardados %d libros en %s.", len(self.libros), self.ruta)

    def obtener_todos(self) -> list[dict]:
        return sorted(self.libros, key=lambda x: x["id"])

    def buscar_por_id(self, libro_id: int) -> dict | None:
        for libro in self.libros:
            if libro["id"] == libro_id:
                return libro
        return None

    def existe_duplicado(self, titulo: str, autor: str, excluir_id: int | None = None) -> bool:
        t_norm = titulo.strip().lower()
        a_norm = autor.strip().lower()
        for libro in self.libros:
            if excluir_id is not None and libro["id"] == excluir_id:
                continue
            if libro["titulo"].strip().lower() == t_norm and libro["autor"].strip().lower() == a_norm:
                return True
        return False

    def crear(self, datos_libro: dict) -> dict:
        nuevo = {
            "id": self.siguiente_id,
            "titulo": datos_libro["titulo"],
            "autor": datos_libro["autor"],
            "anio": datos_libro["anio"],
            "disponible": datos_libro.get("disponible", True),
        }
        self.siguiente_id += 1
        self.libros.append(nuevo)
        self.guardar()
        return nuevo

    def reemplazar(self, libro_id: int, datos_libro: dict) -> dict | None:
        libro = self.buscar_por_id(libro_id)
        if libro is None:
            return None
        libro["titulo"] = datos_libro["titulo"]
        libro["autor"] = datos_libro["autor"]
        libro["anio"] = datos_libro["anio"]
        libro["disponible"] = datos_libro.get("disponible", True)
        self.guardar()
        return libro

    def actualizar_parcial(self, libro_id: int, cambios: dict) -> dict | None:
        libro = self.buscar_por_id(libro_id)
        if libro is None:
            return None
        for clave, valor in cambios.items():
            libro[clave] = valor
        self.guardar()
        return libro

    def eliminar(self, libro_id: int) -> bool:
        for i, libro in enumerate(self.libros):
            if libro["id"] == libro_id:
                del self.libros[i]
                self.guardar()
                return True
        return False