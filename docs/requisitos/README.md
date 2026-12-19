# Requisitos — Índice

| Campo | Valor |
|---|---|
| Etapa | 2 — Requisitos |
| Versão | 1.0.0 |
| Data | 2026-12-18 |
| Status | Aprovado em 2026-12-18 |
| Base | [Descoberta aprovada](descoberta.md) |

## Documentos

| Documento | Conteúdo |
|---|---|
| [descoberta.md](descoberta.md) | Perguntas, decisões e premissas da Etapa 1 |
| [perfis.md](perfis.md) | Perfis de usuário (atores), escopo de acesso e matriz inicial de permissões |
| [requisitos-funcionais.md](requisitos-funcionais.md) | Requisitos funcionais por módulo, com segmento (Comum/Escola/Universidade) e release |
| [regras-de-negocio.md](regras-de-negocio.md) | Regras de negócio numeradas, parâmetros configuráveis e itens A VALIDAR |
| [requisitos-nao-funcionais.md](requisitos-nao-funcionais.md) | Requisitos não funcionais mensuráveis |
| [historias-de-usuario.md](historias-de-usuario.md) | Histórias de usuário com critérios de aceite (Gherkin) para o MVP |
| [rastreabilidade.md](rastreabilidade.md) | Matriz requisito → história → código → teste |
| [../glossario.md](../glossario.md) | Glossário do domínio |

## Convenções de identificação

| Prefixo | Significado | Exemplo |
|---|---|---|
| `RF-<MÓD>-NNN` | Requisito funcional | `RF-CAD-004` |
| `RN-<MÓD>-NNN` | Regra de negócio | `RN-ACA-010` |
| `RNF-<CAT>-NN` | Requisito não funcional | `RNF-SEG-03` |
| `HU-<MÓD>-NNN` | História de usuário | `HU-MAT-002` |
| `AV-NN` | Item a validar com especialista | `AV-02` |

Códigos de módulo: `PLT` Plataforma SaaS · `NUC` Núcleo e Administração · `IAM` Identidade e acesso · `AUD` Auditoria · `CAD` Cadastros · `MAT` Captação e Matrícula · `ACA` Acadêmico · `EAD` EAD e Pedagógico · `FIN` Financeiro · `SUP` Suprimentos/Patrimônio · `RH` Recursos Humanos · `COM` Comunicação · `SEC` Secretaria e GED · `POR` Portal · `BI` BI e Relatórios · `IA` Inteligência Artificial · `IMP` Importação de dados.

Segmento: **C** comum · **E** específico de escola (educação básica) · **U** específico de universidade (educação superior).

Release (proposta preliminar; consolidada no [Roadmap](../roadmap.md), que prevalece em caso de divergência):

| Release | Conteúdo |
|---|---|
| **R1 (MVP)** | Fundação, Plataforma (onboarding), Núcleo, IAM, Auditoria, Cadastros, Matrícula, Acadêmico básico, Financeiro essencial, Portal (consulta), Comunicação (e-mail/push), Importação |
| **R2** | Financeiro completo, Secretaria/GED, Comunicação ampliada, Acadêmico superior |
| **R3** | Suprimentos/Patrimônio, RH, BI e regulatórios, EAD/LTI |
| **R4** | IA, cobrança automatizada da Plataforma, white label mobile |
