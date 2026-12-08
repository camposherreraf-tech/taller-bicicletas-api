# 🚲 API Taller de Bicicletas

## 👉 Cómo acceder a la API

**URL base (clic para abrir):** https://franpro.pythonanywhere.com/

**Publicada en:** PythonAnywhere (plan gratuito). No requiere instalar nada ni iniciar sesión: basta pegar la URL en el navegador.

URLs listas para pegar en la barra de direcciones:

| Qué muestra | URL |
|---|---|
| Presentación de la API y lista de rutas | https://franpro.pythonanywhere.com/ |
| Listado completo | https://franpro.pythonanywhere.com/reparaciones |
| Un elemento | https://franpro.pythonanywhere.com/reparaciones/1 |
| Filtro por estado | https://franpro.pythonanywhere.com/reparaciones?estado=lista |
| Solo las atrasadas | https://franpro.pythonanywhere.com/reparaciones?atrasada=true |
| Resumen y alertas | https://franpro.pythonanywhere.com/resumen |

Los métodos POST, PUT, PATCH y DELETE se prueban con los ejemplos de la sección [Ejemplos de uso](#ejemplos-de-uso).

---

## 👤 Integrantes

- Francisco Andrés campos herrrera — 27084

## 🧩 El problema

1. **¿Cuál es el problema?** El taller de bicicletas de mi tío anota las reparaciones en un cuaderno de papel. Con frecuencia se pierden hojas, se olvida avisar a los clientes cuando su bicicleta está lista y nadie sabe qué reparaciones llevan días atrasadas. Pasa todas las semanas y provoca clientes molestos y plata sin cobrar a tiempo.
2. **¿A quién afecta?** A mi tío, dueño de un taller de barrio, y a sus clientes.
3. **¿Qué datos hay que guardar o consultar?** Reparaciones: cliente (alias), descripción del trabajo, estado, precio estimado y fecha de ingreso. Se consulta qué está lista, qué está atrasada y cuánto dinero queda pendiente.
4. **¿Por qué una API?** Porque una app del celular, una planilla o un mensaje automático de WhatsApp podrían registrar y consultar las reparaciones sin depender del cuaderno.

> Todos los datos de ejemplo son ficticios (clientes con alias). No hay datos personales reales.

## 🗂️ Recurso `reparaciones` y sus campos

| Campo | Tipo | Obligatorio | Reglas de validación |
|---|---|---|---|
| `id` | número entero | automático | Lo asigna la API |
| `cliente` | texto | Sí | 1 a 60 caracteres. Usar alias, no nombres reales |
| `descripcion` | texto | Sí | 1 a 200 caracteres |
| `estado` | categoría | No (por defecto `recibida`) | `recibida`, `en_proceso`, `lista`, `entregada` |
| `precio_estimado` | número entero (pesos) | Sí | Entre 0 y 500000 |
| `fecha_ingreso` | fecha | No (por defecto hoy) | Formato `AAAA-MM-DD`, no futura, posterior al año 2000 |
| `dias_en_taller` | número | calculado | Días desde `fecha_ingreso` hasta hoy |
| `atrasada` | verdadero/falso | calculado | `true` si no está `entregada` y lleva más de 7 días |

**Lógica propia:** la API calcula `dias_en_taller` y `atrasada` en cada reparación, permite filtrar con `?estado=` y `?atrasada=true`, y `/resumen` entrega el conteo por estado, la lista de atrasadas y el monto pendiente de cobro.

## 📍 Endpoints

| Método | Ruta | Qué hace | Códigos |
|---|---|---|---|
| GET | `/` | Presenta la API y lista las rutas | 200 |
| GET | `/reparaciones` | Lista reparaciones (filtros `?estado=` y `?atrasada=`) | 200, 400 |
| GET | `/reparaciones/{id}` | Obtiene una reparación | 200, 404 |
| POST | `/reparaciones` | Crea una reparación | 201, 400 |
| PUT | `/reparaciones/{id}` | Reemplaza una reparación (todos los campos) | 200, 400, 404 |
| PATCH | `/reparaciones/{id}` | Modifica campos sueltos | 200, 400, 404 |
| DELETE | `/reparaciones/{id}` | Elimina una reparación | 200, 404 |
| GET | `/resumen` | Conteo por estado, atrasadas y monto pendiente | 200 |

Otros códigos: **405** si el método no está permitido en esa ruta y **429** si se superan las peticiones permitidas.

## 🧪 Ejemplos de uso

Reemplace `franpro` si usa otra URL. Los ejemplos funcionan tal como están escritos (en PowerShell use `curl.exe`).

**GET (listar con filtro)**

```bash
curl "https://franpro.pythonanywhere.com/reparaciones?estado=lista"
```

```json
{"total": 1, "reparaciones": [{"id": 1, "cliente": "Cliente A", "descripcion": "Cambio de cámara rueda trasera", "estado": "lista", "precio_estimado": 8000, "fecha_ingreso": "2026-12-05", "dias_en_taller": 2, "atrasada": false}]}
```

**POST (crear)**

```bash
curl -X POST "https://franpro.pythonanywhere.com/reparaciones" \
  -H "Content-Type: application/json" \
  -d '{"cliente": "Cliente D", "descripcion": "Cambio de rayos", "precio_estimado": 5000}'
```

```json
{"id": 4, "cliente": "Cliente D", "descripcion": "Cambio de rayos", "estado": "recibida", "precio_estimado": 5000, "fecha_ingreso": "2026-12-07", "dias_en_taller": 0, "atrasada": false}
```
Código de respuesta: **201**.

**PUT (reemplazar)**

```bash
curl -X PUT "https://franpro.pythonanywhere.com/reparaciones/4" \
  -H "Content-Type: application/json" \
  -d '{"cliente": "Cliente D", "descripcion": "Cambio de rayos y centrado", "estado": "en_proceso", "precio_estimado": 9000, "fecha_ingreso": "2026-12-07"}'
```

Respuesta **200** con la reparación actualizada.

**PATCH (modificar un campo)**

```bash
curl -X PATCH "https://franpro.pythonanywhere.com/reparaciones/4" \
  -H "Content-Type: application/json" \
  -d '{"estado": "lista"}'
```

Respuesta **200** con la reparación actualizada.

**DELETE (eliminar)**

```bash
curl -X DELETE "https://franpro.pythonanywhere.com/reparaciones/4"
```

```json
{"mensaje": "Reparación 4 eliminada."}
```

**Error de validación (400)**

```bash
curl -X POST "https://franpro.pythonanywhere.com/reparaciones" \
  -H "Content-Type: application/json" \
  -d '{"cliente": "Cliente E"}'
```

```json
{"error": "Faltan campos obligatorios: descripcion, precio_estimado."}
```

**Ejemplo con Python `requests`**

```python
import requests

base = "https://franpro.pythonanywhere.com"
r = requests.post(f"{base}/reparaciones", json={
    "cliente": "Cliente F",
    "descripcion": "Ajuste de frenos",
    "precio_estimado": 7000,
})
print(r.status_code, r.json())
```

## 🔒 Seguridad

- **Límite de peticiones (429):** 60 por minuto por IP en general y 20 por minuto en POST, PUT, PATCH y DELETE (Flask-Limiter). Evita que alguien sature el servicio.
- **Topes de datos:** `cliente` máx. 60 caracteres, `descripcion` máx. 200, `precio_estimado` entre 0 y 500000 y máximo 500 reparaciones en la base, para que nadie pueda llenarla.
- **Validación (400):** campos obligatorios, tipos, rangos, estados permitidos, fechas válidas y rechazo de campos desconocidos, con mensajes claros.
- **Errores sin detalles internos:** todos los errores devuelven un mensaje genérico en JSON, sin trazas ni rutas del servidor.
- **Consultas SQL parametrizadas:** evitan la inyección SQL.
- **Sin secretos en el código:** la API no usa contraseñas ni tokens.

## ▶️ Cómo ejecutarla

**En local**

```bash
git clone https://github.com/camposherreraf-tech/taller-bicicletas-api.git
cd taller-bicicletas-api
pip install -r requirements.txt
python app.py
```

Abrir http://127.0.0.1:5000/. La base `taller.db` se crea sola con tres reparaciones de ejemplo.

**Publicación:** en PythonAnywhere con una web app Flask (configuración manual), apuntando el archivo WSGI a `app.py`. La base SQLite se conserva entre reinicios.

**Estructura del repositorio**

```
├── app.py            # API completa (rutas, validación, límite, base de datos)
├── requirements.txt  # Dependencias: Flask y Flask-Limiter
├── .gitignore
└── README.md
```
