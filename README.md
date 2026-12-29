# Atlas Vagas

Um agente que procura vagas para você, diz quanto cada uma combina com o seu perfil, avisa quando parece golpe e prepara a candidatura. **Nada é enviado sem você aprovar.**

Ele roda na sua máquina, dentro do [Claude Code](https://code.claude.com/docs/pt/overview). Seu currículo e seu histórico ficam em uma pasta sua, não em um servidor nosso.

**Prefere usar sem instalar?** Estou preparando uma versão do Atlas na web, com IA incluída e painel de candidaturas. Entre na lista de espera: https://atlas-lista-espera.vercel.app/?origem=github

![Painel com o funil de candidaturas e as vagas que esperam decisão, com dados fictícios](docs/painel.png)

## O que ele faz

- **Nota de 0 a 10** para cada vaga, com os pesos e o corte que você escolhe. Ele mostra de onde veio cada ponto.
- **Alerta de golpe:** pedido de taxa, CPF logo de cara, e-mail genérico, empresa sem site, link encurtado.
- **Currículo certo:** escolhe entre as suas versões (suporte, dev, geral) pelo texto da vaga.
- **Banco de respostas:** usa o que você escreveu e adapta para cada empresa. Não inventa experiência.
- **Cadastro protegido:** endereço, nascimento e filiação preenchidos sozinhos. CPF e RG você guarda uma vez e só cola.
- **Planilha** que abre no Excel, com uma linha por vaga.
- **Follow-up:** depois de uma semana sem resposta, lembra você e sugere uma mensagem curta.
- **Relatório da semana:** quantas foram enviadas, quantas tiveram resposta e que tipo de vaga dá mais retorno.

## Instalar

Você precisa de:

1. [Claude Code](https://code.claude.com/docs/pt/quickstart), com uma conta que dê acesso a ele. O Atlas Vagas é gratuito; o plano do Claude é com a Anthropic.
2. [Python 3.11 ou mais novo](https://www.python.org/downloads/). No Windows, marque **Add python.exe to PATH** ao instalar. Não há mais nada para instalar.
3. Um navegador que o Claude possa usar, como o [Claude in Chrome](https://code.claude.com/docs/pt/chrome). Sem ele, o agente ainda avalia as vagas que você colar.

No Claude Code, digite uma linha de cada vez:

```
/plugin marketplace add meczvic/atlas-vagas
/plugin install atlas-vagas@atlas-vagas
```

Depois comece por aqui, com o seu currículo em mãos:

```
/atlas-vagas:configurar
```

## Usar

Converse normalmente. Alguns pedidos para começar:

- "Procure vagas de suporte da última semana."
- "Essa vaga vale a pena?" e cole o anúncio.
- "Quais candidaturas precisam de follow-up?"
- "Como foi minha semana?"

Uma rodada segue sempre esta ordem:

1. O agente busca, lê o anúncio inteiro e dá a nota.
2. Ele mostra a fila, da maior nota para a menor, com o que falta e os alertas.
3. **Você diz quais números aprova.**
4. Ele preenche uma por vez e só anota como enviada depois que o site confirma.

Senha, CAPTCHA, CPF, RG, testes e vídeos são sempre com você.

## Quem envia em cada site

| Site | Quem envia |
|---|---|
| Gupy, Vagas.com, ProgramaThor | o agente, depois da sua aprovação |
| Catho, Infojobs, InHire, Sólides e páginas de empresas | o agente preenche e você clica em enviar |
| Indeed | você; o agente só prepara os textos |
| LinkedIn | fora; o agente só avalia o anúncio que você colar |

Falta um site? [Some o seu](CONTRIBUTING.md#somar-um-site): é um arquivo de texto.

> [!WARNING]
> **Você usa por sua conta.** O [Indeed](https://br.indeed.com/legal?hl=pt_BR) e o [LinkedIn](https://www.linkedin.com/help/linkedin/answer/a1341387) proíbem automação nos termos de uso, e por isso o agente não mexe neles. Os outros sites podem mudar as regras ou limitar a sua conta. Leia os termos de cada site. Este projeto não tem ligação com nenhum deles nem com a Anthropic.

## Seus dados

- Tudo fica em `~/meu-atlas`, na sua máquina: perfil, currículos, respostas e planilha. Para apagar, apague a pasta.
- O programa que calcula a nota não acessa a internet. Um teste do projeto garante isso.
- **O que o Claude lê passa pela Anthropic**, como em qualquer conversa com ele. Isso inclui o seu currículo e o perfil. Veja [como ela trata os dados](https://code.claude.com/docs/pt/data-usage).
- O que você envia em uma candidatura fica com o site e com a empresa.
- Senha e dados bancários não entram em arquivo nenhum. CPF e RG só no cofre, e o agente não recebe os números.

### Cadastro protegido (Windows)

Guarde seus dados uma vez, no seu terminal. O que você digita não aparece na tela:

```
python atlas.py cadastro
```

Eles ficam em `cadastro.cofre`, cifrados pela sua conta do Windows. O arquivo copiado para outro computador não abre. **O cofre não protege contra um programa que rode na sua própria conta.**

Nome, contato, nascimento, endereço e filiação o agente preenche sozinho, só em vaga aprovada, em página https e em site conhecido ou que você marcou como confiável. Para isso, ele lê esses valores, como lê o seu currículo.

CPF e RG você copia e cola. O comando confere o site, pergunta antes e limpa a cópia em 45 segundos:

```
python atlas.py copiar cpf --pagina "https://empresa.gupy.io/..."
```

No Linux e no Mac o cofre ainda não existe: use o preenchimento do seu gerenciador de senhas.

## Testar sem o Claude

A pasta `exemplos` tem uma pessoa e três vagas fictícias:

```
git clone https://github.com/meczvic/atlas-vagas
cd atlas-vagas
python atlas.py iniciar --pasta ../teste-atlas
```

Copie `exemplos/perfil.toml` para a pasta `teste-atlas` e rode:

```
python atlas.py avaliar exemplos/vagas.json --pasta ../teste-atlas
```

A primeira vaga tira 9,7. A terceira sai marcada como suspeita, com cinco motivos.

## Limites

- A nota compara palavras do anúncio com o seu perfil. Ela ajuda a priorizar, mas não prevê se você vai ser chamado.
- O alerta de golpe pode errar para os dois lados. Vaga sem alerta também merece uma pesquisa sobre a empresa.
- Os sites mudam. Se um passo parar de funcionar, [avise aqui](https://github.com/meczvic/atlas-vagas/issues/new/choose).

## De onde veio

O Atlas Vagas nasceu da busca de emprego do [Victor](https://github.com/meczvic), que montou um agente para organizar as próprias candidaturas e depois abriu o código.

Quer ajudar? Leia o [guia de contribuição](CONTRIBUTING.md). Licença [MIT](LICENSE).
