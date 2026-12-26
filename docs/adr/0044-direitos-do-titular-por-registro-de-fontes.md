# ADR-0044: Atender os direitos do titular por um registro de fontes de dados, na mesma transação

| Campo | Valor |
|---|---|
| Status | Aceito (aprovado em 2026-12-26) |
| Data | 2026-12-26 |
| Decisores | Arquitetura, Product Owner, Encarregado (DPO), Jurídico |
| Requisitos relacionados | RF-CAD-016, RF-POR-011, RN-CAD-007, RN-LGPD-002 a 004, RN-LGPD-006, RN-LGPD-007, HU-CAD-008, HU-POR-004, ADR-0005, ADR-0010, ADR-0028 |

## Contexto

Os dados de uma pessoa estão espalhados por sete módulos. Atender um pedido de acesso exige reunir todos; atender um pedido de eliminação exige apagar em todos, sem apagar o que a escola precisa guardar. O desenho da Etapa 4 previa um evento, `DataSubjectErasureApproved`, para cada módulo anonimizar a sua parte.

## Decisão

1. **Cada módulo registra a sua fonte de dados pessoais** em `apps.core.personal_data`. A fonte sabe reunir os dados, dizer o que impede a eliminação, dizer o que precisa ser mantido e eliminar. O módulo `privacy` não conhece os demais.
2. **A eliminação é síncrona e atômica,** e não por evento. Ou todos os módulos eliminam, ou nenhum. O titular recebe a lista do que foi eliminado e do que foi mantido.
3. **A identificação só fica se houver motivo.** Nome, nascimento, CPF e documentos permanecem quando algum módulo declara registro a manter (histórico, matrícula efetivada, contrato assinado, pagamento). Sem motivo, também são eliminados.
4. **Arquivos são apagados do armazenamento,** e não só do banco.
5. **Nenhuma eliminação é automática.** O Encarregado analisa, justifica e confirma. Vínculo ativo, matrícula em andamento e parcela em aberto bloqueiam.
6. **O direito de receber é conferido três vezes:** na geração do relatório, na resposta e em cada download. Se a guarda mudar no meio do caminho, os dados não saem.
7. **No portal, pedem o próprio titular e o responsável legal do menor.** Responsável com acesso restrito não pede, e o vínculo restrito não aparece no relatório: ele gera um aviso só para quem atende.
8. **O relatório sai em PDF e em JSON,** fica disponível por tempo limitado e depois é apagado.
9. **Consentimento é por finalidade e versão.** Texto novo cria versão nova. Revogar vale para a finalidade inteira, e o registro é preservado.
10. **Perfil padrão Encarregado de dados,** com MFA obrigatório. Só atende quem tem o perfil em todas as unidades.

## Alternativas consideradas

| Alternativa | Prós | Contras |
|---|---|---|
| **Registro de fontes, síncrono (escolhida)** | Atômico; o mesmo registro serve ao relatório e à eliminação; resposta imediata ao Encarregado | Um módulo lento atrasa a operação inteira |
| Evento `DataSubjectErasureApproved` | Módulos independentes no tempo | Falha em um módulo deixa a eliminação pela metade; não há como informar o resultado na hora; não resolve o relatório |
| `privacy` lê as tabelas de todos os módulos | Menos código no começo | Quebra as fronteiras; um campo novo fica de fora sem ninguém notar |

## Consequências

- Módulo novo com dado pessoal precisa registrar a sua fonte. A fronteira entre os módulos é conferida por contrato no `import-linter`; a presença da fonte ainda depende da revisão.
- O evento `DataSubjectErasureApproved` não foi criado.
- Continuam fora da eliminação: a trilha de auditoria (imutável, ADR-0010), a identidade global da conta (ADR-0004), que perde só o acesso à escola, e as mensagens enviadas a responsáveis que citam o aluno.
- Com versionamento no S3, a cópia antiga do objeto some só quando a regra de ciclo de vida expira (90 dias).
- **A VALIDAR (Jurídico e DPO, AV-01):** prazo de 15 dias para responder; quem pode pedir pelo menor e a partir de que idade ele pede sozinho; se qualquer responsável legal pode revogar o que outro autorizou; se o Encarregado vê o cadastro de pessoas; se o Administrador continua lendo dados de saúde com justificativa e atendendo pedidos.
- **A VALIDAR (Jurídico, AV-09):** prazos de guarda, o que cada módulo declara manter e os 15 dias de disponibilidade do relatório.
