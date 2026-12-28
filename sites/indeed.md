+++
id = "indeed"
nome = "Indeed"
dominios = ["indeed.com", "indeed.com.br"]
envio = "manual"
motivo = "os termos proíbem usar automação, script ou bot para automatizar a candidatura"
login = true
busca = "https://br.indeed.com/jobs?q={termo}"
conferido_em = 2026-12-28
+++

# Indeed

O agente **não navega nem preenche nada no Indeed**. A pessoa usa o site e o Atlas cuida do resto.

## Buscar
- Se o Claude da pessoa tem o conector oficial do Indeed ligado, use-o para buscar e ler vagas.
- Sem o conector, dê o link de busca e peça que ela cole aqui os anúncios que interessarem.

## Candidatar
1. Avalie e registre a vaga como qualquer outra.
2. Depois da aprovação, entregue na conversa, pronto para copiar: currículo indicado, carta curta e respostas.
3. A pessoa preenche e envia. Quando ela confirmar, rode `marcar ID enviada --por-mim`.

Se o botão levar ao site da empresa, avalie o novo endereço: vale a regra daquele site.

## Termos
Os [termos do Indeed](https://br.indeed.com/legal?hl=pt_BR), lidos em 28/12/2026, proíbem automatizar o processo de candidatura fora das ferramentas oficiais deles.
