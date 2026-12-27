from app.routes.registration_production import _player_count_error


def test_registration_requires_11_players_and_allows_up_to_17():
    assert _player_count_error(10) is not None
    assert all(_player_count_error(count) is None for count in range(11, 18))
    assert _player_count_error(18) is not None


async def test_registration_endpoint_accepts_eleven_players_with_mocked_services(monkeypatch):
    import uuid

    import httpx
    from fastapi import FastAPI

    from app.routes import registration_production as route
    from database import get_db_async
    from tests.registration_2027.conftest import PNG

    class Result:
        rowcount = 1

        def first(self):
            return None

        def scalar_one(self):
            return 0

        def scalar_one_or_none(self):
            return 1

    class FakeDB:
        def __init__(self):
            self.added = []

        async def execute(self, *_args, **_kwargs):
            return Result()

        async def commit(self):
            pass

        async def rollback(self):
            pass

        def add(self, item):
            self.added.append(item)

        async def flush(self):
            pass

    db = FakeDB()

    async def override_db():
        yield db

    async def claim(_db, _key, _fingerprint):
        return 1, None

    async def upload(_receipt, _key):
        return "https://res.cloudinary.com/test/image/upload/receipt.png"

    monkeypatch.setattr(route, "_claim_key", claim)
    monkeypatch.setattr(route, "_upload_receipt", upload)

    app = FastAPI()
    app.include_router(route.router, prefix="/api")
    app.dependency_overrides[get_db_async] = override_db

    data = {
        "team_name": "Eleven Player Test",
        "church_name": "CSI Church Airport",
        "captain_name": "John Samuel",
        "captain_phone": "9876543210",
        "captain_email": "captain@example.com",
        "vice_name": "Peter Paul",
        "vice_phone": "9876543211",
        "vice_email": "vice@example.com",
    }
    data.update({f"player_{i}_name": f"Player {chr(65 + i)}lpha" for i in range(11)})
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post(
            "/api/register/team",
            data=data,
            files={"payment_receipt": ("receipt.png", PNG, "image/png")},
            headers={"Idempotency-Key": str(uuid.uuid4())},
        )

    assert response.status_code == 201, response.text
    assert len(db.added) == 12  # one team and eleven players
