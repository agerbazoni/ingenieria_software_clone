"""Oil & Gas Forecast API - punto de entrada de la aplicación FastAPI"""

from fastapi import FastAPI
import uvicorn
from monitoring import setup_metrics
from modulo_apis.routes import router

app = FastAPI(
    title="Oil & Gas Forecast API",
    version="1.0.0",
    description=(
        "API simple para consultar el listado de pozos "
        "y sus pronósticos de producción."
    ),
)


app.include_router(router)
setup_metrics(app)


if __name__ == "__main__":
    uvicorn.run("src.main:app", host="0.0.0.0", port=8000, reload=True)
