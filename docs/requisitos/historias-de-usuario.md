# Histórias de Usuário

Escopo deste documento: histórias da **R1 (MVP)**, detalhadas com critérios de aceite em Gherkin (pt). Histórias das releases seguintes serão detalhadas no início do ciclo de implementação de cada módulo (Etapa 7, Parte A).

Formato: **Como** <perfil>, **quero** <ação>, **para** <benefício>. Segmento: C/E/U. Prioridade MoSCoW: M (must), S (should), C (could).

---

## 1. Plataforma (PLT)

### HU-PLT-001 — Provisionar nova instituição · C · M
**Como** Superadministrador da plataforma, **quero** criar um tenant por comando ou API, **para** implantar uma nova instituição sem intervenção manual no banco.
Requisitos: RF-PLT-001, RF-PLT-002, RN-PLT-005.

```gherkin
Cenário: Provisionamento bem-sucedido
  Dado que não existe tenant com o subdomínio "colegioalfa"
  Quando eu provisiono o tenant "Colégio Alfa" com plano "Essencial" e subdomínio "colegioalfa"
  Então um schema PostgreSQL exclusivo é criado e migrado
  E os perfis padrão e parâmetros iniciais são criados no schema
  E um convite é enviado ao e-mail do Administrador informado
  E o tenant fica com status "em implantação"

Cenário: Subdomínio duplicado
  Dado que já existe tenant com o subdomínio "colegioalfa"
  Quando eu tento provisionar outro tenant com o mesmo subdomínio
  Então recebo erro 409 com código "tenant_domain_conflict"
  E nenhum schema é criado

Cenário: Falha durante a migração
  Quando ocorre erro na migração do schema novo
  Então o schema é removido, o tenant fica com status "falha" e o erro é registrado
```

### HU-PLT-002 — Habilitar módulos por tenant · C · M
**Como** Superadministrador, **quero** habilitar ou desabilitar módulos de um tenant, **para** refletir o plano contratado.
Requisitos: RF-PLT-004, RN-PLT-003.

```gherkin
Cenário: Módulo desabilitado
  Dado que o módulo "financeiro" está desabilitado para o tenant "colegioalfa"
  Quando um usuário do tenant chama qualquer endpoint do módulo financeiro
  Então recebe erro 403 com código "module_not_enabled"
  E o item de menu do módulo não é exibido

Cenário: Reabilitação preserva dados
  Dado que o módulo foi desabilitado com dados existentes
  Quando o módulo é reabilitado
  Então os dados anteriores voltam a ser acessíveis sem alteração
```

### HU-PLT-003 — Limite de alunos do plano · C · M
**Como** Administrador da instituição, **quero** ser avisado ao me aproximar do limite de alunos, **para** contratar upgrade antes de bloquear matrículas.
Requisitos: RF-PLT-007, RN-PLT-001, RN-PLT-002.

```gherkin
Cenário: Alerta a 90%
  Dado um plano com limite de 500 alunos ativos e 449 alunos ativos
  Quando uma nova matrícula é ativada
  Então o Administrador recebe notificação de 90% do limite

Cenário: Bloqueio a 100%
  Dado 500 alunos ativos em plano com limite de 500
  Quando a Secretaria tenta ativar uma nova matrícula
  Então a operação é recusada com código "plan_student_limit_reached"
  Mas uma rematrícula de aluno já ativo no período anterior é permitida
```

### HU-PLT-004 — Personalizar marca · C · S
**Como** Administrador, **quero** definir logo e cores, **para** que portal e documentos tenham a identidade da instituição.
Requisitos: RF-PLT-005.

```gherkin
Cenário: Contraste insuficiente
  Quando eu defino cor primária e cor de texto com contraste inferior a 4,5:1
  Então o sistema alerta sobre violação de acessibilidade e sugere ajuste
```

### HU-PLT-005 — Acesso temporário do suporte · C · M
**Como** Administrador, **quero** autorizar o suporte a acessar meu tenant por tempo limitado, **para** resolver um chamado sem compartilhar senha.
Requisitos: RF-PLT-008, RN-AUD-001.

```gherkin
Cenário: Acesso expira
  Dado que concedi acesso ao suporte por 4 horas
  Quando as 4 horas se passam
  Então o acesso é revogado automaticamente
  E todas as ações do suporte no período constam na trilha de auditoria
```

## 2. Identidade e Acesso (IAM)

