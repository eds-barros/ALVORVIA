# Regras de Negócio

## 1. Princípios

- **Parametrização antes de codificação**: valores que variam entre instituições, sistemas de ensino ou contratos são **parâmetros** (com valor padrão sugerido), nunca constantes no código.
- **Referências legais**: quando uma regra cita lei, a citação serve como ponto de partida e está marcada **A VALIDAR** até revisão por especialista. Nenhuma regra legal é considerada definitiva sem essa validação.
- Cada regra é implementada exclusivamente na camada `services/` do módulo dono e deve ter ao menos um teste automatizado associado (ver [rastreabilidade](rastreabilidade.md)).

## 2. Plataforma (PLT)

| ID | Regra | Seg |
|---|---|---|
| RN-PLT-001 | **Aluno ativo** para fins de plano é o aluno com ao menos uma matrícula em situação “ativa” no período letivo vigente. | C |
| RN-PLT-002 | Ao atingir 90% do limite de alunos ativos, o Administrador é notificado; ao atingir 100%, novas matrículas ficam bloqueadas (rematrículas são permitidas) até upgrade do plano. Percentuais parametrizáveis pela plataforma. | C |
| RN-PLT-003 | Módulo desabilitado mantém os dados preservados e inacessíveis; reabilitar restaura o acesso. | C |
| RN-PLT-004 | Tenant suspenso: acesso somente leitura para Administrador por prazo parametrizado; demais usuários bloqueados. Tenant cancelado: dados retidos conforme contrato e depois exportados/eliminados (RN-LGPD-005). | C |
| RN-PLT-005 | O identificador do schema é imutável após o provisionamento. | C |

## 3. Identidade e Acesso (IAM)

| ID | Regra | Seg |
|---|---|---|
| RN-IAM-001 | Senha com no mínimo 10 caracteres, verificada contra lista de senhas vazadas/comuns; sem expiração periódica forçada (alinhado ao NIST SP 800-63B). | C |
| RN-IAM-002 | 5 tentativas falhas em 15 minutos bloqueiam o login por 15 minutos (parametrizável), com notificação ao titular. | C |
| RN-IAM-003 | MFA obrigatório para perfis Administrador, Secretaria, Financeiro, Orientação e todos os perfis da plataforma. | C |
| RN-IAM-004 | Access token com validade de 15 min; refresh token de 7 dias, rotativo, revogado em troca de senha ou logout global. | C |
| RN-IAM-005 | Usuário sem perfil ativo em nenhum tenant não acessa nenhuma área além do próprio cadastro de identidade. | C |
| RN-IAM-006 | Um usuário não pode alterar os próprios perfis nem conceder permissões que não possui. Exceção: o Administrador atribui e retira o perfil padrão Orientação, sem ganhar a edição de dados de saúde (ADR-0007). | C |
| RN-IAM-007 | Desativar o vínculo de um usuário com o tenant revoga imediatamente as sessões naquele tenant. | C |

## 4. Núcleo (NUC)

| ID | Regra | Seg |
|---|---|---|
| RN-NUC-001 | Apenas um período letivo “em andamento” por unidade e nível de ensino ao mesmo tempo; períodos de uma mesma unidade e nível não podem se sobrepor. | C |
| RN-NUC-002 | Dias letivos = dias do intervalo do período marcados como letivos no calendário, excluídos feriados, recessos e dias não letivos. | C |
| RN-NUC-003 | Mínimos de carga horária anual e dias letivos são **parâmetros por nível/unidade**. Padrão sugerido para Ensino Fundamental e Médio: 800 horas em 200 dias letivos (LDB, art. 24, I), com o Ensino Médio sujeito a ampliação de carga — **A VALIDAR (AV-02)**. O sistema alerta quando o calendário não atinge o mínimo. | E |
| RN-NUC-004 | Período encerrado não aceita lançamentos acadêmicos, salvo reabertura pela Direção com justificativa auditada. | C |

## 5. Auditoria (AUD)

| ID | Regra | Seg |
|---|---|---|
| RN-AUD-001 | São auditáveis: toda escrita em dados pessoais, acadêmicos, financeiros, de permissões e parâmetros; toda leitura de dados sensíveis; todo evento de autenticação. | C |
| RN-AUD-002 | Retenção padrão de trilhas: 5 anos (parametrizável por tenant) — **A VALIDAR (AV-01)**. | C |
| RN-AUD-003 | Registro de auditoria contém: tenant, usuário, perfil ativo, IP, user-agent, data/hora UTC, ação, entidade, identificador, diferença de campos (com dados sensíveis mascarados) e identificador de correlação. | C |
| RN-AUD-004 | Trilhas não podem ser alteradas ou excluídas por nenhum perfil do tenant. | C |

## 6. Cadastros (CAD)

