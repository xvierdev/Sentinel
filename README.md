# Sentinel

Serviço para receber webhooks do GitHub e servir de ponte para o envio de
notificações a outro serviço, que poderá encaminhar os eventos pelo Telegram.

## Estado atual

O serviço recebe requisições `POST /`, valida a assinatura
`X-Hub-Signature-256` usando o segredo configurado, grava o payload recebido em
`payload.json` e devolve esse payload na resposta. O arquivo é sobrescrito a
cada evento.

> **Importante:** o encaminhamento do payload para outro serviço ainda não está
> implementado. Portanto, a integração com o serviço de Telegram não acontece
> nesta versão.

## Tecnologias

- Python 3.14
- FastAPI e Uvicorn
- aiofiles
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
TOKEN=seu-token-do-cloudflare-tunnel
```

O `TOKEN` é necessário para iniciar o serviço `cloudflared` definido no Compose.
Se não for usar o túnel, inicie apenas o serviço da aplicação:

```bash
docker compose up --build sentinel
```

Para iniciar também o Cloudflare Tunnel:

```bash
docker compose up --build
```

A configuração atual usa a rede Docker externa `sigma-network`; crie essa rede
antes de iniciar os serviços, caso ainda não exista:

```bash
docker network create sigma-network
```

A aplicação escuta na porta `8000` por padrão. No Docker Compose, a variável
`PORT` define a porta do serviço e a porta publicada no host; se não estiver
definida, será usado `8000`.

## Configurar o webhook no GitHub

Nas configurações do repositório, adicione um webhook com:

- **Payload URL:** endereço público do serviço seguido de `/`
- **Content type:** `application/json`
- **Secret:** o mesmo valor de `GITHUB_WEBHOOK_SECRET`
- **SSL verification:** habilitada quando usar HTTPS
- **Events:** selecione os eventos que deseja receber

O GitHub envia a assinatura no cabeçalho `X-Hub-Signature-256`. Requisições
sem esse cabeçalho recebem `401`; assinaturas inválidas recebem `403`.

## Autor

**Wesley Xavier** — [wesley.xvier@gmail.com](mailto:wesley.xvier@gmail.com)