### HU-IAM-001 — Login com JWT · C · M
**Como** usuário, **quero** entrar com e-mail ou CPF e senha, **para** acessar as funcionalidades do meu perfil.
Requisitos: RF-IAM-001, RF-IAM-008, RN-IAM-002, RN-IAM-004.

```gherkin
Cenário: Credenciais válidas sem MFA
  Dado um usuário ativo sem MFA habilitado
  Quando informo credenciais válidas
  Então recebo access token (15 min) e refresh token (7 dias)

Cenário: Bloqueio por tentativas
  Quando erro a senha 5 vezes em 15 minutos
  Então o login fica bloqueado por 15 minutos
  E recebo e-mail informando o bloqueio
  E a mensagem de erro não revela se o usuário existe
```

### HU-IAM-002 — MFA TOTP · C · M
**Como** usuário administrativo, **quero** usar um segundo fator, **para** proteger dados sensíveis da instituição.
Requisitos: RF-IAM-002, RN-IAM-003.

```gherkin
Cenário: Ativação obrigatória
  Dado um usuário com perfil "Financeiro" sem MFA configurado
  Quando faz login com senha correta
  Então é direcionado obrigatoriamente à configuração do TOTP antes de qualquer outra ação

Cenário: Código TOTP inválido
  Dado um usuário com MFA ativo
  Quando informa um código TOTP inválido
  Então nenhum token é emitido e a falha é auditada

Cenário: Códigos de recuperação
  Quando o usuário ativa o MFA
  Então recebe 10 códigos de recuperação de uso único, exibidos uma única vez
```

### HU-IAM-003 — Recuperar senha · C · M
**Como** usuário, **quero** redefinir minha senha por e-mail, **para** recuperar o acesso.
Requisitos: RF-IAM-003, RN-IAM-001, RN-IAM-004.

```gherkin
Cenário: Token expirado
  Dado um link de redefinição emitido há mais de 60 minutos
  Quando tento usá-lo
  Então recebo erro "token_expired"

Cenário: Redefinição revoga sessões
  Quando redefino a senha com sucesso
  Então todos os refresh tokens anteriores são revogados

Cenário: Resposta indistinguível
  Quando solicito redefinição para e-mail inexistente
  Então recebo a mesma resposta de sucesso exibida para e-mails existentes
```

### HU-IAM-004 — Selecionar instituição · C · M
**Como** responsável com filhos em duas instituições clientes, **quero** um único login com seleção de instituição, **para** não gerenciar várias senhas.
Requisitos: RF-IAM-004.

```gherkin
Cenário: Usuário com dois vínculos
  Dado um usuário com vínculo ativo nos tenants "colegioalfa" e "escolabeta"
  Quando faz login
  Então vê a lista das duas instituições para seleção
  E o token emitido após a seleção só é aceito no tenant escolhido

Cenário: Token de outro tenant
  Dado um token emitido para "colegioalfa"
  Quando é usado em requisição para "escolabeta"
  Então a requisição é recusada com 401
```

### HU-IAM-005 — Atribuir perfis com escopo · C · M
**Como** Administrador, **quero** atribuir perfis a usuários por unidade, **para** controlar quem acessa o quê.
Requisitos: RF-IAM-005, RF-IAM-007, RN-IAM-006, RN-IAM-007.

```gherkin
Cenário: Escopo por unidade
  Dado uma Secretária com perfil "Secretaria" apenas na unidade "Centro"
  Quando ela lista alunos
  Então vê somente alunos da unidade "Centro"

Cenário: Autoconcessão proibida
  Quando um usuário tenta atribuir a si mesmo o perfil "Administrador"
  Então a operação é recusada com 403

Cenário: Administrador atribui a Orientação
  Dado um Administrador, que não edita dados de saúde
  Quando atribui o perfil "Orientação/Psicopedagogia" a outra pessoa
  Então a atribuição é aceita e auditada
  E o Administrador continua sem editar dados de saúde
```

### HU-IAM-006 — Perfis personalizados · C · S
**Como** Administrador, **quero** criar perfis a partir de permissões atômicas, **para** adequar o acesso à minha estrutura.
Requisitos: RF-IAM-006.

```gherkin
Cenário: Perfil padrão protegido
  Quando tento excluir o perfil padrão "Professor"
  Então a operação é recusada
```

## 3. Núcleo (NUC)

### HU-NUC-001 — Cadastrar unidades · C · M
**Como** Administrador, **quero** cadastrar unidades com tipo de ensino, **para** que o sistema aplique o modelo acadêmico adequado.
Requisitos: RF-NUC-001.

