
import os
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import date
from pathlib import Path

from flask import Flask, jsonify, render_template, request, session
from werkzeug.security import check_password_hash, generate_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

BASE = Path(__file__).resolve().parent / "asistencia.db"


@contextmanager
def conectar():
    conn = sqlite3.connect(BASE)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()



def usuario_actual():
    id_usuario = session.get("id_usuario")

    if not id_usuario:
        return None

    with conectar() as conn:
        usuario = conn.execute("""
            SELECT u.activo, r.nombre AS rol
            FROM usuarios u
            JOIN roles r ON u.id_rol = r.id_rol
            WHERE u.id_usuario = ?
        """, (id_usuario,)).fetchone()

    if not usuario or usuario["activo"] != 1:
        session.clear()
        return None

    session["rol"] = usuario["rol"]
    return id_usuario


@app.get("/")
def inicio():
    return render_template("index.html")


@app.get("/api/health")
def salud():
    return jsonify({"estado": "ok", "sistema": "Asistencia Escolar"})


@app.post("/api/login")
def login():
    datos = request.get_json(silent=True) or {}
    nombre = str(datos.get("usuario", "")).strip()
    clave = str(datos.get("password", ""))

    if not nombre or not clave:
        return jsonify({"error": "Completa los campos."}), 400

    with conectar() as conn:
        usuario = conn.execute("""
            SELECT u.id_usuario, u.hash_password, u.activo,
                   r.nombre AS rol
            FROM usuarios u
            JOIN roles r ON u.id_rol = r.id_rol
            WHERE u.nombre_usuario = ?
        """, (nombre,)).fetchone()

        valido = (
            usuario is not None
            and usuario["activo"] == 1
            and check_password_hash(usuario["hash_password"], clave)
        )

        if not valido:
            conn.execute("""
                INSERT INTO eventos_seguridad
                (id_usuario, usuario_ingresado, tipo_evento, resultado)
                VALUES (?, ?, 'inicio_sesion_fallido', 'rechazado')
            """, (
                usuario["id_usuario"] if usuario else None,
                nombre
            ))
            return jsonify({"error": "Credenciales incorrectas."}), 401

        session.clear()
        session["id_usuario"] = usuario["id_usuario"]
        session["rol"] = usuario["rol"]

    return jsonify({"rol": session["rol"], "mensaje": "Acceso correcto"})


@app.post("/api/logout")
def logout():
    session.clear()
    return jsonify({"mensaje": "Sesión cerrada"})


@app.get("/api/cursos")
def cursos():
    if not usuario_actual():
        return jsonify({"error": "Inicia sesión."}), 401

    with conectar() as conn:
        if session["rol"] == "administrador":
            filas = conn.execute("""
                SELECT id_curso, nombre FROM cursos
                WHERE activo = 1
            """).fetchall()
        else:
            filas = conn.execute("""
                SELECT c.id_curso, c.nombre
                FROM cursos c
                JOIN profesor_curso pc ON c.id_curso = pc.id_curso
                WHERE pc.id_usuario = ? AND c.activo = 1
            """, (usuario_actual(),)).fetchall()

    return jsonify([dict(fila) for fila in filas])


@app.get("/api/cursos/<int:id_curso>/alumnos")
def alumnos_curso(id_curso):
    if not usuario_actual():
        return jsonify({"error": "Inicia sesión."}), 401

    with conectar() as conn:
        if session["rol"] == "profesor":
            permiso = conn.execute("""
                SELECT 1 FROM profesor_curso
                WHERE id_usuario = ? AND id_curso = ?
            """, (usuario_actual(), id_curso)).fetchone()

            if not permiso:
                return jsonify({"error": "Acceso denegado."}), 403

        filas = conn.execute("""
            SELECT id_alumno, nombres, apellidos
            FROM alumnos
            WHERE id_curso = ? AND activo = 1
            ORDER BY apellidos, nombres
        """, (id_curso,)).fetchall()

    return jsonify([dict(fila) for fila in filas])


