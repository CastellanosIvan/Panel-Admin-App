# Alpha+ Backend API

API FastAPI + SQLAlchemy + SQLite para HU-13 a HU-17. Consulta `../README.md` para requisitos y ejecución completa.

```powershell
cd backend
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn app.main:app --reload
```

Documentación interactiva: http://127.0.0.1:8000/docs
