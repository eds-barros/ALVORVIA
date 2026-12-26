# ADR-0033: Gerar o contrato de um modelo de texto versionado e tratar a assinatura de forma assíncrona, lendo a situação no provedor

| Campo | Valor |
|---|---|
| Status | Aceito (aprovado em 2026-12-24) |
| Data | 2026-12-23 |
| Decisores | Arquitetura, Product Owner, Secretaria, Jurídico |
| Requisitos relacionados | RF-MAT-006, RN-MAT-006, HU-MAT-003, ADR-0005, ADR-0009, ADR-0012, ADR-0018 |

## Contexto

A matrícula só pode ser efetivada com os documentos conferidos e o contrato assinado (RN-MAT-006). O texto do contrato é da escola e muda a cada ano. O provedor pode ficar fora do ar, avisar duas vezes ou não avisar, e a Secretaria precisa ser alertada quando o envio falha (HU-MAT-003). O modelo de dados previa HTML com WeasyPrint para gerar os PDFs.

## Decisão

1. **Modelo em texto simples, versionado** (`documents.DocumentTemplate`), com campos `{{campo}}` de uma lista fechada e `#` para título de cláusula. Publicar cria outra versão. O ALVORVIA não fornece cláusulas.
2. **PDF com reportlab**, no lugar do WeasyPrint previsto. Dado obrigatório ausente e caractere sem fonte bloqueiam a geração, em vez de sair em branco.
3. **Chamadas ao provedor só em tarefas.** A fila é o próprio `Contract` (`next_attempt_at`), com uma varredura por minuto. O envio é tentado até 5 vezes, com espera crescente; depois fica `failed` e aparece no painel de início.
4. **O webhook só avisa.** Depois de conferir o token da URL e o HMAC, a API agenda uma consulta. A situação é sempre lida do provedor, o que torna avisos repetidos ou fora de ordem inofensivos. A cada hora, a varredura consulta os contratos em aberto e cobre avisos perdidos.
5. **O PDF assinado vira a versão 2 do mesmo documento**, e a trilha de evidências fica no contrato. O contrato só é aceito se o hash informado pelo provedor for o do PDF enviado.
6. **Papel como contingência** (`provider = "manual"`), com o arquivo digitalizado obrigatório.
7. **Situação dos documentos lida do cadastro da pessoa** enquanto a matrícula está pendente. Ao efetivar, um retrato fica em `EnrollmentDocumentCheck`; mudanças posteriores nas exigências não alteram matrículas efetivadas.
8. **Borda:** o ALB encaminha `/api/v1/webhooks/*` à API em qualquer host, porque a escola é resolvida pelo host. Nenhum outro caminho da API fica exposto nos hosts das escolas.

```mermaid
flowchart LR
    T[Modelo publicado] --> G[Gerar PDF v1] --> Q[Contract na fila]
    Q --> W[Tarefa] --> P[(Provedor)]
    P -. aviso .-> H[Webhook] --> W
    B[Varredura] --> W
    W -->|concluído e hash igual| S[PDF v2 + evidências + ContractSigned]
```

## Alternativas consideradas

| Alternativa | Prós | Contras |
|---|---|---|
| **Texto com campos + reportlab (escolhida)** | A escola edita sem conhecer HTML; sem injeção de marcação; só pacotes Python | Formatação simples; caracteres limitados às fontes padrão do PDF |
| HTML + WeasyPrint | Leiaute livre | Bibliotecas nativas (Pango) na imagem e no Windows; HTML editável por usuário exige sanitização |
| Upload de DOCX | Familiar para a escola | Conversão para PDF exige LibreOffice; campos difíceis de validar |
| Aplicar o estado que vem no webhook | Menos chamadas | Exige tratar ordem, repetição e perda de avisos |

## Consequências

- Boletins e históricos (C5) podem exigir leiaute mais rico; a escolha do gerador é reavaliada nesse ciclo.
- Nova dependência: `reportlab` (licença BSD), que traz `pillow` e `charset-normalizer`.
- **Risco aceito por prazo (2026-12-25):** o `pillow` 13.0.0 tem a CVE-2026-137940 (GHSA-rr9w-vmjp-9cg9, moderada), sem versão corrigida, e o portão `pip-audit` do CI reprova. A falha está no `ImageMath` com imagens não confiáveis; o contrato não usa imagens. O `reportlab` importa o `pillow` sempre, por isso não dá para retirá-lo. O Product Owner aprovou uma exceção no portão só para esta CVE, válida até 2027-03-31 (`security.yml`); depois disso o job volta a reprovar. Quando sair a versão corrigida, atualizar o pacote e remover a exceção.
- **Não existe adaptador real.** Só o falso está implementado, e ele é bloqueado fora de desenvolvimento e testes (`SIGNATURE_ALLOW_FAKE`). Clicksign ou ZapSign dependem da conta de sandbox (ADR-0018).
- Sem provedor ativo, a escola usa o contrato em papel.
- **A VALIDAR:** nível de assinatura e validade do contrato (AV-05); local dos dados (AV-01/E6); prazo de 15 dias para assinar; uso do nome civil.
