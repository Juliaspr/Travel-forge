from pydantic_settings import BaseSettings, SettingsConfigDict
class Settings(BaseSettings):
    rabbitmq_url: str = "amqp://guest:guest@localhost:5672/"
    openai_api_key: str = ""
    openai_model: str = "gpt-4.1-mini"
    use_openai: bool = False
    use_rabbitmq: bool = True
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
settings = Settings()
