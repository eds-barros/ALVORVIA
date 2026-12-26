# Documentos e telas de pessoas (ciclo C1C.3)

Apps `apps.documents` e `apps.people`, no schema do tenant, e telas em `/app/pessoas`.

- Requisitos: RF-CAD-011; telas de RF-CAD-001 a 010.
- Histórias: HU-CAD-006 e as telas de HU-CAD-001 a 005.
- Modelo de dados: [dados/modulos/documents.md](../dados/modulos/documents.md) e [dados/modulos/people.md](../dados/modulos/people.md).
- Decisão: [ADR-0029](../adr/0029-upload-pelo-backend-e-download-pre-assinado.md) (aceito).

## 1. O que foi entregue

| Entrega | API | Requisitos |
|---|---|---|
| Serviço `documents`: documento com dono genérico, versões imutáveis com SHA-256, tipo pelos bytes, limite de tamanho | interno (`apps.documents.interfaces`) | RF-CAD-011 |
| Armazenamento S3 com SSE-KMS (produção) ou em disco (local e testes) | `/api/v1/documents/files/<token>/` (só local) | ADR-0012, ADR-0029 |
| Verificação antimalware pela etiqueta do GuardDuty; download só de versão `clean` | tarefa `scan_version` | ADR-0029 |
| Documentos da pessoa: tipo, número, emissão, validade, situação (pendente, verificado, rejeitado) | `/people/{id}/documents/`, `/people/documents/{id}/` | HU-CAD-006 |
| Nova versão (volta a pendente), conferência e download auditado | `.../versions/`, `.../review/`, `.../download/` | HU-CAD-006 |
| Foto da pessoa (só imagem) | `/people/{id}/photo/` | RF-CAD-001 |
| Telas: lista e busca, nova pessoa com alerta de duplicidade, ficha em abas (dados, contatos, aluno, saúde, professor, funcionário, documentos) | `/app/pessoas` | RF-CAD-001 a 011 |

## 2. Regras de acesso aos documentos

| Tipo | Ver | Enviar e conferir |
|---|---|---|
| Laudo médico | `people.health.view`; quem só lê informa justificativa | `people.health.manage` |
| Demais | `people.identity.view` | `people.person.manage` |

O documento citado por uma restrição judicial ou por um registro de saúde não pode ser excluído (409 `document_in_use`). A anonimização apaga a foto e os documentos de laudo, comprovante de endereço, vacinação e outros; sem registro a manter, apaga todos. Desde o C7.1, o arquivo também sai do armazenamento (`purge_document`).

## 3. Fluxo

```mermaid
stateDiagram-v2
    [*] --> pending: envio
    pending --> clean: verificação
    pending --> infected: verificação
    clean --> verified: conferência
    clean --> rejected: conferência
    rejected --> pending: nova versão
    verified --> pending: nova versão
```

## 4. Pendências e riscos

- Terraform (`modules/storage`): bucket com SSE-KMS e plano do GuardDuty Malware Protection for S3. A API recebe `DOCUMENTS_BUCKET`, `DOCUMENTS_REGION` e `DOCUMENTS_KMS_KEY_ID` e pode ler as etiquetas dos objetos.
- Ainda não aplicado em conta AWS: o primeiro `apply` em dev confirma o plano do GuardDuty.
- `DocumentTemplate` (modelos para PDF) entrou na C4.2, com o contrato da matrícula ([matricula.md](matricula.md)).
- A VALIDAR: limite de 8 MB; prazo de guarda dos documentos mantidos (AV-09); antimalware de produção (GuardDuty).