@app.post("/api/asistencias")
def registrar_asistencia():
    if not usuario_actual():
        return jsonify({"error": "Inicia sesión."}), 401

    if session["rol"] != "profesor":
        return jsonify({"error": "Acceso denegado."}), 403

    datos = request.get_json(silent=True) or {}

    try:
        id_alumno = int(datos["id_alumno"])
        fecha = str(datos["fecha"])
        date.fromisoformat(fecha)
        estado = str(datos["estado"])
    except (KeyError, ValueError, TypeError):
        return jsonify({"error": "Datos inválidos."}), 400

    if estado not in ("Presente", "Ausente"):
        return jsonify({"error": "Estado inválido."}), 400

    with conectar() as conn:
        permiso = conn.execute("""
            SELECT 1 FROM alumnos a
            JOIN profesor_curso pc ON a.id_curso = pc.id_curso
            JOIN cursos c ON a.id_curso = c.id_curso
            WHERE a.id_alumno = ?
              AND pc.id_usuario = ?
              AND a.activo = 1
              AND c.activo = 1
        """, (id_alumno, usuario_actual())).fetchone()

        if not permiso:
            return jsonify({"error": "Alumno no autorizado."}), 403

        try:
            conn.execute("""
                INSERT INTO asistencias
                (id_alumno, id_usuario, fecha, estado)
                VALUES (?, ?, ?, ?)
            """, (id_alumno, usuario_actual(), fecha, estado))
        except sqlite3.IntegrityError:
            return jsonify({
                "error": "Asistencia duplicada o datos inválidos."
            }), 409

    return jsonify({"mensaje": "Asistencia registrada."}), 201


@app.get("/api/eventos")
def eventos():
    if not usuario_actual():
        return jsonify({"error": "Inicia sesión."}), 401

    if session["rol"] != "administrador":
        return jsonify({"error": "Acceso denegado."}), 403

    with conectar() as conn:
        filas = conn.execute("""
            SELECT fecha_hora, usuario_ingresado,
                   tipo_evento, resultado
            FROM eventos_seguridad
            ORDER BY id_evento DESC
            LIMIT 50
        """).fetchall()

    return jsonify([dict(fila) for fila in filas])


# ========================================
# CRUD DE CURSOS - ADMINISTRADOR
# ========================================

def permiso_cursos_admin():
    if not usuario_actual():
        return jsonify({"error": "Inicia sesión."}), 401

    if session.get("rol") != "administrador":
        return jsonify({"error": "Acceso denegado."}), 403

    return None


def datos_del_curso():
    datos = request.get_json(silent=True) or {}

    nivel = str(datos.get("nivel", "")).strip()
    letra = str(datos.get("letra", "")).strip().upper()

    if not nivel or not letra:
        return None, "Completa el nivel y la letra."

    if len(nivel) > 80 or len(letra) != 1 or not letra.isalpha():
        return None, "Nivel o letra no válidos."

    return {
        "nombre": f"{nivel} {letra}",
        "nivel": nivel,
        "letra": letra
    }, None


# READ - Consultar cursos
@app.get("/api/admin/cursos")
def admin_listar_cursos():
    error = permiso_cursos_admin()
    if error:
        return error

    with conectar() as conn:
        filas = conn.execute("""
            SELECT id_curso, nombre, nivel, letra, activo
            FROM cursos
            ORDER BY id_curso
        """).fetchall()

    return jsonify([dict(fila) for fila in filas])


# CREATE - Crear curso
@app.post("/api/admin/cursos")
def admin_crear_curso():
    error = permiso_cursos_admin()
    if error:
        return error

    datos, mensaje_error = datos_del_curso()

    if mensaje_error:
        return jsonify({"error": mensaje_error}), 400

    try:
        with conectar() as conn:
            resultado = conn.execute("""
                INSERT INTO cursos
                (nombre, nivel, letra, activo)
                VALUES (?, ?, ?, 1)
            """, (
                datos["nombre"],
                datos["nivel"],
                datos["letra"]
            ))

            nuevo_id = resultado.lastrowid

    except sqlite3.IntegrityError:
        return jsonify({
            "error": "Ya existe un curso con ese nivel y letra."
        }), 409

    return jsonify({
        "mensaje": "Curso creado correctamente.",
        "id_curso": nuevo_id
    }), 201


