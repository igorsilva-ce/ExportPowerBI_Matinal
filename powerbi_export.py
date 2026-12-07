from random import uniform
from time import time, sleep

from selenium.common.exceptions import (
    ElementClickInterceptedException,
    ElementNotVisibleException,
    NoSuchElementException,
    TimeoutException,
)
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions
from selenium.webdriver.support.wait import WebDriverWait

from config import read_config
from db import Sqlite
from functions import (
    check_element_exists,
    check_pdf_exists,
    rename_pdf,
    wait_download_pdf,
)
from logger import get_logger
from mail import send_email

log = get_logger('PowerBI Export')


def _get_report_url():
    """Monta a URL do relatório do Power BI a partir das variáveis configuradas."""
    pbi_cfg = read_config().get('power_bi', {})
    power_bi_url = pbi_cfg.get('power_bi_url', 'https://app.powerbi.com/')
    workspace_id = pbi_cfg.get('id_workspace', '')
    report_id = pbi_cfg.get('id_relatorio', '')

    if not workspace_id or not report_id:
        log.critical('POWER_BI_WORKSPACE_ID ou POWER_BI_RELATORIO_ID não configurados no arquivo .env')
        return None

    return f"{power_bi_url.rstrip('/')}/groups/{workspace_id}/reports/{report_id}/ReportSection"


def _open_report(driver, wait, report_url):
    """Abre a URL do relatório e aguarda o redirecionamento inicial da página."""
    driver.get(report_url)
    wait.until(expected_conditions.url_changes(report_url))


def _clear_all_filters(driver, wait):
    """Limpa todos os filtros ativos (ícones de borracha) no relatório."""
    try:
        wait.until(expected_conditions.visibility_of_element_located((By.CSS_SELECTOR, '.clear')))
    except TimeoutException:
        log.error('Não foi possível efetuar a limpeza dos filtros')

    qtd_borrachas = len(driver.find_elements(By.CSS_SELECTOR, '.clear'))
    for indice in range(qtd_borrachas):
        try:
            driver.find_elements(By.CSS_SELECTOR, '.clear')[indice].click()
        except ElementClickInterceptedException:
            log.error('Não foi possível limpar os filtros')
        except IndexError:
            continue


def _expand_vendor_filter(driver, wait):
    """Aguarda e expande o painel de filtro de Vendedor."""
    try:
        wait.until(expected_conditions.element_to_be_clickable((By.CSS_SELECTOR, '.title[aria-label^="Vendedor é"]')))
        driver.find_element(By.CSS_SELECTOR, '#exploreFilterContainer .title[aria-label^="Vendedor é"]').click()
    except TimeoutException:
        log.error('Filtro não ficou disponível a tempo')


def _select_vendor(driver, wait, vendor):
    """Pesquisa e seleciona um vendedor específico no filtro do Power BI."""
    search_selector = '.searchHeader input[aria-label="Pesquisar"]'
    try:
        wait.until(expected_conditions.element_to_be_clickable((By.CSS_SELECTOR, search_selector)))
    except TimeoutException:
        log.warning('Pesquisa não ficou disponível a tempo')

    try:
        search_input = driver.find_element(By.CSS_SELECTOR, search_selector)
        search_input.clear()
        search_input.send_keys(vendor)
    except NoSuchElementException:
        log.warning(f'Não foi possível pesquisar o vendedor {vendor}')

    sleep(uniform(1.5, 2.5))
    if check_element_exists(driver, '//p[@class="slicerEmptyResult"]'):
        log.warning(f'{vendor} - Nenhum vendedor localizado')
        return False

    checkbox_selector = f'.visibleGroup > .row > .slicerItemContainer[title="{vendor}"] > .slicerCheckbox'
    try:
        driver.find_element(By.CSS_SELECTOR, checkbox_selector).click()
    except ElementClickInterceptedException:
        log.warning(f'{vendor} - Falha ao selecionar o vendedor.')
        return False
    except NoSuchElementException:
        log.warning(f'Vendedor {vendor} está na lista, mas não foi localizado')
        return False

    sleep(1.5)
    return True


