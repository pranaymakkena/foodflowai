"""Two-step login with an authenticator app, recovery codes, lockout, admin requirement."""
import time

import pytest

from app import mfa
from tests.conftest import register

PW = "Passw0rdOK"


def _code(secret, offset_steps=0):
    return mfa.totp_at(secret, time.time() + offset_steps * mfa.STEP)


def test_totp_matches_rfc6238_vectors_and_blocks_replay():
    secret = "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ"                 # "12345678901234567890" in base32
    assert mfa.totp_at(secret, 59) == "287082" and mfa.totp_at(secret, 1111111109) == "081804"
    assert mfa.totp_at(secret, 1234567890) == "005924"
    step = mfa.verify_totp(secret, "287082", now=59)
    assert step == 1
    assert mfa.verify_totp(secret, "287082", last_step=step, now=59) is None          # same code twice
    assert mfa.verify_totp(secret, "287082", now=59 + 30) == 1                         # one step late is fine
    assert mfa.verify_totp(secret, "287082", now=59 + 90) is None                      # too old
    assert mfa.verify_totp(secret, "28708", now=59) is None and mfa.verify_totp(secret, "abcdef", now=59) is None
    assert mfa.verify_totp(secret, "287 082", now=59) == 1                             # spaces from copying are fine


def test_recovery_codes_are_one_time_and_not_stored_in_clear():
    shown, stored = mfa.new_recovery_codes()
    assert len(shown) == 10 and all(len(c) == 11 and c[5] == "-" for c in shown)
    assert shown[0].replace("-", "") not in stored and shown[0] not in stored
    left = mfa.use_recovery_code(stored, shown[3].lower().replace("-", " "))           # typed any way
    assert left is not None and mfa.recovery_left(left) == 9
    assert mfa.use_recovery_code(left, shown[3]) is None                                # already used
    assert mfa.use_recovery_code(stored, "AAAAA-BBBBB") is None and mfa.use_recovery_code(stored, "") is None
    s = mfa.new_secret()
    assert mfa.decrypt_secret(mfa.encrypt_secret(s)) == s and mfa.decrypt_secret("garbage") is None


def _enable(client, h, email):
    st = client.post("/auth/mfa/setup", json={"password": PW}, headers=h)
    assert st.status_code == 200, st.text
    body = st.json()
    secret = body["otpauth_uri"].split("secret=")[1].split("&")[0]
    assert body["qr_svg"].lstrip().startswith("<?xml") and "issuer=FoodFlow%20AI" in body["otpauth_uri"]
    assert body["secret"].replace(" ", "") == secret
    en = client.post("/auth/mfa/enable", json={"code": _code(secret, -1)}, headers=h)
    assert en.status_code == 200, en.text
    return secret, en.json()["recovery_codes"]


