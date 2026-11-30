# SGI Clínica Dental Maró

Sistema de gestión de inventario y abastecimiento: insumos y lotes (FEFO), alertas,
órdenes de compra con recepción parcial, trazabilidad y conteo físico de lotes,
kits quirúrgicos, panel BI y auditoría.

- **Backend:** Django 5 + Django REST Framework + PostgreSQL 15 (carpeta `backend/`)
- **Frontend:** Vue 3 + Vite + Tailwind 4 (carpeta `frontend/`)
- Todo se levanta con **Docker Compose**; no hace falta instalar Python ni Node.

## Requisitos

- Docker y Docker Compose v2 (`docker compose version`)
- Git
- Puertos libres: **5173** (frontend), **8000** (backend) y **5432** (PostgreSQL).
  Si alguno está ocupado, ver [Puertos y nombres configurables](#puertos-y-nombres-configurables).

## Levantar desde cero

```bash
git clone https://github.com/gosuux/SGIClinicaDentalMaro-Mi_Local.git
cd SGIClinicaDentalMaro-Mi_Local

# 1) Construir y arrancar (la primera vez tarda unos minutos).
#    El backend aplica las migraciones automáticamente al arrancar.
docker compose up -d --build

# 2) Comprobar que todo está arriba y que las migraciones se aplicaron
docker compose ps
docker compose exec backend python manage.py showmigrations inventario

# 3) Crear el primer usuario administrador (pide la contraseña por consola)
docker compose exec backend python manage.py crear_administrador --username admin --email tu-correo@ejemplo.cl
```

Abrir **http://localhost:5173** e iniciar sesión con ese usuario.

### Inicio de sesión con código (MFA)

Después de la contraseña, el sistema pide un código de 6 dígitos que se envía por correo.
En desarrollo, si no configuraste el correo (ver abajo), el código **no se envía**: aparece en los logs del backend:

```bash
docker compose logs backend | grep "\[MFA\]"
```

Con `DJANGO_DEBUG=True` (valor por defecto) también se acepta el código de desarrollo **`123456`**.
Ese código no funciona con `DJANGO_DEBUG=False`.

## Datos de demostración (opcional)

Para ver el Dashboard, el Panel BI, las alertas, las órdenes y los kits con contenido,
se pueden generar datos **ficticios** (todo con prefijo `DEMO`). El comando es repetible:
no borra nada y no duplica si se ejecuta otra vez.

```bash
docker compose exec backend python manage.py datos_demo
```

Opcionalmente crea también usuarios de prueba por rol (`demo_admin`, `demo_bodega`, `demo_dentista`)
con la contraseña que elijas:

```bash
docker compose exec backend python manage.py datos_demo --con-usuarios --clave-usuarios 'ElijeUnaClave-123'
```

> No uses `seed_data` salvo que quieras **borrar** el inventario: ese comando limpia la base antes de poblarla.

## Pruebas

```bash
docker compose exec backend python manage.py test inventario
docker compose exec frontend npm run build      # comprueba que el frontend compila
```

## Configuración (variables de entorno)

Todo es opcional en desarrollo. Para cambiar algo, copia el ejemplo y edítalo
(el archivo `backend/.env` **no** se sube a Git):

```bash
cp backend/.env.example backend/.env
docker compose restart backend
```

| Variable | Para qué |
|---|---|
| `DJANGO_SECRET_KEY` | Clave de Django. Obligatoria si `DJANGO_DEBUG=False`. |
| `DJANGO_DEBUG` | `True` por defecto (desarrollo). |
| `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `DEFAULT_FROM_EMAIL` | Envío real de correos (Gmail con *App Password*). Si están vacías, los correos se imprimen en `docker compose logs backend`. |

### Puertos y nombres configurables

Si ya tienes otra copia corriendo o un puerto ocupado, define estas variables al levantar
(o en un archivo `.env` en la raíz del proyecto, junto a `docker-compose.yml`):

| Variable | Por defecto |
|---|---|
| `FRONTEND_PORT` | `5173` |
| `BACKEND_PORT` | `8000` |
| `DB_HOST_PORT` | `5432` |
| `VITE_API_URL` | `http://localhost:8000/api/` (debe usar el mismo puerto que `BACKEND_PORT`) |
| `MARO_PREFIX` | `maro` (prefijo de los nombres de contenedor) |

Ejemplo de una segunda copia en otros puertos, con su propio proyecto y volumen de base de datos:

```bash
MARO_PREFIX=maro2 FRONTEND_PORT=5174 BACKEND_PORT=8001 DB_HOST_PORT=5433 \
VITE_API_URL=http://localhost:8001/api/ \
docker compose -p maro2 up -d --build
```

## Comandos útiles

```bash
docker compose logs -f backend         # ver logs del backend
docker compose restart frontend        # reiniciar el frontend
docker compose down                    # apagar (conserva la base de datos)
docker compose down -v                 # apagar y BORRAR la base de datos
```

## Roles

| Rol | Acceso |
|---|---|
| ADMINISTRADOR | Todo, incluida Auditoría y la aprobación de conteos físicos |
| BODEGA | Inventario, alertas, compras, recepción, lotes, conteos y kits |
| DENTISTA / ASISTENTE | Dashboard y consulta |

## Lector de códigos

El botón **Cámara** lee códigos de barras/QR con la cámara. También funciona una
**pistola lectora** USB/Bluetooth en modo teclado: basta escanear en Insumos,
Movimientos o Trazabilidad, sin hacer clic en ningún campo.
