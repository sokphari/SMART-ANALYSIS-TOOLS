import pytest

from app.core.security import hash_password, verify_password
from app.modules.auth.schemas import RegisterIn, SettingsPatch


def test_argon_password_hash_round_trip():
    encoded = hash_password("ExampleStrongPass9!")
    assert encoded != "ExampleStrongPass9!"
    assert verify_password("ExampleStrongPass9!", encoded)
    assert not verify_password("WrongPass9!", encoded)


def test_registration_rejects_weak_password():
    with pytest.raises(Exception):
        RegisterIn(name="Example User", email="user@example.com", password="weakpassword")


def test_settings_reject_invalid_timezone_and_locale():
    with pytest.raises(Exception):
        SettingsPatch(timezone="Mars/Olympus")
    with pytest.raises(Exception):
        SettingsPatch(language="xx")