| ID | Regra | Seg |
|---|---|---|
| RN-CAD-001 | CPF é único por tenant e validado por dígito verificador. Sem CPF (ex.: criança recém-nascida, estrangeiro), exige-se alerta de possível duplicidade por nome + data de nascimento + nome da mãe/responsável. | C |
| RN-CAD-002 | **Menor de idade**: idade inferior a 18 anos na data de referência (Código Civil, art. 5º) — **A VALIDAR** tratamento de emancipados. | C |
| RN-CAD-003 | Todo aluno menor deve ter ao menos um responsável legal com vínculo ativo; o cadastro não é concluído sem ele. Ao atingir a maioridade, o sistema notifica a Secretaria para revisão dos vínculos e o aluno passa a poder ser seu próprio responsável. | C |
| RN-CAD-004 | Toda matrícula tem exatamente um **responsável financeiro** (pessoa física ou jurídica, ou o próprio aluno maior). | C |
| RN-CAD-005 | Responsável legal sem guarda pode ter acesso restrito por decisão registrada (ex.: medida judicial), com anexo do documento e bloqueio de visualização no portal. | C |
| RN-CAD-006 | Dados de saúde e necessidades especiais são classificados como **dados pessoais sensíveis**; acesso apenas pelos perfis da matriz e com registro de consulta (RF-AUD-002). | C |
| RN-CAD-007 | Pessoa com vínculo acadêmico ou financeiro não pode ser excluída fisicamente; aplica-se exclusão lógica ou anonimização (RN-LGPD-004). | C |
| RN-CAD-008 | Uma mesma pessoa pode acumular papéis (ex.: professor e responsável) sem duplicar o cadastro. | C |

## 7. Matrícula (MAT)

| ID | Regra | Seg |
|---|---|---|
| RN-MAT-001 | A matrícula em turma respeita a capacidade de vagas da turma; exceção somente com permissão específica e justificativa. | C |
| RN-MAT-002 | Idade mínima por série/etapa (data de corte) é parâmetro por unidade — **A VALIDAR (AV-02)**. O sistema alerta, sem bloquear, quando a idade não corresponde. | E |
| RN-MAT-003 | A rematrícula pode ser condicionada à inexistência de débitos do período anterior, conforme parâmetro da instituição (Lei 9.870/1999, art. 5º) — **A VALIDAR (AV-08)**. | C |
| RN-MAT-004 | Pendências financeiras **não** podem bloquear emissão de documentos de transferência, aplicação de provas ou acesso a boletim e notas (Lei 9.870/1999, art. 6º) — **A VALIDAR (AV-08)**. | C |
| RN-MAT-005 | Trancamento, cancelamento e transferência geram evento de domínio com data de efetivação; o Financeiro recalcula parcelas futuras conforme política parametrizada (cancelar, manter, proporcionalizar). | C |
| RN-MAT-006 | A matrícula só passa a “ativa” após: documentos obrigatórios conferidos (ou dispensados com justificativa) e contrato assinado (ou aceite presencial registrado), conforme parâmetro. | C |
| RN-MAT-007 | Matrícula em disciplina exige pré-requisitos cumpridos, ausência de choque de horário e limites mínimo/máximo de créditos por período (parâmetros por curso). | U |
| RN-MAT-008 | Um aluno não pode ter duas matrículas ativas no mesmo nível de ensino, curso e período na mesma unidade. | C |

## 8. Acadêmico (ACA)

| ID | Regra | Seg |
|---|---|---|
| RN-ACA-001 | Frequência mínima para aprovação é parâmetro por nível/curso. Padrão sugerido: 75% do total de horas letivas (educação básica: LDB, art. 24, VI); para o ensino superior, o mesmo padrão sugerido — **A VALIDAR (AV-02)**. | C |
| RN-ACA-002 | Educação Infantil: avaliação por acompanhamento e registro do desenvolvimento, sem objetivo de promoção (LDB, art. 31) — **A VALIDAR**. Controle de frequência conforme parâmetro. | E |
| RN-ACA-003 | A fórmula de média é configurável (aritmética, ponderada, soma de pontos) por sistema de avaliação; arredondamento e casas decimais parametrizáveis. | C |
| RN-ACA-004 | Resultado final é apurado na ordem: frequência → nota → recuperação/exame → conselho de classe (E). Reprovação por frequência prevalece sobre aprovação por nota, salvo decisão de conselho onde permitido pelo regimento — **A VALIDAR**. | C |
| RN-ACA-005 | Nota de recuperação substitui ou compõe a média conforme parâmetro (substitui se maior; média entre ambas; outra fórmula). | C |
| RN-ACA-006 | Professor só lança frequência e notas em turmas/disciplinas a que está alocado e dentro do prazo da etapa. | C |
| RN-ACA-007 | Toda alteração de nota após fechamento da etapa exige perfil Coordenação, justificativa e gera auditoria e notificação ao aluno/responsável. | C |
| RN-ACA-008 | Frequência é registrada por aula (hora-aula); faltas justificadas por atestado são registradas sem abono automático, salvo hipóteses legais parametrizadas — **A VALIDAR**. | C |
| RN-ACA-009 | Alerta de frequência é disparado quando o aluno ultrapassa percentual parametrizado do limite de faltas (padrão: 50% e 80% do máximo permitido). | C |
| RN-ACA-010 | Coeficiente de rendimento (CR) = média das notas finais ponderada pela carga horária/créditos das disciplinas cursadas; inclusão de reprovações parametrizável. | U |
| RN-ACA-011 | Professor não pode estar alocado a duas aulas no mesmo horário; sala não pode receber duas turmas simultâneas; turma não pode ter duas aulas simultâneas (exceto subdivisões configuradas). | C |

