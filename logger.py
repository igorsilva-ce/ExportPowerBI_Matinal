# from logging import basicConfig
# from logging import DEBUG, INFO, WARNING, ERROR, CRITICAL
# from logging import debug, info, warning, error, critical
from logging.handlers import TimedRotatingFileHandler
from logging import StreamHandler
from logging import getLogger
from logging import Formatter
from logging import Filter
from config import read_config


class NoParsingFilter(Filter):
    def filter(self, record):
        replace_msg = '(thread_function)'
        if replace_msg in record.msg:
            return False


yaml_config_file = './config.yaml'
config = read_config(yaml_config_file)
log_file = read_config()['log']['arquivo_log']

message_format = Formatter('%(asctime)s ; '
                           '%(levelname)-8s ; '
                           '%(threadName)-22s ; '
                           # '%(name)s ; '
                           '%(filename)-14s ; '
                           '%(message)s')


_file_handler = None
_console_handler = None


def get_file_handler():
    global _file_handler
    if _file_handler is None:
        log_cfg = read_config()['log']
        _file_handler = TimedRotatingFileHandler(
            log_file,
            encoding="utf8",
            when="d",
            interval=log_cfg['dias'],
            backupCount=log_cfg['backup_qtd'],
        )
        _file_handler.setFormatter(message_format)
        _file_handler.setLevel(log_cfg['file_log_level'])
    return _file_handler


def get_console_handler():
    global _console_handler
    if _console_handler is None:
        _console_handler = StreamHandler()
        _console_handler.setFormatter(message_format)
        _console_handler.setLevel(read_config()['log']['console_log_level'])
    return _console_handler


def get_logger(logger_name):
    log = getLogger(logger_name)
    log.setLevel(read_config()['log']['log_level'])
    if not log.handlers:
        log.addHandler(get_console_handler())
        log.addHandler(get_file_handler())
    log.propagate = False
    return log


# ----------------------------------------------------------------------
# if __name__ == "__main__":
#     logger = get_logger("Logger module")
#     logger.debug('debug testeç')
#     logger.info('info testeç')
#     logger.warning('warning testeç (thread_function)')
#     logger.error('error testeç')
#     logger.critical('critical testeç')
