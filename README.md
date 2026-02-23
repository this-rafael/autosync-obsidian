# autosync-obsidian

Ferramenta CLI para sincronização automática de repositórios Git no **logon** e **logoff/shutdown** do Windows. Ideal para quem usa o Obsidian (ou qualquer pasta Git) e quer que os commits/pushes aconteçam sem intervenção manual.

## Como funciona

Em cada evento (logon, logoff ou shutdown), o executável:

1. Lê a lista de repositórios do arquivo `%USERPROFILE%\autosync-obsidian.config.json`
2. Para cada repositório:
   - Verifica se é um repo Git válido e sem merge/rebase em andamento
   - Executa `git add -A` + `git commit` (com mensagem com timestamp)
   - Executa `git push`
   - Se o push for rejeitado por divergência, cria uma branch de fallback (`autosync/YYYY-MM-DD_HH-MM-SS`) e faz push dela
3. Registra cada resultado em log diário em `%LOCALAPPDATA%\autosync-obsidian\logs\`

---

## Pré-requisitos

- **Windows 10 ou superior**
- **Git** instalado e disponível no `PATH` (`git --version` deve funcionar no terminal)
- **Credenciais Git configuradas** para os remotes dos seus repositórios (SSH key ou Git Credential Manager)

> O executável final **não exige Python** instalado na máquina do usuário.

---

## Instalação

> **Requer execução como Administrador** para registrar as tarefas no Agendador de Tarefas do Windows.

### 1. Baixe o executável

Baixe o arquivo `autosync_obsidian.exe` para qualquer pasta do seu computador.

### 2. Instale via PowerShell elevado

Abra o **PowerShell como Administrador** e execute:

```powershell
.\autosync_obsidian.exe install
```

Isso faz automaticamente:

| Passo | Ação |
|-------|------|
| 1 | Copia o EXE para `%LOCALAPPDATA%\autosync-obsidian\` |
| 2 | Cria os diretórios `logs\` e `locks\` |
| 3 | Cria `%USERPROFILE%\autosync-obsidian.config.json` (arquivo skeleton, se não existir) |
| 4 | Registra tarefa de **logon** no Agendador de Tarefas |
| 5 | Registra tarefa de **shutdown/restart** (Evento 1074) |
| 6 | Registra tarefa de **logoff** (Evento 4634) |

> A instalação é **idempotente** — pode ser executada múltiplas vezes sem efeito colateral.

### 3. Configure seus repositórios

Edite o arquivo de configuração para informar quais repositórios sincronizar:

```powershell
notepad "$env:USERPROFILE\autosync-obsidian.config.json"
```

Estrutura esperada:

```json
{
  "config": [
    "C:\\Users\\SeuUsuario\\Documents\\MeuVault",
    "D:\\Obsidian\\OutroVault"
  ]
}
```

- Cada entrada deve ser o caminho absoluto para a raiz de um repositório Git.
- Caminhos com `\` precisam ser escapados como `\\` dentro do JSON.

---

## Uso manual

Você também pode acionar a sincronização manualmente pelo terminal:

```powershell
# Simula o evento de logon
& "$env:LOCALAPPDATA\autosync-obsidian\autosync_obsidian.exe" login

# Simula o evento de logoff
& "$env:LOCALAPPDATA\autosync-obsidian\autosync_obsidian.exe" exit
```

---

## Verificar os logs

Os logs ficam em `%LOCALAPPDATA%\autosync-obsidian\logs\` com um arquivo por dia:

```powershell
# Listar arquivos de log
Get-ChildItem "$env:LOCALAPPDATA\autosync-obsidian\logs"

# Ver o log de hoje
Get-Content "$env:LOCALAPPDATA\autosync-obsidian\logs\$(Get-Date -Format 'yyyy-MM-dd').log"
```

Formato de cada linha de log:

```
YYYY-MM-DD HH:MM:SS | LEVEL | C:\Caminho\Do\Repo | OPERAÇÃO | chave=valor ...
```

---

## Desinstalar

```powershell
# Abrir PowerShell como Administrador e executar:
& "$env:LOCALAPPDATA\autosync-obsidian\autosync_obsidian.exe" uninstall
```

Remove as 3 tarefas do Agendador de Tarefas e o diretório de instalação.

> O arquivo `%USERPROFILE%\autosync-obsidian.config.json` é **preservado** na desinstalação.

---

## Comportamento em casos especiais

| Situação | O que acontece |
|----------|----------------|
| Repositório sem alterações | Nenhum commit é feito; operação registrada como `SKIPPED` |
| Repositório inexistente ou inválido | Erro registrado no log; demais repositórios continuam |
| Merge/rebase em andamento | Repositório ignorado naquela sessão |
| Push rejeitado por divergência | Cria branch `autosync/YYYY-MM-DD_HH-MM-SS` e faz push dela |
| Git não encontrado no PATH | Erro fatal registrado; código de saída 127 |
| Timeout de comando Git (30s) | Processo Git encerrado; erro registrado no log |
| Outro processo já sincronizando o mesmo repo | Ignorado (lock por arquivo; nenhum erro) |

---

## Estrutura dos arquivos instalados

```
%LOCALAPPDATA%\autosync-obsidian\
├── autosync_obsidian.exe    ← executável
├── logs\
│   ├── 2026-02-23.log
│   └── 2026-02-24.log
└── locks\
    └── <hash>.lock          ← arquivos de lock por repositório

%USERPROFILE%\
└── autosync-obsidian.config.json  ← sua configuração (preservada no uninstall)
```

---

## Tarefas no Agendador de Tarefas

A instalação cria três tarefas com os nomes:

| Nome da Tarefa | Gatilho | Argumento |
|----------------|---------|-----------|
| `AutosyncObsidian-Login` | Logon do usuário | `login` |
| `AutosyncObsidian-Shutdown` | Evento de sistema 1074 (shutdown/restart) | `exit` |
| `AutosyncObsidian-Logoff` | Evento de segurança 4634 (logoff) | `exit` |

Para verificar no Agendador de Tarefas: abra `taskschd.msc` e procure pelas tarefas acima na biblioteca raiz.

---

## Desenvolvimento

### Setup do ambiente

```powershell
git clone <repo-url> autosync-obsidian
cd autosync-obsidian

python -m venv .venv
.venv\Scripts\Activate.ps1

pip install -r requirements.txt
pip install -r requirements-dev.txt
```

### Rodar os testes

```powershell
$env:PYTHONPATH = "src"
pytest tests/ -v
```

### Build do executável

```powershell
$env:PYTHONPATH = "src"
pyinstaller autosync_obsidian.spec
# Executável gerado em: dist\autosync_obsidian.exe
```

### Estrutura do código-fonte

```
src/autosync_obsidian/
├── __main__.py      # Entry point; roteamento de modos
├── cli.py           # Parsing de argumentos (argparse)
├── config.py        # Leitura e validação do JSON de configuração
├── git_ops.py       # Wrapper subprocess de Git com timeout + taskkill
├── sync_engine.py   # Orquestração completa do fluxo por repositório
├── logger.py        # Setup de logging diário estruturado
├── lock.py          # Lock por repositório via filelock
└── installer.py     # Instalação/desinstalação das tarefas agendadas
```

---

## Códigos de saída

| Código | Significado |
|--------|-------------|
| `0` | Sucesso |
| `1` | Erro de configuração ou erro fatal |
| `2` | Argumento inválido passado na linha de comando |
| `127` | Git não encontrado no PATH |
