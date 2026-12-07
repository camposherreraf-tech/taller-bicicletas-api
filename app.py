"""API REST del taller de bicicletas: registro y seguimiento de reparaciones."""
import os
import sqlite3
from datetime import date, timedelta

from flask import Flask, g, jsonify, request
from flask_limiter import Limiter

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "taller.db")

ESTADOS = ["recibida", "en_proceso", "lista", "entregada"]
DIAS_ATRASO = 7          # más de 7 días sin entregar = atrasada
MAX_REGISTROS = 500      # tope de filas en la base
MAX_CLIENTE = 60
MAX_DESCRIPCION = 200
MAX_PRECIO = 500000
CAMPOS = ["cliente", "descripcion", "estado", "precio_estimado", "fecha_ingreso"]

app = Flask(__name__)
app.json.sort_keys = False
app.json.ensure_ascii = False


def clave_ip():
    """IP real del visitante (detrás del proxy del hosting)."""
    xff = request.headers.get("X-Forwarded-For", "")
    return xff.split(",")[0].strip() or request.remote_addr or "desconocida"


limiter = Limiter(
    clave_ip,
    app=app,
    default_limits=["60 per minute"],
    storage_uri="memory://",
)


# ---------------------------------------------------------------- base de datos
def conectar():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    return con


def db():
    if "db" not in g:
        g.db = conectar()
    return g.db


@app.teardown_appcontext
def cerrar_db(_exc):
    con = g.pop("db", None)
    if con is not None:
        con.close()


def iniciar_db():
    con = conectar()
    con.execute(
        """CREATE TABLE IF NOT EXISTS reparaciones (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            cliente TEXT NOT NULL,
            descripcion TEXT NOT NULL,
            estado TEXT NOT NULL,
            precio_estimado INTEGER NOT NULL,
            fecha_ingreso TEXT NOT NULL
        )"""
    )
    if con.execute("SELECT COUNT(*) FROM reparaciones").fetchone()[0] == 0:
        hoy = date.today()
        ejemplos = [
            ("Cliente A", "Cambio de cámara rueda trasera", "lista", 8000,
             (hoy - timedelta(days=2)).isoformat()),
            ("Cliente B", "Ajuste de frenos y cambios", "en_proceso", 15000,
             (hoy - timedelta(days=10)).isoformat()),
            ("Cliente C", "Cadena nueva y engrase", "entregada", 12000,
             (hoy - timedelta(days=15)).isoformat()),
        ]
        con.executemany(
            "INSERT INTO reparaciones (cliente, descripcion, estado, "
            "precio_estimado, fecha_ingreso) VALUES (?,?,?,?,?)",
            ejemplos,
        )
    con.commit()
    con.close()


iniciar_db()


# ------------------------------------------------------------------- utilidades
class ErrorValidacion(Exception):
    pass


def fila_a_dict(fila):
    d = dict(fila)
    dias = (date.today() - date.fromisoformat(d["fecha_ingreso"])).days
    d["dias_en_taller"] = dias
    d["atrasada"] = d["estado"] != "entregada" and dias > DIAS_ATRASO
    return d


def texto(valor, nombre, maximo):
    if not isinstance(valor, str):
        raise ErrorValidacion(f"'{nombre}' debe ser texto.")
    valor = valor.strip()
    if not valor:
        raise ErrorValidacion(f"'{nombre}' no puede estar vacío.")
    if len(valor) > maximo:
        raise ErrorValidacion(f"'{nombre}' no puede superar {maximo} caracteres.")
    return valor


