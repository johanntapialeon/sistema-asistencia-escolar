
import sqlite3
from pathlib import Path

BASE = Path(__file__).resolve().parent / "asistencia.db"

if not BASE.exists():
    raise SystemExit("Primero ejecuta crear_bd.py")

conexion = sqlite3.connect(BASE)
conexion.execute("PRAGMA foreign_keys = ON")

print("\n=== PRUEBA 1: TABLAS EXISTENTES ===")
tablas = conexion.execute("""
    SELECT name FROM sqlite_master
    WHERE type = 'table'
    AND name NOT LIKE 'sqlite_%'
    ORDER BY name
""").fetchall()

for tabla in tablas:
    print(tabla[0])

print("Total de tablas:", len(tablas))


print("\n=== PRUEBA 2: PROFESORES Y CURSOS ===")
datos = conexion.execute("""
    SELECT u.nombre, c.nombre
    FROM profesor_curso pc
    JOIN usuarios u ON pc.id_usuario = u.id_usuario
    JOIN cursos c ON pc.id_curso = c.id_curso
""").fetchall()

for profesor, curso in datos:
    print(profesor, "->", curso)


print("\n=== PRUEBA 3: ALUMNOS Y CURSOS ===")
datos = conexion.execute("""
    SELECT a.nombres, a.apellidos, c.nombre
    FROM alumnos a
    JOIN cursos c ON a.id_curso = c.id_curso
""").fetchall()

for nombre, apellido, curso in datos:
    print(nombre, apellido, "->", curso)


print("\n=== PRUEBA 4: INTEGRIDAD REFERENCIAL ===")
errores = conexion.execute(
    "PRAGMA foreign_key_check"
).fetchall()

print("Errores encontrados:", len(errores))


print("\n=== PRUEBA 5: CLAVE FORANEA INVALIDA ===")
conexion.execute("SAVEPOINT prueba_fk")

try:
    conexion.execute("""
        INSERT INTO alumnos
        (id_curso, codigo_alumno, nombres, apellidos)
        VALUES (999999, 'TEMP_FK', 'Prueba', 'Temporal')
    """)
    print("ERROR: se permitio un curso inexistente")
except sqlite3.IntegrityError:
    print("CORRECTO: se rechazo el curso inexistente")
finally:
    conexion.execute("ROLLBACK TO SAVEPOINT prueba_fk")
    conexion.execute("RELEASE SAVEPOINT prueba_fk")


print("\n=== PRUEBA 6: ASISTENCIA DUPLICADA ===")

relacion = conexion.execute("""
    SELECT a.id_alumno, pc.id_usuario
    FROM alumnos a
    JOIN profesor_curso pc ON pc.id_curso = a.id_curso
    LIMIT 1
""").fetchone()

if relacion:
    id_alumno, id_profesor = relacion
    conexion.execute("SAVEPOINT prueba_duplicado")

    try:
        datos = (
            id_alumno, id_profesor,
            "2099-12-31", "Presente"
        )

        consulta = """
            INSERT INTO asistencias
            (id_alumno, id_usuario, fecha, estado)
            VALUES (?, ?, ?, ?)
        """

        conexion.execute(consulta, datos)
        conexion.execute(consulta, datos)

        print("ERROR: se permitio duplicar asistencia")

    except sqlite3.IntegrityError:
        print("CORRECTO: se rechazo la asistencia duplicada")
    finally:
        conexion.execute("ROLLBACK TO SAVEPOINT prueba_duplicado")
        conexion.execute("RELEASE SAVEPOINT prueba_duplicado")
else:
    print("No hay alumnos y profesores asignados para probar")


conexion.close()
print("\nPruebas finalizadas.")
