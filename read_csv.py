from pandas import read_csv
from pandas import DataFrame
from math import ceil
from datetime import date
from pathlib import Path
from db import Sqlite
from functions import create_directory
from logger import get_logger

log = get_logger('csv to db')


def create_databases_from_csv(morning_list, qtd_files):
    # Dataframe headers
    headers = ['url_name',
               'mail',
               'vendor',
               'date',
               'downloaded',
               'sent']
    # Create Dataframe from complete CSV file
    df = read_csv(morning_list,  # CSV File
                  sep=";",  # Separator
                  names=headers,  # Headers
                  encoding='ISO-8859-1')  # File encoding

    log.debug(f'Arquivo carregado: {morning_list}')

    # Create 3 new columns
    df['date'] = date.today()
    df['downloaded'] = 0
    df['sent'] = 0

    # Registry count per file (rounded up) using method ceil
    qtd_per_file = ceil(df.shape[0] / qtd_files)
    log.debug(f'{qtd_per_file} registros por arquivo')

    # Loop for create DataFrames, create directory and insert on DB
    for index, initial_line in enumerate(range(0, df.shape[0], qtd_per_file)):
        idx = index + 1
        final_line = initial_line + qtd_per_file
        database_path = fr"{Path().resolve()}\{idx}_download\\"
        create_directory(database_path)
        df_part = df.iloc[initial_line:final_line]
        Sqlite(database_path).pandas_to_sql(df_part)