def validar_campo(nombre, valor):
    if nombre == "cliente":
        return texto(valor, "cliente", MAX_CLIENTE)
    if nombre == "descripcion":
        return texto(valor, "descripcion", MAX_DESCRIPCION)
    if nombre == "estado":
        if valor not in ESTADOS:
            raise ErrorValidacion(f"'estado' debe ser uno de: {', '.join(ESTADOS)}.")
        return valor
    if nombre == "precio_estimado":
        if isinstance(valor, bool) or not isinstance(valor, int):
            raise ErrorValidacion("'precio_estimado' debe ser un número entero (pesos).")
        if not 0 <= valor <= MAX_PRECIO:
            raise ErrorValidacion(f"'precio_estimado' debe estar entre 0 y {MAX_PRECIO}.")
        return valor
    if nombre == "fecha_ingreso":
        if not isinstance(valor, str):
            raise ErrorValidacion("'fecha_ingreso' debe ser texto con formato AAAA-MM-DD.")
        try:
            f = date.fromisoformat(valor)
        except ValueError:
            raise ErrorValidacion("'fecha_ingreso' no es una fecha válida (use AAAA-MM-DD).")
        if f > date.today():
            raise ErrorValidacion("'fecha_ingreso' no puede ser una fecha futura.")
        if f.year < 2000:
            raise ErrorValidacion("'fecha_ingreso' debe ser posterior al año 2000.")
        return f.isoformat()


def validar(datos, obligatorios):
    if not isinstance(datos, dict) or not datos:
        raise ErrorValidacion("El cuerpo debe ser un JSON (objeto) con los campos de la reparación.")
    desconocidos = [c for c in datos if c not in CAMPOS]
    if desconocidos:
        raise ErrorValidacion(f"Campos no permitidos: {', '.join(map(str, desconocidos))}.")
    faltan = [c for c in obligatorios if c not in datos]
    if faltan:
        raise ErrorValidacion(f"Faltan campos obligatorios: {', '.join(faltan)}.")
    return {c: validar_campo(c, v) for c, v in datos.items()}


def cuerpo_json():
    return request.get_json(force=True, silent=True)


def buscar(rid):
    fila = db().execute("SELECT * FROM reparaciones WHERE id = ?", (rid,)).fetchone()
    if fila is None:
        return None
    return fila


def no_encontrada(rid):
    return jsonify(error=f"No existe la reparación con id {rid}."), 404


# ------------------------------------------------------------------------ rutas
@app.get("/")
def inicio():
    base = request.host_url.rstrip("/")
    return jsonify(
        nombre="API Taller de Bicicletas",
        descripcion="Registro y seguimiento de reparaciones de un taller de bicicletas.",
        version="1.0",
        rutas={
            "listar": f"GET {base}/reparaciones",
            "filtrar_por_estado": f"GET {base}/reparaciones?estado=lista",
            "solo_atrasadas": f"GET {base}/reparaciones?atrasada=true",
            "obtener_una": f"GET {base}/reparaciones/1",
            "crear": f"POST {base}/reparaciones",
            "reemplazar": f"PUT {base}/reparaciones/1",
            "modificar": f"PATCH {base}/reparaciones/1",
            "eliminar": f"DELETE {base}/reparaciones/1",
            "resumen": f"GET {base}/resumen",
        },
        estados_validos=ESTADOS,
    )


@app.get("/reparaciones")
def listar():
    sql, params = "SELECT * FROM reparaciones", []
    estado = request.args.get("estado")
    if estado is not None:
        if estado not in ESTADOS:
            return jsonify(error=f"'estado' debe ser uno de: {', '.join(ESTADOS)}."), 400
        sql += " WHERE estado = ?"
        params.append(estado)
    sql += " ORDER BY id"
    filas = [fila_a_dict(f) for f in db().execute(sql, params).fetchall()]

    atrasada = request.args.get("atrasada")
    if atrasada is not None:
        if atrasada.lower() not in ("true", "false"):
            return jsonify(error="'atrasada' debe ser true o false."), 400
        quiero = atrasada.lower() == "true"
        filas = [f for f in filas if f["atrasada"] == quiero]
    return jsonify(total=len(filas), reparaciones=filas)


@app.get("/reparaciones/<int:rid>")
def obtener(rid):
    fila = buscar(rid)
    if fila is None:
        return no_encontrada(rid)
    return jsonify(fila_a_dict(fila))


