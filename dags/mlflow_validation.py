"""DAG de prueba: Validar que MLflow está integrado correctamente."""

from datetime import datetime
from typing import Any

from airflow.decorators import dag, task


@dag(
    dag_id="test_mlflow_integration",
    description="Test MLflow connection and basic experiment tracking",
    schedule=None,
    start_date=datetime(2024, 1, 1),
    catchup=False,
    tags=["mlflow", "test"],
)
def test_mlflow() -> None:
    """Test MLflow integration with Airflow."""

    @task
    def check_mlflow_connection() -> dict[str, str]:
        """Verifica que MLflow esté accesible."""
        import mlflow

        mlflow.set_tracking_uri("http://mlflow:5000")
        uri = mlflow.get_tracking_uri()
        print(f"✓ MLflow tracking URI: {uri}")

        client = mlflow.tracking.MlflowClient()
        experiments = client.search_experiments()
        print(f"✓ MLflow conectado. Experimentos existentes: {len(experiments)}")
        return {"status": "connected"}

    @task
    def train_test_model() -> dict[str, float]:
        """Entrena un modelo de prueba y lo registra en MLflow."""
        import mlflow
        import mlflow.sklearn
        from sklearn.datasets import make_regression
        from sklearn.ensemble import RandomForestRegressor
        from sklearn.metrics import mean_squared_error, r2_score
        from sklearn.model_selection import train_test_split

        mlflow.set_tracking_uri("http://mlflow:5000")
        mlflow.set_experiment("test_experiment")

        # Generar datos de prueba
        # pylint: disable=invalid-name
        X, y = make_regression(n_samples=100, n_features=10, noise=10, random_state=42)
        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=0.2, random_state=42
        )

        with mlflow.start_run(run_name="rf_baseline"):
            model = RandomForestRegressor(n_estimators=50, random_state=42)
            model.fit(X_train, y_train)

            y_pred = model.predict(X_test)
            mse = mean_squared_error(y_test, y_pred)
            rmse = mse**0.5
            r2 = r2_score(y_test, y_pred)

            mlflow.log_params(
                {
                    "n_estimators": 50,
                    "random_state": 42,
                }
            )
            mlflow.log_metrics(
                {
                    "rmse": rmse,
                    "r2": r2,
                }
            )
            mlflow.sklearn.log_model(
                model,
                artifact_path="model",
                registered_model_name="test_model",
                pip_requirements=["scikit-learn==1.9.0"],
            )

            print("✓ Modelo entrenado")
            print(f"  RMSE: {rmse:.4f}")
            print(f"  R2: {r2:.4f}")
            print("  Registrado como: test_model")

            return {
                "rmse": float(rmse),
                "r2": float(r2),
            }

    @task
    def check_model_registry(_model_metrics: dict[str, Any]) -> dict[str, Any]:
        """Verifica que el modelo está en el registry."""
        import mlflow
        from mlflow.exceptions import MlflowException

        mlflow.set_tracking_uri("http://mlflow:5000")
        client = mlflow.tracking.MlflowClient()

        try:
            model_versions = client.search_model_versions("name='test_model'")
            print("✓ Modelo 'test_model' encontrado en registry")
            print(f"  Versiones: {len(model_versions)}")
            for version in model_versions:
                print(f"    - v{version.version}: {version.current_stage}")
            return {"model_found": True, "versions": len(model_versions)}
        except MlflowException as e:
            print(f"✗ Error: {e}")
            return {"model_found": False, "error": str(e)}

    mlflow_ok = check_mlflow_connection()
    metrics = train_test_model()
    registry = check_model_registry(metrics)

    mlflow_ok >> registry


test_mlflow()