## 9. Financeiro (FIN)

| ID | Regra | Seg |
|---|---|---|
| RN-FIN-001 | O valor da anuidade/semestralidade e o número de parcelas seguem o plano de pagamento vigente na data da matrícula; reajustes não afetam contratos já firmados no período. | C |
| RN-FIN-002 | Parcelas são geradas somente quando a matrícula é confirmada (evento `EnrollmentConfirmed`); a geração é idempotente. | C |
| RN-FIN-003 | Descontos têm ordem de aplicação e regra de acumulação configuráveis; desconto total não pode exceder 100% nem o limite parametrizado sem aprovação por alçada. | C |
| RN-FIN-004 | Desconto de pontualidade só vale para pagamento até o vencimento (ou dia limite parametrizado). | C |
| RN-FIN-005 | Encargos por atraso (multa e juros) são parâmetros por tenant/contrato. Valores de referência — multa de 2% e juros de mora de 1% ao mês pró-rata — **A VALIDAR (AV-08)**. | C |
| RN-FIN-006 | Baixa por webhook é idempotente pelo identificador da transação no gateway; divergência de valor gera pendência de conciliação. | C |
| RN-FIN-007 | Estorno ou cancelamento de baixa exige perfil Financeiro, justificativa e gera auditoria. | C |
| RN-FIN-008 | Valores monetários são armazenados em `Decimal` com 2 casas; arredondamento bancário (half-even) nas divisões de parcelas, com diferença lançada na última parcela. | C |
| RN-FIN-009 | Régua de cobrança respeita preferências de canal e horários permitidos para contato; cobranças não podem expor o devedor a constrangimento (CDC, art. 42) — **A VALIDAR**. | C |
| RN-FIN-010 | Credenciais de gateway pertencem ao tenant e são armazenadas criptografadas; o fornecedor não intermedeia valores (decisão Q-07). | C |

## 10. LGPD (transversal)

| ID | Regra | Seg |
|---|---|---|
| RN-LGPD-001 | Cada categoria de dado pessoal tem finalidade e base legal registradas no inventário (`docs/lgpd/`); campos sem finalidade não são coletados (minimização). | C |
| RN-LGPD-002 | Tratamento de dados de crianças deve ser realizado no seu melhor interesse; quando a base legal for consentimento, este é dado por ao menos um dos pais ou responsável legal (LGPD, art. 14) — **A VALIDAR (AV-01)** quais tratamentos dependem de consentimento versus outras bases legais. | C |
| RN-LGPD-003 | Consentimentos (ex.: uso de imagem) são registrados com versão do termo, data, titular/responsável e permitem revogação a qualquer tempo. | C |
| RN-LGPD-004 | Pedido de exclusão: dados sem obrigação legal de guarda são eliminados ou anonimizados; dados com obrigação de guarda (ex.: histórico escolar, registros fiscais) são mantidos e bloqueados para uso além dessa finalidade — prazos **A VALIDAR (AV-09)**. | C |
| RN-LGPD-005 | Ao término do contrato do tenant, os dados são devolvidos (exportação) e eliminados após prazo contratual, com termo de eliminação. | C |
| RN-LGPD-006 | Exportações em massa de dados pessoais exigem permissão específica e são auditadas. | C |
| RN-LGPD-007 | Solicitações do titular são respondidas dentro do prazo definido pelo controlador, com protocolo e trilha. | C |

## 11. Itens A VALIDAR adicionados nesta etapa

| ID | Item | Responsável sugerido |
|---|---|---|
| AV-07 | Leiautes e regras vigentes do Educacenso e do Censo da Educação Superior | Regulatório |
| AV-08 | Aplicação da Lei 9.870/1999 (rematrícula, inadimplência) e encargos de atraso em contratos educacionais | Jurídico |
| AV-09 | Tabela de temporalidade de documentos escolares e acadêmicos (prazos de guarda) | Jurídico/Regulatório |

Os itens AV-01 a AV-06 seguem registrados em [descoberta.md](descoberta.md#5-itens-marcados-como-a-validar).
