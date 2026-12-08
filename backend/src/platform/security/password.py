import hashlib
import secrets

from pwdlib import PasswordHash

_password_hasher = PasswordHash.recommended()
_DUMMY_PASSWORD_HASH = _password_hasher.hash(secrets.token_urlsafe(32))


def hash_password(plain_password: str) -> str:
    """Gera hash seguro (Argon2) para senhas de usuários."""
    return _password_hasher.hash(plain_password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verifica senha em texto puro contra o hash armazenado."""
    return _password_hasher.verify(plain_password, password_hash)


def verify_dummy_password(plain_password: str) -> None:
    """Gasta o mesmo tempo de uma verificação real, para o login não revelar se o e-mail existe."""
    _password_hasher.verify(plain_password, _DUMMY_PASSWORD_HASH)


def hash_ip_address(ip_address: str | None, salt: str) -> str | None:
    """Armazena apenas hash SHA-256 do IP (minimização de dados / LGPD)."""
    if not ip_address:
        return None
    digest = hashlib.sha256(f"{salt}:{ip_address}".encode("utf-8")).hexdigest()
    return digest