```gherkin
Cenário: Unidade de ensino básico
  Quando cadastro a unidade "Centro" com tipo "básico"
  Então apenas estruturas de série/turma/bimestre ficam disponíveis para ela

Cenário: Unidade com ambos
  Quando cadastro a unidade "Campus Norte" com tipo "ambos"
  Então ficam disponíveis estruturas de série/turma e de curso/matriz
```

### HU-NUC-002 — Período letivo · C · M
**Como** Secretaria, **quero** cadastrar o ano letivo e suas etapas, **para** organizar lançamentos acadêmicos.
Requisitos: RF-NUC-002, RF-NUC-003, RN-NUC-001, RN-NUC-004.

```gherkin
Cenário: Sobreposição de períodos
  Dado o ano letivo 2027 da unidade "Centro" de 01/02/2027 a 15/12/2027
  Quando cadastro outro período do mesmo nível com início em 01/12/2027
  Então recebo erro "period_overlap"

Cenário: Etapas fora do período
  Quando cadastro um bimestre com fim posterior ao fim do ano letivo
  Então recebo erro de validação
```

### HU-NUC-003 — Calendário acadêmico · C · M
**Como** Secretaria, **quero** marcar dias letivos, feriados e eventos, **para** calcular dias letivos e informar a comunidade.
Requisitos: RF-NUC-004, RF-NUC-005, RN-NUC-002, RN-NUC-003.

```gherkin
Cenário: Alerta de mínimo de dias letivos
  Dado parâmetro de mínimo de 200 dias letivos para a unidade
  Quando o calendário do ano totaliza 196 dias letivos
  Então o sistema exibe alerta indicando déficit de 4 dias
```

### HU-NUC-004 — Parâmetros da instituição · C · M
**Como** Administrador, **quero** ajustar parâmetros por instituição ou unidade, **para** refletir o regimento sem alterar código.
Requisitos: RF-NUC-006.

```gherkin
Cenário: Precedência de escopo
  Dado parâmetro "frequencia_minima" = 75 na instituição e 80 na unidade "Centro"
  Quando o sistema consulta o parâmetro para a unidade "Centro"
  Então obtém 80
  E cada alteração de parâmetro fica registrada com valor anterior, novo e autor
```

## 4. Auditoria (AUD)

### HU-AUD-001 — Trilha de alterações · C · M
**Como** Administrador, **quero** consultar quem alterou cada dado, **para** responder a questionamentos e incidentes.
Requisitos: RF-AUD-001, RF-AUD-004, RF-AUD-005, RN-AUD-003, RN-AUD-004.

```gherkin
Cenário: Alteração registrada
  Quando a Secretaria altera o telefone de um aluno
  Então é gravado registro com usuário, data/hora, IP, valor anterior e novo

Cenário: Imutabilidade
  Quando qualquer usuário do tenant tenta alterar ou excluir um registro de auditoria
  Então a operação não é permitida nem pela API nem pelo banco (permissão de apenas inserção)
```

### HU-AUD-002 — Registro de consulta a dados sensíveis · C · M
**Como** Encarregado (DPO) da instituição, **quero** saber quem consultou dados de saúde, **para** comprovar controle de acesso perante a LGPD.
Requisitos: RF-AUD-002, RN-CAD-006.

```gherkin
Cenário: Consulta auditada com justificativa
  Dado um usuário com perfil "Direção" que precisa ver dados de saúde
  Quando abre a ficha de saúde de um aluno
  Então deve informar justificativa
  E a consulta é registrada com usuário, aluno, campos visualizados e justificativa

Cenário: Acesso negado também é auditado
  Quando um Professor tenta acessar o diagnóstico de um aluno
  Então recebe 403 e a tentativa é registrada
```

## 5. Cadastros (CAD)

### HU-CAD-001 — Cadastrar aluno · C · M
**Como** Secretaria, **quero** cadastrar um aluno com dados pessoais, documentos e endereço, **para** permitir sua matrícula.
Requisitos: RF-CAD-001, RF-CAD-002, RF-CAD-003, RN-CAD-001.

