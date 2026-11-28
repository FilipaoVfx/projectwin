"""Almacén de documentos JSON sobre SQLite: obligaciones, metas, facturas, grupos, decisiones, auditoría…

Cada colección guarda documentos con `id`, `creado` y `actualizado`. Es deliberadamente simple:
una tabla, un índice por colección y JSON adentro. Vive en `PULSO_DIR_DATOS`, fuera de git.
"""

import json
import sqlite3
import uuid
from collections.abc import Callable
from pathlib import Path

from .formato import ahora_iso


class NoEncontrado(Exception):
    def __init__(self, coleccion: str, doc_id: str) -> None:
        super().__init__(f"{coleccion}/{doc_id}")
        self.coleccion = coleccion
        self.doc_id = doc_id


class Docs:
    def __init__(self, ruta: Path) -> None:
        self.db = sqlite3.connect(ruta, check_same_thread=False)
        self.db.execute(
            "create table if not exists docs (coleccion text, id text, creado text, datos text, primary key (coleccion, id))"
        )
        self.db.commit()

    def crear(self, coleccion: str, datos: dict, doc_id: str | None = None) -> dict:
        ahora = ahora_iso()
        doc = {"id": doc_id or uuid.uuid4().hex[:12], "creado": ahora, "actualizado": ahora, **datos}
        self.db.execute(
            "insert into docs (coleccion, id, creado, datos) values (?, ?, ?, ?)",
            (coleccion, doc["id"], doc["creado"], json.dumps(doc, ensure_ascii=False, default=str)),
        )
        self.db.commit()
        return doc

    def guardar(self, coleccion: str, doc: dict) -> dict:
        doc["actualizado"] = ahora_iso()
        doc.setdefault("creado", doc["actualizado"])
        self.db.execute(
            "insert or replace into docs (coleccion, id, creado, datos) values (?, ?, ?, ?)",
            (coleccion, doc["id"], doc["creado"], json.dumps(doc, ensure_ascii=False, default=str)),
        )
        self.db.commit()
        return doc

    def obtener(self, coleccion: str, doc_id: str) -> dict:
        fila = self.db.execute("select datos from docs where coleccion = ? and id = ?", (coleccion, doc_id)).fetchone()
        if not fila:
            raise NoEncontrado(coleccion, doc_id)
        return json.loads(fila[0])

    def buscar(self, coleccion: str, doc_id: str) -> dict | None:
        try:
            return self.obtener(coleccion, doc_id)
        except NoEncontrado:
            return None

    def listar(self, coleccion: str, filtro: Callable[[dict], bool] | None = None, recientes_primero: bool = False) -> list[dict]:
        orden = "desc" if recientes_primero else "asc"
        filas = self.db.execute(f"select datos from docs where coleccion = ? order by creado {orden}", (coleccion,)).fetchall()
        docs = [json.loads(f[0]) for f in filas]
        return [d for d in docs if filtro(d)] if filtro else docs

    def borrar(self, coleccion: str, doc_id: str) -> None:
        self.obtener(coleccion, doc_id)
        self.db.execute("delete from docs where coleccion = ? and id = ?", (coleccion, doc_id))
        self.db.commit()

    def vacia(self, coleccion: str) -> bool:
        return self.db.execute("select 1 from docs where coleccion = ? limit 1", (coleccion,)).fetchone() is None
