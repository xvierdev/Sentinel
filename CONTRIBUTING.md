# Como contribuir

Agradecemos seu interesse em contribuir com o Sentinel. Relate problemas e
proponha mudanças por meio de issues e pull requests no GitHub.

## Preparação do ambiente

O projeto requer Python 3.14 e [uv](https://docs.astral.sh/uv/). Clone o
repositório e instale as dependências, incluindo as ferramentas de
desenvolvimento:

```bash
uv sync --group dev
```

## Desenvolvendo

- Prefira mudanças pequenas, focadas e compatíveis com o comportamento descrito
  no README.
- Inclua ou atualize testes para mudanças de comportamento.
- Não inclua segredos, tokens ou dados pessoais em commits, testes ou exemplos.
- Atualize o README ou o changelog quando a mudança afetar o uso ou o
  comportamento do serviço.

Os testes unitários ficam em `test/unit/`; os testes de integração da API e do
encaminhamento ficam em `test/integration/`.

## Verificações

Antes de abrir um pull request, execute:

```bash
uv run pytest
uv run coverage run -m pytest
uv run coverage report
uv run ruff check src test
uv run ruff format --check src test
uv run mypy src
```

## Pull requests

Descreva o problema resolvido, a abordagem escolhida e quaisquer alterações
visíveis para quem usa o serviço. Informe os comandos de validação executados e
se algum deles não pôde ser concluído. Mantenha o pull request focado em uma
mudança coesa.