# UPDATE - Modificar curso
@app.put("/api/admin/cursos/<int:id_curso>")
def admin_editar_curso(id_curso):
    error = permiso_cursos_admin()
    if error:
        return error

    datos, mensaje_error = datos_del_curso()

    if mensaje_error:
        return jsonify({"error": mensaje_error}), 400

    try:
        with conectar() as conn:
            existe = conn.execute("""
                SELECT id_curso
                FROM cursos
                WHERE id_curso = ? AND activo = 1
            """, (id_curso,)).fetchone()

            if not existe:
                return jsonify({
                    "error": "Curso activo no encontrado."
                }), 404

            conn.execute("""
                UPDATE cursos
                SET nombre = ?, nivel = ?, letra = ?
                WHERE id_curso = ?
            """, (
                datos["nombre"],
                datos["nivel"],
                datos["letra"],
                id_curso
            ))

    except sqlite3.IntegrityError:
        return jsonify({
            "error": "Ya existe otro curso con ese nivel y letra."
        }), 409

    return jsonify({"mensaje": "Curso actualizado."})


# DELETE - Desactivar curso
@app.delete("/api/admin/cursos/<int:id_curso>")
def admin_desactivar_curso(id_curso):
    error = permiso_cursos_admin()
    if error:
        return error

    with conectar() as conn:
        resultado = conn.execute("""
            UPDATE cursos
            SET activo = 0
            WHERE id_curso = ? AND activo = 1
        """, (id_curso,))

        if resultado.rowcount == 0:
            return jsonify({
                "error": "Curso activo no encontrado."
            }), 404

    return jsonify({
        "mensaje": "Curso desactivado correctamente."
    })


# ==========================================
# CRUD DE ALUMNOS - ADMINISTRADOR
# ==========================================

def permiso_alumnos_admin():
    if not usuario_actual():
        return jsonify({"error": "Inicia sesión."}), 401

    if session.get("rol") != "administrador":
        return jsonify({"error": "Acceso denegado."}), 403

    return None


def validar_datos_alumno():
    datos = request.get_json(silent=True)

    if not isinstance(datos, dict):
        return None, "Envía datos válidos."

    codigo = str(datos.get("codigo_alumno") or "").strip().upper()
    nombres = str(datos.get("nombres") or "").strip()
    apellidos = str(datos.get("apellidos") or "").strip()

    try:
        id_curso = int(datos.get("id_curso"))
    except (ValueError, TypeError):
        return None, "Selecciona un curso válido."

    if not codigo or not nombres or not apellidos:
        return None, "Completa todos los campos."

    if id_curso <= 0:
        return None, "Selecciona un curso válido."

    if len(codigo) > 20:
        return None, "El código no puede superar 20 caracteres."

    if len(nombres) > 100 or len(apellidos) > 100:
        return None, "El nombre o apellido es demasiado largo."

    if any(c in codigo + nombres + apellidos for c in "\r\n\t"):
        return None, "Los campos contienen caracteres no permitidos."

    return {
        "codigo_alumno": codigo,
        "nombres": nombres,
        "apellidos": apellidos,
        "id_curso": id_curso
    }, None


# READ - Listar alumnos
@app.get("/api/admin/alumnos")
def admin_listar_alumnos():
    error = permiso_alumnos_admin()
    if error:
        return error

    with conectar() as conn:
        filas = conn.execute("""
            SELECT
                a.id_alumno,
                a.codigo_alumno,
                a.nombres,
                a.apellidos,
                a.id_curso,
                c.nombre AS nombre_curso,
                a.activo
            FROM alumnos a
            JOIN cursos c ON a.id_curso = c.id_curso
            ORDER BY a.id_alumno
        """).fetchall()

    return jsonify([dict(fila) for fila in filas])


# CREATE - Crear alumno
@app.post("/api/admin/alumnos")
def admin_crear_alumno():
    error = permiso_alumnos_admin()
    if error:
        return error

    datos, mensaje_error = validar_datos_alumno()

    if mensaje_error:
        return jsonify({"error": mensaje_error}), 400

    try:
        with conectar() as conn:
            curso = conn.execute("""
                SELECT id_curso FROM cursos
                WHERE id_curso = ? AND activo = 1
            """, (datos["id_curso"],)).fetchone()

            if not curso:
                return jsonify({
                    "error": "El curso no existe o está inactivo."
                }), 400

            resultado = conn.execute("""
                INSERT INTO alumnos
                (codigo_alumno, nombres, apellidos, id_curso, activo)
                VALUES (?, ?, ?, ?, 1)
            """, (
                datos["codigo_alumno"],
                datos["nombres"],
                datos["apellidos"],
                datos["id_curso"]
            ))

            nuevo_id = resultado.lastrowid

    except sqlite3.IntegrityError:
        return jsonify({
            "error": "El código del alumno ya existe."
        }), 409

    return jsonify({
        "mensaje": "Alumno creado correctamente.",
        "id_alumno": nuevo_id
    }), 201


