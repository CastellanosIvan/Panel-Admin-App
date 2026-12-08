# Alpha+ Administración

Panel administrativo React + Vite y API FastAPI con base de datos SQLite.

## Módulos incluidos

- **HU-13 – Películas:** catálogo propio, alta, consulta, edición, eliminación y activación/desactivación. El catálogo externo FlashTV se mantiene separado.
- **HU-14 – Series y episodios:** administración de series propias, temporadas y episodios. El contenido importado del proveedor es de solo lectura.
- **HU-15 – Canales:** CRUD de canales propios, búsqueda y activación/desactivación. Los canales externos se consultan por separado.
- **HU-16 – Usuarios y suscripciones:** alta, consulta, edición, eliminación, roles, estado de usuario y administración de suscripciones. Las contraseñas se almacenan con PBKDF2-HMAC-SHA256.
- **HU-17 – Programación EPG:** alta, consulta, edición y eliminación de programas de canales propios; valida horario final y evita traslapes.

## Requisitos

- Python 3.10 o superior
- Node.js 20.19+ o 22.12+
- npm

## Preparar backend (Windows PowerShell)

```powershell
cd backend
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn app.main:app --reload
```

API: http://127.0.0.1:8000  
Documentación: http://127.0.0.1:8000/docs  
Estado: http://127.0.0.1:8000/api/health

La aplicación crea las tablas faltantes al iniciar, sin borrar las tablas existentes. La base local `alpha_plus.db` se conserva en la carpeta backend.

## Preparar frontend (otra terminal)

```powershell
cd frontend
npm ci
npm run dev
```

Abrir la URL local que indique Vite (normalmente http://localhost:5173).

## Integración Xtream (opcional)

Para activar el catálogo externo, configurar `XTREAM_BASE_URL`, `XTREAM_USERNAME` y `XTREAM_PASSWORD` en `backend/.env`. No compartir ni subir ese archivo. Los registros propios de Alpha+ se mantienen separados de los datos del proveedor.

## Notas de seguridad y alcance

- Esta entrega es un panel administrativo local de desarrollo. Antes de publicarlo en Internet, implementar autenticación de administradores, autorización por roles, HTTPS, gestión de secretos y políticas de respaldo.
- Las contraseñas de usuarios se guardan como hashes PBKDF2; no se implementó inicio de sesión/autenticación de usuarios finales en esta etapa.
- Los enlaces de reproducción deben ser URLs que el administrador esté autorizado a utilizar.
- La programación EPG administrada aquí corresponde a canales propios; la consulta EPG del proveedor sigue disponible en su ruta de catálogo externo.