```gherkin
Cenário: CPF duplicado
  Dado uma pessoa com CPF "529.982.247-25" já cadastrada no tenant
  Quando cadastro um aluno com o mesmo CPF
  Então o sistema propõe reutilizar a pessoa existente em vez de duplicar

Cenário: CPF inválido
  Quando informo CPF com dígito verificador inválido
  Então recebo erro de validação "invalid_cpf"

Cenário: Possível duplicidade sem CPF
  Dado um aluno "Ana Souza" nascido em 10/03/2021, filho de "Maria Souza"
  Quando cadastro aluno sem CPF com os mesmos nome, data de nascimento e mãe
  Então o sistema alerta possível duplicidade e exige confirmação
```

### HU-CAD-002 — Responsável legal obrigatório para menor · C · M
**Como** Secretaria, **quero** que o sistema exija responsável legal para menores, **para** cumprir a LGPD e o regimento.
Requisitos: RF-CAD-004, RF-CAD-005, RN-CAD-002, RN-CAD-003.

```gherkin
Cenário: Menor sem responsável
  Dado um aluno com 10 anos
  Quando tento concluir o cadastro sem responsável legal
  Então o cadastro permanece "incompleto" e não pode ser matriculado

Cenário: Maioridade atingida
  Dado um aluno que completa 18 anos hoje
  Quando a rotina diária é executada
  Então a Secretaria recebe tarefa de revisão de vínculos do aluno
```

### HU-CAD-003 — Vínculos familiares e responsável financeiro · C · M
**Como** Secretaria, **quero** registrar vínculos e indicar responsáveis legal, pedagógico e financeiro, **para** direcionar comunicação e cobrança corretamente.
Requisitos: RF-CAD-004, RN-CAD-004, RN-CAD-005, RN-CAD-008.

```gherkin
Cenário: Mesmo responsável para irmãos
  Dado a responsável "Maria" já vinculada ao aluno "João"
  Quando vinculo "Maria" ao aluno "Ana"
  Então não é criado novo cadastro de pessoa para "Maria"
  E "Maria" passa a ver ambos os alunos no portal

Cenário: Restrição judicial
  Dado um responsável com restrição de acesso registrada e documento anexado
  Quando ele acessa o portal
  Então não visualiza dados do aluno restringido
```

### HU-CAD-004 — Dados de saúde e necessidades especiais · C · M
**Como** Orientação educacional, **quero** registrar dados de saúde e adaptações, **para** garantir o cuidado e a inclusão do aluno.
Requisitos: RF-CAD-006, RF-CAD-007, RN-CAD-006.

```gherkin
Cenário: Visão do professor
  Dado um aluno com deficiência registrada e adaptação "tempo adicional em avaliações"
  Quando o Professor da turma consulta o aluno
  Então vê a adaptação pedagógica
  Mas não vê diagnóstico, CID ou laudos
```

### HU-CAD-005 — Professores e funcionários · C · M
**Como** Secretaria, **quero** cadastrar professores com titulação e funcionários com lotação, **para** alocá-los e conceder acesso.
Requisitos: RF-CAD-009, RF-CAD-010, RN-CAD-008.

```gherkin
Cenário: Professor também é responsável
  Dado a pessoa "Carlos" cadastrada como responsável
  Quando a cadastro como professor
  Então o mesmo registro de pessoa recebe o papel de professor
  E o usuário de "Carlos" passa a ter os perfis "Responsável" e "Professor"
```

### HU-CAD-006 — Documentos digitalizados · C · M
**Como** Secretaria, **quero** anexar documentos com tipo e validade, **para** comprovar a documentação do aluno.
Requisitos: RF-CAD-011.

```gherkin
Cenário: Nova versão de documento
  Quando envio nova versão do RG de um aluno
  Então a versão anterior é preservada no histórico
  E o arquivo é armazenado criptografado e acessível apenas por URL temporária

Cenário: Arquivo não permitido
  Quando envio arquivo executável ou maior que o limite configurado
  Então o upload é recusado
```

### HU-CAD-007 — Estrutura acadêmica da escola · E · M
**Como** Secretaria, **quero** cadastrar séries, turmas, turnos e componentes curriculares, **para** matricular alunos e lançar notas.
Requisitos: RF-CAD-013, RF-CAD-015.

```gherkin
Cenário: Turma vinculada ao período
  Quando cadastro a turma "5º A - Manhã" no ano letivo 2027 com 30 vagas e sala "101"
  Então a turma fica disponível para matrícula com 30 vagas
```

### HU-CAD-008 — Anonimização a pedido do titular · C · M
**Como** Encarregado (DPO), **quero** anonimizar dados de um ex-aluno, **para** atender pedido de eliminação respeitando a guarda obrigatória.
Requisitos: RF-CAD-016, RN-CAD-007, RN-LGPD-004.

