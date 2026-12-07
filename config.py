import os
from os.path import isfile
from dotenv import load_dotenv
from yaml import safe_load, YAMLError

load_dotenv()


def _str_to_bool(value, default=False):
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in ("1", "true", "yes", "sim", "on")


def read_config(config_file='./config.yaml'):
    configuration = {}
    if isfile(config_file):
        with open(config_file, "r", encoding="utf-8") as stream:
            try:
                configuration = safe_load(stream) or {}
            except YAMLError as exc:
                print(f'Erro ao ler {config_file}: {exc}')

    main_cfg = configuration.setdefault('main', {})
    pbi_cfg = configuration.setdefault('power_bi', {})
    email_cfg = configuration.setdefault('email', {})
    configuration.setdefault('log', {})

    # Sobrescreve/complementa parâmetros com variáveis de ambiente (.env)
    if os.getenv('LISTA_VENDEDORES_PATH'):
        main_cfg['lista_vendedores_completa'] = os.getenv('LISTA_VENDEDORES_PATH')

    if os.getenv('POWER_BI_URL'):
        pbi_cfg['power_bi_url'] = os.getenv('POWER_BI_URL')
    pbi_cfg['usuario'] = os.getenv('POWER_BI_USUARIO')
    pbi_cfg['senha'] = os.getenv('POWER_BI_SENHA')
    pbi_cfg['id_workspace'] = os.getenv('POWER_BI_WORKSPACE_ID', '')
    pbi_cfg['id_relatorio'] = os.getenv('POWER_BI_RELATORIO_ID', '')
    if os.getenv('POWER_BI_NOME_RELATORIO'):
        pbi_cfg['nome_relatorio'] = os.getenv('POWER_BI_NOME_RELATORIO')
    if 'navegador_oculto' not in pbi_cfg and 'chrome_oculto' in pbi_cfg:
        pbi_cfg['navegador_oculto'] = pbi_cfg['chrome_oculto']
    if os.getenv('NAVEGADOR_OCULTO') is not None:
        pbi_cfg['navegador_oculto'] = _str_to_bool(os.getenv('NAVEGADOR_OCULTO'), default=False)

    email_cfg['smtp_host'] = os.getenv('SMTP_HOST', '')
    if os.getenv('SMTP_PORTA'):
        email_cfg['smtp_porta'] = int(os.getenv('SMTP_PORTA'))
    if os.getenv('SMTP_STARTTLS') is not None:
        email_cfg['smtp_starttls'] = _str_to_bool(os.getenv('SMTP_STARTTLS'), default=True)
    email_cfg['usuario'] = os.getenv('SMTP_USUARIO') or None
    email_cfg['senha'] = os.getenv('SMTP_SENHA') or None
    email_cfg['remetente'] = os.getenv('EMAIL_REMETENTE', '')
    email_cfg['copia_oculta'] = os.getenv('EMAIL_COPIA_OCULTA', '')

    return configuration


if __name__ == "__main__":
    cfg = read_config()
    print(f"Power BI URL: {cfg['power_bi'].get('power_bi_url')}")
