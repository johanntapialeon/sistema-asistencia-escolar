
import sqlite3
from pathlib import Path
from getpass import getpass
from werkzeug.security import (
    generate_password_hash,
    check_password_hash
)

BASE = Path(__file__).resolve().parent / "asistencia.db"

if not BASE.exists():
    raise SystemExit("ERROR: No se encuentra asistencia.db")

conexion = sqlite3.connect(BASE)

usuarios = ["profesor_demo", "admin_demo"]

try:
    for nombre in usuarios:
        usuario = conexion.execute("""
            SELECT id_usuario
            FROM usuarios
            WHERE nombre_usuario = ?
        """, (nombre,)).fetchone()

        if usuario is None:
            print(f"ERROR: No existe {nombre}")
            continue

        print(f"\nRestableciendo contraseña de {nombre}")

        clave = getpass("Nueva contraseña: ")
        repetir = getpass("Repetir contraseña: ")

        if clave != repetir:
            print("ERROR: Las contraseñas no coinciden.")
            continue

        if len(clave) < 8:
            print("ERROR: Usa al menos 8 caracteres.")
            continue

        hash_nuevo = generate_password_hash(clave)

        conexion.execute("""
            UPDATE usuarios
            SET hash_password = ?, activo = 1
            WHERE id_usuario = ?
        """, (hash_nuevo, usuario[0]))

        conexion.commit()

        print("Contraseña actualizada:", 
              check_password_hash(hash_nuevo, clave))

finally:
    conexion.close()

print("\nProceso terminado.")
