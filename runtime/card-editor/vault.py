"""Minimal generic-credential interface, with explicit OS backends only."""
import json
import os
import sys

if os.name == "nt":
    from win32cred import CredRead, CredWrite, CredDelete
else:
    def backend():
        try:
            if sys.platform == "darwin":
                from keyring.backends.macOS import Keyring
            elif sys.platform.startswith("linux"):
                from keyring.backends.SecretService import Keyring
            else:
                raise ImportError
            return Keyring()
        except Exception:
            raise OSError("Install keyring and unlock the system key store.") from None

    def CredRead(name, kind):
        value = backend().get_password("AgentOrchestra", name)
        if value is None:
            raise FileNotFoundError
        user, secret = json.loads(value)
        return dict(UserName=user, CredentialBlob=secret.encode("utf-16le"))

    def CredWrite(item, flags):
        value = json.dumps([item.get("UserName", ""), item["CredentialBlob"]])
        backend().set_password("AgentOrchestra", item["TargetName"], value)

    def CredDelete(name, kind, flags):
        backend().delete_password("AgentOrchestra", name)
