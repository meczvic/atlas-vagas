+++
id = "gupy"
nome = "Gupy"
dominios = ["gupy.io"]
envio = "agente"
login = true
busca = "https://portal.gupy.io/job-search/term={termo}"
espaco = "%20"
conferido_em = 2026-12-28
+++

# Gupy

Usada por milhares de empresas. O portal junta as vagas de todas elas, e cada empresa tem um endereço próprio, como `empresa.gupy.io`.

## Buscar
- A busca abre sem login. Para remotas, acrescente `&workplaceTypes[]=remote` ao link.
- Cada cartão mostra empresa, cidade, modalidade e data de publicação.
- A lista mistura anúncios antigos, às vezes de anos atrás. Olhe a data de publicação e o prazo de inscrição.
- Vaga "Banco de Talentos" não é vaga aberta. Só siga se a pessoa quiser.

## Ler
- O anúncio separa responsabilidades, requisitos e informações adicionais. Leia as três partes: benefícios e modelo de contrato costumam estar na última.
- O selo "Remoto" do topo às vezes contradiz o texto. Vale o que o texto explica; na dúvida, deixe em branco.
- As etapas no fim da página mostram se há testes.
- Guarde o link da empresa (`empresa.gupy.io/jobs/...` ou `/job/...`), não o da busca.

## Candidatar
1. A pessoa entra na conta dela. O agente não digita senha nem código.
2. Confira se o currículo cadastrado é o que o Atlas escolheu. A Gupy reaproveita o perfil da pessoa, e mudar algo ali vale para todas as candidaturas: não edite sem ela pedir.
3. As telas vêm nesta ordem: **Dados adicionais** (indicação e se já trabalha lá), **Perguntas criadas pela empresa**, **Apresente-se** (opcional) e **Finalizar candidatura**.
4. Leia **todas** as perguntas da empresa antes de preencher. **As respostas não podem ser editadas depois.** Asterisco (`*`) marca as obrigatórias.
5. Pretensão, nível de ferramenta e motivo de saída saem do perfil e do banco (`responder`). Se uma obrigatória depender da pessoa, não salve: `marcar N pendente --motivo "falta X, prazo Y"` e siga para a próxima.
6. Algumas empresas pedem CPF, RG e nome da mãe já aqui. Use `campos`: o nome da mãe vem do cofre, e CPF e RG a pessoa cola. Preencha o resto e deixe a aba aberta para ela.
7. Opcional sem resposta fica em branco. A Gupy avisa "Perguntas opcionais não respondidas" e deixa enviar assim mesmo.
8. "Apresente-se" aceita até 1.500 caracteres e 3 habilidades do perfil. Vale preencher com fatos ligados à vaga, sem aumentar cargo nem função.
9. Perguntas de diversidade são opcionais e são da pessoa.
10. Testes e vídeos são da pessoa: marque a vaga como pendente e diga o prazo.

A tela de perguntas pode vir vazia. Recarregue uma vez; se continuar vazia, siga em frente.

## Confirmação
A tela mostra **"Candidatura finalizada!"** e a vaga aparece em "Minhas candidaturas". Sem isso, não marque como enviada.

## Termos
Nos termos para pessoas candidatas lidos em 28/12/2026 não encontramos regra específica sobre automação. Eles proíbem se candidatar **em nome de terceiros** e permitem suspender contas por uso impróprio. Por isso o agente só envia candidaturas da própria pessoa, uma a uma e aprovadas por ela.
