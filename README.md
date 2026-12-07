# Exportador Automatizado de Relatórios Power BI (PDF & E-mail)

Este projeto automatiza a filtragem e exportação em lote de relatórios do **Microsoft Power BI** em formato PDF (individualizados por vendedor/destinatário) utilizando **Selenium WebDriver** com **Microsoft Edge**, gerencia a fila de processamento paralelo em bancos **SQLite** locais e realiza o envio automático dos relatórios por e-mail via **SMTP**.

## 🔧 Funcionalidades

- Detecção automática da versão do **Microsoft Edge** instalada e download/atualização automática do `msedgedriver.exe` correspondente
- Processamento paralelo (**multi-threading**) com particionamento automático da lista de vendedores em pastas e bancos **SQLite** independentes
- Autenticação automatizada no portal do **Microsoft Power BI** e filtragem dinâmica por vendedor
- Exportação dos relatórios em **PDF**, validação de arquivos já baixados e retomada automática de itens pendentes
- Envio automatizado de e-mails com relatório PDF em anexo, corpo em HTML customizável (`mail.html`), cópia oculta (BCC), suporte a **STARTTLS** e autenticação SMTP opcional
- Isolamento seguro de credenciais e identificadores sensíveis via arquivo `.env`
- Registro detalhado de progresso e erros com rotação automática de arquivos de log

---

## 🛠️ Instruções de Configuração

### 1. Clonar o Repositório

```bash
git clone <url-do-seu-repositorio>
cd <pasta-do-repositorio>
```

---

### 2. Instalar as Dependências

Certifique-se de ter o **Python 3.12+** (ou **3.13** ao usar `uv`) instalado.

Usando `pip`:

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

Ou usando `uv`:

```bash
uv sync
```

---

### 3. Criar o Arquivo `.env`

Copie o modelo `.env.example` para `.env` na raiz do projeto e preencha com os seus dados:

```powershell
Copy-Item .env.example .env
```

Conteúdo do arquivo `.env`:

```env
# Caminho da Lista de Vendedores (CSV separado por ponto e vírgula)
LISTA_VENDEDORES_PATH=./ListaVendedoresFull.csv

# Credenciais e Identificadores do Power BI
POWER_BI_URL=https://app.powerbi.com/
POWER_BI_USUARIO=seu.usuario@empresa.com.br
POWER_BI_SENHA="sua_senha_aqui"
POWER_BI_WORKSPACE_ID=00000000-0000-0000-0000-000000000000
POWER_BI_RELATORIO_ID=00000000-0000-0000-0000-000000000000
POWER_BI_NOME_RELATORIO=RelatorioMatinal

# ======================= CONFIGURAÇÃO DE E-MAIL (SMTP) =======================
# SMTP_STARTTLS - Define se a conexão deve negociar TLS (true ou false)
# SMTP_USUARIO  - Opcional: preencha apenas se o servidor exigir autenticação
# SMTP_SENHA    - Opcional: senha de autenticação do servidor SMTP
# =============================================================================
SMTP_HOST=smtp.empresa.com.br
SMTP_PORTA=587
SMTP_STARTTLS=true
SMTP_USUARIO=
SMTP_SENHA=
EMAIL_REMETENTE=relatorios@empresa.com.br
EMAIL_COPIA_OCULTA=auditoria@empresa.com.br
```

---

### 4. Preparar a Lista de Vendedores e o `config.yaml`

1. Crie o arquivo `ListaVendedoresFull.csv` tomando como base o arquivo `ListaVendedoresFull.example.csv` (separado por `;`, sem cabeçalho):
   ```csv
   JOAO%20DA%20SILVA;joao.silva@exemplo.com.br,gestor@exemplo.com.br;JOAO DA SILVA
   MARIA%20OLIVEIRA;maria.oliveira@exemplo.com.br,gestor@exemplo.com.br;MARIA OLIVEIRA
   ```
   - **Coluna 1:** Identificador/nome codificado para URL
   - **Coluna 2:** E-mail(s) de destino (separados por vírgula quando houver mais de um)
   - **Coluna 3:** Nome exato do vendedor conforme exibido no filtro do relatório no Power BI

2. Ajuste, se necessário, os parâmetros operacionais no arquivo `config.yaml` (como `quantidade_processos`, `navegador_oculto: true/false` e `email.enviar: true/false`).

---

## 🔄 Como Funciona

1. **Carregamento de Configurações e Variáveis de Ambiente**
   * O módulo `config.py` lê os parâmetros técnicos do `config.yaml` e os combina com as credenciais e IDs definidos no `.env` (com suporte a fallback pelo Gerenciador de Credenciais do Windows em `credentials.py`).

2. **Preparação do Ambiente e Particionamento em SQLite**
   * O `main.py` encerra eventuais processos residuais de navegador/driver configurados e aciona `read_csv.py`, que divide o CSV igualmente entre `N` pastas de trabalho (`1_download/`, `2_download/`, etc.), registrando o status de cada item em um banco local `matinal.db`.

3. **Gerenciamento Automático do Edge WebDriver**
   * O `edge_driver.py` identifica instantaneamente a versão instalada do **Microsoft Edge** no Windows e baixa/atualiza automaticamente o `msedgedriver.exe` compatível a partir do repositório oficial da Microsoft, mantendo cache local em `.wdm/` com bloqueio seguro entre threads.

4. **Inicialização Paralela e Autenticação no Power BI**
   * Cada thread inicia sua própria instância do navegador via `browser.py` (com gerenciador de contexto `with` para fechamento garantido e suporte a `--headless=new`) e realiza o login no portal via `powerbi_auth.py`.

