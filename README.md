# Control y pago de parqueaderos residenciales

Aplicación web (Flask + SQLAlchemy + SQLite/PostgreSQL) para controlar entradas y salidas, gestionar espacios,
liquidar tarifas automáticamente, registrar y conciliar pagos, y generar reportes y auditoría.

## Puesta en marcha

```bash
python3.12 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/flask --app run seed --reset      # crea la BD con datos de prueba (30 días de operación)
.venv/bin/flask --app run run               # http://127.0.0.1:5000  (solo localhost)
```

Las **credenciales de prueba se generan al azar** y quedan en `instance/demo_credentials.txt` (permisos 0600).
Usuarios: `admin`, `gerente`, `vigilante`, `vigilante2`, `contador`, `residente`.

Producción: `gunicorn -b 127.0.0.1:8000 'run:app'` detrás de un proxy inverso con **TLS 1.2+** (nginx/HAProxy) y
`FORCE_HTTPS=1`. No cree usuarios demo; use `flask --app run create-admin <usuario>`.

Pruebas: `.venv/bin/python -m pytest -q` (158 pruebas).

## Variables de entorno

| Variable | Uso |
|---|---|
| `SECRET_KEY` | Firma de sesiones y cadena de integridad de pagos. Si falta se genera en `instance/secret_key` (0600). **No la cambie** una vez hay pagos: invalidaría la verificación de integridad. |
| `FIELD_ENCRYPTION_KEY` | Clave Fernet que cifra teléfono y correo de residentes. Si falta se genera en `instance/field_key`. **Respáldela aparte**: sin ella esos datos no se pueden leer. |
| `DATABASE_URL` | Por defecto SQLite en `instance/`. Para PostgreSQL: `postgresql+psycopg://...` (instale `psycopg`). |
| `FORCE_HTTPS=1` | Cookies `Secure` + HSTS. |
| `SESSION_MINUTES` | Inactividad máxima de sesión (30). |
| `BACKUP_DIR`, `BACKUP_KEEP` | Destino y rotación de copias. |
| `DEVICE_API_KEY_SHA256` | SHA-256 de la API key de cámaras/lectores. Sin valor, la API responde 503. |
| `PAYMENT_WEBHOOK_SECRET` | Secreto HMAC del webhook de la pasarela. Sin valor, responde 503. |

## Uso como app de celular (PWA)

La aplicación es instalable: manifiesto (`/manifest.webmanifest`), service worker (`/sw.js`), íconos y pantalla
sin conexión. Solo se cachean archivos estáticos; **nunca** páginas, JSON ni PDF (datos personales y financieros).

* **Requisito: HTTPS.** Los navegadores solo instalan PWA y activan el service worker en HTTPS (o `localhost`).
  Publique la app detrás de un proxy con certificado válido (nginx/Caddy) y use `FORCE_HTTPS=1`.
* **Android (Chrome):** menú ⋮ → *Instalar app* (o el botón "Instalar app" de la barra superior).
* **iPhone (Safari):** botón Compartir → *Añadir a pantalla de inicio*.
* **Probar sin certificado:** en Android con depuración USB, `chrome://inspect` → *Port forwarding* `5000 → localhost:5000`;
  el teléfono verá `http://localhost:5000` como contexto seguro. La app no escucha en `0.0.0.0` por política de seguridad.
* Al cambiar archivos estáticos suba `SW_VERSION` en `app/views/pwa.py` para renovar la caché de los dispositivos.

## Roles y permisos

| Rol | Alcance |
|---|---|
| Administrador general | Todo, incluidos usuarios y copias de seguridad. |
| Administrador del conjunto | Parqueaderos, residentes, vehículos, tarifas, reportes, auditoría, accesos. |
| Vigilante | Consola de entradas/salidas, tablero, cobro en caja. |
| Contabilidad | Dashboard, cobros, pagos, anulaciones, conciliación, reportes financieros. |
| Residente | Portal: sus vehículos, movimientos, cobros, pagos y comprobantes (solo los propios). |
| **Súper usuario** | Todo lo anterior (salvo el portal de residentes) **más** licencias, apariencia y corrección de transacciones. Es el único rol que puede ver o crear otros súper usuarios. |

