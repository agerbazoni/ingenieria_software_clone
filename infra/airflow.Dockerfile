FROM apache/airflow:2.9.1-python3.11

RUN pip install --no-cache-dir \
    psycopg2-binary==2.9.9 \
    boto3==1.34.162 \
    pandas==2.2.2 \
    mlflow==2.18.0 \
    scikit-learn==1.9.0 \
    xgboost==3.2.0 \
    numpy==1.26.4 \
    matplotlib==3.9.4 \
    evidently==0.4.32
