# ADR-0028: Cadastro único de pessoa visível em todo o tenant; escopo por unidade só nos papéis com unidade

| Campo | Valor |
|---|---|
| Status | Aceito (2026-12-19) |
| Data | 2026-12-19 |
| Decisores | Arquitetura |
| Requisitos relacionados | RF-CAD-001, RF-CAD-002, RN-CAD-001, RN-CAD-008; ADR-0006, ADR-0007 |

## Contexto

O ADR-0007 restringe o acesso por unidade (ABAC): um perfil atribuído a uma unidade só alcança os registros dela. O cadastro de pessoas é único no tenant (RN-CAD-008), e a mesma pessoa pode ser mãe de um aluno da unidade Norte e professora na unidade Sul.

`Person` não tem unidade. Os papéis `Student` e `Staff` têm. `Teacher` ainda não tem: a alocação por unidade e turma entra no C2. O vínculo de responsável herda a unidade do aluno.

A detecção de duplicidade (RN-CAD-001) precisa enxergar todas as pessoas do tenant. Se a Secretaria da unidade Norte não vir a pessoa já cadastrada pela unidade Sul, cria um segundo cadastro, e é exatamente isso que a regra quer impedir.

## Decisão

1. **Dados gerais da pessoa** (nome, documentos, contatos, endereços, contatos de emergência): quem tem `people.person.view` ou `people.person.manage` em qualquer unidade acessa a pessoa em todo o tenant. A busca e a prévia de duplicidade também.
2. **Papéis com unidade** (`Student`, `Staff`) e o que pende deles (vínculos de responsáveis, adaptações e autorizados a buscar) seguem o escopo por unidade. Fora do escopo, a resposta é 404. Criar um papel numa unidade fora do escopo devolve 403 `unit_out_of_scope`.
3. **Dados sensíveis** (saúde e necessidades especiais) exigem a permissão própria e geram auditoria a cada leitura, com justificativa obrigatória para quem só lê. O CPF e o RG saem mascarados sem `people.identity.view`.

## Alternativas consideradas

- **Pessoa visível só pelas unidades dos seus papéis.** Esconde a pessoa recém-criada, que ainda não tem papel, e quebra a detecção de duplicidade entre unidades. Também exige regra especial para professores, que não têm unidade até o C2. Rejeitada.
- **Adicionar `unit_id` à pessoa.** Contradiz o cadastro único: a mesma pessoa pertence a várias unidades. Rejeitada.

## Consequências

- Uma Secretaria restrita à unidade Norte vê os dados gerais de pessoas que só têm vínculo com a unidade Sul. Os dados sensíveis e os papéis da outra unidade continuam protegidos.
- Se a instituição exigir isolamento total entre unidades (mantenedoras com escolas independentes), a regra muda para a primeira alternativa, e a duplicidade passa a ser verificada por um serviço que devolve apenas "existe/não existe". Essa necessidade fica registrada para validação.
- A visão restrita do Professor (nota 1 de perfis.md: nome, foto e matrícula dos alunos das suas turmas) entra no C2, com as turmas.
