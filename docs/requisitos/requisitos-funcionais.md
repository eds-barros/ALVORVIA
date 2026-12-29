# Requisitos Funcionais

Segmento: **C** comum · **E** escola · **U** universidade. Release: proposta preliminar (ver [README](README.md)).
Regras de negócio referenciadas estão em [regras-de-negocio.md](regras-de-negocio.md).

## 1. Plataforma SaaS (PLT)

| ID | Requisito | Seg | Rel |
|---|---|---|---|
| RF-PLT-001 | Cadastrar tenant (mantenedora) com razão social, CNPJ, plano, domínio/subdomínio e status (em implantação, ativo, suspenso, cancelado). | C | R1 |
| RF-PLT-002 | Provisionar o schema do tenant por comando de gerenciamento e por API, executando migrações e dados iniciais (perfis padrão, parâmetros). | C | R1 |
| RF-PLT-003 | Cadastrar planos com faixa de alunos ativos, módulos inclusos e limites (usuários, armazenamento). | C | R1 |
| RF-PLT-004 | Habilitar/desabilitar módulos por tenant (feature flags), refletindo imediatamente em API e menus. | C | R1 |
| RF-PLT-005 | Personalizar marca por tenant: logo, cores primária/secundária e nome de exibição. | C | R1 |
| RF-PLT-006 | Domínio próprio com emissão automática de certificado TLS. | C | R2 |
| RF-PLT-007 | Bloquear novas matrículas quando o limite de alunos ativos do plano for atingido, com alerta prévio (RN-PLT-002). | C | R1 |
| RF-PLT-008 | Conceder acesso temporário do suporte ao tenant, autorizado pelo Administrador e auditado. | C | R1 |
| RF-PLT-009 | Painel de métricas de uso por tenant (alunos ativos, usuários, armazenamento, chamadas de API). | C | R2 |
| RF-PLT-010 | Faturamento da assinatura: registro manual de faturas na R1; cobrança automatizada na R4. | C | R1/R4 |

## 2. Identidade e Acesso (IAM)

| ID | Requisito | Seg | Rel |
|---|---|---|---|
| RF-IAM-001 | Login por e-mail ou CPF e senha, com emissão de JWT (access/refresh) e revogação de refresh token. | C | R1 |
| RF-IAM-002 | MFA TOTP opcional para todos e obrigatório para perfis administrativos (RN-IAM-003). | C | R1 |
| RF-IAM-003 | Recuperação de senha por e-mail com token de uso único e expiração. | C | R1 |
| RF-IAM-004 | Identidade única entre tenants com seleção de instituição após login, quando houver vínculo com mais de uma. | C | R1 |
| RF-IAM-005 | Atribuir um ou mais perfis por usuário, com escopo de unidade. | C | R1 |
| RF-IAM-006 | Criar perfis personalizados a partir de permissões atômicas. | C | R1 |
| RF-IAM-007 | Políticas ABAC declarativas (unidade, turma, vínculo, titularidade). | C | R1 |
| RF-IAM-008 | Bloqueio temporário após tentativas de login malsucedidas (RN-IAM-002). | C | R1 |
| RF-IAM-009 | Convite de usuário por e-mail com definição de senha no primeiro acesso. | C | R1 |
| RF-IAM-010 | Encerrar sessões ativas do usuário (logout global). | C | R1 |
| RF-IAM-011 | Login social/SSO institucional (Google Workspace, Microsoft Entra ID). | C | R3 |

## 3. Núcleo e Administração (NUC)

| ID | Requisito | Seg | Rel |
|---|---|---|---|
| RF-NUC-001 | Cadastrar unidades (escola, campus, polo) com tipo de ensino: básico, superior ou ambos. | C | R1 |
| RF-NUC-002 | Cadastrar períodos letivos: ano letivo (E) ou semestre/período (U), com datas de início e fim e status (planejado, em andamento, encerrado). | C | R1 |
| RF-NUC-003 | Definir divisões do período: bimestre/trimestre (E) ou etapas avaliativas (U). | C | R1 |
| RF-NUC-004 | Calendário acadêmico por unidade: dias letivos, feriados, recessos, eventos e prazos. | C | R1 |
| RF-NUC-005 | Calcular dias letivos e carga horária prevista por período a partir do calendário (RN-NUC-002). | C | R1 |
| RF-NUC-006 | Parâmetros da instituição por chave/valor tipados, com escopo instituição ou unidade e histórico de alteração. | C | R1 |
| RF-NUC-007 | Configurar numeração de matrícula/RA (máscara e sequência por unidade/ano). | C | R1 |