5. **Limpeza de Filtros e Seleção do Vendedor**
   * O `powerbi_export.py` navega até o relatório alvo, limpa os filtros ativos e pesquisa/seleciona cada vendedor pendente no segmentador do Power BI.

6. **Exportação e Validação do PDF**
   * Aciona a opção de exportação para **PDF**, verifica eventuais alertas de limite de exportação do serviço, aguarda a finalização do arquivo temporário (`.crdownload`) e renomeia o PDF gerado para `<NomeRelatorio> - <NomeVendedor>.pdf`.

7. **Atualização de Status e Disparo de E-mail**
   * Atualiza o registro do vendedor como baixado no SQLite (`downloaded = 1`) e, caso `email.enviar` esteja ativo, envia o PDF anexado ao template `mail.html` via SMTP para os destinatários cadastrados e cópia oculta.

8. **Monitoramento por Logs**
   * Todas as operações de cada thread são registradas em tempo real no console e em `logs.log`, com rotação automática configurável.

---

## 📝 Como Usar

Execute o script principal:

```bash
python main.py
```

Ou utilizando `uv`:

```bash
uv run python main.py
```

Para executar a suíte de testes unitários com `pytest`:

```bash
pytest -v
```

Ou utilizando `uv`:

```bash
uv run pytest -v
```

---

## 📂 Estrutura do Projeto

```text
├── main.py                             # Script principal que orquestra as threads de execução
├── edge_driver.py                      # Detecção da versão do Edge e download/cache automático do msedgedriver
├── browser.py                          # Configuração e ciclo de vida da instância Selenium (context manager)
├── powerbi_auth.py                     # Fluxo de autenticação no portal do Microsoft Power BI
├── powerbi_export.py                   # Manipulação de filtros e exportação dos relatórios em PDF no Power BI
├── config.py                           # Leitura unificada do config.yaml e variáveis do .env
├── config.yaml                         # Parâmetros técnicos e operacionais (sem dados sensíveis)
├── credentials.py                      # Obtenção segura de credenciais (.env / Keyring do SO)
├── read_csv.py                         # Particionamento do CSV de vendedores para os bancos SQLite
├── db.py                               # Operações de leitura e atualização nos bancos SQLite locais
├── mail.py                             # Montagem e envio dos e-mails com anexo PDF via SMTP
├── mail.html                           # Template HTML do corpo do e-mail
├── functions.py                        # Utilitários de arquivos, PDFs, diretórios e processos
├── logger.py                           # Configuração de logs em console e arquivo rotativo
├── tests/                              # Suíte de testes unitários automatizados (pytest)
├── .env.example                        # Modelo documentado das variáveis de ambiente
├── ListaVendedoresFull.example.csv     # Exemplo fictício de planilha de vendedores/destinatários
├── pyproject.toml                      # Metadados do projeto e dependências (uv / PEP 621)
└── requirements.txt                    # Lista de dependências Python para instalação via pip
```

---

## 🧪 Exemplo de Saída

* Os PDFs exportados são salvos nas pastas de trabalho de cada thread (ex.: `./1_download/RelatorioMatinal - JOAO DA SILVA.pdf`).
* Saída de log:

  ```text
  2026-12-07 08:00:01,120 ; INFO     ; MainThread             ; functions.py   ; Processo: msedge.exe finalizado com sucesso. Retorno: 0
  2026-12-07 08:00:03,415 ; INFO     ; Thread-1 (thread_func) ; edge_driver.py ; EdgeDriver configurado automaticamente (158.0.4370.61): C:\Projeto\.wdm\drivers\edgedriver\win64\158.0.4370.61\msedgedriver.exe
  2026-12-07 08:00:05,110 ; INFO     ; Thread-1 (thread_func) ; browser.py     ; Navegador iniciado
  2026-12-07 08:00:12,840 ; INFO     ; Thread-1 (thread_func) ; powerbi_auth.py; Autenticação no Power BI concluída
  2026-12-07 08:00:49,210 ; INFO     ; Thread-1 (thread_func) ; powerbi_export.py ; JOAO DA SILVA - PDF baixado - 36.0 segundos
  2026-12-07 08:00:50,512 ; INFO     ; Thread-1 (thread_func) ; mail.py        ; JOAO DA SILVA - Email enviado para: joao.silva@exemplo.com.br,gestor@exemplo.com.br
  2026-12-07 08:01:27,904 ; INFO     ; Thread-1 (thread_func) ; powerbi_export.py ; MARIA OLIVEIRA - PDF baixado - 37.0 segundos
  2026-12-07 08:01:29,118 ; INFO     ; Thread-1 (thread_func) ; mail.py        ; MARIA OLIVEIRA - Email enviado para: maria.oliveira@exemplo.com.br,gestor@exemplo.com.br
  2026-12-07 08:01:37,125 ; INFO     ; Thread-1 (thread_func) ; browser.py     ; Navegador finalizado
  ```

---

## ✅ Pré-requisitos

* Sistema operacional **Windows** com navegador **Microsoft Edge** instalado
* **Python 3.12+** (ou **Python 3.13** ao utilizar o ambiente gerenciado pelo `uv`)
* Conta com acesso ao **Power BI Service** e permissão de visualização e exportação para PDF no Workspace e Relatório configurados
* Acesso a um servidor **SMTP** (necessário apenas quando `email.enviar` estiver definido como `true` no `config.yaml`)

---

## 👨‍💻 Autor

* Igor Sousa
* GitHub: i60r..
