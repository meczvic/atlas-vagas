# Como contribuir

Toda ajuda vale: um site novo, um golpe que passou batido, um texto confuso.

**Nunca coloque dados reais** em issue, teste ou exemplo: nada de currículo, telefone, e-mail ou print com nome. Use a "Ana Exemplo" e endereços `@exemplo.com`.

## Somar um site

1. Copie `sites/_modelo.md` para `sites/nome-do-site.md`.
2. Preencha o cabeçalho. Leia os termos do site e escolha `envio`:
   - `agente`: os termos não proíbem automação e você deu o link deles;
   - `pessoa`: você não achou os termos ou ficou em dúvida;
   - `manual`: os termos proíbem automatizar a candidatura;
   - `fora`: os termos proíbem qualquer automação ou o site bloqueia contas.
3. Descreva como buscar, ler, se candidatar e confirmar. Escreva o que se vê na tela, não seletores de código: a página muda, o texto muda menos.
4. Teste com uma vaga de verdade, sem precisar enviar.

Para testar antes de mandar, coloque o arquivo em `~/meu-atlas/sites`. Módulo pessoal só acrescenta: ele não afrouxa a regra de um site que já existe.

## Mexer no código

```
python -m venv .venv
.venv/Scripts/activate        # no Linux e no Mac: source .venv/bin/activate
pip install -e ".[dev]"
```

Antes de abrir o pull request:

```
ruff format .
ruff check .
mypy
pytest
python scripts/checar_privacidade.py
```

O último comando procura dado pessoal. Crie um arquivo `.privado.txt` na raiz com o seu nome, rua e telefone, um por linha, para ele procurar isso também. O Git ignora esse arquivo.

## O que não aceitamos

- Um jeito de desligar a aprovação.
- Entregar número de documento ao agente ou preenchê-lo sem a pessoa.
- Resolver CAPTCHA, trocar de IP ou disfarçar a automação.
- Criar conta, pagar ou aceitar termos pela pessoa.
- Dependência externa ou acesso à internet em `atlas_vagas/`.

A [arquitetura](docs/arquitetura.md) explica o porquê dessas regras.
