
import hashlib
import hmac
import os
import smtplib
import sqlite3
import ssl

from contextlib import closing
from email.message import EmailMessage
from pathlib import Path

from flask import (
    Blueprint, current_app,
    render_template, request
)
from itsdangerous import (
    URLSafeTimedSerializer, BadSignature
)
from werkzeug.security import generate_password_hash


recuperacion_bp = Blueprint("recuperacion", __name__)

DB = Path(__file__).resolve().parent / "asistencia.db"
SALT = "recuperacion-clave-escolar"


def serializador():
    return URLSafeTimedSerializer(current_app.secret_key)


def prueba_hash(hash_guardado):
    return hashlib.sha256(
        hash_guardado.encode("utf-8")
    ).hexdigest()


def conexion():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def enviar_enlace(destinatario, enlace):
    usuario = os.environ["MAIL_USER"]
    clave = os.environ["MAIL_APP_PASSWORD"]

    correo = EmailMessage()
    correo["From"] = usuario
    correo["To"] = destinatario
    correo["Subject"] = "Recuperar contraseña - Asistencia Escolar"

    correo.set_content(
        "Se solicitó recuperar tu contraseña.\n\n"
        "Abre este enlace para crear una nueva:\n"
        f"{enlace}\n\n"
        "El enlace vence en 15 minutos.\n"
        "Si no solicitaste el cambio, ignora este mensaje."
    )

    with smtplib.SMTP(
        "smtp.gmail.com", 587, timeout=15
    ) as servidor:
        servidor.starttls(
            context=ssl.create_default_context()
        )
        servidor.login(usuario, clave)
        servidor.send_message(correo)


@recuperacion_bp.route(
    "/recuperar-clave", methods=["GET", "POST"]
)
def recuperar_clave():
    if request.method == "GET":
        return render_template(
            "recuperar_clave.html", mensaje=None
        )

    correo = request.form.get(
        "correo", ""
    ).strip().lower()

    if correo:
        with closing(conexion()) as conn:
            usuario = conn.execute(
                """
                SELECT id_usuario, correo, hash_password
                FROM usuarios
                WHERE LOWER(correo) = ?
                  AND activo = 1
                """,
                (correo,)
            ).fetchone()

        if usuario:
            token = serializador().dumps(
                {
                    "uid": usuario["id_usuario"],
                    "proof": prueba_hash(
                        usuario["hash_password"]
                    )
                },
                salt=SALT
            )

            base = os.environ["PUBLIC_URL"].rstrip("/")
            enlace = (
                f"{base}/restablecer-clave/{token}"
            )

            try:
                enviar_enlace(usuario["correo"], enlace)
            except Exception:
                current_app.logger.exception(
                    "Falló el envío de recuperación"
                )

    # Respuesta igual para correos existentes e inexistentes.
    return render_template(
        "recuperar_clave.html",
        mensaje=(
            "Si existe una cuenta activa asociada "
            "a ese correo, recibirás instrucciones "
            "para recuperar tu contraseña."
        )
    )


@recuperacion_bp.route(
    "/restablecer-clave/<token>",
    methods=["GET", "POST"]
)
def restablecer_clave(token):
    try:
        datos = serializador().loads(
            token, salt=SALT, max_age=900
        )
        usuario_id = int(datos["uid"])
        proof = datos["proof"]
    except (BadSignature, KeyError, TypeError, ValueError):
        return render_template(
            "restablecer_clave.html",
            valido=False,
            mensaje="Enlace inválido o vencido."
        ), 400

    with closing(conexion()) as conn:
        usuario = conn.execute(
            """
            SELECT hash_password
            FROM usuarios
            WHERE id_usuario = ? AND activo = 1
            """,
            (usuario_id,)
        ).fetchone()

    if not usuario or not hmac.compare_digest(
        proof, prueba_hash(usuario["hash_password"])
    ):
        return render_template(
            "restablecer_clave.html",
            valido=False,
            mensaje="Este enlace ya no es válido."
        ), 400

    if request.method == "GET":
        return render_template(
            "restablecer_clave.html",
            valido=True,
            mensaje=None
        )

    nueva = request.form.get("password", "")
    confirmacion = request.form.get("confirmar", "")

    if (
        len(nueva) < 10
        or len(nueva) > 128
        or nueva != confirmacion
    ):
        return render_template(
            "restablecer_clave.html",
            valido=True,
            mensaje=(
                "Las claves deben coincidir y tener "
                "entre 10 y 128 caracteres."
            )
        ), 400

    # La actualización vuelve a comprobar el hash
    # para evitar usar un enlace después de otro cambio.
    with closing(conexion()) as conn:
        with conn:
            actualizado = conn.execute(
                """
                UPDATE usuarios
                SET hash_password = ?
                WHERE id_usuario = ?
                  AND hash_password = ?
                  AND activo = 1
                """,
                (
                    generate_password_hash(nueva),
                    usuario_id,
                    usuario["hash_password"]
                )
            )

    if actualizado.rowcount != 1:
        return render_template(
            "restablecer_clave.html",
            valido=False,
            mensaje="El enlace dejó de ser válido."
        ), 400

    return render_template(
        "restablecer_clave.html",
        valido=False,
        mensaje=(
            "Contraseña actualizada correctamente. "
            "Ya puedes iniciar sesión."
        )
    )
