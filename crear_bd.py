
import sqlite3
from getpass import getpass
from pathlib import Path
from werkzeug.security import generate_password_hash

CARPETA = Path(__file__).resolve().parent
BASE = CARPETA / "asistencia.db"
ESQUEMA = CARPETA / "esquema.sql"

conexion = sqlite3.connect(BASE)
conexion.execute("PRAGMA foreign_keys = ON")

with open(ESQUEMA, "r", encoding="utf-8") as archivo:
    conexion.executescript(archivo.read())

conexion.executemany(
    "INSERT OR IGNORE INTO roles (id_rol, nombre) VALUES (?, ?)",
    [(1, "administrador"), (2, "profesor")]
)

usuarios = [
    (1, "Administrador Demo", "admin@ejemplo.test", "admin_demo"),
    (2, "Profesor Demo", "profesor@ejemplo.test", "profesor_demo")
]

for id_rol, nombre, correo, usuario in usuarios:
    existe = conexion.execute(
        "SELECT id_usuario FROM usuarios WHERE nombre_usuario = ?",
        (usuario,)
    ).fetchone()

    if not existe:
        clave = getpass(f"Crear contraseña para {usuario}: ")
        if len(clave) < 8:
            raise ValueError("La contraseña debe tener al menos 8 caracteres.")

        conexion.execute("""
            INSERT INTO usuarios
            (id_rol, nombre, correo, nombre_usuario, hash_password)
            VALUES (?, ?, ?, ?, ?)
        """, (
            id_rol, nombre, correo, usuario,
            generate_password_hash(clave)
        ))

conexion.execute("""
    INSERT OR IGNORE INTO cursos
    (id_curso, nombre, nivel, letra)
    VALUES (1, '1° Medio A', '1° Medio', 'A')
""")

conexion.executemany("""
    INSERT OR IGNORE INTO alumnos
    (id_alumno, id_curso, codigo_alumno, nombres, apellidos)
    VALUES (?, ?, ?, ?, ?)
""", [
    (1, 1, "A001", "Ana", "Pérez"),
    (2, 1, "A002", "Pedro", "González")
])

profesor = conexion.execute("""
    SELECT id_usuario FROM usuarios
    WHERE nombre_usuario = 'profesor_demo'
""").fetchone()

conexion.execute("""
    INSERT OR IGNORE INTO profesor_curso
    (id_usuario, id_curso)
    VALUES (?, 1)
""", (profesor[0],))

conexion.commit()

errores = conexion.execute(
    "PRAGMA foreign_key_check"
).fetchall()

tablas = conexion.execute("""
    SELECT name FROM sqlite_master
    WHERE type = 'table'
    AND name NOT LIKE 'sqlite_%'
    ORDER BY name
""").fetchall()

print("Tablas creadas:", len(tablas))
for tabla in tablas:
    print("-", tabla[0])

print("Errores de claves foráneas:", len(errores))
print("Base de datos:", BASE)

conexion.close()