## 4. Auditoria (AUD)

| ID | Requisito | Seg | Rel |
|---|---|---|---|
| RF-AUD-001 | Registrar criação, alteração (valores antes/depois) e exclusão de entidades auditáveis. | C | R1 |
| RF-AUD-002 | Registrar **consulta** a dados pessoais sensíveis (saúde, necessidades especiais, PEI, documentos). | C | R1 |
| RF-AUD-003 | Registrar autenticação: login, falha, MFA, troca de senha, logout. | C | R1 |
| RF-AUD-004 | Consultar trilha de auditoria por usuário, entidade, período e ação, com exportação. | C | R1 |
| RF-AUD-005 | Trilhas imutáveis (apenas inserção) e retenção configurável (RN-AUD-002). | C | R1 |

## 5. Cadastros (CAD)

| ID | Requisito | Seg | Rel |
|---|---|---|---|
| RF-CAD-001 | Cadastro único de **pessoa** (dados civis, CPF, documentos, contatos, endereços, foto), reutilizado por aluno, responsável, professor e funcionário. | C | R1 |
| RF-CAD-002 | Detectar duplicidade por CPF e por nome + data de nascimento (RN-CAD-001). | C | R1 |
| RF-CAD-003 | Cadastro de **aluno** com RA, situação, unidade e dados escolares anteriores. | C | R1 |
| RF-CAD-004 | Cadastro de **responsável** e **vínculo familiar** (pai, mãe, tutor legal, outro) com indicação de responsável legal, pedagógico e financeiro. | C | R1 |
| RF-CAD-005 | Exigir responsável legal para aluno menor de idade (RN-CAD-003). | C | R1 |
| RF-CAD-006 | Dados de saúde: alergias, medicamentos, plano de saúde, contatos de emergência, restrições alimentares. | C | R1 |
| RF-CAD-007 | Necessidades especiais/deficiência e adaptações pedagógicas, com acesso restrito (perfis.md, nota 3). | C | R1 |
| RF-CAD-008 | Pessoas autorizadas a buscar o aluno (E), com foto e documento. | E | R1 |
| RF-CAD-009 | Cadastro de **professor**: titulação, formação, áreas de atuação, regime de trabalho. | C | R1 |
| RF-CAD-010 | Cadastro de **funcionário**: cargo, setor, unidade de lotação. | C | R1 |
| RF-CAD-011 | Upload de documentos digitalizados com tipo, validade e versionamento em armazenamento S3 criptografado. | C | R1 |
| RF-CAD-012 | Cadastro de fornecedores (PF/PJ). | C | R2 |
| RF-CAD-013 | Estrutura acadêmica (E): segmentos, séries/anos, turmas, turnos, disciplinas/componentes curriculares e matriz por série. | E | R1 |
| RF-CAD-014 | Estrutura acadêmica (U): cursos, habilitações, matrizes curriculares versionadas, disciplinas com créditos/carga horária, pré e correquisitos, ofertas/turmas. | U | R2 |
| RF-CAD-015 | Salas, laboratórios e espaços com capacidade e recursos. | C | R1 |
| RF-CAD-016 | Anonimização de pessoa a pedido do titular, respeitando obrigações de guarda (RN-LGPD-004). | C | R1 |

## 6. Captação e Matrícula (MAT)