```gherkin
Cenário: Anonimização com guarda obrigatória
  Dado um ex-aluno com histórico escolar emitido
  Quando executo a anonimização
  Então contatos, foto, dados de saúde e endereço são eliminados
  E os dados necessários ao histórico permanecem bloqueados para outras finalidades
  E a operação é auditada
```

No C7.1, sem registro a manter, nome, nascimento, CPF e documentos também são eliminados.

## 6. Matrícula (MAT)

### HU-MAT-001 — Pré-matrícula online · C · M
**Como** responsável, **quero** fazer a pré-matrícula e enviar documentos pela internet, **para** evitar deslocamento.
Requisitos: RF-MAT-004.

```gherkin
Cenário: Pré-matrícula enviada
  Quando preencho os dados e envio os documentos obrigatórios
  Então a pré-matrícula fica "em análise" e a Secretaria é notificada
```

### HU-MAT-002 — Efetivar matrícula · C · M
**Como** Secretaria, **quero** efetivar a matrícula em uma turma, **para** que o aluno passe a constar no diário e no financeiro.
Requisitos: RF-MAT-005, RF-MAT-012, RN-MAT-001, RN-MAT-006, RN-MAT-008.

```gherkin
Cenário: Turma lotada
  Dado uma turma com 30 vagas e 30 alunos ativos
  Quando tento matricular mais um aluno sem permissão de exceção
  Então recebo erro "class_full"

Cenário: Matrícula confirmada
  Dado documentos conferidos e contrato assinado
  Quando efetivo a matrícula
  Então ela passa a "ativa", o evento "EnrollmentConfirmed" é publicado
  E as parcelas do plano de pagamento são geradas uma única vez
```

### HU-MAT-003 — Contrato com assinatura eletrônica · C · M
**Como** responsável financeiro, **quero** assinar o contrato eletronicamente, **para** concluir a matrícula sem papel.
Requisitos: RF-MAT-006.

```gherkin
Cenário: Contrato assinado
  Quando o provedor de assinatura notifica a conclusão
  Então o PDF assinado é armazenado no GED do aluno e a matrícula avança

Cenário: Provedor indisponível
  Quando o envio ao provedor falha
  Então o envio é reprocessado automaticamente com backoff e a Secretaria é alertada após esgotar as tentativas
```

### HU-MAT-004 — Rematrícula online · C · M
**Como** responsável, **quero** rematricular meu filho pelo portal, **para** garantir a vaga do próximo ano.
Requisitos: RF-MAT-007, RF-POR-005, RN-MAT-003, RN-MAT-004.

```gherkin
Cenário: Escolha do plano de pagamento
  Dado que a série seguinte tem o plano principal e uma opção à vista
  Quando escolho a turma
  Então vejo o valor, as parcelas e os vencimentos de cada plano
  E as parcelas seguem o plano que escolhi quando a escola confirma

Cenário: Condições alteradas com a tela aberta
  Dado que o Financeiro mudou o plano depois que abri a tela
  Quando peço a rematrícula
  Então o pedido é recusado e vejo os valores novos

Cenário: Débito impede rematrícula (se parametrizado)
  Dado parâmetro "bloquear_rematricula_com_debito" ativo
  E parcela vencida do ano anterior em aberto
  Quando inicio a rematrícula
  Então sou informado do débito e da opção de regularização

Cenário: Débito não bloqueia documentos
  Dado parcela vencida em aberto
  Quando solicito boletim ou declaração de transferência
  Então o documento é disponibilizado normalmente
```

### HU-MAT-005 — Transferência, trancamento e cancelamento · C · M
**Como** Secretaria, **quero** registrar movimentações da matrícula, **para** manter histórico e ajustar o financeiro.
Requisitos: RF-MAT-009, RF-MAT-010, RF-FIN-014, RN-MAT-005.

```gherkin
Cenário: Cancelamento
  Quando cancelo uma matrícula com data de efetivação 30/06/2027 e motivo informado
  Então a matrícula fica "cancelada" a partir dessa data
  E o evento "EnrollmentCancelled" é publicado
  E as parcelas posteriores são tratadas conforme a política financeira parametrizada
```