@app.post("/reparaciones")
@limiter.limit("20 per minute")
def crear():
    total = db().execute("SELECT COUNT(*) FROM reparaciones").fetchone()[0]
    if total >= MAX_REGISTROS:
        return jsonify(error=f"Se alcanzó el máximo de {MAX_REGISTROS} reparaciones."), 400
    datos = validar(cuerpo_json(), ["cliente", "descripcion", "precio_estimado"])
    datos.setdefault("estado", "recibida")
    datos.setdefault("fecha_ingreso", date.today().isoformat())
    cur = db().execute(
        "INSERT INTO reparaciones (cliente, descripcion, estado, precio_estimado, fecha_ingreso) "
        "VALUES (:cliente, :descripcion, :estado, :precio_estimado, :fecha_ingreso)",
        datos,
    )
    db().commit()
    return jsonify(fila_a_dict(buscar(cur.lastrowid))), 201


@app.put("/reparaciones/<int:rid>")
@limiter.limit("20 per minute")
def reemplazar(rid):
    if buscar(rid) is None:
        return no_encontrada(rid)
    datos = validar(cuerpo_json(), CAMPOS)
    datos["id"] = rid
    db().execute(
        "UPDATE reparaciones SET cliente=:cliente, descripcion=:descripcion, estado=:estado, "
        "precio_estimado=:precio_estimado, fecha_ingreso=:fecha_ingreso WHERE id=:id",
        datos,
    )
    db().commit()
    return jsonify(fila_a_dict(buscar(rid))), 200


@app.patch("/reparaciones/<int:rid>")
@limiter.limit("20 per minute")
def modificar(rid):
    if buscar(rid) is None:
        return no_encontrada(rid)
    datos = validar(cuerpo_json(), [])
    # Los nombres de columna vienen de la lista CAMPOS (validada), no del usuario.
    sets = ", ".join(f"{c} = :{c}" for c in datos)
    datos["id"] = rid
    db().execute(f"UPDATE reparaciones SET {sets} WHERE id = :id", datos)
    db().commit()
    return jsonify(fila_a_dict(buscar(rid))), 200


@app.delete("/reparaciones/<int:rid>")
@limiter.limit("20 per minute")
def eliminar(rid):
    if buscar(rid) is None:
        return no_encontrada(rid)
    db().execute("DELETE FROM reparaciones WHERE id = ?", (rid,))
    db().commit()
    return jsonify(mensaje=f"Reparación {rid} eliminada."), 200


@app.get("/resumen")
def resumen():
    filas = [fila_a_dict(f) for f in db().execute("SELECT * FROM reparaciones ORDER BY id")]
    por_estado = {e: 0 for e in ESTADOS}
    for f in filas:
        por_estado[f["estado"]] += 1
    atrasadas = [
        {"id": f["id"], "cliente": f["cliente"], "estado": f["estado"],
         "dias_en_taller": f["dias_en_taller"]}
        for f in filas if f["atrasada"]
    ]
    pendiente = sum(f["precio_estimado"] for f in filas if f["estado"] != "entregada")
    return jsonify(
        total_reparaciones=len(filas),
        por_estado=por_estado,
        dias_para_considerar_atraso=DIAS_ATRASO,
        atrasadas=atrasadas,
        monto_pendiente_de_cobro=pendiente,
    )


# ------------------------------------------------------------ manejo de errores
@app.errorhandler(ErrorValidacion)
def error_validacion(e):
    return jsonify(error=str(e)), 400


@app.errorhandler(400)
def error_400(_e):
    return jsonify(error="Solicitud incorrecta."), 400


@app.errorhandler(404)
def error_404(_e):
    return jsonify(error="Ruta no encontrada. Revise la lista de rutas en la URL base."), 404


@app.errorhandler(405)
def error_405(_e):
    return jsonify(error="Método no permitido para esta ruta."), 405


@app.errorhandler(429)
def error_429(_e):
    return jsonify(error="Demasiadas peticiones. Espere un minuto e intente de nuevo."), 429


@app.errorhandler(500)
def error_500(_e):
    return jsonify(error="Error interno. Intente más tarde."), 500


if __name__ == "__main__":
    app.run(debug=False)
