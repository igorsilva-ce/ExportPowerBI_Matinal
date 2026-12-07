import os
from dotenv import load_dotenv
from keyring import get_credential
from config import read_config

load_dotenv()

_ENV_CREDENTIAL_KEYS = {
    'power_bi': ('POWER_BI_USUARIO', 'POWER_BI_SENHA'),
    'email': ('SMTP_USUARIO', 'SMTP_SENHA'),
    'smtp': ('SMTP_USUARIO', 'SMTP_SENHA'),
}


def get_credentials_keyring(service_name):
    """Consulta credenciais no Gerenciador de Credenciais do sistema operacional."""
    credential = get_credential(service_name=service_name, username=None)
    if credential is not None:
        return credential.username, credential.password
    return None


def get_credentials(service_key):
    """Obtém credenciais a partir do arquivo .env (ou fallback no Gerenciador de Credenciais)."""
    env_keys = _ENV_CREDENTIAL_KEYS.get(service_key)
    if env_keys:
        username = os.getenv(env_keys[0])
        password = os.getenv(env_keys[1])
    else:
        cfg = read_config().get(service_key, {})
        username = cfg.get('usuario')
        password = cfg.get('senha')

    if username and password:
        return username, password

    return get_credentials_keyring(service_key)


if __name__ == "__main__":
    creds = get_credentials('power_bi')
    if creds:
        print(f"Credenciais carregadas para o usuário: {creds[0]}")
    else:
        print("Credenciais não configuradas no .env nem no Gerenciador de Credenciais.")
