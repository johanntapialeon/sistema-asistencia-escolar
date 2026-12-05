
const $ = (selector) => document.querySelector(selector);

function mensaje(texto) {
    $("#mensaje").textContent = texto;
}

async function solicitar(url, opciones = {}) {
    const respuesta = await fetch(url, opciones);
    const datos = await respuesta.json();

    if (!respuesta.ok) {
        throw new Error(datos.error || "Ocurrió un error.");
    }
    return datos;
}

function opcionesJSON(datos) {
    return {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(datos)
    };
}

$("#form-login").addEventListener("submit", async (evento) => {
    evento.preventDefault();

    try {
        const datos = await solicitar("/api/login", opcionesJSON({
            usuario: $("#usuario").value,
            password: $("#password").value
        }));

        $("#seccion-login").hidden = true;
        $("#panel").hidden = false;
        $("#titulo-panel").textContent = "Panel de " + datos.rol;

        if (datos.rol === "profesor") {
            $("#panel-profesor").hidden = false;
            $("#panel-admin").hidden = true;
            await cargarCursos();
       } else {
    $("#panel-profesor").hidden = true;
    $("#panel-admin").hidden = false;

    await cargarCursosAdmin();
    await cargarCursosParaAlumnos();
    await cargarAlumnosAdmin();
    await cargarCursosParaUsuarios();
    await cargarUsuariosAdmin();
}

        mensaje("Inicio de sesión correcto.");
    } catch (error) {
        mensaje(error.message);
    }
});

async function cargarCursos() {
    const cursos = await solicitar("/api/cursos");
    const selector = $("#curso");

    selector.replaceChildren();

    for (const curso of cursos) {
        const opcion = document.createElement("option");
        opcion.value = curso.id_curso;
        opcion.textContent = curso.nombre;
        selector.appendChild(opcion);
    }

    await cargarAlumnos();
}

async function cargarAlumnos() {
    const idCurso = $("#curso").value;
    const lista = $("#lista-alumnos");
    lista.replaceChildren();

    if (!idCurso) return;

    try {
        const alumnos = await solicitar(
            `/api/cursos/${idCurso}/alumnos`
        );

        for (const alumno of alumnos) {
            const fila = document.createElement("div");
            fila.className = "alumno";
            fila.dataset.id = alumno.id_alumno;

            const nombre = document.createElement("p");
            nombre.textContent =
                alumno.nombres + " " + alumno.apellidos;

            const selector = document.createElement("select");
            for (const estado of ["Presente", "Ausente"]) {
                const opcion = document.createElement("option");
                opcion.value = estado;
                opcion.textContent = estado;
                selector.appendChild(opcion);
            }

            fila.append(nombre, selector);
            lista.appendChild(fila);
        }
    } catch (error) {
        mensaje(error.message);
    }
}

$("#curso").addEventListener("change", cargarAlumnos);

$("#guardar").addEventListener("click", async () => {
    const fecha = $("#fecha").value;
    const filas = document.querySelectorAll(".alumno");

    if (!fecha || filas.length === 0) {
        mensaje("Selecciona una fecha y un curso con alumnos.");
        return;
    }

    let guardados = 0;
    let errores = 0;

    for (const fila of filas) {
        try {
            await solicitar("/api/asistencias", opcionesJSON({
                id_alumno: Number(fila.dataset.id),
                fecha: fecha,
                estado: fila.querySelector("select").value
            }));
            guardados++;
        } catch {
            errores++;
        }
    }

    mensaje(`Guardados: ${guardados}. No guardados: ${errores}.`);
});

$("#ver-eventos").addEventListener("click", async () => {
    try {
        const eventos = await solicitar("/api/eventos");
        $("#resultado-eventos").textContent =
            JSON.stringify(eventos, null, 2);
    } catch (error) {
        mensaje(error.message);
    }
});

$("#salir").addEventListener("click", async () => {
    await solicitar("/api/logout", { method: "POST" });
    location.reload();
});