### HU-MAT-006 — Bolsas e descontos na matrícula · C · M
**Como** Financeiro, **quero** conceder bolsa/desconto com aprovação por alçada, **para** controlar renúncia de receita.
Requisitos: RF-MAT-011, RF-FIN-003, RN-FIN-003.

```gherkin
Cenário: Desconto acima da alçada
  Dado alçada do perfil "Financeiro" de até 20%
  Quando concedo desconto de 30%
  Então o desconto fica "aguardando aprovação" da Direção
```

## 7. Acadêmico básico (ACA)

### HU-ACA-001 — Registrar aula e frequência · C · M
**Como** Professor, **quero** registrar conteúdo e frequência de cada aula, **para** cumprir o diário de classe.
Requisitos: RF-ACA-001, RN-ACA-006, RN-ACA-008.

```gherkin
Cenário: Turma não atribuída
  Quando um Professor tenta lançar frequência em turma a que não está alocado
  Então recebe 403

Cenário: Lançamento com todos presentes por padrão
  Quando abro a chamada de uma aula
  Então todos os alunos ativos aparecem como presentes e marco apenas as faltas
```

### HU-ACA-002 — Configurar sistema de avaliação · C · M
**Como** Coordenação, **quero** configurar escala, etapas, pesos e fórmula, **para** refletir o regimento.
Requisitos: RF-ACA-003, RF-ACA-004, RN-ACA-003.

```gherkin
Cenário: Média ponderada
  Dado etapas com pesos 2, 2, 3, 3 e notas 6, 7, 8, 9
  Quando a média é calculada com 1 casa decimal
  Então o resultado é 7,7
```

### HU-ACA-003 — Lançar notas e recuperação · C · M
**Como** Professor, **quero** lançar notas e recuperação, **para** que médias sejam calculadas automaticamente.
Requisitos: RF-ACA-005, RF-ACA-006, RN-ACA-005, RN-ACA-007.

```gherkin
Cenário: Recuperação substitui se maior
  Dado média de etapa 5,0 e regra "substitui se maior"
  Quando lanço recuperação 7,0
  Então a média da etapa passa a 7,0

Cenário: Alteração após fechamento
  Dado etapa fechada
  Quando o Professor tenta alterar uma nota
  Então a operação é recusada e somente a Coordenação pode alterar com justificativa
```

### HU-ACA-004 — Apurar resultado final · C · M
**Como** Secretaria, **quero** apurar o resultado final, **para** definir aprovação e emitir documentos.
Requisitos: RF-ACA-007, RF-ACA-008, RN-ACA-001, RN-ACA-004.

```gherkin
Cenário: Reprovação por frequência
  Dado frequência mínima de 75% e aluno com 70% de frequência e média 9,0
  Quando o resultado é apurado
  Então a situação é "reprovado por frequência"

Cenário: Conselho de classe
  Dado aluno "reprovado por nota" com deliberação de conselho registrada
  Quando o conselho altera o resultado
  Então a situação passa a "aprovado pelo conselho" com ata vinculada
```

### HU-ACA-005 — Boletim · E · M
**Como** responsável, **quero** visualizar e baixar o boletim, **para** acompanhar o desempenho do meu filho.
Requisitos: RF-ACA-009, RF-POR-002.

```gherkin
Cenário: Boletim de etapa
  Dado a etapa "1º bimestre" fechada
  Quando acesso o boletim
  Então vejo notas e faltas por componente e posso baixar o PDF
```

### HU-ACA-006 — Alerta de frequência · C · S
**Como** Coordenação, **quero** ser alertada quando um aluno se aproxima do limite de faltas, **para** agir preventivamente.
Requisitos: RF-ACA-018, RN-ACA-009.

```gherkin
Cenário: 80% do limite
  Dado limite de 200 faltas no ano e aluno com 160 faltas
  Quando a rotina diária executa
  Então Coordenação e responsável recebem alerta
```

### HU-ACA-007 — Calendário de provas · C · S
**Como** Secretaria, Supervisão ou Direção, **quero** marcar as provas de cada turma no calendário, **para** que as famílias saibam com antecedência o dia e a matéria.
Requisitos: RF-ACA-019, RF-POR-002.

```gherkin
Cenário: Prova publicada
  Dado a prova de Matemática do 5º A marcada para um dia letivo e publicada
  Quando o responsável por um aluno do 5º A abre o portal
  Então vê a data, o horário e a matéria da prova

Cenário: Rascunho
  Dado uma prova em rascunho
  Quando o responsável abre o portal
  Então a prova não aparece

Cenário: Aviso à família
  Dado duas provas do 5º A publicadas de uma vez
  Quando a publicação é salva
  Então o responsável recebe uma única mensagem com as duas provas
  E recebe outra se uma delas mudar ou sair do calendário
```

