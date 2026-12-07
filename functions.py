from shutil import rmtree
from time import sleep
from os import rename
from os import remove
from os import path
from os import unlink
from os import listdir
from os import makedirs
from subprocess import call, DEVNULL, STDOUT
from re import search
from re import sub
from datetime import date
from selenium.common.exceptions import NoSuchElementException
from selenium.webdriver.common.by import By
from pathlib import Path
from db import Sqlite
from logger import get_logger

log = get_logger('Generic Functions')


def check_element_exists(browser, xpath):
    sleep(0.5)
    try:
        browser.find_element(By.XPATH, xpath)
    except NoSuchElementException:
        return False
    return True


def remove_invalid_characters(vendor_string):
    name_without_special_chars = sub(r"[^A-Za-z0-9áàâãéèêíïìóôõöúçñÁÀÂÃÉÈÍÏÓÔÕÖÚÇÑ ]", "_", vendor_string)
    return name_without_special_chars


def rename_pdf(downloadPath, report_name, newName):
    i = 0
    try_count = 5
    name_without_special_chars = remove_invalid_characters(newName)
    old_filename = f"{downloadPath}{report_name}.pdf"
    new_filename = f"{downloadPath}{report_name} - {name_without_special_chars}.pdf"
    while i < try_count:
        try:
            rename(old_filename, new_filename)
        except FileNotFoundError as e:
            log.error(f'Erro: Arquivo {old_filename} não localizado: \n{e}')
            sleep(2)
            try_count -= 1
            log.debug(f'Tentativa(s) faltante(s): {try_count}')
            continue
        except FileExistsError as e:
            if path.exists(new_filename):
                remove(new_filename)
            log.error(f'O arquivo {new_filename} já existe. Erro: {e}')
            break
        except OSError as e:
            log.error(f'Sintaxe incorreta do nome do arquivo: {e}')
            break
        else:
            log.debug(f'Arquivo: {new_filename} - Renomeado com Sucesso')
            break


def check_pdf_exists(downloadPath, report_name, Seller):
    vendor = remove_invalid_characters(Seller)  # Seller.replace('/', '_')
    file_path = f"{downloadPath}{report_name} - {vendor}.pdf"
    return path.isfile(file_path)


def check_pdf_has_downloaded(download_path, report_name):
    file_minimum_size = 100
    all_vendors = Sqlite(download_path).select_all_vendors()
    for vendor in all_vendors:
        seller = remove_invalid_characters(vendor)  # vendor.replace('/', '_')
        file_path = f"{download_path}{report_name} - {seller}.pdf"

        if path.isfile(file_path):  # File exists?
            file_size = Path(file_path).stat().st_size / 1024
            if file_size > file_minimum_size:  # Greater than 100KB?
                Sqlite(download_path).update_download(vendor, 1)
                # Sqlite(download_path).update_sent(vendor, receiver, 1)
        else:
            Sqlite(download_path).update_download(vendor, 0)


def delete_old_pdf(download_path, report_name):
    for filename in listdir(download_path):
        file_path = path.join(download_path, filename)
        regex1 = fr"{report_name}\s[(]\d*[)][.]pdf"
        regex2 = fr"{report_name}.pdf"
        file_creation_date = date.fromtimestamp(path.getmtime(file_path))
        if (file_creation_date < date.today()) or \
                (search(regex1, filename)) or \
                (search(regex2, filename)):
            try:
                if path.isfile(file_path) or path.islink(file_path):
                    unlink(file_path)
                elif path.isdir(file_path):
                    rmtree(file_path)
            except Exception as e:
                log.error(f"Falha ao deletar {file_path}. Motivo: {e}")


def wait_download_pdf(path_to_downloads):
    seconds = 0
    download_wait = True
    while download_wait and seconds < 20:
        sleep(0.5)
        download_wait = False
        for file_name in listdir(path_to_downloads):
            if file_name.endswith('.crdownload'):
                download_wait = True
        seconds += 1
    return seconds


def create_directory(directory):
    try:
        makedirs(directory, exist_ok=True)
    except OSError as error:
        log.critical(f"Pasta '{directory}' não pode ser criada. Erro: {error}")


def kill_process(processlist):
    for processname in processlist:
        returncode = call(['taskkill', '/im', processname, '/f'], stdout=DEVNULL, stderr=STDOUT)
        if returncode == 0:
            log.info(f'Processo: {processname} finalizado com sucesso. Retorno: {returncode}')


# if __name__ == "__main__":
#     # my_str = "hey/ th~!\*:?<>er|e"
#     vendor = 'VENDEDOR| VAGO IN*D KA NO/NE àç~~aãêÍÓíì\ 123 ç@ hey/ th~!\*:?<>er|e'
#     vendor = remove_invalid_characters(vendor)
#     print(vendor)
