from os.path import isfile
from pathlib import Path
from threading import Thread
from time import sleep

from browser import Driver
from config import read_config
from db import Sqlite
from functions import check_pdf_has_downloaded, delete_old_pdf, kill_process
from logger import get_logger
from powerbi_auth import login_power_bi
from powerbi_export import export_vendor_reports
from read_csv import create_databases_from_csv

log = get_logger('Main module')


def thread_func(number, path, report_name):
    sleep((int(number) - 1) * 5)
    delete_old_pdf(path, report_name)
    check_pdf_has_downloaded(path, report_name)
    download_pending = Sqlite(path).select_download_pendings()
    if not download_pending:
        log.info('Sem documentos pendentes')
        return

    try:
        with Driver(path) as driver:
            if not login_power_bi(driver):
                log.error('Falha ao autenticar no Power BI')
                return
            export_vendor_reports(driver, report_name, path, download_pending)
    except Exception as exc:
        log.error(f'Erro durante a execução da thread {number}: {exc}')


def main():
    yaml_config_file = './config.yaml'
    config = read_config(yaml_config_file)

    threads_qtd = config['main']['quantidade_processos']
    pbi_report_name = config['power_bi']['nome_relatorio']
    vendor_list_full = config['main']['lista_vendedores_completa']
    process_to_kill = config['main']['encerrar_processos']

    kill_process(process_to_kill)
    if isfile(vendor_list_full):
        create_databases_from_csv(vendor_list_full, threads_qtd)

        for index in range(1, (threads_qtd + 1)):
            download_path = fr"{Path().resolve()}\{index}_download\\"
            thread = Thread(target=thread_func, args=(str(index), download_path, pbi_report_name))
            thread.start()
    else:
        log.critical(f'Não foi possível ler o arquivo "{vendor_list_full}" ')


if __name__ == "__main__":
    main()
