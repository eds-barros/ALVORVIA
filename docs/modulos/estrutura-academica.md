# Estrutura acadêmica (ciclo C2.1)

App `apps.curriculum`, no schema do tenant, e telas em `/app/cursos`, `/app/matrizes`, `/app/disciplinas` e `/app/salas`.

- Requisitos: RF-CAD-013 (estrutura da escola), RF-CAD-014 (estrutura do superior), RF-CAD-015 (salas).
- História: HU-CAD-007. As turmas da história entram no C2.2.
- Modelo de dados: [dados/modulos/curriculum.md](../dados/modulos/curriculum.md).
- Dicionário: [dados/dicionario/curriculum.md](../dados/dicionario/curriculum.md).
- Decisão: [ADR-0014](../adr/0014-modelo-academico-unificado.md), modelo acadêmico unificado.

## 1. O que foi entregue

| Entrega | API (`/api/v1/curriculum/`) | Requisitos |
|---|---|---|
| Curso: etapa da educação básica ou curso superior, com modalidade e código e-MEC | `programs/`, `programs/{id}/` | RF-CAD-013, RF-CAD-014 |
| Unidades que ofertam o curso; a unidade precisa ofertar o nível de ensino | `programs/{id}/units/` | RF-CAD-013 |
| Catálogo de disciplinas, com área e ementa; disciplina usada em matriz não é excluída | `subjects/`, `subjects/{id}/` | RF-CAD-013 |
| Matriz curricular versionada: rascunho, vigente e descontinuada | `curricula/`, `curricula/{id}/`, `.../activate/`, `.../retire/`, `.../new-version/` | RF-CAD-014, ADR-0014 |
| Níveis (séries, anos ou períodos) com idade de referência | `curricula/{id}/levels/`, `levels/{id}/` | RF-CAD-013 |
| Disciplinas da matriz: carga, créditos, tipo, forma de avaliação e frequência | `curricula/{id}/components/`, `components/{id}/` | RF-CAD-013, RF-CAD-014 |
| Pré-requisitos e correquisitos sem ciclos (superior) | `components/{id}/requisites/`, `requisites/{id}/` | RF-CAD-014, RN-MAT-007 (base) |
| Salas, laboratórios e espaços por unidade, com capacidade e recursos | `rooms/`, `rooms/{id}/` | RF-CAD-015 |

## 2. Ciclo de vida da matriz

```mermaid
stateDiagram-v2
    [*] --> draft: criar (versão n+1)
    draft --> draft: níveis, disciplinas, requisitos
    draft --> active: ativar (sem pendências)
    draft --> [*]: excluir rascunho
    active --> retired: descontinuar
    active --> draft: nova versão (cópia)
    retired --> draft: nova versão (cópia)
```

Regras:

- um curso tem no máximo um rascunho por vez (409 `curriculum_draft_exists`);
- só o rascunho aceita alterações (409 `curriculum_not_draft`). A matriz vigente ou descontinuada é histórico, e os alunos permanecem na versão em que ingressaram;
- mais de uma versão pode ficar vigente ao mesmo tempo, para atender turmas que ingressaram em anos diferentes. Descontinuar é decisão da gestão;
- a ativação calcula a carga horária das obrigatórias e recusa (422 `curriculum_incomplete`) quando:
  - o curso está inativo;
  - não há nível ou disciplina, ou há nível sem disciplina;
  - na educação básica, há disciplina sem série ou ano;
  - no superior, falta crédito em alguma disciplina ou há obrigatória sem período ideal;
- optativa sem período ideal e requisitos valem só para o superior.

## 3. Autorização

| Recurso | Consulta | Cadastro | Escopo |
|---|---|---|---|
| Cursos, matrizes e disciplinas | `curriculum.structure.view` | `curriculum.structure.manage` | Catálogo do tenant, como o cadastro de pessoas (ADR-0028). Incluir ou retirar unidade do curso exige a permissão de cadastro naquela unidade (403 `unit_out_of_scope`) |
| Salas | `curriculum.room.view` | `curriculum.room.manage` | Por unidade (ABAC). Fora do escopo, 404 |

Perfis: Direção e Secretaria cadastram; Professor e Orientação consultam a estrutura; Professor consulta salas. A matriz de perfis não tem linha para a estrutura acadêmica: a distribuição está **A VALIDAR**.

## 4. Telas

| Tela | Rota | Conteúdo |
|---|---|---|
| Cursos e matrizes | `/app/cursos` | Busca por código ou nome, filtros de nível e unidade, novo curso |
| Curso | `/app/cursos/{id}` | Dados, versões da matriz e unidades que ofertam |
| Matriz | `/app/matrizes/{id}` | Níveis e disciplinas agrupados, requisitos (superior), pendências para ativar e ações do ciclo de vida |
| Disciplinas | `/app/disciplinas` | Catálogo com busca, edição e exclusão |
| Salas | `/app/salas` | Salas por unidade, com recursos e acessibilidade |

## 5. Pendências e riscos

- Turmas, turma-disciplina, atribuição docente e escopo do professor: C2.2.
- No C2.2, a sala padrão de turma passa a bloquear a exclusão da sala.
- A VALIDAR: distribuição das permissões por perfil; carga horária mínima por etapa (AV-02), hoje sem validação na ativação.
