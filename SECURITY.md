# Segurança

O Atlas Vagas lida com currículo, endereço e documento. Se você achou um jeito de vazar esses dados, enviar candidatura sem aprovação ou burlar a checagem de site, avise **em particular**.

## Como avisar

Na página do projeto, abra **Security** e depois **Report a vulnerability**. Não abra uma issue pública. Conte o que acontece, como repetir e a versão (`python atlas.py --version`). **Use só dados inventados.**

## O que o projeto garante

- Nada é liberado para envio sem aprovação registrada daquela vaga.
- O código em `atlas_vagas/` não acessa a rede.
- CPF e RG nunca são entregues ao agente. Só `copiar` abre esses campos, com a pessoa no terminal.
- Dado de cadastro só sai para vaga aprovada, em https e em site conhecido ou marcado pela pessoa.

## O que ele não garante

- **Programa rodando na sua conta do Windows consegue abrir o cofre.** Ele protege o arquivo copiado, não uma máquina invadida.
- O agente segue instruções escritas; o código não impede fisicamente um clique no navegador.
- O alerta de golpe ajuda, mas não acha tudo.
- O que o Claude lê passa pela Anthropic, e o que você envia fica com a empresa da vaga.

Só a versão mais nova recebe correção.
