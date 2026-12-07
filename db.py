from sqlite3 import connect
from sqlite3 import Error
from sqlite3 import DatabaseError
from logger import get_logger

log = get_logger('Database Manipulation')


class Sqlite(object):
    def __init__(self, database_path):
        self.__db_location = rf"{database_path}matinal.db"
        try:
            self.__db_connection = connect(self.__db_location)
            log.debug('Conexão com o banco de dados inicializada')
            self.__cursor = self.__db_connection.cursor()
            log.debug('Cursor com o banco de dados inicializada')
        except Error as e:
            print(f'Error while connecting to sqlite: {e}')

    def select_all_vendors(self):
        select_all = """ SELECT vendor FROM matinal_log """
        self.__cursor.execute(select_all)
        all_vendors = self.__cursor.fetchall()
        vendors_list = []
        for index in range(len(all_vendors)):
            vendors_list.append(all_vendors[index][0])

        return vendors_list

    def select_mail(self, vendor):
        select_one = """ SELECT mail FROM matinal_log WHERE vendor = ? """
        self.__cursor.execute(select_one, (vendor,))
        record = self.__cursor.fetchone()
        if record is not None:
            log.debug(f'E-mail localizado: {record[0].split(",")}')
            return record[0].split(",")
        else:
            log.error(f'Vendedor "{vendor}" não localizado no banco de dados')

    def select_download_pendings(self):
        select_pendings = """ SELECT vendor FROM matinal_log WHERE downloaded = 0 """
        self.__cursor.execute(select_pendings)
        pending_records = self.__cursor.fetchall()
        # Tratar as tuplas do banco de dados
        if not pending_records:
            log.info('Sem registros pendentes')
            return []
        pending_list = []
        for index in range(len(pending_records)):
            pending_list.append(pending_records[index][0])
        # Retornar a lista de registros
        return pending_list

    def select_mail_pending(self):
        select_mail_pending = """ SELECT vendor, mail FROM matinal_log WHERE downloaded = 1 and sent = 0 """
        self.__cursor.execute(select_mail_pending)
        pending_mail_records = self.__cursor.fetchall()
        return pending_mail_records

    # def insert(self, data):
    #     insert_query = """ INSERT INTO matinal_log (vendor, date, mail)
    #                   VALUES(?,?,?) """
    #     try:
    #         self.__cursor.execute(insert_query, data)
    #         self.__commit__()
    #     except Error as e:
    #         self.__rollback__()
    #         print(f'Error while inserting data: {e}')

    def pandas_to_sql(self, DataFrame):
        try:
            DataFrame.to_sql('matinal_log', self.__db_connection, if_exists='replace', index=False)
            log.debug('Tabela criada e dados inseridos com sucesso')
            self.__commit__()
        except DatabaseError as e:
            self.__rollback__()
            log.error(f'Error while inserting data: {e}')

    def update_download(self, vendor, downloaded=0):
        update_download = """Update matinal_log set downloaded = ? where vendor = ?"""
        data = (downloaded, vendor)
        try:
            self.__cursor.execute(update_download, data)
            self.__commit__()
        except Error as e:
            self.__rollback__()
            log.error(f'Error while update data: {e}')

    def update_sent(self, vendor, mail, sent=0):
        update_sent = """Update matinal_log set sent = ? where vendor = ? and mail = ?"""
        data = (sent, vendor, mail)
        try:
            self.__cursor.execute(update_sent, data)
            self.__commit__()
        except Error as e:
            self.__rollback__()
            log.error(f'Error while update data: {e}')
            
    def update_mail(self, mail):
        update_mail = """update matinal_log set mail = ?"""
        data = (mail, )
        try:
            self.__cursor.execute(update_mail, data)
            self.__commit__()
        except Error as e:
            self.__rollback__()
            log.error(f'Error while update data: {e}')
            
    # def drop(self):
    #     drop_query = """ DROP TABLE IF EXISTS matinal_log """
    #     self.__cursor.executescript(drop_query)

    def __commit__(self):
        self.__db_connection.commit()
        log.debug('Commit')

    def __rollback__(self):
        self.__db_connection.rollback()
        log.debug('Rollback')

    def close(self):
        if getattr(self, '_Sqlite__cursor', None) is not None:
            self.__cursor.close()
            self.__cursor = None
            log.debug('Cursor com o banco de dados finalizado')
        if getattr(self, '_Sqlite__db_connection', None) is not None:
            self.__db_connection.close()
            self.__db_connection = None
            log.debug('Conexão com o banco de dados finalizada')

    def __del__(self):
        self.close()


if __name__ == "__main__":
    from pathlib import Path
    download_path = fr"{Path().resolve()}\1_download\\"

    download_pendings = Sqlite(download_path).select_download_pendings()
    if not download_pendings:
        print('sem registros pendentes')
    else:
        print(download_pendings)