// =======================================
// CRUD DE CURSOS - ADMINISTRADOR
// =======================================

let cursoEditando = null;


// Consultar los cursos
async function cargarCursosAdmin() {
    const cursos = await solicitar("/api/admin/cursos");

    const tabla = $("#lista-cursos-admin");
    tabla.replaceChildren();

    for (const curso of cursos) {
        const fila = document.createElement("tr");

        const celdaId = document.createElement("td");
        celdaId.textContent = curso.id_curso;

        const celdaNombre = document.createElement("td");
        celdaNombre.textContent = curso.nombre;

        const celdaEstado = document.createElement("td");
        celdaEstado.textContent =
            curso.activo ? "Activo" : "Inactivo";

        const celdaAcciones = document.createElement("td");

        if (curso.activo) {
            const botonEditar = document.createElement("button");
            botonEditar.textContent = "Editar";
            botonEditar.type = "button";
            botonEditar.className = "boton-accion";

            botonEditar.addEventListener("click", () => {
                cursoEditando = curso.id_curso;

                $("#nivel-curso").value = curso.nivel;
                $("#letra-curso").value = curso.letra;

                $("#guardar-curso").textContent = "Actualizar curso";
                $("#cancelar-edicion").hidden = false;

                $("#nivel-curso").focus();

                mensaje("Editando curso: " + curso.nombre);
            });

            const botonDesactivar = document.createElement("button");
            botonDesactivar.textContent = "Desactivar";
            botonDesactivar.type = "button";
            botonDesactivar.className = "boton-accion peligro";

            botonDesactivar.addEventListener("click", async () => {
                const confirmar = window.confirm(
                    "¿Deseas desactivar el curso " + curso.nombre + "?"
                );

                if (!confirmar) return;

                try {
                    await solicitar(
                        `/api/admin/cursos/${curso.id_curso}`,
                        { method: "DELETE" }
                    );

                    cancelarEdicionCurso();
                    await cargarCursosAdmin();
                    await cargarCursosParaAlumnos();
                    await cargarCursosParaUsuarios();
                    await cargarUsuariosAdmin();
                    mensaje("Curso desactivado correctamente.");

                } catch (error) {
                    mensaje(error.message);
                }
            });

            celdaAcciones.append(
                botonEditar,
                botonDesactivar
            );
        } else {
            celdaAcciones.textContent = "Desactivado";
        }

        fila.append(
            celdaId,
            celdaNombre,
            celdaEstado,
            celdaAcciones
        );

        tabla.appendChild(fila);
    }
}


// Limpiar el formulario
function cancelarEdicionCurso() {
    cursoEditando = null;

    $("#form-curso").reset();
    $("#guardar-curso").textContent = "Crear curso";
    $("#cancelar-edicion").hidden = true;
}


// Crear o modificar
$("#form-curso").addEventListener("submit", async (evento) => {
    evento.preventDefault();

    const datos = {
        nivel: $("#nivel-curso").value.trim(),
        letra: $("#letra-curso").value.trim().toUpperCase()
    };

    const editando = cursoEditando !== null;

    const ruta = editando
        ? `/api/admin/cursos/${cursoEditando}`
        : "/api/admin/cursos";

    const metodo = editando ? "PUT" : "POST";

    try {
        const respuesta = await solicitar(ruta, {
            method: metodo,
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify(datos)
        });

        cancelarEdicionCurso();
        await cargarCursosAdmin();

        mensaje(respuesta.mensaje);

    } catch (error) {
        mensaje(error.message);
    }
});


// Cancelar edición
$("#cancelar-edicion").addEventListener("click", () => {
    cancelarEdicionCurso();
    mensaje("Edición cancelada.");
});


// ==========================================
// CRUD DE ALUMNOS - ADMINISTRADOR
// ==========================================

let alumnoEditando = null;


