-- Create MLflow database and user
CREATE DATABASE mlflow OWNER airflow;
GRANT ALL PRIVILEGES ON DATABASE mlflow TO airflow;
