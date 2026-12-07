import smtplib
from socket import error
from email.mime.multipart import MIMEMultipart
from email.mime.application import MIMEApplication
from email.mime.text import MIMEText
from os.path import basename, isfile
from db import Sqlite
from config import read_config
from functions import remove_invalid_characters
from logger import get_logger

log = get_logger('Send emails')

# Lê os parâmetros de configuração (.env + config.yaml)
_email_cfg = read_config()['email']
smtp_host = _email_cfg['smtp_host']
smtp_port = _email_cfg['smtp_porta']
smtp_starttls = _email_cfg.get('smtp_starttls', True)
smtp_user = _email_cfg.get('usuario')
smtp_password = _email_cfg.get('senha')
send_mail = _email_cfg['enviar']
sender = _email_cfg['remetente']
bcc = _email_cfg['copia_oculta']


def send_email(download_path, report_name, vendor):
    if not send_mail:
        log.info(f'Parametrizado para não enviar e-mail. Vendedor: {vendor}')
        return

    if not smtp_host or not sender:
        log.error('SMTP_HOST ou EMAIL_REMETENTE não configurados no arquivo .env')
        return

    mail_list = Sqlite(download_path).select_mail(vendor)
    if not mail_list:
        log.error(f'Falha ao enviar e-mail do "{vendor}". Vendedor não localizado no banco de dados')
        return

    receiver = ','.join(mail_list)
    recipients = list(mail_list)
    if bcc:
        recipients.append(bcc)

    session = None
    try:
        session = smtplib.SMTP(host=smtp_host, port=smtp_port)
        session.set_debuglevel(0)
        session.ehlo()

        if smtp_starttls and session.has_extn('starttls'):
            session.starttls()
            session.ehlo()

        if smtp_user and smtp_password:
            session.login(smtp_user, smtp_password)
            log.debug(f'Autenticação SMTP efetuada com sucesso para o usuário {smtp_user}')

        log.debug(f'Enviar e-mail do vendedor {vendor}')
        message_text = __mail_message(sender, receiver, vendor, report_name, download_path)
        log.debug(f'De: {sender} - Para: {recipients}')
        session.sendmail(sender, recipients, message_text)

        log.info(f'{vendor} - Email enviado para: {receiver}')

    except smtplib.SMTPAuthenticationError as e:
        log.error(f'Credenciais SMTP inválidas: {e}')
    except smtplib.SMTPConnectError as e:
        log.error(f'Falha durante a conexão com o servidor SMTP: {e}')
    except smtplib.SMTPServerDisconnected as e:
        log.error(f'Servidor SMTP desconectado inesperadamente: {e}')
    except smtplib.SMTPException as e:
        log.error(f'Erro de SMTP: {e}')
    except error as e:
        log.error(f'Socket Error - Falha de conexão: {e}')
    finally:
        if session is not None:
            try:
                session.quit()
                log.debug('Sessão de e-mail finalizada')
            except smtplib.SMTPException:
                pass


def __mail_message(from_mail: str, to_mail: str, vendor_name: str, report_name: str, path):
    html_body_path = read_config()['email']['corpo']
    if not isfile(html_body_path):
        log.error(f'Arquivo "{html_body_path}" não localizado')
        raise FileNotFoundError(html_body_path)

    pdf_attachment_path = f'{path}{report_name} - {remove_invalid_characters(vendor_name)}.pdf'
    if not isfile(pdf_attachment_path):
        log.error(f'Arquivo "{pdf_attachment_path}" não localizado')
        raise FileNotFoundError(pdf_attachment_path)

    with open(html_body_path, 'r', encoding='utf-8') as html_file, \
            open(pdf_attachment_path, 'rb') as pdf_file:
        pdf = MIMEApplication(pdf_file.read(), _subtype='pdf')
        pdf.add_header('Content-Disposition',
                       'attachment',
                       filename=basename(pdf_attachment_path))
        html_text = MIMEText(html_file.read(), 'html')

    message = MIMEMultipart(_subparts=(html_text, pdf))
    message['From'] = from_mail
    message['To'] = to_mail
    message['Subject'] = f'{report_name} - {vendor_name}'

    return message.as_string()


if __name__ == "__main__":
    from pathlib import Path
    report = read_config()['power_bi']['nome_relatorio']
    pdf_download_path = fr"{Path().resolve()}\1_download\\"
    vendedores_exemplo = ['JOAO DA SILVA']

    for vendedor in vendedores_exemplo:
        send_email(pdf_download_path, report, vendedor)