// Cargar cursos activos en el selector
async function cargarCursosParaAlumnos() {
    const cursos = await solicitar("/api/admin/cursos");
    const selector = $("#curso-alumno");
    const anterior = selector.value;

    selector.replaceChildren();

    const inicial = document.createElement("option");
    inicial.value = "";
    inicial.textContent = "Selecciona un curso";
    selector.appendChild(inicial);

    for (const curso of cursos) {
        if (!curso.activo) continue;

        const opcion = document.createElement("option");
        opcion.value = String(curso.id_curso);
        opcion.textContent = curso.nombre;

        selector.appendChild(opcion);
    }

    const existe = Array.from(selector.options).some(
        opcion => opcion.value === anterior
    );

    if (existe) {
        selector.value = anterior;
    }
}


// READ - Mostrar alumnos
async function cargarAlumnosAdmin() {
    const alumnos = await solicitar("/api/admin/alumnos");
    const tabla = $("#lista-alumnos-admin");

    tabla.replaceChildren();

    for (const alumno of alumnos) {
        const fila = document.createElement("tr");

        const celdaId = document.createElement("td");
        celdaId.textContent = alumno.id_alumno;

        const celdaCodigo = document.createElement("td");
        celdaCodigo.textContent = alumno.codigo_alumno;

        const celdaNombre = document.createElement("td");
        celdaNombre.textContent =
            alumno.nombres + " " + alumno.apellidos;

        const celdaCurso = document.createElement("td");
        celdaCurso.textContent = alumno.nombre_curso;

        const celdaEstado = document.createElement("td");
        celdaEstado.textContent =
            alumno.activo ? "Activo" : "Inactivo";

        const celdaAcciones = document.createElement("td");

        if (alumno.activo) {

            // BOTON EDITAR
            const botonEditar = document.createElement("button");
            botonEditar.type = "button";
            botonEditar.textContent = "Editar";
            botonEditar.className = "boton-accion";

            botonEditar.addEventListener("click", () => {
                const selector = $("#curso-alumno");

                const cursoDisponible = Array.from(
                    selector.options
                ).some(opcion =>
                    opcion.value === String(alumno.id_curso)
                );

                if (!cursoDisponible) {
                    mensaje(
                        "El curso del alumno está inactivo. " +
                        "No se puede editar desde este formulario."
                    );
                    return;
                }

                alumnoEditando = alumno.id_alumno;

                $("#codigo-alumno").value =
                    alumno.codigo_alumno;

                $("#nombres-alumno").value =
                    alumno.nombres;

                $("#apellidos-alumno").value =
                    alumno.apellidos;

                $("#curso-alumno").value =
                    String(alumno.id_curso);

                $("#guardar-alumno").textContent =
                    "Actualizar alumno";

                $("#cancelar-edicion-alumno").hidden = false;

                $("#codigo-alumno").focus();

                mensaje("Editando alumno: " + alumno.nombres);
            });

            // BOTON DESACTIVAR
            const botonDesactivar =
                document.createElement("button");

            botonDesactivar.type = "button";
            botonDesactivar.textContent = "Desactivar";
            botonDesactivar.className =
                "boton-accion peligro";

            botonDesactivar.addEventListener(
                "click",
                async () => {

                    const confirmar = window.confirm(
                        "¿Deseas desactivar a " +
                        alumno.nombres + " " +
                        alumno.apellidos + "?"
                    );

                    if (!confirmar) return;

                    try {
                        await solicitar(
                            `/api/admin/alumnos/${alumno.id_alumno}`,
                            { method: "DELETE" }
                        );

                        cancelarEdicionAlumno();
                        await cargarAlumnosAdmin();

                        mensaje(
                            "Alumno desactivado correctamente."
                        );

                    } catch (error) {
                        mensaje(error.message);
                    }
                }
            );

            celdaAcciones.append(
                botonEditar,
                botonDesactivar
            );

        } else {
            celdaAcciones.textContent = "Desactivado";
        }

        fila.append(
            celdaId,
            celdaCodigo,
            celdaNombre,
            celdaCurso,
            celdaEstado,
            celdaAcciones
        );

        tabla.appendChild(fila);
    }
}


