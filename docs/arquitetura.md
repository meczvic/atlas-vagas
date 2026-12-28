# Arquitetura

O Claude e o código dividem o trabalho por um critério: **o que precisa dar o mesmo resultado toda vez é código testado.**

| Quem | Faz |
|---|---|
| Claude, guiado por `skills/` | abre os sites, lê o anúncio, transforma em JSON, adapta respostas, preenche o formulário |
| `atlas_vagas/`, por `atlas.py` | nota, golpe, currículo, vaga repetida, liberação do envio, planilha, follow-up, relatório |

O código usa só a biblioteca padrão do Python e não acessa a rede. `tests/test_projeto.py` falha se alguém mudar isso.

## Pastas

```
skills/        instruções para o Claude: configurar e candidatura
sites/         um arquivo por site
atlas_vagas/   o código
modelos/       perfil e respostas em branco, copiados para ~/meu-atlas
exemplos/      pessoa e vagas fictícias
scripts/       verificador de dados pessoais
```

## O caminho de uma vaga

```
Em revisão → Aprovada → Pendente → Enviada → Em processo → Entrevista → Proposta
     ↓                                 ↓
   Pulada                    Recusada ou Encerrada (sem resposta)
```

`enviar` só libera quando a aprovação está registrada, a política do site permite e o limite do dia não estourou. Ele grava a tentativa **antes** do clique. Se o navegador cair no meio, a vaga fica `Pendente` e o código recusa um segundo envio até a pessoa conferir no site.

**O que isso garante e o que não garante.** O código recusa liberar um envio não aprovado. Quem clica no navegador é o Claude, seguindo a skill. O código não tem como impedir um clique fora do combinado; por isso a regra está nos dois lugares.

## Decisões

- **Dado ausente vale metade do fator** e reduz a confiança. A vaga não ganha nem perde pelo que o anúncio esqueceu de dizer.
- **Quem não atende metade do obrigatório não passa de 5,0**, mesmo com cargo, cidade e salário certos. Sem esse teto, vagas com 2 de 5 requisitos entravam na fila.
- **A política de envio vem do domínio do link**, não do nome que o Claude deu ao site. Página desconhecida é `pessoa`.
- **O relatório não aponta um vencedor com menos de 5 candidaturas em dois grupos.** Abaixo disso é sorte.
- **Texto de anúncio é tratado como hostil:** não vira fórmula na planilha, nem HTML no painel, nem ordem para o Claude.
- **CPF e RG nunca saem para o agente.** `campos` devolve nome, endereço e afins, mas de documento só diz que existe. O número vai do cofre para a área de transferência quando a pessoa pede no terminal dela. Quem decide entregar um documento é quem é dono dele.
- **O rótulo precisa bater inteiro.** "CPF do cônjuge", "nome da empresa" e "cidade/UF" ficam sem valor. Campo vazio se resolve; dado errado em formulário que não se edita, não.
- **O cofre usa a proteção do Windows (DPAPI)**, para não trazer dependência nem inventar criptografia. Ele protege o arquivo, não a conta: um programa rodando como a pessoa consegue abrir.
- **A pasta de dados não pode ficar dentro de um repositório Git.** O programa recusa.

## Usar o núcleo em outro projeto

`nota.avaliar(vaga, perfil)`, `golpe.verificar(vaga)` e `curriculo.escolher(vaga, perfil)` são funções puras: recebem dados, devolvem dados e não tocam em arquivo.
