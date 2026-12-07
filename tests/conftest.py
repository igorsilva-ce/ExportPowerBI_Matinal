import os
import pytest

ENV_KEYS = (
    "LISTA_VENDEDORES_PATH",
    "POWER_BI_URL",
    "POWER_BI_USUARIO",
    "POWER_BI_SENHA",
    "POWER_BI_WORKSPACE_ID",
    "POWER_BI_RELATORIO_ID",
    "POWER_BI_NOME_RELATORIO",
    "NAVEGADOR_OCULTO",
    "SMTP_HOST",
    "SMTP_PORTA",
    "SMTP_STARTTLS",
    "SMTP_USUARIO",
    "SMTP_SENHA",
    "EMAIL_REMETENTE",
    "EMAIL_COPIA_OCULTA",
    "SE_DRIVER_MIRROR_URL",
)


@pytest.fixture
def clean_env(monkeypatch):
    """Remove variáveis de ambiente do projeto para testes determinísticos e isolados."""
    for key in ENV_KEYS:
        monkeypatch.delenv(key, raising=False)
    return monkeypatch


@pytest.fixture
def db_dir(tmp_path):
    """Retorna um caminho temporário com barra final no padrão esperado por Sqlite."""
    folder = tmp_path / "1_download"
    folder.mkdir(parents=True, exist_ok=True)
    return f"{folder}{os.sep}"