| ID | Requisito | Seg | Rel |
|---|---|---|---|
| RF-MAT-001 | Funil de leads (CRM): origem, etapas configuráveis, interações e conversão em candidato. | C | R2 |
| RF-MAT-002 | Processo seletivo/vestibular: inscrição, taxa, provas, classificação e convocação. | U | R2 |
| RF-MAT-003 | Processo de admissão (E): entrevista/avaliação diagnóstica e lista de espera por série. | E | R2 |
| RF-MAT-004 | Pré-matrícula online com envio de documentos e conferência pela Secretaria. | C | R1 |
| RF-MAT-005 | Efetivar matrícula vinculando aluno a período, unidade e turma (E) ou curso/matriz (U), respeitando vagas (RN-MAT-001). | C | R1 |
| RF-MAT-006 | Gerar contrato de prestação de serviços a partir de modelo e enviar para assinatura eletrônica avançada via provedor (decisão Q-09). | C | R1 |
| RF-MAT-007 | Rematrícula online condicionada a pendências financeiras e documentais (RN-MAT-003). | C | R1 |
| RF-MAT-008 | Matrícula em disciplinas por período (U), com validação de pré-requisitos, choques de horário e limite de créditos. | U | R2 |
| RF-MAT-009 | Transferência interna (turma/turno/unidade) e externa, com emissão de documentos. | C | R1 |
| RF-MAT-010 | Trancamento, cancelamento e reingresso com registro de motivo e efeitos financeiros (RN-MAT-005). | C | R1/R2 |
| RF-MAT-011 | Bolsas e descontos concedidos na matrícula, com aprovação por alçada. | C | R1 |
| RF-MAT-012 | Ao efetivar a matrícula, publicar evento de domínio `EnrollmentConfirmed` para Financeiro e Acadêmico. | C | R1 |

## 7. Acadêmico (ACA)

| ID | Requisito | Seg | Rel |
|---|---|---|---|
| RF-ACA-001 | Diário de classe: registro de aulas (data, conteúdo, carga), frequência por aluno e plano de aula. | C | R1 |
| RF-ACA-002 | Fechamento do diário por etapa com bloqueio de edição; reabertura por Coordenação com justificativa. | C | R1 |
| RF-ACA-003 | Configurar sistema de avaliação por série/curso: escala (nota numérica, conceito, parecer descritivo), etapas, pesos e fórmula de média. | C | R1 |
| RF-ACA-004 | Parecer descritivo para Educação Infantil (sem nota). | E | R1 |
| RF-ACA-005 | Lançamento de notas por avaliação, com cálculo automático de médias. | C | R1 |
| RF-ACA-006 | Recuperação (paralela, de etapa, final) e exame, conforme regra configurada. | C | R1 |
| RF-ACA-007 | Apuração de resultado final (aprovado, reprovado por nota, reprovado por frequência, em recuperação, aprovado em conselho). | C | R1 |
| RF-ACA-008 | Conselho de classe com registro de deliberações e alteração de resultado. | E | R1 |
| RF-ACA-009 | Boletim escolar (PDF) por etapa e final. | E | R1 |
| RF-ACA-010 | Histórico escolar (E) e histórico acadêmico com CR/coeficiente (U). | C | R1/R2 |
| RF-ACA-011 | Progressão parcial/dependência. | C | R2 |
| RF-ACA-012 | Grade de horários com alocação de professores e salas e detecção de conflitos (professor, sala, turma). Antecipado para o C10.4. | C | R2 |
| RF-ACA-013 | Aproveitamento de estudos e equivalência de disciplinas. | U | R2 |
| RF-ACA-014 | TCC, estágios e atividades complementares com controle de carga horária. | U | R3 |
| RF-ACA-015 | Emissão de declarações, certificados e atas a partir de modelos. | C | R2 |
| RF-ACA-016 | Diploma digital. | U | Épico separado (AV-05) |
| RF-ACA-017 | Biblioteca: acervo, empréstimo, reserva, renovação e multas. | C | R3 |
| RF-ACA-018 | Alerta de frequência abaixo do limite parametrizado para Coordenação e responsáveis. | C | R1 |
| RF-ACA-019 | Calendário de provas por turma e disciplina, publicado no portal do aluno e do responsável. | C | R1 |

## 8. EAD e Pedagógico (EAD)

| ID | Requisito | Seg | Rel |
|---|---|---|---|
| RF-EAD-001 | Integração LTI 1.3 com AVA externo: sincronizar turmas, matrículas e notas (decisão Q-12). | C | R3 |
| RF-EAD-002 | Ocorrências disciplinares com tipificação, medidas e ciência do responsável. | C | R2 |
| RF-EAD-003 | Atendimentos de orientação educacional/psicopedagógica com acesso restrito. | C | R2 |
| RF-EAD-004 | Plano Educacional Individualizado (PEI) com metas, adaptações e acompanhamento. | C | R2 |
| RF-EAD-005 | Gestão de polos EAD e avaliações presenciais. | U | R3 |

