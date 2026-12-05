
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS roles (
    id_rol INTEGER PRIMARY KEY,
    nombre TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS usuarios (
    id_usuario INTEGER PRIMARY KEY AUTOINCREMENT,
    id_rol INTEGER NOT NULL,
    nombre TEXT NOT NULL,
    correo TEXT NOT NULL UNIQUE,
    nombre_usuario TEXT NOT NULL UNIQUE,
    hash_password TEXT NOT NULL,
    activo INTEGER NOT NULL DEFAULT 1
        CHECK (activo IN (0, 1)),
    FOREIGN KEY (id_rol) REFERENCES roles(id_rol)
);

CREATE TABLE IF NOT EXISTS cursos (
    id_curso INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre TEXT NOT NULL,
    nivel TEXT NOT NULL,
    letra TEXT NOT NULL,
    activo INTEGER NOT NULL DEFAULT 1
        CHECK (activo IN (0, 1)),
    UNIQUE (nivel, letra)
);

CREATE TABLE IF NOT EXISTS alumnos (
    id_alumno INTEGER PRIMARY KEY AUTOINCREMENT,
    id_curso INTEGER NOT NULL,
    codigo_alumno TEXT NOT NULL UNIQUE,
    nombres TEXT NOT NULL,
    apellidos TEXT NOT NULL,
    activo INTEGER NOT NULL DEFAULT 1
        CHECK (activo IN (0, 1)),
    FOREIGN KEY (id_curso) REFERENCES cursos(id_curso)
);

CREATE TABLE IF NOT EXISTS profesor_curso (
    id_usuario INTEGER NOT NULL,
    id_curso INTEGER NOT NULL,
    PRIMARY KEY (id_usuario, id_curso),
    FOREIGN KEY (id_usuario) REFERENCES usuarios(id_usuario),
    FOREIGN KEY (id_curso) REFERENCES cursos(id_curso)
);

CREATE TABLE IF NOT EXISTS asistencias (
    id_asistencia INTEGER PRIMARY KEY AUTOINCREMENT,
    id_alumno INTEGER NOT NULL,
    id_usuario INTEGER NOT NULL,
    fecha TEXT NOT NULL,
    estado TEXT NOT NULL
        CHECK (estado IN ('Presente', 'Ausente')),
    FOREIGN KEY (id_alumno) REFERENCES alumnos(id_alumno),
    FOREIGN KEY (id_usuario) REFERENCES usuarios(id_usuario),
    UNIQUE (id_alumno, fecha)
);

CREATE TABLE IF NOT EXISTS eventos_seguridad (
    id_evento INTEGER PRIMARY KEY AUTOINCREMENT,
    id_usuario INTEGER,
    usuario_ingresado TEXT,
    fecha_hora TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    tipo_evento TEXT NOT NULL,
    resultado TEXT NOT NULL,
    FOREIGN KEY (id_usuario) REFERENCES usuarios(id_usuario)
);

CREATE INDEX IF NOT EXISTS idx_alumnos_curso
ON alumnos(id_curso);

CREATE INDEX IF NOT EXISTS idx_asistencias_fecha
ON asistencias(fecha);

CREATE INDEX IF NOT EXISTS idx_eventos_fecha
ON eventos_seguridad(fecha_hora);