// Limpiar formulario
function cancelarEdicionAlumno() {
    alumnoEditando = null;

    $("#form-alumno").reset();

    $("#guardar-alumno").textContent =
        "Crear alumno";

    $("#cancelar-edicion-alumno").hidden = true;
}


// CREATE y UPDATE
$("#form-alumno").addEventListener(
    "submit",
    async (evento) => {

        evento.preventDefault();

        const datos = {
            codigo_alumno:
                $("#codigo-alumno").value.trim(),
            nombres:
                $("#nombres-alumno").value.trim(),
            apellidos:
                $("#apellidos-alumno").value.trim(),
            id_curso:
                Number($("#curso-alumno").value)
        };

        const editando = alumnoEditando !== null;

        const ruta = editando
            ? `/api/admin/alumnos/${alumnoEditando}`
            : "/api/admin/alumnos";

        const metodo = editando ? "PUT" : "POST";

        const boton = $("#guardar-alumno");
        boton.disabled = true;

        try {
            const respuesta = await solicitar(ruta, {
                method: metodo,
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify(datos)
            });

            cancelarEdicionAlumno();
            await cargarAlumnosAdmin();

            mensaje(respuesta.mensaje);

        } catch (error) {
            mensaje(error.message);

        } finally {
            boton.disabled = false;
        }
    }
);


// Cancelar edicion
$("#cancelar-edicion-alumno").addEventListener(
    "click",
    () => {
        cancelarEdicionAlumno();
        mensaje("Edición cancelada.");
    }
);

// ==========================================
// CRUD DE USUARIOS - ADMINISTRADOR
// ==========================================

let usuarioEditando = null;


// Mostrar cursos solo cuando el rol es Profesor
function actualizarRolFormulario() {
    const esProfesor = $("#rol-usuario").value === "2";
    $("#asignacion-cursos").hidden = !esProfesor;
}

$("#rol-usuario").addEventListener(
    "change",
    actualizarRolFormulario
);


// Cargar cursos disponibles para asignar
async function cargarCursosParaUsuarios() {
    const cursos = await solicitar("/api/admin/cursos");
    const selector = $("#cursos-usuario");

    selector.replaceChildren();

    for (const curso of cursos) {
        if (!curso.activo) continue;

        const opcion = document.createElement("option");
        opcion.value = String(curso.id_curso);
        opcion.textContent = curso.nombre;
        selector.appendChild(opcion);
    }
}