La matriz está en `app/constants.py` (`PERMISSIONS`) y se verifica en `tests/test_flows.py::test_role_matrix`.

## Súper usuario (menú «Súper usuario»)

* **Licencias** (`/super/licencias`): periodos de uso autorizados (inicio, vencimiento, activa/suspendida, extender 1–24
  meses). Sin licencia vigente la aplicación **se bloquea para todos** (redirige a una pantalla de «servicio no disponible»;
  la API responde 402) excepto el súper usuario, que siempre puede ingresar a renovarla. Tras el vencimiento hay unos
  **días de gracia** configurables (3 por defecto) y desde 15 días antes aparece un aviso. En bases ya existentes la
  migración crea una licencia de cortesía de 30 días.
* **Apariencia y nombres** (`/super/apariencia`): nombre de la aplicación y del conjunto, **logo** (PNG/JPG/WEBP ≤ 2 MB; se
  re-codifica a PNG para descartar contenido ajeno a la imagen), color institucional (se valida contraste con texto blanco),
  NIT, dirección, ciudad, teléfono, pie del comprobante, formato de impresión y días de gracia.
* **Transacciones** (`/super/transacciones`): modificar pagos, cobros y movimientos; eliminar uno a uno; o **borrar todas**.
  Cada acción exige **reconfirmar su contraseña** y un **motivo (≥ 10 caracteres)**; los borrados escriben antes una **copia de
  seguridad automática**, recalculan la cadena de integridad de pagos y dejan en la auditoría los valores *anteriores*.
  «Borrar todo» exige además escribir la frase `BORRAR TODAS LAS TRANSACCIONES` y conserva residentes, vehículos,
  parqueaderos, tarifas, usuarios, licencias, configuración y la bitácora. **Estas acciones son irreversibles salvo
  restaurando la copia de seguridad.**

## Mensualidades de parqueaderos privados

* Cree una tarifa de tipo **Mensualidad** (valor mensual y día de vencimiento, por defecto el 10).
* En **Mensualidades** (administrador, gerente y contabilidad) se genera el cobro del mes para cada parqueadero privado con
  vehículo asignado. Es **idempotente**: no duplica (índice único por parqueadero + periodo + residente).
* Si el residente usa **su propio** parqueadero privado, el tiempo de permanencia **no genera cobro** (lo cubre la
  mensualidad). Visitantes y parqueaderos no asignados siguen cobrándose por tiempo.
* Si el residente tiene mensualidades vencidas, el vigilante ve una **alerta** al registrar su ingreso (no se le impide entrar).
* Las mensualidades se cobran, concilian y descargan igual que cualquier cobro, y el residente las ve en su portal.

## Comprobante de pago imprimible

* Tras cobrar se muestra el comprobante con **Imprimir** (vista mínima `/pagos/comprobante/<id>/imprimir`), **Descargar PDF** y
  **Continuar**. Incluye logo, nombre, NIT, dirección, ciudad, teléfono, datos del pago, pie personalizado y huella de integridad.
* Dos formatos configurables: **tiquete 80 mm** (impresora térmica) u **hoja carta**; el PDF respeta el mismo formato.
* Opción de **abrir la impresión automáticamente** al cobrar. Los residentes también pueden imprimir sus propios comprobantes.
* Con la CSP estricta no hay scripts en línea: el botón usa `data-print` y el autoprint `data-autoprint`, manejados en `app.js`.

## Reglas de negocio clave

* **Una sola sesión abierta por placa y por parqueadero**, garantizado también con índices únicos parciales en la BD.
* **Liquidación** (`app/services/tariffs.py`): gracia → días completos (tarifa día) → resto por hora + fracción
  (la fracción nunca supera la hora) con tarifa nocturna por minuto → tope por día para el resto → tope máximo.
  Se elige la tarifa activa vigente de mayor prioridad y especificidad (eventos/temporadas con fechas).
