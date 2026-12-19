# Política de segurança

## Como relatar uma vulnerabilidade

Não abra issue pública. Envie o relato ao canal privado de segurança da equipe ALVORVIA, com passos de reprodução e impacto. O canal oficial ainda será definido antes do piloto (pendência da Etapa 8).

Prazo de resposta: confirmação em até 2 dias úteis; correção de falhas críticas priorizada sobre qualquer outra entrega.

## Escopo e princípios

- Isolamento entre tenants por schema, verificado por teste em todo módulo (RNF-SEG-04).
- Dados pessoais classificados por campo. Dados de alto risco são cifrados na aplicação (ADR-0013) e mascarados em logs e trilhas.
- Auditoria append-only (ADR-0010).
- CI com varredura de segredos, SCA e SAST (RNF-SEG-05 e RNF-SEG-07).
- Segredos apenas em variáveis de ambiente e no gerenciador de segredos; nunca em código ou em `.env` versionado.