# UPDATE - Modificar alumno
@app.put("/api/admin/alumnos/<int:id_alumno>")
def admin_editar_alumno(id_alumno):
    error = permiso_alumnos_admin()
    if error:
        return error

    datos, mensaje_error = validar_datos_alumno()

    if mensaje_error:
        return jsonify({"error": mensaje_error}), 400

    try:
        with conectar() as conn:
            alumno = conn.execute("""
                SELECT id_curso FROM alumnos
                WHERE id_alumno = ? AND activo = 1
            """, (id_alumno,)).fetchone()

            if not alumno:
                return jsonify({
                    "error": "Alumno activo no encontrado."
                }), 404

            curso = conn.execute("""
                SELECT id_curso FROM cursos
                WHERE id_curso = ? AND activo = 1
            """, (datos["id_curso"],)).fetchone()

            if not curso:
                return jsonify({
                    "error": "El curso no existe o está inactivo."
                }), 400

            # Evitar alterar el historial de asistencia
            if alumno["id_curso"] != datos["id_curso"]:
                tiene_asistencia = conn.execute("""
                    SELECT 1 FROM asistencias
                    WHERE id_alumno = ?
                    LIMIT 1
                """, (id_alumno,)).fetchone()

                if tiene_asistencia:
                    return jsonify({
                        "error": (
                            "No se puede cambiar de curso a un alumno "
                            "que ya tiene asistencias registradas."
                        )
                    }), 409

            conn.execute("""
                UPDATE alumnos
                SET codigo_alumno = ?,
                    nombres = ?,
                    apellidos = ?,
                    id_curso = ?
                WHERE id_alumno = ?
            """, (
                datos["codigo_alumno"],
                datos["nombres"],
                datos["apellidos"],
                datos["id_curso"],
                id_alumno
            ))

    except sqlite3.IntegrityError:
        return jsonify({
            "error": "Ya existe otro alumno con ese código."
        }), 409

    return jsonify({
        "mensaje": "Alumno actualizado correctamente."
    })


# DELETE - Desactivar alumno
@app.delete("/api/admin/alumnos/<int:id_alumno>")
def admin_desactivar_alumno(id_alumno):
    error = permiso_alumnos_admin()
    if error:
        return error

    with conectar() as conn:
        resultado = conn.execute("""
            UPDATE alumnos
            SET activo = 0
            WHERE id_alumno = ? AND activo = 1
        """, (id_alumno,))

        if resultado.rowcount == 0:
            return jsonify({
                "error": "Alumno activo no encontrado."
            }), 404

    return jsonify({
        "mensaje": "Alumno desactivado correctamente."
    })


# ==========================================
# CRUD DE USUARIOS - ADMINISTRADOR
# ==========================================

def permiso_usuarios_admin():
    if not usuario_actual():
        return jsonify({"error": "Inicia sesión."}), 401

    if session.get("rol") != "administrador":
        return jsonify({"error": "Acceso denegado."}), 403

    return None


def validar_datos_usuario(crear=False):
    datos = request.get_json(silent=True)

    if not isinstance(datos, dict):
        return None, "Datos inválidos."

    nombre = str(datos.get("nombre") or "").strip()
    correo = str(datos.get("correo") or "").strip().lower()
    nombre_usuario = str(
        datos.get("nombre_usuario") or ""
    ).strip().lower()
    password = str(datos.get("password") or "")

    try:
        id_rol = int(datos.get("id_rol"))
    except (ValueError, TypeError):
        return None, "Selecciona un rol válido."

    cursos = datos.get("cursos", [])

    if not isinstance(cursos, list) or len(cursos) > 30:
        return None, "Lista de cursos inválida."

    try:
        cursos = list(dict.fromkeys(int(c) for c in cursos))
    except (ValueError, TypeError):
        return None, "Los cursos deben tener identificadores válidos."

    if any(c <= 0 for c in cursos):
        return None, "Curso inválido."

    if not (2 <= len(nombre) <= 100):
        return None, "El nombre debe tener entre 2 y 100 caracteres."

    if (
        len(correo) > 150
        or "@" not in correo
        or "." not in correo.split("@")[-1]
        or any(c.isspace() for c in correo)
    ):
        return None, "Correo electrónico inválido."

    if (
        not 3 <= len(nombre_usuario) <= 50
        or not all(
            c.isalnum() or c in "._-"
            for c in nombre_usuario
        )
    ):
        return None, "Nombre de usuario inválido."

    if id_rol not in (1, 2):
        return None, "Rol inválido."

    if crear and not password:
        return None, "Debes ingresar una contraseña."

    if password and not 8 <= len(password) <= 128:
        return None, "La contraseña debe tener entre 8 y 128 caracteres."

    if id_rol == 2 and not cursos:
        return None, "Asigna al menos un curso al profesor."

    if id_rol == 1 and cursos:
        return None, "Los administradores no necesitan cursos."

    return {
        "nombre": nombre,
        "correo": correo,
        "nombre_usuario": nombre_usuario,
        "id_rol": id_rol,
        "password": password,
        "cursos": cursos
    }, None


