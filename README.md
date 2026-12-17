# Gestor de Relógios AiFace

Aplicativo **desktop para Windows** para listar relógios de ponto **AiFace / AI Biometric Device Management System** em uma lista manual de IPs, ler seus campos e aplicar configurações **personalizadas** ou **modelos padronizados**. O projeto também continua funcionando como webservice FastAPI, para quem preferir o modo servidor.

## Aplicativo desktop (recomendado)

Execute:

```bat
dist\GestorAiFace.exe
```

Abre uma janela nativa com toda a interface atual — sem navegador, sem console e sem serviço deixado rodando no servidor. Internamente o app sobe a API em `127.0.0.1` numa porta livre e a encerra quando a janela é fechada, portanto **não precisa de token, firewall ou configuração de rede**.

Recursos da janela:

- menu **Arquivo**: abrir a pasta de dados e **Sair**;
- menu **Janela**: **Minimizar para bandeja** e **Restaurar**;
- ícone na bandeja do Windows: clique duplo restaura a janela e o menu oferece **Abrir janela**, **Abrir pasta de dados** e **Sair**;
- apenas uma instância por vez (uma segunda abertura é ignorada);
- para iniciar já na bandeja: `GestorAiFace.exe --minimized`.

O app usa o **Edge WebView2 Runtime** para renderizar a interface (já incluído no Windows 11 e normalmente presente no Windows 10). Logs de diagnóstico ficam em `%APPDATA%\GestorAiFace\desktop.log`.

### Gerar o executável

```bat
.venv\Scripts\python.exe -m pip install -r requirements.txt
build.bat
```

O arquivo é gerado em `dist\GestorAiFace.exe`. O `build.bat` usa o `desktop.spec` (PyInstaller `--onefile --windowed`, com `app/static` incorporado).

Para rodar em modo desenvolvimento sem gerar o `.exe`:

```bat
.venv\Scripts\python.exe desktop_main.py
```

### Onde ficam os dados no desktop

Os arquivos são gravados em `%APPDATA%\GestorAiFace\` (equivalente a `config/` e `data/` do projeto):

- `config\devices.json`, `config\profiles.json`;
- `data\history.jsonl`, `data\firmware.json`, `data\firmware\`;
- `desktop.log`.

Na primeira execução, equipamentos, modelos, histórico e firmware da instalação anterior são copiados automaticamente — desde que o `.exe` esteja na pasta do projeto ou ao lado de um `config/` antigo. Arquivos existentes nunca são sobrescritos. Para usar outra pasta, defina `WPS_USER_DATA_DIR` antes de abrir o app; `WPS_CONFIG_DIR` e `WPS_DATA_DIR` continuam sobrepondo os caminhos individualmente.

## GitHub e atualizações

Código-fonte e releases públicos: **https://github.com/RafaelJosePortoSilva/GestorAiFace-Desktop**

No aplicativo desktop, a aba **Atualizações** (ou o menu **Ajuda → Verificar atualizações**) consulta a última release do GitHub, mostra as notas e permite instalar com confirmação em duas etapas. O `.exe` é baixado, validado por SHA256 quando o arquivo `.sha256` é publicado, e substituído automaticamente depois que o aplicativo fecha — os dados em `%APPDATA%\GestorAiFace\` não são alterados.

Para publicar uma versão nova:

1. Atualize `__version__` em `app/version.py` (por exemplo `1.2.0`);
2. faça commit e crie a tag `v1.2.0`;
3. envie a tag: `git push origin v1.2.0`.

O workflow `.github/workflows/release.yml` roda os testes, gera o `.exe` no Windows, calcula o SHA256 e publica a release com os dois arquivos. O repositório usado pelo atualizador pode ser alterado com a variável `WPS_GITHUB_REPO` (`owner/repo`); `WPS_GITHUB_TOKEN` é opcional e serve apenas para aumentar o limite da API do GitHub.

Os arquivos reais `config/devices.json` e `config/profiles.json` **não são versionados** para não expor IPs, nomes e senhas. Use `config/devices.example.json` e `config/profiles.example.json` como referência; na primeira execução do desktop, a configuração existente é copiada automaticamente para a pasta do usuário.

## Modo servidor (opcional / legado)

```bat
run.bat
```

O `run.bat` escuta em **0.0.0.0:8000**, então o painel abre localmente em `http://127.0.0.1:8000` e também de outras máquinas da rede em `http://IP-DESTE-PC:8000` (descubra o IP com `ipconfig`). A documentação interativa fica em `/docs`.

Para rodar em outra porta:

```bat
.venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8080
```

**Antes de expor na rede, defina um token** — sem ele, qualquer pessoa na LAN poderá configurar os relógios:

```bat
set WPS_API_TOKEN=um-token-forte
run.bat
```

O painel pede o token no topo e o salva no `localStorage`. Chamadas à API devem enviar o cabeçalho `X-API-Token`. Se o Windows Firewall bloquear o acesso, libere a porta:

```bat
netsh advfirewall firewall add rule name="Gestor AiFace 8000" dir=in action=allow protocol=TCP localport=8000
```

### Iniciar automaticamente ao ligar o PC

Para abrir o aplicativo desktop no logon, crie/atualize um atalho na pasta de Inicialização do usuário (`shell:startup`) apontando para `dist\GestorAiFace.exe` com o argumento `--minimized` (ele abre direto na bandeja e não cria uma segunda instância).

O script antigo `autostart.ps1` continua disponível apenas para o **modo servidor**: inicia o uvicorn em segundo plano (sem janela de console) após o logon, verificando a porta 8000. Para desativar, remova o atalho da pasta `shell:startup`. Para iniciar manualmente sem console:

```bat
powershell -NoProfile -ExecutionPolicy Bypass -File autostart.ps1
```

## Configuração

### `config/devices.json`

Lista manual de equipamentos. `defaults` serve para senha, porta, usuário e timeout padrão. Exemplo:

```json
{
  "defaults": { "port": 80, "scheme": "http", "username": "admin", "password": "123", "timeout": 3.0 },
  "devices": [
    { "id": "relogio-01", "host": "192.0.2.10", "label": "Recepção", "location": "Matriz", "tags": ["matriz"], "enabled": true, "notes": "Leitor da portaria", "archived": false },
    { "id": "relogio-02", "host": "192.0.2.11", "label": "Portaria", "enabled": true, "notes": "", "archived": false }
  ]
}
```

`notes` é uma observação livre exibida na aba **Equipamentos**. `archived: true` oculta o equipamento por padrão e o exclui da sondagem de status e da aplicação em lote; use **Mostrar arquivados** no painel para vê-lo e desarquivá-lo.

Também é possível cadastrar/editar/remover equipamentos pelo painel ou pelas rotas `/api/devices` (botões **Obs.** e **Arquivar** na tabela).

### `config/profiles.json`

Modelos de configuração. Os campos usam valores **legíveis** (IP em pontos, `HH:MM`, `MM/DD`), não os inteiros da API do equipamento:

```json
{
  "name": "padrao-matriz",
  "description": "Padrão da matriz",
  "fields": { "language": 19, "time_format": 0, "serverip": "192.0.2.10", "door_opentime": 5 },
  "company": { "companyname": "Minha Empresa", "companycpny": "" }
}
```

Edite no painel (aba **Modelos**), diretamente no arquivo ou use **Salvar como modelo** na aba Configuração para copiar o estado atual de um equipamento. Nesse caso, os campos secretos são removidos e a origem (equipamento/IP/serial) fica registrada no modelo.

## Funcionamento

1. **Identificação:** `GET /home.html` procura marcadores da interface e `POST /api` com `{"cmd":"getlang"}` confirma a assinatura e devolve o número de série.
2. **Leitura:** `reg`, `getdevinfo` e `getcompanyfile`. IPs, horários e datas são decodificados (`app/codec.py`).
3. **Configuração por categorias:** a aba Configuração reproduz as 13 categorias da tela *Device setup* do equipamento, na mesma ordem: `elevator control`, `Enroll Option`, `Shift`, `Time`, `Bell`, `System=>Device setup`, `System=>Advanced setup`, `lock setting`, `Comm set=>serial`, `Comm set=>server`, `Comm set=>Ethernet`, `Comm set=>WIFI` e `Comm set=>APP Notify`. Cada categoria tem seu botão **Enviar para o Dispositivo**. **Prévia de todas as abas** e **Enviar todas as abas para o Dispositivo** cobrem as 13 categorias e os dados da empresa de uma só vez.
4. **Aplicação personalizada:** os campos informados são mesclados sobre a configuração **atual** lida do equipamento e enviados em `setdevinfo` (com `password`, `cmd` e `nowtime`). Isso evita zerar parâmetros não informados.
5. **Modelo a partir do equipamento:** **Salvar como modelo** lê a configuração atual, remove campos secretos, inclui a empresa quando marcado e grava um modelo reutilizável. A prévia mostra quantidade de campos e alguns valores antes da confirmação.
6. **Biblioteca de firmware:** o botão **Salvar arquivo na biblioteca** grava o `.zip`/`.pkg` em `data/firmware/` com metadados em `data/firmware.json` (nome, tamanho, MD5, descrição e data). Depois é só escolher o arquivo salvo no painel e usar **Enviar arquivo salvo para o Dispositivo**, sem selecionar o arquivo novamente.
7. **Atualizar FW:** aceita `.zip` ou `.pkg` (para `.pkg`, o nome precisa conter `-update-`). O arquivo é enviado em chunks de 1 MiB para `/api/firmware/upload`, com MD5 progressivo e uma última requisição vazia com o MD5 final, exatamente como a página do equipamento. O painel valida o arquivo, mostra progresso e pede confirmação. O envio aceita um arquivo local ou um `firmware_id` da biblioteca.
8. **Aplicação padronizada:** um modelo é aplicado a um ou vários equipamentos; opcionalmente inclui os dados da empresa (`setcompanyfile`).
9. **Status, observação e arquivamento:** ao abrir o painel, e a cada 30 segundos, os equipamentos ativos são sondados; `Online` exige a assinatura AiFace, `Online (sem assinatura)` indica apenas que o IP respondeu. Use **Obs.** para anotar detalhes do relógio e **Arquivar** para ocultá-lo. Arquivados não são sondados nem entram em lote e podem ser vidos com **Mostrar arquivados**.
10. **Segurança:** toda escrita exige `confirm: true` na API; o painel mostra uma prévia e pede confirmação. Todas as aplicações são registradas em `data/history.jsonl`.