## 8. Financeiro essencial (FIN)

### HU-FIN-001 — Planos de pagamento · C · M
**Como** Financeiro, **quero** definir planos por série com parcelas e vencimentos, **para** gerar a cobrança das matrículas.
Requisitos: RF-FIN-001, RN-FIN-001, RN-FIN-008.

```gherkin
Cenário: Divisão com resto
  Dado anuidade de R$ 10.000,00 em 12 parcelas
  Quando as parcelas são geradas
  Então 11 parcelas são de R$ 833,33 e a última de R$ 833,37
```

### HU-FIN-002 — Emitir boleto e PIX · C · M
**Como** Financeiro, **quero** emitir boleto registrado e PIX, **para** receber as mensalidades.
Requisitos: RF-FIN-004, RN-FIN-010.

```gherkin
Cenário: Gateway sem credenciais
  Dado tenant sem credenciais de gateway configuradas
  Quando tento emitir boleto
  Então recebo erro "gateway_not_configured"
```

### HU-FIN-003 — Baixa automática · C · M
**Como** Financeiro, **quero** que pagamentos sejam baixados automaticamente, **para** reduzir trabalho manual.
Requisitos: RF-FIN-005, RN-FIN-006.

```gherkin
Cenário: Webhook duplicado
  Dado que o webhook da transação "TX123" já foi processado
  Quando o gateway reenvia o mesmo webhook
  Então nenhuma baixa adicional é registrada

Cenário: Valor divergente
  Quando o valor pago difere do valor devido
  Então a parcela fica com pendência de conciliação
```

### HU-FIN-004 — Encargos e descontos · C · M
**Como** Financeiro, **quero** que multa, juros e desconto de pontualidade sejam calculados automaticamente, **para** cobrar o valor correto.
Requisitos: RF-FIN-003, RF-FIN-006, RN-FIN-004, RN-FIN-005.

```gherkin
Cenário: Pagamento em atraso
  Dado parcela de R$ 1.000,00 vencida há 10 dias, multa 2% e juros 1% a.m. pró-rata
  Quando calculo o valor atualizado
  Então o valor é R$ 1.023,33

Cenário: Perda do desconto de pontualidade
  Dado desconto de pontualidade de 5% até o vencimento
  Quando o pagamento ocorre após o vencimento
  Então o desconto não é aplicado
```

### HU-FIN-005 — Régua de cobrança · C · S
**Como** Financeiro, **quero** configurar lembretes antes e após o vencimento, **para** reduzir inadimplência.
Requisitos: RF-FIN-008, RN-FIN-009.

```gherkin
Cenário: Lembrete D-3
  Dado régua com lembrete 3 dias antes do vencimento por e-mail
  Quando faltam 3 dias para o vencimento de uma parcela em aberto
  Então o responsável financeiro recebe e-mail com segunda via

Cenário: Fora do horário de contato
  Dado horário de contato das 9h às 18h, de segunda a sexta
  Quando a etapa cai às 20h ou no domingo
  Então a mensagem espera o próximo horário permitido

Cenário: Sem repetição
  Dado responsável com duas parcelas na mesma etapa
  Quando a rotina roda várias vezes no dia
  Então ele recebe uma única mensagem, com as duas parcelas
```

Na C6.4, a mensagem leva ao portal, onde estão o PIX e o boleto atuais; o boleto não vai anexado.

## 9. Portal (POR)

### HU-POR-001 — Visão de vários filhos · C · M
**Como** responsável, **quero** alternar entre meus filhos, **para** acompanhar todos em um só lugar.
Requisitos: RF-POR-001.

```gherkin
Cenário: Somente filhos vinculados
  Dado responsável vinculado a "João" e "Ana"
  Quando acesso o portal
  Então vejo apenas "João" e "Ana" no seletor
  E qualquer tentativa de acessar outro aluno por ID retorna 404
```

### HU-POR-002 — Financeiro no portal · C · M
**Como** responsável financeiro, **quero** ver parcelas e emitir segunda via, **para** pagar em dia.
Requisitos: RF-POR-003.

```gherkin
Cenário: Responsável não financeiro
  Dado responsável apenas pedagógico
  Quando acessa o portal
  Então a área financeira não é exibida
```

