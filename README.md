# Sentinel

Serviço para receber webhooks do GitHub e servir de ponte para o envio de
notificações a outro serviço, que poderá encaminhar os eventos pelo Telegram.

## Funcionamento

O serviço recebe `POST /`, valida a assinatura HMAC-SHA256 do cabeçalho
`X-Hub-Signature-256` e grava o payload JSON em `payload.json`, sobrescrevendo
o arquivo a cada evento.

Quando `SEND_URL` está configurada, payloads com commits são validados e
encaminhados ao serviço de destino. O encaminhamento inclui o repositório e uma
lista com a mensagem, data, autor e arquivos adicionados, removidos e alterados
de cada commit do push. Eventos sem commits são salvos, mas não encaminhados.
Na mensagem encaminhada, o nome do repositório aparece primeiro como
`repository name: <name>`, seguido pelo JSON dos commits. Sem `SEND_URL`, o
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

Configure o segredo usado para validar as assinaturas dos webhooks. Use o
mesmo valor configurado no GitHub:

```bash
export GITHUB_WEBHOOK_SECRET="seu-segredo"
```

Para encaminhar os eventos a outro serviço, configure também `SEND_URL` e
`CHAT_ID`. Por exemplo, para a API do Telegram:

```bash
export SEND_URL="https://api.telegram.org/bot<token>/sendMessage"
export CHAT_ID="seu-chat-id"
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
CHAT_ID=seu-chat-id
TOKEN=seu-token-do-cloudflare-tunnel
```

`SEND_URL` e `CHAT_ID` são opcionais; sem `SEND_URL`, os payloads são apenas
salvos localmente. `TOKEN` é necessário para iniciar o serviço `cloudflared`.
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