### Rotas principais

| Método | Rota | Descrição |
|---|---|---|
| GET | `/api/health` |healthcheck |
| GET | `/api/meta` | campos configuráveis, campos secretos, comandos de leitura |
| GET / POST | `/api/devices` | listar / cadastrar equipamentos |
| PUT | `/api/devices/{id}` | editar equipamento (inclui `notes` e `archived`; senha mascarada é preservada) |
| POST | `/api/devices/refresh` | sondar equipamentos ativos (arquivados são ignorados) |
| GET | `/api/devices/{id}` | identificação + configuração + empresa |
| GET | `/api/devices/{id}/config` | configuração atual decodificada |
| POST | `/api/devices/{id}/preview` | prévia de alterações (sem gravar) |
| POST | `/api/devices/{id}/apply` | aplicar campos personalizados (`confirm: true`) |
| POST | `/api/devices/{id}/company` | aplicar dados da empresa |
| POST | `/api/devices/{id}/save-profile` | salvar configuração atual como modelo (`confirm: true`) |
| POST | `/api/devices/{id}/command` | comando somente-leitura (ex.: `getrtlog`) |
| POST | `/api/devices/{id}/firmware` | validar/enviar firmware local (`file`) ou salvo (`firmware_id`), `confirm: true` |
| GET | `/api/devices/{id}/firmware/jobs/{job_id}` | progresso/resultado do envio de firmware |
| GET / POST | `/api/firmware` | listar / salvar arquivos na biblioteca (`confirm: true` no POST) |
| DELETE | `/api/firmware/{id}?confirm=true` | excluir arquivo salvo da biblioteca |
| GET | `/api/devices/{id}/diff?profile=nome` | diferenças entre equipamento e modelo |
| GET / POST / DELETE | `/api/profiles` | modelos de configuração |
| POST | `/api/bulk/apply` | aplicar modelo a vários equipamentos |
| GET | `/api/history` | histórico de alterações |

Exemplo de aplicação personalizada:

```bat
curl -X POST http://127.0.0.1:8000/api/devices/relogio-01/apply ^
  -H "Content-Type: application/json" ^
  -d "{\"fields\":{\"language\":19,\"serverip\":\"192.0.2.10\",\"door_opentime\":5},\"confirm\":true,\"operator\":\"joao\"}"
```

Envio de firmware (resposta traz o `job_id` para acompanhamento):

```bat
curl -X POST http://127.0.0.1:8000/api/devices/J%20Melo/firmware ^
  -F "file=@firmware-update-1.0.pkg" ^
  -F "confirm=true" ^
  -F "operator=joao"
```

Salvar na biblioteca e depois enviar o arquivo salvo:

```bat
curl -X POST http://127.0.0.1:8000/api/firmware ^
  -F "file=@firmware-update-1.0.pkg" ^
  -F "description=Versao 2.20" ^
  -F "confirm=true"

curl -X POST http://127.0.0.1:8000/api/devices/J%20Melo/firmware ^
  -F "firmware_id=ID-RETORNADO-ACIMA" ^
  -F "confirm=true" ^
  -F "operator=joao"
```

## Testes

```bat
.venv\Scripts\python.exe tests\smoke_test.py
.venv\Scripts\python.exe tests\desktop_check.py
```

O `desktop_check.py` valida a migração dos dados, a API local e os arquivos da interface sem abrir a janela. O `smoke_test.py` sobe um equipamento AiFace simulado e um servidor isolado em portas próprias, validando identificação, decodificação, prévia e envio de todas as abas, categorias, novos campos, empresa, modelo salvo do equipamento, lote, observação, arquivamento (fora da sondagem e do lote), desarquivamento, biblioteca de firmware, upload de firmware local e salvo (chunks, MD5 e progresso) e histórico. Não grava nos arquivos de configuração do projeto nem em equipamentos reais.

Para isolar configurações/dados de outra instância, use as variáveis `WPS_CONFIG_DIR` e `WPS_DATA_DIR`.

## Observações

- O equipamento envia a senha em texto claro no JSON da API e expõe senhas internas em `getdevinfo`. O painel mascara esses campos; o arquivo `config/devices.json` contém as credenciais em texto claro — proteja o acesso ao host.
- O serviço usa apenas a lista manual de IPs (sem varredura automática da rede), conforme definido.
- Antes de aplicar em lote, use **Prévia** para conferir as diferenças.
