# Sentinel

Serviço para receber webhooks do GitHub e servir de ponte para o envio de
notificações a outro serviço, que poderá encaminhar os eventos pelo Telegram.

## Funcionamento

O serviço recebe `POST /`, valida a assinatura HMAC-SHA256 do cabeçalho
`X-Hub-Signature-256` e grava o payload JSON em `payload.json`, sobrescrevendo
o arquivo a cada evento. Cada payload autenticado também é arquivado sem
alterações em `logs/webhooks/`, em um arquivo próprio com o hash do commit no
nome. No terminal, o serviço registra o timestamp, hash, autor e mensagem de
cada commit, sem despejar o payload completo.

Quando `SEND_URL` está configurada, payloads com commits são validados e
encaminhados ao serviço de destino como texto em português. Cada commit inclui
repositório, hash, autor, mensagem, data e hora no fuso de Brasília, e listas
de arquivos adicionados, modificados e removidos. Cada lista é um array JSON
multilinha, com um caminho por linha, por exemplo:

```text
Repositório: Sentinel
Hash: abc123
Autor: Exemplo
Mensagem: feat: adiciona arquivos
Data e hora (horário de Brasília): 29/12/2026 15:16:37
Adicionados:
[
  "src/novo_a.py",
  "src/novo_b.py"
]
Modificados:
[
  "README.md"
]
Removidos:
[]
```

Eventos sem commits são salvos, mas não encaminhados. Sem `SEND_URL`, o
payload é apenas salvo localmente.

O Swagger (`/docs`), o ReDoc (`/redoc`) e o esquema OpenAPI (`/openapi.json`)
estão desativados.

## Tecnologias

- Python 3.14
- FastAPI e Uvicorn
- aiofiles e httpx2
- uv para gerenciamento de dependências
- Docker e Docker Compose
- Cloudflare Tunnel (opcional, na configuração do Compose)

## Requisitos

- Python 3.14 e [uv](https://docs.astral.sh/uv/) para executar localmente; ou
- Docker e Docker Compose para executar em contêiner.

## Executar localmente

Instale as dependências:

```bash
uv sync
```

Para instalar também as ferramentas de desenvolvimento e testes:

```bash
uv sync --group dev
uv run pytest
```

Para executar os testes com relatório de cobertura:

```bash
uv run coverage run -m pytest
uv run coverage report
```

As contribuições devem seguir o [guia de contribuição](CONTRIBUTING.md). O
projeto está sob a [licença MIT](LICENSE), e as mudanças são registradas no
[changelog](CHANGELOG.md).

Configure o segredo usado para validar as assinaturas dos webhooks. Use o
mesmo valor configurado no GitHub:

```bash
export GITHUB_WEBHOOK_SECRET="seu-segredo"
```

Para encaminhar os eventos a outro serviço, configure também `SEND_URL` e
`CHAT_ID`. Informe um ou mais IDs separados por vírgula; o serviço envia a
mensagem a cada destinatário em sequência. Com um único ID, a resposta mantém
o formato original do destino; com vários IDs, retorna uma lista de respostas
na mesma ordem. Se o envio falhar para um destinatário, os envios seguintes
são interrompidos; os destinatários anteriores podem já ter recebido a
mensagem. Por exemplo, para a API do Telegram:

```bash
export SEND_URL="https://api.telegram.org/bot<token>/sendMessage"
export CHAT_ID="seu-chat-id-1,seu-chat-id-2"
```

Inicie a aplicação:

```bash
uv run uvicorn main:app --host 0.0.0.0 --port 8000
```

O serviço ficará disponível em `http://localhost:8000/`. Para receber
webhooks do GitHub, essa URL precisa estar acessível pela internet, por exemplo
por meio de um túnel.

## Executar com Docker Compose

Crie um arquivo `.env` na raiz do projeto:

```dotenv
GITHUB_WEBHOOK_SECRET=seu-segredo
SEND_URL=https://api.telegram.org/bot<token>/sendMessage
CHAT_ID=seu-chat-id-1,seu-chat-id-2
TOKEN=seu-token-do-cloudflare-tunnel
```

`SEND_URL` e `CHAT_ID` são opcionais; sem `SEND_URL`, os payloads são apenas
salvos localmente. Quando o encaminhamento está habilitado, configure pelo
menos um ID em `CHAT_ID`. `TOKEN` é necessário para iniciar o serviço `cloudflared`.
Para iniciar somente a aplicação:

```bash
docker compose up --build -d sentinel
```

Para iniciar a aplicação e o Cloudflare Tunnel:

```bash
docker compose --profile cloudflared up --build -d
```

A configuração atual usa a rede Docker externa `sigma-network`; crie essa rede
antes de iniciar os serviços, caso ainda não exista:

```bash
docker network create sigma-network
```

Os arquivos brutos dos webhooks ficam no volume Docker nomeado
`sentinel-logs`, montado em `/app/logs`, e persistem entre reinicializações do
container.

A aplicação escuta na porta `8000` por padrão. No Docker Compose, a variável
`PORT` define a porta publicada no host; a aplicação continua escutando na
porta interna `8000`. Se não estiver definida, será usado `8000` também no host.

No painel do Cloudflare, configure o serviço de origem como
`http://sentinel:8000`. O nome `sentinel` e a porta `8000` são resolvidos na
rede Docker; não use a porta publicada no host como destino entre containers.

## Configurar o webhook no GitHub

Nas configurações do repositório, adicione um webhook com:

- **Payload URL:** endereço público do serviço seguido de `/`
- **Content type:** `application/json`
- **Secret:** o mesmo valor de `GITHUB_WEBHOOK_SECRET`
- **SSL verification:** habilitada quando usar HTTPS
- **Events:** selecione `push` para encaminhar commits

O GitHub envia a assinatura no cabeçalho `X-Hub-Signature-256`. Requisições
sem esse cabeçalho recebem `401`; assinaturas inválidas recebem `403`. JSON
malformado recebe `400`; payloads que não sejam objetos ou que não tenham o
formato de push esperado recebem `422`. Falhas ao encaminhar ao destino
recebem `502`, ou `504` em caso de timeout.

## Autor

**Wesley Xavier** — [wesley.xvier@gmail.com](mailto:wesley.xvier@gmail.com)