## 9. Financeiro (FIN)

| ID | Requisito | Seg | Rel |
|---|---|---|---|
| RF-FIN-001 | Planos de pagamento por série/curso/período: anuidade/semestralidade, número de parcelas e vencimentos. | C | R1 |
| RF-FIN-002 | Gerar parcelas (títulos a receber) ao consumir o evento `EnrollmentConfirmed`. | C | R1 |
| RF-FIN-003 | Descontos (pontualidade, irmãos, convênio, comercial) e bolsas com regra de acumulação (RN-FIN-003). | C | R1 |
| RF-FIN-004 | Emissão de boleto registrado e PIX (QR dinâmico) via adapter de gateway com credenciais do tenant (decisão Q-07). | C | R1 |
| RF-FIN-005 | Baixa automática por webhook do gateway e baixa manual com auditoria. | C | R1 |
| RF-FIN-006 | Cálculo de multa, juros e correção em atraso conforme parâmetros e contrato (RN-FIN-005). | C | R1 |
| RF-FIN-007 | Cartão de crédito recorrente e débito automático. | C | R2 |
| RF-FIN-008 | Régua de cobrança configurável (lembretes antes/depois do vencimento). | C | R1 |
| RF-FIN-009 | Negociação e acordos de dívida com parcelamento e quebra de acordo. | C | R2 |
| RF-FIN-010 | Contas a pagar, fluxo de caixa, conciliação bancária (OFX/CNAB), centros de custo, orçamento e DRE. | C | R2 |
| RF-FIN-011 | Emissão de NFS-e via provedor agregador (decisão Q-08). | C | R2 |
| RF-FIN-012 | Recibos e informe de pagamentos para declaração de IR. | C | R2 |
| RF-FIN-013 | Comissões e repasses (ex.: polos, captadores). | C | R3 |
| RF-FIN-014 | Ajuste financeiro automático em transferência, trancamento e cancelamento (evento de domínio). | C | R1 |

## 10. Suprimentos, Patrimônio e Expediente (SUP) — R3

| ID | Requisito | Seg | Rel |
|---|---|---|---|
| RF-SUP-001 | Almoxarifado: itens, estoque por local, entradas, saídas, requisições e estoque mínimo. Antecipado para o C10.5. | C | R3 |
| RF-SUP-002 | Compras: cotação, pedido, aprovação por alçada e recebimento. | C | R3 |
| RF-SUP-003 | Patrimônio: tombamento, transferência, depreciação, manutenção e inventário. | C | R3 |
| RF-SUP-004 | Chamados internos e manutenção predial. | C | R3 |
| RF-SUP-005 | Transporte escolar: rotas, veículos, motoristas, alunos por rota. | E | R3 |
| RF-SUP-006 | Cantina/refeitório: cardápio, créditos e consumo. | C | R3 |

## 11. Recursos Humanos (RH) — R3

| ID | Requisito | Seg | Rel |
|---|---|---|---|
| RF-RH-001 | Admissão, contratos e documentos do colaborador. | C | R3 |
| RF-RH-002 | Integração com folha de pagamento externa (exportação/importação). | C | R3 |
| RF-RH-003 | Ponto, férias e afastamentos. | C | R3 |
| RF-RH-004 | Carga horária docente atribuída × contratada. | C | R3 |
| RF-RH-005 | Avaliação de desempenho e capacitação. | C | R3 |

## 12. Comunicação (COM)

| ID | Requisito | Seg | Rel |
|---|---|---|---|
| RF-COM-001 | Comunicados segmentados (unidade, série/curso, turma, perfil) com confirmação de leitura. | C | R1 |
| RF-COM-002 | Notificações por e-mail e push (PWA). | C | R1 |
| RF-COM-003 | Preferências de notificação por usuário e canal. | C | R1 |
| RF-COM-004 | SMS e WhatsApp como módulos adicionais com bilhetagem (decisão Q-13). | C | R2 |
| RF-COM-005 | Agenda, enquetes e mural. | C | R2 |
| RF-COM-006 | Chat institucional moderado. | C | R3 |
| RF-COM-007 | Autorizações digitais (passeio, saída, uso de imagem) com aceite do responsável. | E | R2 |

