# Copyright 2026 Digital Harbor (https://digitalharbor.com.sa)
# License OPL-1 (https://www.odoo.com/documentation/master/legal/licenses.html).
"""Test helpers: sign activation tokens with a throwaway key instead of Digital Harbor's."""
import base64
import json
import time
from unittest.mock import patch

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from ..models import muqeem_license
from ..models.odoo_compat import get_param, set_param


def b64(data):
    return base64.urlsafe_b64encode(data).decode().rstrip("=")


def make_token(key, db_uuid, **extra):
    payload = dict({"code": "MUQ-TEST-TEST-TEST-TEST", "db_uuid": db_uuid, "email": "it@example.com",
                    "company_name": "Test Co", "activated_at": "2026-11-15T10:00:00", "product": "muqeem"}, **extra)
    body = b64(json.dumps(payload).encode())
    return body + "." + b64(key.sign(body.encode()))


def activate_for_tests(test_class):
    """Patch in a test public key and store a valid token for this database. Call from setUpClass."""
    key = Ed25519PrivateKey.generate()
    pem = key.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)
    patcher = patch.object(muqeem_license, "PUBLIC_KEY_PEM", pem)
    patcher.start()
    test_class.addClassCleanup(patcher.stop)
    env = test_class.env
    set_param(env, "dh_muqeem.license_token", make_token(key, get_param(env, "database.uuid")))
    set_param(env, "dh_muqeem.license_code", "MUQ-TEST-TEST-TEST-TEST")
    set_param(env, "dh_muqeem.license_checked_at", str(int(time.time())))
    set_param(env, "dh_muqeem.license_locked", False)
    test_class.license_key = key
    return key
