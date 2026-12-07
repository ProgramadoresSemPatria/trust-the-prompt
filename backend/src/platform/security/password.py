import hashlib
from pwdlib import PasswordHash

_password_hasher = PasswordHash.recommended()


def hash_password(plain_password: str) -> str:
    """Gera hash seguro (Argon2) para senhas de usuários."""
    return _password_hasher.hash(plain_password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verifica senha em texto puro contra o hash armazenado."""
    return _password_hasher.verify(plain_password, password_hash)


def hash_ip_address(ip_address: str | None, salt: str) -> str | None:
    """Armazena apenas hash SHA-256 do IP (minimização de dados / LGPD)."""
    if not ip_address:
        return None
    digest = hashlib.sha256(f"{salt}:{ip_address}".encode("utf-8")).hexdigest()
    return digest
