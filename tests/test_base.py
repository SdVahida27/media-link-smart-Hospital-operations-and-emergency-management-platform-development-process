
from fastapi import status
from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_home() -> None:
    response = client.get("/")

    assert response.status_code == status.HTTP_200_OK
    assert response.json() == {"message": "Welcome to MedLink API"}
