# Adaptive Cyber Deception System Using AI

Prototype based on the project patent concept.

## Windows PowerShell

```powershell
py -m venv .venv
.\\.venv\\Scripts\\Activate.ps1
python -m pip install --upgrade pip
pip install -e ".[dev]"
pytest
uvicorn adcs.api.main:app --reload
```

Open http://127.0.0.1:8000/docs

## Layout

- `src/adcs/interceptor` - file access interception
- `src/adcs/risk` - weighted risk scoring
- `src/adcs/ml` - anomaly detection
- `src/adcs/deception` - dynamic decoy generation
- `src/adcs/trust` - progressive trust
- `src/adcs/feedback` - feedback and learning
- `src/adcs/storage` - persistence
- `src/adcs/api` - FastAPI application
- `tests` - automated tests