// READ - Listar usuarios
async function cargarUsuariosAdmin() {
    const usuarios = await solicitar("/api/admin/usuarios");
    const tabla = $("#lista-usuarios-admin");

    tabla.replaceChildren();

    for (const usuario of usuarios) {
        const fila = document.createElement("tr");

        function crearCelda(texto) {
            const celda = document.createElement("td");
            celda.textContent = texto;
            return celda;
        }

        const cursos = usuario.cursos
            .map(curso => curso.nombre)
            .join(", ") || "No corresponde";

        const acciones = document.createElement("td");

        if (usuario.activo) {
            // EDITAR
            const editar = document.createElement("button");
            editar.type = "button";
            editar.textContent = "Editar";
            editar.className = "boton-accion";

            editar.addEventListener("click", () => {
                usuarioEditando = usuario.id_usuario;

                $("#nombre-usuario-form").value = usuario.nombre;
                $("#correo-usuario").value = usuario.correo;
                $("#login-usuario").value = usuario.nombre_usuario;
                $("#rol-usuario").value = String(usuario.id_rol);

                $("#clave-usuario").value = "";
                $("#clave-usuario").required = false;
                $("#clave-usuario").placeholder =
                    "Dejar vacío para conservar la contraseña";

                actualizarRolFormulario();

                const ids = usuario.cursos.map(
                    curso => String(curso.id_curso)
                );

                for (const opcion of $("#cursos-usuario").options) {
                    opcion.selected = ids.includes(opcion.value);
                }

                $("#guardar-usuario").textContent =
                    "Actualizar usuario";

                $("#cancelar-edicion-usuario").hidden = false;

                $("#nombre-usuario-form").focus();

                mensaje("Editando usuario: " + usuario.nombre);
            });

            // DESACTIVAR
            const desactivar = document.createElement("button");
            desactivar.type = "button";
            desactivar.textContent = "Desactivar";
            desactivar.className = "boton-accion peligro";

            desactivar.addEventListener("click", async () => {
                if (!window.confirm(
                    "¿Desactivar la cuenta " +
                    usuario.nombre_usuario + "?"
                )) return;

                try {
                    const respuesta = await solicitar(
                        `/api/admin/usuarios/${usuario.id_usuario}`,
                        { method: "DELETE" }
                    );

                    cancelarEdicionUsuario();
                    await cargarUsuariosAdmin();
                    mensaje(respuesta.mensaje);
                } catch (error) {
                    mensaje(error.message);
                }
            });

            acciones.append(editar, desactivar);

        } else {
            // REACTIVAR
            const activar = document.createElement("button");
            activar.type = "button";
            activar.textContent = "Activar";
            activar.className = "boton-accion";

            activar.addEventListener("click", async () => {
                try {
                    const respuesta = await solicitar(
                        `/api/admin/usuarios/${usuario.id_usuario}/activar`,
                        { method: "PATCH" }
                    );

                    await cargarUsuariosAdmin();
                    mensaje(respuesta.mensaje);
                } catch (error) {
                    mensaje(error.message);
                }
            });

            acciones.appendChild(activar);
        }

        fila.append(
            crearCelda(usuario.id_usuario),
            crearCelda(usuario.nombre),
            crearCelda(usuario.nombre_usuario),
            crearCelda(usuario.correo),
            crearCelda(usuario.rol),
            crearCelda(cursos),
            crearCelda(usuario.activo ? "Activo" : "Inactivo"),
            acciones
        );

        tabla.appendChild(fila);
    }
}


// Limpiar formulario de usuarios
function cancelarEdicionUsuario() {
    usuarioEditando = null;

    $("#form-usuario").reset();

    $("#clave-usuario").required = true;
    $("#clave-usuario").placeholder = "Mínimo 8 caracteres";

    $("#guardar-usuario").textContent = "Crear usuario";
    $("#cancelar-edicion-usuario").hidden = true;

    actualizarRolFormulario();
}


// CREATE y UPDATE
$("#form-usuario").addEventListener("submit", async (evento) => {
    evento.preventDefault();

    const cursos = Array.from(
        $("#cursos-usuario").selectedOptions
    ).map(opcion => Number(opcion.value));

    const datos = {
        nombre: $("#nombre-usuario-form").value.trim(),
        correo: $("#correo-usuario").value.trim(),
        nombre_usuario: $("#login-usuario").value.trim(),
        id_rol: Number($("#rol-usuario").value),
        password: $("#clave-usuario").value,
        cursos: $("#rol-usuario").value === "2" ? cursos : []
    };

    const editando = usuarioEditando !== null;

    const ruta = editando
        ? `/api/admin/usuarios/${usuarioEditando}`
        : "/api/admin/usuarios";

    const metodo = editando ? "PUT" : "POST";

    const boton = $("#guardar-usuario");
    boton.disabled = true;

    try {
        const respuesta = await solicitar(ruta, {
            method: metodo,
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify(datos)
        });

        cancelarEdicionUsuario();
        await cargarUsuariosAdmin();

        mensaje(respuesta.mensaje);

    } catch (error) {
        mensaje(error.message);

    } finally {
        boton.disabled = false;
    }
});


// Cancelar edición
$("#cancelar-edicion-usuario").addEventListener(
    "click",
    () => {
        cancelarEdicionUsuario();
        mensaje("Edición cancelada.");
    }
);

actualizarRolFormulario();