### HU-POR-003 — Atualizar dados cadastrais · C · S
**Como** responsável, **quero** atualizar meus contatos e endereço, **para** manter a escola informada.
Requisitos: RF-POR-006.

```gherkin
Cenário: Campo crítico
  Quando altero o nome civil
  Então a alteração fica pendente de aprovação da Secretaria
```

No C8.1, contatos, endereço e contatos de emergência mudam na hora. Nome, nascimento, CPF, RG e filiação esperam a Secretaria ([ADR-0046](../adr/0046-meus-dados-direto-e-campos-criticos-com-aprovacao.md)). O responsável legal edita os dados do aluno menor.

### HU-POR-004 — Direitos do titular · C · M
**Como** titular de dados, **quero** solicitar acesso, correção ou exclusão dos meus dados, **para** exercer meus direitos previstos na LGPD.
Requisitos: RF-POR-011, RN-LGPD-007.

```gherkin
Cenário: Solicitação de acesso
  Quando solicito relatório dos meus dados
  Então é aberto protocolo e o Encarregado é notificado
  E recebo o relatório em formato legível quando atendido
```

No C7.1, o relatório sai em PDF e JSON e fica disponível por 15 dias. O responsável legal pede pelo aluno menor. A correção é pedida por texto; desde o C8.1, o cadastro também pode ser editado no portal (HU-POR-003).

## 10. Comunicação e Importação (COM, IMP)

### HU-COM-001 — Comunicado segmentado · C · M
**Como** Secretaria, **quero** enviar comunicado a uma turma, **para** informar apenas os interessados.
Requisitos: RF-COM-001, RF-COM-002, RF-COM-003.

```gherkin
Cenário: Confirmação de leitura
  Quando envio comunicado com confirmação de leitura à turma "5º A"
  Então responsáveis dos alunos ativos da turma recebem por e-mail e push conforme preferências
  E acompanho quem confirmou a leitura
```

### HU-IMP-001 — Importar cadastros legados · C · M
**Como** Administrador em implantação, **quero** importar alunos e responsáveis de planilha, **para** iniciar o uso sem redigitar dados.
Requisitos: RF-IMP-001, RF-IMP-002, RF-IMP-004.

```gherkin
Cenário: Linhas inválidas
  Dado planilha com 1.000 linhas, 12 com CPF inválido
  Quando executo a validação
  Então vejo pré-visualização com 988 linhas válidas e relatório das 12 rejeitadas
  E nada é gravado até eu confirmar a importação

Cenário: Origem rastreada
  Quando confirmo a importação
  Então cada registro guarda sistema e identificador de origem
```

### HU-IMP-002 — Importar saldos em aberto · C · M
**Como** Financeiro em implantação, **quero** importar as dívidas do sistema anterior, **para** receber e cobrar tudo em um só lugar.
Requisitos: RF-IMP-003, RF-IMP-004.

```gherkin
Cenário: Saldo vira parcela
  Dado aluno já cadastrado e planilha com um título de R$ 850,00 vencido
  Quando confirmo a importação
  Então a parcela aparece no Financeiro e no portal de quem paga por R$ 850,00, sem multa nem juros novos

Cenário: Responsável sem vínculo
  Dado título com CPF de quem não é responsável pelo aluno
  Quando executo a validação
  Então a linha é rejeitada

Cenário: Mesmo arquivo duas vezes
  Quando envio de novo um título já importado da mesma origem
  Então a linha é rejeitada e a dívida não duplica
```

### HU-IMP-003 — Importar matrículas em vigor · C · M
**Como** Administrador em implantação, **quero** colocar os alunos migrados nas turmas do ano em curso, **para** abrir a rematrícula sem refazer cada matrícula.
Requisitos: RF-IMP-006, RF-IMP-007, RF-IMP-004.

```gherkin
Cenário: Aluno migrado chega à rematrícula
  Dado aluno já importado e turma aberta com vaga
  Quando confirmo a importação da matrícula dele
  Então ela fica ativa, sem contrato e sem parcelas
  E o aluno aparece na campanha de rematrícula do ano seguinte

Cenário: Turma lotada
  Dado turma com uma vaga e duas linhas na planilha
  Quando executo a validação
  Então a segunda linha é rejeitada

Cenário: Conferência
  Dado uma linha rejeitada sem correção nem explicação
  Quando executo a conferência da migração
  Então ela termina com erro e mostra a linha e o motivo
```