def _export_pdf_in_ui(driver, wait, vendor):
    """Aciona o menu Exportar -> PDF na interface do Power BI e aguarda a geração."""
    # Aguarda o botão Exportar ficar disponível
    try:
        wait.until(expected_conditions.element_to_be_clickable((By.ID, 'exportMenuBtn')))
    except TimeoutException as error:
        log.warning(f'{vendor} - Botão Exportar não ficou disponível a tempo. Erro: {error}')
        return False

    # Clica no botão Exportar
    try:
        driver.find_element(By.ID, 'exportMenuBtn').click()
        sleep(0.5)
    except ElementClickInterceptedException as error:
        log.warning(f'{vendor} - Falha ao clicar em Exportar. Erro: {error}')
        return False

    # Aguarda a opção PDF ficar disponível
    pdf_option_selector = '.pbi-office-icon[name="PdfPBI_16"]'
    try:
        wait.until(expected_conditions.element_to_be_clickable((By.CSS_SELECTOR, pdf_option_selector)))
    except TimeoutException as error:
        log.warning(f'{vendor} - Botão download não ficou disponível a tempo. Erro: {error}')
        return False

    # Clica na opção PDF
    try:
        driver.find_element(By.CSS_SELECTOR, pdf_option_selector).click()
    except ElementClickInterceptedException as error:
        log.warning(f'{vendor} - Falha ao clicar no botão download. Erro: {error}')
        return False

    try:
        wait.until(expected_conditions.element_to_be_clickable((By.CSS_SELECTOR, 'template-dialog , #okButton')))
    except (ElementNotVisibleException, TimeoutException) as error:
        log.warning(f'{vendor} - Botão Ok não ficou disponível para download. Erro: {error}')
        return False

    try:
        driver.find_element(By.CSS_SELECTOR, '#okButton').click()
    except ElementClickInterceptedException as error:
        log.warning(f'{vendor} - Falha ao clicar no botão OK. Erro: {error}')
        return False

    # Verifica se o limite de exportação do Power BI foi atingido
    sleep(uniform(0.1, 3.9))
    if check_element_exists(driver, '//*[@id="mat-dialog-title-1"]'):
        log.warning(f'{vendor} - Não foi possível exportar. Limite atingido!!!')
        return False

    # Aguarda processamento e mensagem de êxito
    try:
        sleep(uniform(0.1, 3.9))
        wait.until(
            expected_conditions.invisibility_of_element(
                (By.CSS_SELECTOR, '.powerbi-spinner[title="Carregando ..."]')
            )
        )
        sleep(uniform(0.1, 3.9))
        wait.until(
            expected_conditions.visibility_of_element_located(
                (By.CSS_SELECTOR, '.pbi-glyph-success[title="Êxito!"]')
            )
        )
    except TimeoutException:
        log.warning(f'{vendor} - Falha ao baixar o PDF do vendedor.')
        return False

    return True


def _process_downloaded_pdf(download_path, report_name, vendor, t_initial):
    """Confirma o download em disco, renomeia o PDF, atualiza o SQLite e envia o e-mail."""
    wait_download_pdf(download_path)
    t_total = time() - t_initial
    log.info(f'{vendor} - PDF baixado - {round(t_total, 0)} segundos')

    rename_pdf(download_path, report_name, vendor)
    Sqlite(download_path).update_download(vendor, 1)
    send_email(download_path, report_name, vendor)


def export_vendor_reports(driver, report_name, download_path, vendor_list):
    """Filtra e exporta os relatórios em PDF de todos os vendedores pendentes da lista."""
    report_url = _get_report_url()
    if not report_url:
        return

    wait = WebDriverWait(driver, 120)
    _open_report(driver, wait, report_url)
    _clear_all_filters(driver, wait)
    _expand_vendor_filter(driver, wait)

    for vendor in vendor_list:
        t_initial = time()
        if check_pdf_exists(download_path, report_name, vendor):
            log.info(f'PDF do {vendor} já foi baixado')
            continue

        if not _select_vendor(driver, wait, vendor):
            continue

        if not _export_pdf_in_ui(driver, wait, vendor):
            continue

        _process_downloaded_pdf(download_path, report_name, vendor, t_initial)

    sleep(8)
