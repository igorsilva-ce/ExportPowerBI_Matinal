from random import uniform
from time import sleep
from urllib.parse import quote, urlparse

from selenium.common.exceptions import (
    StaleElementReferenceException,
    TimeoutException,
    WebDriverException,
)
from selenium.webdriver.common.by import By
from selenium.webdriver.support.wait import WebDriverWait

from config import read_config
from credentials import get_credentials
from logger import get_logger

log = get_logger('PowerBI Auth')


def _build_auth_url(power_bi_url, username=None):
    base_url = f"{power_bi_url.rstrip('/')}/home?noSignUpCheck=1"
    if username:
        return f"{base_url}&UPN={quote(username)}"
    return base_url


def _get_visible_element(driver, css_selector):
    """Retorna o primeiro elemento visível para o seletor CSS informado, ou None."""
    try:
        for element in driver.find_elements(By.CSS_SELECTOR, css_selector):
            try:
                if element.is_displayed():
                    return element
            except StaleElementReferenceException:
                continue
    except WebDriverException:
        return None
    return None


def _is_power_bi_host(current_url, power_bi_host='powerbi.com'):
    host = urlparse(current_url or '').netloc.lower()
    if not host:
        return False
    return host.endswith('powerbi.com') or host == power_bi_host


def _detect_auth_state(driver, power_bi_host='powerbi.com'):
    """
    Detecta o estado atual da tela durante o acesso ao Power BI:
    - 'senha': campo de senha visível
    - 'email': campo de e-mail (loginfmt) visível
    - 'manter_logado': tela "Continuar conectado?" (botão Sim/Yes) visível
    - 'powerbi': página do Power BI carregada (usuário já autenticado)
    - False: página ainda em carregamento/redirecionamento
    """
    if _get_visible_element(driver, 'input[type="password"]') is not None:
        return 'senha'
    if _get_visible_element(driver, 'input[name="loginfmt"]') is not None:
        return 'email'
    if _get_visible_element(driver, 'input[value="Sim"], input[value="Yes"]') is not None:
        return 'manter_logado'

    if _is_power_bi_host(getattr(driver, 'current_url', ''), power_bi_host):
        if driver.execute_script('return document.readyState') == 'complete':
            return 'powerbi'

    return False


def login_power_bi(driver):
    """Garante que a sessão no Power BI esteja autenticada, pulando o login caso já esteja ativa."""
    pbi_cfg = read_config().get('power_bi', {})
    power_bi_url = pbi_cfg.get('power_bi_url', 'https://app.powerbi.com/')
    power_bi_host = urlparse(power_bi_url).netloc.lower() or 'powerbi.com'

    creds = get_credentials('power_bi')
    if creds:
        user, password = creds
    else:
        user = pbi_cfg.get('usuario') or None
        password = pbi_cfg.get('senha') or None

    auth_url = _build_auth_url(power_bi_url, user)
    wait = WebDriverWait(driver, 30)

    try:
        driver.get(auth_url)

        estado = wait.until(lambda d: _detect_auth_state(d, power_bi_host))

        # Confirma novamente após breve espera caso o domínio powerbi.com tenha carregado
        # por um instante antes de redirecionar para a tela de login/SSO da Microsoft
        if estado == 'powerbi':
            sleep(3)
            estado = wait.until(lambda d: _detect_auth_state(d, power_bi_host))

        log.debug(f'Tela detectada: {estado}')

        if estado == 'powerbi':
            log.info('Power BI já autenticado, login não necessário')
            return True

        if estado == 'email':
            if not user:
                log.critical('Tela de login solicitou e-mail, mas POWER_BI_USUARIO não está configurado')
                return False
            campo_email = _get_visible_element(driver, 'input[name="loginfmt"]')
            campo_email.clear()
            campo_email.send_keys(user)
            driver.find_element(By.ID, 'idSIButton9').click()
            log.debug('E-mail preenchido')

            estado = wait.until(
                lambda d: s if (s := _detect_auth_state(d, power_bi_host)) in ('senha', 'manter_logado', 'powerbi') else False
            )

        if estado == 'senha':
            if not password:
                log.critical('Tela de login solicitou senha, mas POWER_BI_SENHA não está configurada')
                return False
            campo_senha = _get_visible_element(driver, 'input[type="password"]')
            campo_senha.send_keys(password)
            log.debug('Senha preenchida')
            sleep(0.5)
            driver.find_element(By.ID, 'idSIButton9').click()
            log.debug('Clicou no botão entrar')
            sleep(uniform(0.5, 3.9))

            estado = wait.until(
                lambda d: s if (s := _detect_auth_state(d, power_bi_host)) in ('manter_logado', 'powerbi') else False
            )

        if estado == 'manter_logado':
            botao_sim = _get_visible_element(driver, 'input[value="Sim"], input[value="Yes"]')
            if botao_sim is not None:
                botao_sim.click()
                log.debug('Continuar logado? Clicou em SIM!')

            wait.until(lambda d: _detect_auth_state(d, power_bi_host) == 'powerbi')

        driver.execute_script('return document.readyState')
        log.info('Autenticação no Power BI concluída')
        return True

    except TimeoutException:
        current_url = getattr(driver, 'current_url', 'desconhecida')
        log.error(f'Tempo esgotado ao aguardar autenticação do Power BI. URL atual: {current_url}')
        try:
            driver.save_screenshot('erro_login.png')
        except Exception:
            pass
        return False
    except WebDriverException as exc:
        log.error(f'Falha no navegador durante a autenticação no Power BI: {exc}')
        return False