## 13. Secretaria e GED (SEC) — R2

| ID | Requisito | Seg | Rel |
|---|---|---|---|
| RF-SEC-001 | Protocolos e solicitações de serviço com tipos, prazos (SLA), taxas e fluxo de atendimento. | C | R2 |
| RF-SEC-002 | GED com versionamento, metadados, temporalidade e busca. | C | R2 |
| RF-SEC-003 | Emissão automática de documentos com código de verificação de autenticidade. | C | R2 |
| RF-SEC-004 | Controle de acesso/portaria por QR Code dinâmico (decisão Q-14). | C | R3 |

## 14. Portal do Aluno e Responsáveis (POR)

| ID | Requisito | Seg | Rel |
|---|---|---|---|
| RF-POR-001 | PWA responsiva com login único e seletor de aluno (vários filhos) e de instituição. | C | R1 |
| RF-POR-002 | Consulta de notas, frequência, boletim e calendário. | C | R1 |
| RF-POR-003 | Financeiro: parcelas, segunda via de boleto, PIX copia-e-cola, histórico de pagamentos. | C | R1 |
| RF-POR-004 | Comunicados e notificações. | C | R1 |
| RF-POR-005 | Rematrícula online com assinatura de contrato. | C | R1 |
| RF-POR-006 | Atualização de dados cadastrais pelo próprio titular, sujeita a aprovação da Secretaria para campos críticos. | C | R1 |
| RF-POR-007 | Solicitação de documentos/declarações e acompanhamento de protocolos. | C | R2 |
| RF-POR-008 | Negociação de débitos online. | C | R2 |
| RF-POR-009 | Ocorrências, autorizações, agendamento de reuniões. | C | R2 |
| RF-POR-010 | Transporte, cardápio e biblioteca. | C | R3 |
| RF-POR-011 | Exercício de direitos do titular LGPD (acesso, correção, exportação, pedido de exclusão). | C | R1 |

## 15. BI e Relatórios (BI) — R3

| ID | Requisito | Seg | Rel |
|---|---|---|---|
| RF-BI-001 | Dashboards de evasão, inadimplência, desempenho, ocupação e receita sobre réplica de leitura. | C | R3 |
| RF-BI-002 | Relatórios operacionais em PDF/Excel em cada módulo (lista de alunos, frequência, inadimplentes). | C | R1+ |
| RF-BI-003 | Exportação para Educacenso (E) e Censo da Educação Superior (U) — leiautes **A VALIDAR** (AV-07). | C | R3 |
| RF-BI-004 | API de dados para integração com ferramentas externas. | C | R3 |

## 16. Importação de dados (IMP)

| ID | Requisito | Seg | Rel |
|---|---|---|---|
| RF-IMP-001 | Importar pessoas, alunos, responsáveis e vínculos via CSV/Excel com modelo padrão. | C | R1 |
| RF-IMP-002 | Área de staging com validação, pré-visualização, relatório de rejeições e confirmação. | C | R1 |
| RF-IMP-003 | Importar saldo financeiro em aberto (títulos a receber). | C | R1 |
| RF-IMP-004 | Rastrear origem do registro importado (sistema e identificador legado). | C | R1 |
| RF-IMP-005 | Importar histórico acadêmico completo. | C | R2 |
| RF-IMP-006 | Importar as matrículas em vigor, para o aluno migrado aparecer nas turmas e na rematrícula. Acrescentado na C9.4. | C | R1 |
| RF-IMP-007 | Conferir a migração: totais do sistema anterior contra o importado, com toda rejeição corrigida ou explicada. Acrescentado na C9.4. | C | R1 |

## 17. Inteligência Artificial (IA) — R4

| ID | Requisito | Seg | Rel |
|---|---|---|---|
| RF-IA-001 | Predição de risco de evasão e inadimplência com explicabilidade. | C | R4 |
| RF-IA-002 | Assistente virtual para secretaria e portal. | C | R4 |
| RF-IA-003 | Apoio à geração de planos de aula e relatórios pedagógicos. | C | R4 |
