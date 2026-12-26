# Perfis de Usuário e Escopo de Acesso

## 1. Princípios

1. **RBAC + ABAC**: o perfil (papel) concede permissões sobre recursos; atributos restringem o alcance (unidade, turma, vínculo familiar, titularidade do dado).
2. **Menor privilégio**: nenhum perfil padrão concede acesso a dados sensíveis de saúde, necessidades especiais ou PEI, salvo quando listado explicitamente.
3. **Perfis acumuláveis**: um usuário pode ter vários perfis no mesmo tenant (ex.: professor que também é responsável) e perfis em tenants diferentes (identidade única — decisão Q-04).
4. **Perfis personalizáveis**: o Administrador da instituição pode criar perfis derivados a partir das permissões atômicas; os perfis padrão não podem ser excluídos.
5. **Escopo por unidade**: perfis administrativos são atribuídos por unidade (ou “todas as unidades”).

## 2. Perfis da plataforma (schema público)

| Perfil | Descrição | Escopo |
|---|---|---|
| **Superadministrador da plataforma** | Equipe ALVORVIA: gestão de tenants, planos, módulos e monitoramento | Todos os tenants, **sem acesso a dados pessoais** dos tenants |
| **Suporte da plataforma** | Atendimento; acesso a dados do tenant somente com autorização temporária concedida pelo Administrador da instituição, auditada | Tenant autorizado, por prazo definido |
| **Financeiro da plataforma** | Faturamento das assinaturas | Dados contratuais dos tenants |

## 3. Perfis padrão do tenant

| Perfil | Segmento | Descrição | Escopo ABAC padrão |
|---|---|---|---|
| **Administrador** | C | Gestão integral da instituição, parametrização, usuários e perfis | Unidades atribuídas |
| **Direção/Coordenação** | C | Gestão pedagógica, aprovação de exceções acadêmicas | Unidades/cursos atribuídos |
| **Supervisão escolar** | C | Calendário de provas e consulta de turmas e diários | Unidades atribuídas |
| **Secretaria** | C | Cadastros, matrícula, documentos e histórico | Unidades atribuídas |
| **Financeiro** | C | Planos de pagamento, cobrança, baixas, negociação | Unidades atribuídas |
| **Professor** | C | Diário de classe, notas, frequência, planos de aula | Turmas/disciplinas em que leciona |
| **Orientação/Psicopedagogia** | C | Ocorrências, atendimentos, PEI, acesso a dados de necessidades especiais | Unidades atribuídas |
| **Aluno** | C | Consulta da própria vida acadêmica e financeira (quando responsável financeiro de si) | Próprio registro |
| **Responsável** | E (C quando aluno menor no superior) | Consulta e ações sobre alunos vinculados | Alunos com vínculo ativo |
| **Funcionário** | C | Acesso a funcionalidades operacionais conforme permissões adicionais | Unidade de lotação |
| **Encarregado de dados** | C | Pedidos dos titulares, consentimentos e eliminação de dados (LGPD) | Todas as unidades |

> Os perfis Administrador, Secretaria, Financeiro, Professor, Aluno e Responsável são exigidos pelo escopo. Direção/Coordenação, Orientação/Psicopedagogia e Funcionário foram propostos para viabilizar as regras de LGPD e o PEI e **aprovados pelo Product Owner em 2026-12-18**. A Supervisão escolar entrou em 2026-12-25, quando o Product Owner decidiu que a Supervisora também marca provas; as demais consultas do perfil estão **A VALIDAR**, e por isso ele não aparece na matriz inicial abaixo. O Encarregado de dados entrou no C7.1, conforme a HU-CAD-008 (**A VALIDAR** com o DPO).

## 4. Matriz inicial de permissões (R1)

Legenda: **T** total · **E** escrita (criar/editar) · **L** leitura · **P** próprio/vinculado · **—** sem acesso.

| Recurso | Admin | Dir./Coord. | Secretaria | Financeiro | Professor | Orientação | Aluno | Responsável |
|---|---|---|---|---|---|---|---|---|
| Parametrização da instituição | T | L | L | — | — | — | — | — |
| Usuários e perfis | T | — | L | — | — | — | — | — |
| Calendário acadêmico | T | E | E | L | L | L | L | L |
| Cadastro de pessoas (dados gerais) | T | L | E | L | L¹ | L | P | P |
| Documentos de identificação (CPF, RG) | T | L | E | L | — | — | P | P |
| Dados de saúde/necessidades especiais | L² | L² | — | — | L³ | E | P | P |
| Vínculos familiares | T | L | E | L | — | L | P | P |
| Matrícula | T | L | E | L | — | — | P⁴ | P⁴ |
| Diário, notas e frequência | L | E⁵ | L | — | E (turmas) | L | P | P |
| Financeiro do aluno | L | — | L | E | — | — | P⁶ | P⁶ |
| Trilhas de auditoria | T | — | — | — | — | — | — | — |
| Pedidos dos titulares e consentimentos⁷ | T | — | — | — | — | — | P | P |

Notas:
1. Professor vê nome, foto e matrícula dos alunos das suas turmas.
2. Leitura auditada com justificativa obrigatória.
3. Professor vê apenas as **adaptações pedagógicas** necessárias (ex.: “necessita de tempo adicional”), não diagnóstico/CID.
4. Pré-matrícula/rematrícula online e assinatura de contrato.
5. Coordenação pode reabrir diário fechado e lançar nota em exceção, com justificativa auditada.
6. Somente o responsável financeiro (ou o aluno quando for seu próprio responsável financeiro).
7. O Encarregado de dados também tem acesso total a esta linha e leitura do cadastro de pessoas. No portal, o aluno maior pede por si, e o responsável legal, pelo menor.

A matriz completa por permissão atômica (`<módulo>.<recurso>.<ação>`) será mantida em `docs/seguranca/matriz-permissoes.md` a partir da Etapa 7.
