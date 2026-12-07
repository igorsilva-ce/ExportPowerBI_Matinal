from types import SimpleNamespace

import pytest

import config
import credentials


@pytest.mark.parametrize(
    "raw_value,default,expected",
    [
        (True, False, True),
        (False, True, False),
        ("true", False, True),
        ("TRUE", False, True),
        ("1", False, True),
        ("sim", False, True),
        ("yes", False, True),
        ("on", False, True),
        ("false", True, False),
        ("0", True, False),
        ("no", True, False),
        (None, True, True),
        (None, False, False),
    ],
)
def test_str_to_bool(raw_value, default, expected):
    assert config._str_to_bool(raw_value, default=default) is expected


def test_read_config_merges_yaml_and_env(tmp_path, clean_env):
    yaml_file = tmp_path / "config.yaml"
    yaml_file.write_text(
        """
main:
  quantidade_processos: 4
  lista_vendedores_completa: "./padrao.csv"
power_bi:
  power_bi_url: "https://app.powerbi.com/"
  nome_relatorio: "Padrao"
  navegador_oculto: false
email:
  enviar: true
  smtp_porta: 587
  smtp_starttls: true
  corpo: "./mail.html"
log:
  arquivo_log: "./logs.log"
""".strip(),
        encoding="utf-8",
    )

    clean_env.setenv("LISTA_VENDEDORES_PATH", "./custom.csv")
    clean_env.setenv("POWER_BI_USUARIO", "user@exemplo.com")
    clean_env.setenv("POWER_BI_SENHA", "segredo123")
    clean_env.setenv("POWER_BI_WORKSPACE_ID", "ws-id-001")
    clean_env.setenv("POWER_BI_RELATORIO_ID", "rpt-id-002")
    clean_env.setenv("POWER_BI_NOME_RELATORIO", "RelatorioCustom")
    clean_env.setenv("NAVEGADOR_OCULTO", "true")
    clean_env.setenv("SMTP_HOST", "smtp.exemplo.com")
    clean_env.setenv("SMTP_PORTA", "2525")
    clean_env.setenv("SMTP_STARTTLS", "false")
    clean_env.setenv("SMTP_USUARIO", "smtp_user")
    clean_env.setenv("SMTP_SENHA", "smtp_pass")
    clean_env.setenv("EMAIL_REMETENTE", "remetente@exemplo.com")
    clean_env.setenv("EMAIL_COPIA_OCULTA", "bcc@exemplo.com")

    cfg = config.read_config(str(yaml_file))

    assert cfg["main"]["quantidade_processos"] == 4
    assert cfg["main"]["lista_vendedores_completa"] == "./custom.csv"
    assert cfg["power_bi"]["usuario"] == "user@exemplo.com"
    assert cfg["power_bi"]["senha"] == "segredo123"
    assert cfg["power_bi"]["id_workspace"] == "ws-id-001"
    assert cfg["power_bi"]["id_relatorio"] == "rpt-id-002"
    assert cfg["power_bi"]["nome_relatorio"] == "RelatorioCustom"
    assert cfg["power_bi"]["navegador_oculto"] is True
    assert cfg["email"]["smtp_host"] == "smtp.exemplo.com"
    assert cfg["email"]["smtp_porta"] == 2525
    assert cfg["email"]["smtp_starttls"] is False
    assert cfg["email"]["usuario"] == "smtp_user"
    assert cfg["email"]["senha"] == "smtp_pass"
    assert cfg["email"]["remetente"] == "remetente@exemplo.com"
    assert cfg["email"]["copia_oculta"] == "bcc@exemplo.com"


def test_read_config_backward_compatible_chrome_oculto(tmp_path, clean_env):
    yaml_file = tmp_path / "legacy.yaml"
    yaml_file.write_text(
        """
power_bi:
  chrome_oculto: true
""".strip(),
        encoding="utf-8",
    )

    cfg = config.read_config(str(yaml_file))
    assert cfg["power_bi"]["navegador_oculto"] is True


def test_read_config_missing_file_returns_defaults(tmp_path, clean_env):
    missing_file = tmp_path / "inexistente.yaml"
    cfg = config.read_config(str(missing_file))

    assert "main" in cfg
    assert "power_bi" in cfg
    assert "email" in cfg
    assert "log" in cfg
    assert cfg["power_bi"]["id_workspace"] == ""


def test_get_credentials_from_env(clean_env):
    clean_env.setenv("POWER_BI_USUARIO", "bi@exemplo.com")
    clean_env.setenv("POWER_BI_SENHA", "senha_forte")

    assert credentials.get_credentials("power_bi") == ("bi@exemplo.com", "senha_forte")


def test_get_credentials_falls_back_to_keyring(clean_env, monkeypatch):
    monkeypatch.setattr(
        credentials,
        "get_credential",
        lambda service_name, username=None: SimpleNamespace(username="kr_user", password="kr_password"),
    )

    assert credentials.get_credentials("power_bi") == ("kr_user", "kr_password")


def test_get_credentials_returns_none_when_unavailable(clean_env, monkeypatch):
    monkeypatch.setattr(credentials, "get_credential", lambda service_name, username=None: None)

    assert credentials.get_credentials("power_bi") is None
