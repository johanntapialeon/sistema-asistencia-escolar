# Sistema de Asistencia Escolar

Proyecto de título de Técnico en Informática (IPLACEX, 2026). Aplicación web para registrar asistencia escolar y administrar alumnos, cursos y usuarios.

## Funcionalidades

- Inicio y cierre de sesión con roles de administrador y profesor.
- Administración de usuarios, alumnos y cursos (creación, consulta, edición y desactivación).
- Asignación de cursos a profesores y registro de asistencia.
- Consulta de eventos de seguridad asociados a intentos de inicio de sesión fallidos.
- Validación de relaciones y prevención de registros duplicados de asistencia.

## Tecnologías

Python, Flask, SQLite (`sqlite3`), HTML, CSS y JavaScript. Las contraseñas se almacenan como hashes mediante Werkzeug. El esquema relacional contiene siete tablas.

## Instalación local

Requisitos: Python 3.13 (versión del entorno original) y Git si se desea clonar el repositorio.

Desde una terminal abierta en la carpeta del proyecto, en Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe crear_bd.py
.\.venv\Scripts\python.exe app.py
```

Durante la creación de la base de datos se solicitan contraseñas para los usuarios `admin_demo` y `profesor_demo`. El script crea un curso y dos alumnos de ejemplo. Utiliza contraseñas nuevas, exclusivamente para tu instalación local.

Abrir http://127.0.0.1:5000 en el navegador e iniciar sesión con uno de los usuarios de prueba.

La base de datos se genera localmente y no se distribuye en este repositorio. La aplicación genera una clave de sesión temporal si no se configura la variable de entorno `SECRET_KEY`. Para un despliegue, configura una clave privada persistente y utiliza HTTPS.

## Estructura

```text
app.py                  Aplicación Flask y rutas API
crear_bd.py             Inicialización de la base de datos
esquema.sql             Definición de tablas y restricciones
probar_bd.py            Pruebas de integridad de datos
recuperacion.py         Módulo de recuperación de contraseña (no integrado)
restablecer_claves.py   Utilidad local de cambio de contraseñas demo
static/                 JavaScript y CSS
templates/              Plantillas HTML
requirements.txt        Dependencias de Python
```

## Pruebas de base de datos

Después de inicializar la base de datos, ejecutar:

```powershell
.\.venv\Scripts\python.exe probar_bd.py
```

El script comprueba las tablas, las relaciones, las claves foráneas y el rechazo de asistencia duplicada.

## Estado del proyecto

Proyecto académico, no destinado a gestionar datos reales de estudiantes sin una revisión adicional de seguridad. El módulo de recuperación por correo está incluido en el código, pero no está registrado en la aplicación principal. No forma parte de las funciones disponibles en esta versión.

## Autor

Johann Tapia León