def test_two_step_login_end_to_end(client, monkeypatch):
    from app.routers import two_step
    mails = []
    monkeypatch.setattr(two_step, "send_email", lambda to, subject, body: mails.append(subject) or True)
    org = register(client, "MFA Co")
    h, email = org["headers"], org["email"]
    assert client.get("/auth/mfa/status", headers=h).json() == {"enabled": False, "recovery_codes_left": 0}
    assert client.post("/auth/mfa/setup", json={"password": "wrong"}, headers=h).status_code == 400
    assert client.post("/auth/mfa/enable", json={"code": "123456"}, headers=h).status_code == 409        # no setup yet
    start = client.post("/auth/mfa/setup", json={"password": PW}, headers=h).json()
    secret = start["otpauth_uri"].split("secret=")[1].split("&")[0]
    assert client.post("/auth/mfa/enable", json={"code": "000000"}, headers=h).status_code == 400          # wrong code
    assert client.get("/auth/mfa/status", headers=h).json()["enabled"] is False
    en = client.post("/auth/mfa/enable", json={"code": _code(secret, -1)}, headers=h)
    assert en.status_code == 200 and len(en.json()["recovery_codes"]) == 10
    codes = en.json()["recovery_codes"]
    assert client.get("/auth/mfa/status", headers=h).json() == {"enabled": True, "recovery_codes_left": 10}
    assert client.get("/auth/me", headers=h).json()["mfa_enabled"] is True
    assert client.post("/auth/mfa/setup", json={"password": PW}, headers=h).status_code == 409

    # Password alone no longer starts a session
    r = client.post("/auth/login", json={"email": email, "password": PW})
    assert r.status_code == 200 and r.json()["mfa_required"] is True and "access_token" not in r.json()
    token = r.json()["mfa_token"]
    assert client.post("/auth/login", json={"email": email, "password": "Wrong1234"}).status_code == 401
    # the short-lived token is not a session
    assert client.get("/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code == 401
    # wrong code, then the right one (this code is for the current step)
    assert client.post("/auth/login/mfa", json={"mfa_token": token, "code": "000000"}).status_code == 401
    good = _code(secret)
    ok = client.post("/auth/login/mfa", json={"mfa_token": token, "code": good})
    assert ok.status_code == 200 and ok.json()["access_token"] and ok.json()["email"] == email
    me = client.get("/auth/me", headers={"Authorization": f"Bearer {ok.json()['access_token']}"})
    assert me.status_code == 200
    # the same code can't be used again, even with a fresh first step
    t2 = client.post("/auth/login", json={"email": email, "password": PW}).json()["mfa_token"]
    assert client.post("/auth/login/mfa", json={"mfa_token": t2, "code": good}).status_code == 401
    # a nonsense or someone else's token
    assert client.post("/auth/login/mfa", json={"mfa_token": "junk", "code": good}).status_code == 401
    assert client.post("/auth/login/mfa", json={"mfa_token": ok.json()["access_token"], "code": good}).status_code == 401

    # A recovery code works once, emails the owner, and shows the count going down
    mails.clear()
    t3 = client.post("/auth/login", json={"email": email, "password": PW}).json()["mfa_token"]
    rc = client.post("/auth/login/mfa", json={"mfa_token": t3, "code": codes[0].lower()})
    assert rc.status_code == 200 and any("recovery code" in s for s in mails)
    h2 = {"Authorization": f"Bearer {rc.json()['access_token']}"}
    assert client.get("/auth/mfa/status", headers=h2).json()["recovery_codes_left"] == 9
    t4 = client.post("/auth/login", json={"email": email, "password": PW}).json()["mfa_token"]
    assert client.post("/auth/login/mfa", json={"mfa_token": t4, "code": codes[0]}).status_code == 401

    # New recovery codes replace the old ones (needs password and a code)
    assert client.post("/auth/mfa/recovery-codes", json={"password": "bad", "code": codes[1]}, headers=h2).status_code == 400
    new = client.post("/auth/mfa/recovery-codes", json={"password": PW, "code": codes[1]}, headers=h2)
    assert new.status_code == 200 and len(new.json()["recovery_codes"]) == 10
    t5 = client.post("/auth/login", json={"email": email, "password": PW}).json()["mfa_token"]
    assert client.post("/auth/login/mfa", json={"mfa_token": t5, "code": codes[2]}).status_code == 401   # old code is dead

    # Turning it off needs the password and a code, and tells the owner
    mails.clear()
    fresh = new.json()["recovery_codes"]
    assert client.post("/auth/mfa/disable", json={"password": PW, "code": "000000"}, headers=h2).status_code == 400
    assert client.post("/auth/mfa/disable", json={"password": "bad", "code": fresh[0]}, headers=h2).status_code == 400
    off = client.post("/auth/mfa/disable", json={"password": PW, "code": fresh[0]}, headers=h2)
    assert off.status_code == 200 and off.json()["enabled"] is False and any("turned off" in s for s in mails)
    plain = client.post("/auth/login", json={"email": email, "password": PW})
    assert plain.status_code == 200 and plain.json()["access_token"] and "mfa_required" not in plain.json()


def test_wrong_codes_lock_the_second_step(client):
    org = register(client, "MFA Lock Co")
    secret, codes = _enable(client, org["headers"], org["email"])
    token = client.post("/auth/login", json={"email": org["email"], "password": PW}).json()["mfa_token"]
    for _ in range(5):
        assert client.post("/auth/login/mfa", json={"mfa_token": token, "code": "111111"}).status_code == 401
    locked = client.post("/auth/login/mfa", json={"mfa_token": token, "code": _code(secret)})      # even the right code
    assert locked.status_code == 429 and "minute" in locked.json()["detail"]
    # still locked when asked another way (recovery code)
    assert client.post("/auth/login/mfa", json={"mfa_token": token, "code": codes[0]}).status_code == 429
    from app.database import SessionLocal
    from app.models.db_models import User
    db = SessionLocal()
    try:
        u = db.query(User).filter(User.email == org["email"]).first()
        u.mfa_locked_until = None                                                              # time passes
        db.commit()
    finally:
        db.close()
    assert client.post("/auth/login/mfa", json={"mfa_token": token, "code": _code(secret)}).status_code == 200


