# Pedagógico: ocorrências (ciclo C10.2)

App `apps.pedagogical`, no schema do tenant. Faz parte do módulo contratado `academic`.

- Requisitos: RF-EAD-002; RF-POR-009 em parte (ocorrências; autorizações e reuniões seguem na R2).
- Decisão: [ADR-0054](../adr/0054-ocorrencias-com-relato-interno-e-comunicacao-em-separado.md) (Proposto).
- Modelo de dados: [dados/modulos/pedagogical.md](../dados/modulos/pedagogical.md). Dicionário: [dados/dicionario/pedagogical.md](../dados/dicionario/pedagogical.md).

## 1. O que foi entregue

| Entrega | API (`/api/v1/pedagogical/`) | Tela |
|---|---|---|
| Tipos de ocorrência, com gravidade | `occurrence-types/`, `occurrence-types/{id}/` | `/app/ocorrencias/tipos` |
| Registro e correção do relato | `students/`, `occurrences/`, `occurrences/{id}/` | `/app/ocorrencias`, `/app/professor/ocorrencias` |
| Análise: comunicar, arquivar ou cancelar | `occurrences/{id}/publish/`, `/dismiss/`, `/cancel/` | `/app/ocorrencias/{id}` |
| Ciência presencial | `occurrences/{id}/acknowledgement/` | `/app/ocorrencias/{id}` |
| Portal: leitura e ciência | `portal/students/{id}/occurrences/`, `portal/occurrences/{id}/acknowledge/` | `/portal/ocorrencias`, com chamada no Início e em Mais |
| Pendências | `occurrences/summary/` | Painel de início |

## 2. Situações

```mermaid
stateDiagram-v2
    [*] --> open: registro
    open --> open: correção do relato
    open --> published: comunicar a família
    open --> dismissed: arquivar, com motivo
    published --> cancelled: cancelar, com motivo
```

Dar ciência não muda a situação: a tela mostra "Aguardando ciência", "Ciência atrasada" ou "Família ciente".

## 3. Quem faz o quê

| Pessoa | Alcance |
|---|---|
| Professor (`occurrence.register`) | Registra para os alunos que ensina hoje; vê e corrige só os próprios registros, enquanto estão em análise |
| Direção, Orientação e Administrador (`occurrence.manage`) | Todas as ocorrências das unidades do perfil; tipos; análise; ciência presencial |
| Responsável legal do menor ou aluno maior | Ocorrências comunicadas e canceladas, sem o relato interno nem os motivos |

A unidade e a turma são as da matrícula ativa no período da data, dentro do alcance de quem registra. Sem matrícula ativa, vale a unidade do cadastro.

## 4. Regras

- **Datas:** a ocorrência não pode ser futura. A suspensão começa na data da ocorrência ou depois.
- **Textos:** relato, texto para a família, motivos e nota da ciência têm no mínimo 10 caracteres.
- **Prazo de ciência:** `pedagogical.acknowledgement_days`, 3 dias (**A VALIDAR**). Só marca atraso e gera pendência; não há sanção automática.
- **Tipo desativado:** some dos novos registros e continua nos antigos.
- **Concorrência:** a mudança de situação trava o registro; quem chega depois recebe 409 `occurrence_status_conflict`.

## 5. Avisos

`OccurrencePublished` e `OccurrenceCancelled` saem pela outbox. A categoria `occurrences` avisa, por e-mail e notificação, quem responde pelo aluno. A mensagem não traz o tipo, o texto nem a medida.

## 6. Dados pessoais

- O relato, os textos e os motivos são restritos: respostas com `Cache-Control: no-store` e auditoria só do passo.
- O relatório do titular traz o que foi comunicado. O relato interno fica de fora, com um aviso para o Encarregado avaliar.
- A eliminação apaga os textos e mantém data, tipo e medida (**A VALIDAR**, DPO e Jurídico).

## 7. Testes

`apps/pedagogical/tests/test_occurrences_api.py`, `frontend/src/components/__tests__/occurrences.test.tsx` e `e2e/aparencia.spec.ts`.
