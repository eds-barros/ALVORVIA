# ADR-0019: Usar PWA com cache apenas do app shell e fila offline restrita à chamada do professor

| Campo | Valor |
|---|---|
| Status | Aceito (Etapa 6 aprovada em 2026-12-18) |
| Data | 2026-12-18 |
| Decisores | Arquitetura, UX, Product Owner |
| Requisitos relacionados | RNF-USA-02, RF-POR-001, RF-COM-002, HU-ACA-001, ADR-0011, ADR-0013 |

## Contexto

- O portal deve ser uma PWA instalável (RNF-USA-02) e receber notificações push (RF-COM-002).
- Professores registram a chamada em sala, onde o Wi-Fi da escola costuma ser instável. Perder a chamada ou obrigar o professor a redigitar compromete a adoção.
- Guardar dados pessoais no aparelho aumenta o risco: celulares e computadores compartilhados, perda do aparelho e dados de menores.
- O BFF (ADR-0011) mantém os tokens em cookies httpOnly. Por isso, o service worker não manipula tokens.

## Decisão

1. **Service worker com cache só do app shell.** HTML, JS, CSS, fontes e ícones usam *stale-while-revalidate*, com versão por deploy.
2. **Respostas de API com dados pessoais não são cacheadas pelo service worker.** Elas recebem `Cache-Control: no-store` no BFF. Sem conexão, o portal mostra o OfflineBanner e os estados vazios adequados.
3. **Exceção única na R1: a área do professor.**
   - **Pré-carga:** quando há conexão, o app baixa para o IndexedDB as aulas do dia e da semana corrente e as listas de alunos dessas turmas-disciplina.
   - **Dados mínimos:** guarda só o id, o nome de exibição e uma marca "possui adaptação", sem texto da adaptação, saúde, CPF, contatos ou foto.
   - **Fila offline:** gravações de chamada e de conteúdo da aula entram em uma fila no IndexedDB, com `Idempotency-Key` (UUIDv7 gerado no aparelho).
   - **Sincronização:** acontece ao reconectar, por evento `online` e Background Sync quando o navegador suporta, com reenvio exponencial.
   - **Conflitos:**
     - o servidor é a fonte da verdade;
     - a frequência é gravada por (aula, aluno) com *last-write-wins* pelo `recorded_at` do aparelho;
     - gravações em etapa fechada são **rejeitadas** e aparecem ao professor com o motivo;
     - nada é descartado em silêncio.
4. **Proteções locais:**
   - os dados ficam vinculados ao `user_id` e ao tenant;
   - são apagados no logout e na troca de instituição;
   - expiram em 7 dias;
   - não são armazenados quando o usuário marca "Este aparelho é compartilhado" no login.

   O conteúdo do IndexedDB é cifrado com uma chave AES-GCM não exportável (WebCrypto). Isso protege contra cópia dos arquivos do perfil do navegador, mas **não** contra código malicioso na mesma origem, risco tratado pela CSP estrita do ADR-0011.
5. **Sessão expirada offline:** a fila é mantida. Ao reconectar, o BFF tenta renovar o token. Se não conseguir, pede login e só sincroniza quando o mesmo `user_id` entra de novo.
6. **Notas não funcionam offline na R1.** A grade de notas exige conexão, pois o salvamento é por célula e a recuperação depende de cálculo no servidor. Esse ponto será reavaliado após o piloto.

## Alternativas consideradas

| Alternativa | Prós | Contras |
|---|---|---|
| Sem offline | Simples; nenhum dado no aparelho | Chamada perdida com Wi-Fi instável; baixa adoção pelos professores |
| **Offline restrito à chamada (escolhida)** | Resolve a dor principal com o mínimo de dado local | Fila e sincronização a manter; testes em rede degradada |
| Offline-first completo (portal e backoffice) | Melhor experiência sem rede | Muito dado pessoal no aparelho; resolução de conflitos complexa em notas e financeiro; esforço incompatível com o roadmap |
| App nativo do professor | APIs de armazenamento seguro do sistema | Fora da R1; o app white label está planejado para a R4 |

## Consequências

**Positivas**

- O professor registra a chamada mesmo sem rede, e o estado de sincronização fica visível por aula.
- A exposição de dados no aparelho é mínima e tem prazo de expiração.

**Negativas / custos**

- Cerca de 0,5 a 1 sprint a mais no ciclo C5 (Squad A). Cabe na folga da trilha acadêmica, que não está no caminho crítico da Onda 1 ([roadmap §7](../roadmap.md#7-dependencias-e-caminho-critico)).
- Testes E2E com rede simulada como offline e lenta passam a fazer parte da Parte F do C5.
- **Push no iPhone exige que o usuário instale a PWA na tela de início** (iOS 16.4 ou superior). O e-mail continua como canal de reserva, e o portal mostra um guia de instalação no iOS.

**Ações decorrentes**

- Endpoints de chamada e de conteúdo aceitam o cabeçalho `Idempotency-Key` e o campo `recorded_at`, que entram no contrato da API do módulo `academic`.
- Registrar na auditoria a origem `offline_sync` e a diferença entre `recorded_at` e o horário de recebimento.

## Referências

- [Fluxo F-05](../ux/fluxos.md#f-05-chamada-e-registro-de-aula-professor)
- [Wireframe T-301](../ux/wireframes/professor.md#t-301-hoje)