def cursos_asignables(conn, cursos):
    if not cursos:
        return True

    marcadores = ",".join("?" for _ in cursos)

    cantidad = conn.execute(f"""
        SELECT COUNT(*)
        FROM cursos
        WHERE activo = 1
          AND id_curso IN ({marcadores})
    """, cursos).fetchone()[0]

    return cantidad == len(cursos)


def guardar_asignaciones(conn, id_usuario, cursos):
    conn.execute("""
        DELETE FROM profesor_curso
        WHERE id_usuario = ?
    """, (id_usuario,))

    conn.executemany("""
        INSERT INTO profesor_curso (id_usuario, id_curso)
        VALUES (?, ?)
    """, [
        (id_usuario, id_curso)
        for id_curso in cursos
    ])


# READ - Consultar usuarios
@app.get("/api/admin/usuarios")
def admin_listar_usuarios():
    error = permiso_usuarios_admin()
    if error:
        return error

    with conectar() as conn:
        filas = conn.execute("""
            SELECT u.id_usuario, u.nombre, u.correo,
                   u.nombre_usuario, u.id_rol,
                   u.activo, r.nombre AS rol
            FROM usuarios u
            JOIN roles r ON u.id_rol = r.id_rol
            ORDER BY u.id_usuario
        """).fetchall()

        resultado = []

        for fila in filas:
            usuario = dict(fila)

            cursos = conn.execute("""
                SELECT c.id_curso, c.nombre, c.activo
                FROM profesor_curso pc
                JOIN cursos c ON pc.id_curso = c.id_curso
                WHERE pc.id_usuario = ?
            """, (usuario["id_usuario"],)).fetchall()

            usuario["cursos"] = [
                dict(curso) for curso in cursos
            ]

            resultado.append(usuario)

    return jsonify(resultado)


# CREATE - Crear usuario
@app.post("/api/admin/usuarios")
def admin_crear_usuario():
    error = permiso_usuarios_admin()
    if error:
        return error

    datos, mensaje_error = validar_datos_usuario(crear=True)

    if mensaje_error:
        return jsonify({"error": mensaje_error}), 400

    try:
        with conectar() as conn:
            if not cursos_asignables(conn, datos["cursos"]):
                return jsonify({
                    "error": "Uno de los cursos no está activo."
                }), 400

            resultado = conn.execute("""
                INSERT INTO usuarios
                (nombre, correo, nombre_usuario,
                 id_rol, hash_password, activo)
                VALUES (?, ?, ?, ?, ?, 1)
            """, (
                datos["nombre"],
                datos["correo"],
                datos["nombre_usuario"],
                datos["id_rol"],
                generate_password_hash(datos["password"])
            ))

            nuevo_id = resultado.lastrowid

            guardar_asignaciones(
                conn, nuevo_id, datos["cursos"]
            )

    except sqlite3.IntegrityError:
        return jsonify({
            "error": "El correo o nombre de usuario ya existe."
        }), 409

    return jsonify({
        "mensaje": "Usuario creado correctamente.",
        "id_usuario": nuevo_id
    }), 201