* El cobro guarda el **desglose del cálculo**; modificar una tarifa no cambia cobros ya generados. Cada cambio de
  tarifa queda en `tariff_history` (antes → después, usuario, fecha) y en la auditoría.
* **Pagos**: parciales permitidos, sin sobrepago, referencia obligatoria en transferencia/electrónico. No se borran:
  se **anulan** con motivo. Cada pago se encadena con HMAC-SHA256 al anterior; `flask --app run verify-integrity`
  (y la pantalla de conciliación) detectan cualquier alteración directa en la BD.
* Estados de cobro: pendiente, pagado, vencido (pendiente con fecha límite pasada; visitantes vencen el mismo día,
  residentes a 5 días — constantes en `app/services/access.py`), anulado.
* **Auditoría** de solo inserción (el ORM bloquea UPDATE/DELETE) con usuario, fecha/hora e IP.

## Arquitectura y extensibilidad

```
app/models.py          modelo relacional
app/services/          reglas de negocio (accesos, tarifas, pagos, reportes, estadísticas, auditoría, backup)
app/views/             blueprints HTTP delgados; app/views/api.py = API de integración
app/templates, static  UI responsive sin scripts/estilos en línea (CSP estricta)
```

* **Lectura de placas (LPR) y QR**: `POST /api/v1/access/events` con `X-API-Key` y
  `{"plate":"ABC123","direction":"in|out","source":"lpr|qr","vehicle_type":"car"}`. Reutiliza exactamente los mismos
  servicios que la consola del vigilante (misma validación, tarifa y auditoría); en salida responde
  `barrier_open` cuando no hay valor por pagar. Genere la clave con `python -c "import secrets,hashlib;k=secrets.token_urlsafe(32);print(k,hashlib.sha256(k.encode()).hexdigest())"`.
* **Pasarela de pagos**: implemente `PaymentGateway` (`app/services/payments.py`), regístrela con `set_gateway()`
  y apunte el webhook del proveedor a `POST /api/v1/payments/webhook` (firma HMAC `X-Signature`, idempotente). El
  portal ya muestra el botón "Pagar en línea", deshabilitado hasta activar la pasarela.
* **Escalamiento**: cambie `DATABASE_URL` a PostgreSQL (los índices parciales, `RETURNING` y bloqueos de fila ya son
  compatibles). La aplicación no guarda estado en memoria entre peticiones, por lo que puede correr varios workers.

## Protección de datos y seguridad

Contraseñas con hash scrypt (Werkzeug) y política mínima de 10 caracteres; bloqueo tras 5 intentos fallidos;
cambio obligatorio en el primer ingreso; CSRF en todos los formularios; cookies HttpOnly/SameSite; CSP, X-Frame-Options,
nosniff; teléfono y correo cifrados en reposo (Fernet); consultas parametrizadas (ORM); Excel protegido contra
inyección de fórmulas; errores genéricos al usuario y detalle solo en el log del servidor.

## Copias de seguridad

* Manual: menú *Copias de seguridad* (admin general) o `flask --app run backup`.
* Programada (cron diario): `0 2 * * * cd /ruta/parqueaderos && .venv/bin/flask --app run backup`.
* PostgreSQL: use `pg_dump` y respalde también `FIELD_ENCRYPTION_KEY`.
* Las copias contienen datos personales (cifrados) y quedan con permisos 0600 en un directorio 0700; guárdelas fuera
  del servidor.

## Limitaciones conocidas

* Sin MFA ni SSO (SAML/OIDC): la autenticación es local usuario/contraseña. Para cumplir una política corporativa
  que lo exija, integre un proveedor OIDC delante o mediante Flask-Login + Authlib.
* No hay límite de peticiones por IP (solo bloqueo por cuenta); aplíquelo en el proxy inverso.
* Chart.js 4.5.1 se sirve localmente (`static/js/chart.umd.min.js`, licencia MIT) para no depender de CDN.
