"""Environment configuration for the document translator API."""

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings loaded from environment variables."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    llm_core_url: str = "https://llm-core.demo.jeenai.app"
    llm_core_jwt: str = "eyJhbGciOiJSUzI1NiIsInR5cCI6IkpXVCIsImtpZCI6Ii0tLS0tQkVHSU4gUFVCTElDIEtFWS0tLS0tXG5NSUlCSWpBTkJna3Foa2lHOXcwQkFRRUZBQU9DQVE4QU1JSUJDZ0tDQVFFQTBIU2FiUFp2M0RiUVdwaVFjbDVPXG5xVCtBWFFxbERwTFZpNE5rcmxSUXdQVExnck9BSVlVZms3S0tYMXNTS0drTXp2U3ZxY2ZLWTJudHVtZjlNSzEzXG5NNzg5Mys0M0owYUhjQnpjdWdqV2J6L3Z0aFozSnU2RklJTzhuQnlTSE1BdlcrZWxZOW94Kzh3eitCRXUvTml5XG4xN1pKSnYrNXFuWS9kNXZ6eHh3VkpmVnp2eEVJTW9oUERobUMwMkloRXVIbXJKVmtVejJaUVkyL1l1NStMREdsXG5nMzhqM2RBQkc3ajkxMklicnEzU2tZTzUrWWpZbCs0OHVXa0dxWVNFVmVVVGNkWGxZZDIxNkFjQ3VCS0o3TktnXG5QaW9GRGxRK3dwY3Y1V2dvVHhneG9tWldER0c3RlN3S0R6NExEbFJoV09nTjV3a3g4RUdGb09BY1FzYVZxeTVQXG50UUlEQVFBQlxuLS0tLS1FTkQgUFVCTElDIEtFWS0tLS0tIn0.eyJkYXRhIjp7ImVtYWlsIjoiZGFuaWVsc0BqZWVuLmFpIiwicHJvdmlkZXIiOiJaSVRBREVMIiwieml0YWRlbFVzZXJJZCI6IjM3NDM0NzE4MTYzNDYxODE1MiIsIm9yZ2FuaXphdGlvbklkIjoiZjYxMDhhYTEtY2Q1Yi00YThkLWEyYWItMmMxOTdjZmQ3Njk1Iiwicm9sZXMiOlsiYjA4ZDE3MmUtNjc0Yi00NWNjLTkwOTQtOTQxZTNmMzEyODM0Il0sInNlc3Npb25JZCI6IjliNmRmMGM5LTAzNmYtNGMyYy04NmIzLTdkZmE0MTdlZWJjYiIsInR5cGUiOiJyZWZyZXNoIiwiY2xpZW50SWQiOiJmNzExYzZhYS03OGIxLTQ3ZTQtOTg2YS0wNGJmNzE3NDA0MGUifSwiaXNzIjoibWljcm9zZXJ2aWNlLWplZW4iLCJhdWQiOiJtaWNyb3NlcnZpY2UtamVlbiIsImV4cCI6MTc4NjA4NTQ5MiwiaWF0IjoxNzgzNDkzNDkyLCJqdGkiOiI4NWY0OTc0OC0xODRkLTQ1NGYtOTQ4ZS01NzIxOTYxOGJkOGUifQ.z3H1OLSe9Hthq-uGknC97QkxN7hRi1G4UEow8peO-b78L5Pt7pgODK4eGZksfjdVyEIrth_bo6LfeJCivp5ZWeo9JK_a8VTIIyTwbmcl1kpJyJpM5iGh0VXD2-rh_QsEOqfO05E5XmPIIwWD8WPqcjDE_5JW4GBvhMhPhNmo_UVKjJXoXYzllVokw3mougHLYt931Vx82wN4EbehgKd-Ra2dQFTlPBJZspR9zB7AQwgkfFjafjxxv6WA7Ck5RDD2WXp8FH6JfMs4jPXTlO9KSO2-pl5CNoDGYQyfdW3MZ9V2N2sjfLFp5ytsThfZV3WSKXLOHu8XGntEwqHEaL35PA"
    llm_model: str = "gpt-4o-mini"
    llm_max_retries: int = 2
    llm_timeout_seconds: float = 120.0

    storage_dir: Path = Path("./storage")
    upload_dir: Path = Path("./storage/uploads")
    generated_dir: Path = Path("./storage/generated")
    public_base_url: str = "http://localhost:8000"
    file_ttl_hours: int = 24

    docx_batch_size: int = 1
    spreadsheet_batch_size: int = 50

    host: str = "0.0.0.0"
    port: int = 8000


def get_settings() -> Settings:
    return Settings()