# UPDATE - Modificar usuario
@app.put("/api/admin/usuarios/<int:id_usuario>")
def admin_editar_usuario(id_usuario):
    error = permiso_usuarios_admin()
    if error:
        return error

    datos, mensaje_error = validar_datos_usuario()

    if mensaje_error:
        return jsonify({"error": mensaje_error}), 400

    mi_id = usuario_actual()

    try:
        with conectar() as conn:
            actual = conn.execute("""
                SELECT id_rol, activo
                FROM usuarios
                WHERE id_usuario = ?
            """, (id_usuario,)).fetchone()

            if not actual or actual["activo"] != 1:
                return jsonify({
                    "error": "Usuario activo no encontrado."
                }), 404

            if (
                id_usuario == mi_id
                and datos["id_rol"] != actual["id_rol"]
            ):
                return jsonify({
                    "error": "No puedes cambiar tu propio rol."
                }), 403

            if (
                actual["id_rol"] == 1
                and datos["id_rol"] != 1
            ):
                cantidad = conn.execute("""
                    SELECT COUNT(*)
                    FROM usuarios
                    WHERE id_rol = 1 AND activo = 1
                """).fetchone()[0]

                if cantidad <= 1:
                    return jsonify({
                        "error": "Debe existir un administrador activo."
                    }), 409

            if not cursos_asignables(conn, datos["cursos"]):
                return jsonify({
                    "error": "Uno de los cursos no está activo."
                }), 400

            if datos["password"]:
                conn.execute("""
                    UPDATE usuarios
                    SET nombre = ?, correo = ?,
                        nombre_usuario = ?, id_rol = ?,
                        hash_password = ?
                    WHERE id_usuario = ?
                """, (
                    datos["nombre"],
                    datos["correo"],
                    datos["nombre_usuario"],
                    datos["id_rol"],
                    generate_password_hash(datos["password"]),
                    id_usuario
                ))
            else:
                conn.execute("""
                    UPDATE usuarios
                    SET nombre = ?, correo = ?,
                        nombre_usuario = ?, id_rol = ?
                    WHERE id_usuario = ?
                """, (
                    datos["nombre"],
                    datos["correo"],
                    datos["nombre_usuario"],
                    datos["id_rol"],
                    id_usuario
                ))

            guardar_asignaciones(
                conn, id_usuario, datos["cursos"]
            )

    except sqlite3.IntegrityError:
        return jsonify({
            "error": "El correo o usuario ya está registrado."
        }), 409

    return jsonify({"mensaje": "Usuario actualizado."})


# DELETE - Desactivar usuario
@app.delete("/api/admin/usuarios/<int:id_usuario>")
def admin_desactivar_usuario(id_usuario):
    error = permiso_usuarios_admin()
    if error:
        return error

    if id_usuario == usuario_actual():
        return jsonify({
            "error": "No puedes desactivar tu propia cuenta."
        }), 403

    with conectar() as conn:
        actual = conn.execute("""
            SELECT id_rol, activo
            FROM usuarios
            WHERE id_usuario = ?
        """, (id_usuario,)).fetchone()

        if not actual or actual["activo"] != 1:
            return jsonify({
                "error": "Usuario activo no encontrado."
            }), 404

        if actual["id_rol"] == 1:
            cantidad = conn.execute("""
                SELECT COUNT(*)
                FROM usuarios
                WHERE id_rol = 1 AND activo = 1
            """).fetchone()[0]

            if cantidad <= 1:
                return jsonify({
                    "error": "No puedes desactivar al último administrador."
                }), 409

        conn.execute("""
            UPDATE usuarios
            SET activo = 0
            WHERE id_usuario = ?
        """, (id_usuario,))

    return jsonify({
        "mensaje": "Usuario desactivado correctamente."
    })


# PATCH - Reactivar usuario
@app.patch("/api/admin/usuarios/<int:id_usuario>/activar")
def admin_activar_usuario(id_usuario):
    error = permiso_usuarios_admin()
    if error:
        return error

    with conectar() as conn:
        actual = conn.execute("""
            SELECT id_rol FROM usuarios
            WHERE id_usuario = ?
        """, (id_usuario,)).fetchone()

        if not actual:
            return jsonify({
                "error": "Usuario no encontrado."
            }), 404

        if actual["id_rol"] == 2:
            asignacion = conn.execute("""
                SELECT 1 FROM profesor_curso pc
                JOIN cursos c ON pc.id_curso = c.id_curso
                WHERE pc.id_usuario = ?
                  AND c.activo = 1
                LIMIT 1
            """, (id_usuario,)).fetchone()

            if not asignacion:
                return jsonify({
                    "error": "El profesor necesita un curso activo."
                }), 409

        conn.execute("""
            UPDATE usuarios
            SET activo = 1
            WHERE id_usuario = ?
        """, (id_usuario,))

    return jsonify({"mensaje": "Usuario activado."})

if __name__ == "__main__":
    app.run()
