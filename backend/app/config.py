from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Optional

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Database
    DATABASE_URL: str
    POSTGRES_DB: str
    POSTGRES_USER: str
    POSTGRES_PASSWORD: str

    # OpenAI / LLM
    OPENAI_API_KEY: str
    LLM_MODEL: str = "gpt-4o-mini"
    LLM_BASE_URL: Optional[str] = "https://api.euron.one/api/v1/euri"

    # App Settings
    SECRET_KEY: str
    MAX_UPLOAD_SIZE_MB: int = 50

    # JWT Settings
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # Rule Engine Thresholds
    LARGE_TXN_THRESHOLD: float = 10000.0
    WEEKEND_FLAG: bool = True
    MONTH_END_FLAG: bool = True
    FREQ_SPIKE_RATIO: float = 3.0
    HIGH_FREQ_24H: int = 10
    RULE_ANOMALY_THRESHOLD: float = 0.3

    # Statistical Engine Thresholds
    ZSCORE_MEDIUM_THRESHOLD: float = 2.0
    ZSCORE_HIGH_THRESHOLD: float = 3.0
    DEVIATION_RATIO_THRESHOLD: float = 2.5
    STAT_ANOMALY_THRESHOLD: float = 0.35

    # ML Engine Settings
    MODEL_ARTIFACTS_ROOT: str = "ml_training/artifacts"
    ISOLATION_FOREST_MODEL_PATH: str = "ml_training/artifacts/isolation_forest.joblib"
    ISOLATION_FOREST_MODEL_URI: str = "models:/IsolationForest/Production"
    AUTOENCODER_MODEL_PATH: str = "ml_training/artifacts/autoencoder.pt"
    AUTOENCODER_MODEL_URI: str = "models:/Autoencoder/Production"
    AUTOENCODER_SCALER_PATH: str = "ml_training/artifacts/scaler.joblib"
    AUTOENCODER_THRESHOLD_PATH: str = "ml_training/artifacts/threshold.joblib"

    # LSTM Settings
    LSTM_MODEL_PATH: str = "ml_training/artifacts/lstm.pt"
    LSTM_MODEL_URI: str = "models:/LSTMForecaster/Production"
    LSTM_SCALER_PATH: str = "ml_training/artifacts/lstm_scaler.joblib"
    LSTM_THRESHOLD_PATH: str = "ml_training/artifacts/lstm_threshold.joblib"

    # Celery / Redis
    REDIS_URL: str = "redis://localhost:6379/0"
    CELERY_BROKER_URL: str = "redis://localhost:6379/0"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/0"

    # MLflow Settings
    MLFLOW_TRACKING_URI: str = "http://localhost:5001"
    MLFLOW_EXPERIMENT_NAME: str = "financial-anomaly-detection"

    # API Version
    API_V1_STR: str = "/api/v1"

    # Retraining Settings
    RETRAINING_THRESHOLD: int = 10000

settings = Settings()
