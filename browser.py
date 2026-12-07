from fake_useragent import UserAgent
from selenium import webdriver
from selenium.webdriver.edge.options import Options

from config import read_config
from edge_driver import get_edge_service
from logger import get_logger

log = get_logger('Browser')


def _build_browser_options(download_path, headless):
    """Monta as opções e preferências de download/execução do navegador."""
    ua = UserAgent(browsers=['edge', 'chrome'])
    user_agent = ua.random

    browser_options = Options()
    prefs = {
        "profile.default_content_settings.popups": 0,
        "download.prompt_for_download": False,
        "directory_upgrade": True,
        "download.default_directory": download_path,
        "extensions_to_open": "",
        "safebrowsing_for_trusted_sources_enabled": False,
        "safebrowsing.enabled": False,
        "credentials_enable_service": False,
        "profile.password_manager_enabled": False,
    }
    browser_options.page_load_strategy = 'normal'
    browser_options.add_experimental_option("prefs", prefs)

    # Prevenir detecção de automação
    browser_options.add_experimental_option("excludeSwitches", ['enable-logging', 'enable-automation'])
    browser_options.add_experimental_option('useAutomationExtension', False)
    browser_options.add_argument('--disable-blink-features=AutomationControlled')
    browser_options.add_argument(f'--user-agent={user_agent}')

    if headless:
        log.debug('Navegador configurado em modo oculto')
        browser_options.add_argument("--headless=new")

    browser_options.add_argument("--start-maximized")
    browser_options.add_argument("--no-sandbox")
    browser_options.add_argument("--disable-extensions")
    browser_options.add_argument("--disable-plugins")
    browser_options.add_argument("--disable-gpu")
    browser_options.add_argument("--disable-3d-apis")
    browser_options.add_argument("--disable-accelerated-video")
    browser_options.add_argument("--disable-software-rasterizer")
    browser_options.add_argument("--disable-notifications")
    browser_options.add_argument("--disable-dev-shm-usage")
    return browser_options


class Driver:
    """Gerencia a instância do navegador Selenium WebDriver e seu ciclo de vida."""

    def __init__(self, download_path, headless=None):
        self.driver = None
        self.download_path = download_path

        if headless is None:
            pbi_cfg = read_config().get('power_bi', {})
            headless = pbi_cfg.get('navegador_oculto', pbi_cfg.get('chrome_oculto', False))

        browser_options = _build_browser_options(download_path, headless)
        service = get_edge_service()

        self.driver = webdriver.Edge(service=service, options=browser_options)
        self.driver.execute_cdp_cmd(
            "Page.setDownloadBehavior",
            {"behavior": "allow", "downloadPath": download_path},
        )
        log.info('Navegador iniciado')

    def close(self):
        """Encerra a instância do navegador de forma determinística e segura."""
        if getattr(self, 'driver', None) is not None:
            try:
                self.driver.quit()
                log.info('Navegador finalizado')
            except Exception as exc:
                log.debug(f'Erro ao finalizar navegador: {exc}')
            finally:
                self.driver = None

    def __enter__(self):
        return self.driver

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()
        return False

    def __del__(self):
        self.close()
