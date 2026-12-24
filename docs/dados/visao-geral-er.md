# Visão Geral do Modelo de Dados

## 1. Mapa entre módulos (R1)

Linhas sólidas: FK física. Linhas tracejadas: referência por UUID entre módulos (integridade garantida pelo service dono).

```mermaid
flowchart LR
    subgraph public
        TEN[platform.Tenant]
        USR[identity.User]
        MEM[identity.TenantMembership]
    end
    subgraph tenant["schema do tenant"]
        UNIT[institution.Unit]
        AP[institution.AcademicPeriod]
        GP[institution.GradingPeriod]
        PER[people.Person]
        STU[people.Student]
        GL[people.GuardianshipLink]
        TCH[people.Teacher]
        PRG[curriculum.Program]
        CUR[curriculum.Curriculum]
        LVL[curriculum.CurriculumLevel]
        CMP[curriculum.CurriculumComponent]
        CG[curriculum.ClassGroup]
        SEC[curriculum.Section]
        ENR[enrollment.Enrollment]
        SE[enrollment.SectionEnrollment]
        LES[academic.Lesson]
        SCO[academic.Score]
        INS[finance.Installment]
        RA[access.RoleAssignment]
        DOC[documents.Document]
    end
    MEM --> USR
    MEM --> TEN
    RA --> USR
    PER --> USR
    AP --> UNIT
    GP --> AP
    STU --> PER
    TCH --> PER
    GL --> STU
    GL --> PER
    CUR --> PRG
    LVL --> CUR
    CMP --> LVL
    CG -.-> AP
    CG --> LVL
    SEC --> CMP
    SEC --> CG
    SEC -.-> AP
    ENR -.-> STU
    ENR -.-> AP
    ENR -.-> CG
    SE --> ENR
    SE -.-> SEC
    LES -.-> SEC
    SCO -.-> SE
    INS -.-> ENR
    INS -.-> PER
    PER -.-> DOC
```

## 2. Modelo acadêmico unificado

Decisão: [ADR-0014](../adr/0014-modelo-academico-unificado.md).

```mermaid
flowchart TB
    PRG["Program<br/>E: Ensino Fundamental — Anos Iniciais<br/>U: Bacharelado em Administração"]
    CUR["Curriculum (versão)<br/>Matriz 2027"]
    LVL["CurriculumLevel<br/>E: 5º ano · U: 3º período"]
    CMP["CurriculumComponent<br/>E: Matemática 5º ano (200 h)<br/>U: Cálculo I (4 créditos, 60 h)"]
    AP["AcademicPeriod<br/>E: 2027 · U: 2027.1"]
    CG["ClassGroup<br/>E: 5º A — Manhã (obrigatória)<br/>U: opcional"]
    SEC["Section (turma-disciplina)<br/>E: 5º A — Matemática (automática)<br/>U: Cálculo I — Turma 01 (oferta)"]
    ENR["Enrollment<br/>aluno + período + nível/curso"]
    SE["SectionEnrollment<br/>E: automática · U: escolhida"]
    DIA["Diário, frequência, avaliações, notas, resultado"]

    PRG --> CUR --> LVL --> CMP
    AP --> CG
    LVL --> CG
    CMP --> SEC
    CG --> SEC
    AP --> SEC
    ENR --> SE --> SEC
    SE --> DIA
    SEC --> DIA
```

| Fluxo | Escola | Universidade |
|---|---|---|
| Criar oferta do período | Criar turmas (`ClassGroup`); o service gera uma `Section` por componente do nível | Criar `Section` por disciplina ofertada (com ou sem turma-base) |
| Matricular | `Enrollment` com `class_group_id`; service gera `SectionEnrollment` para todas as seções da turma | `Enrollment` no curso; `SectionEnrollment` por disciplina escolhida, com validação de pré-requisitos, choques e créditos (RN-MAT-007) |
| Lançar diário e notas | Por `Section` | Por `Section` |
| Apurar resultado | Por `SectionEnrollment` + conselho de classe | Por `SectionEnrollment`; CR do aluno |

## 3. Ciclo de vida das entidades principais

```mermaid
stateDiagram-v2
    state "Enrollment" as E {
        [*] --> pending
        pending --> active: documentos + contrato (RN-MAT-006)
        pending --> cancelled
        active --> locked: trancamento
        locked --> active: reingresso
        active --> transferred
        active --> cancelled
        active --> completed: período encerrado
    }
```

```mermaid
stateDiagram-v2
    state "Installment" as I {
        [*] --> open
        open --> paid
        open --> waived: desconto de 100%
        waived --> open: desconto encerrado
        open --> partially_paid: pagamento parcial (R2)
        partially_paid --> paid
        open --> cancelled
        open --> renegotiated: acordo (R2)
        paid --> open: estorno (RN-FIN-007)
    }
```
