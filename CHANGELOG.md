# Changelog

Todas as mudanças relevantes deste projeto são documentadas neste arquivo.

O formato segue [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/)
e o versionamento segue [Semantic Versioning](https://semver.org/lang/pt-BR/).

## [Não lançado]

### Adicionado

- Envio sequencial de notificações para vários IDs configurados em `CHAT_ID`.
- Testes automatizados para formatação de commits, recebimento de webhooks e
  encaminhamento simulado.
- Medição de cobertura de testes com coverage.py.
- Arquivamento individual dos payloads brutos recebidos e logs resumidos por
  commit no terminal.
- Instruções de contribuição e licença MIT.
- Dependências de desenvolvimento para pytest, Ruff e mypy.

### Alterado

- Formatação das notificações de push para incluir hash, autor, data/hora de
  Brasília e listas de arquivos em português como arrays JSON multilinha.
- Organização do código em módulos para payloads e validação de assinatura.
