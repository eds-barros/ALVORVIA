# ADR-0034: Receber a pré-matrícula em página pública com protocolo e código, e a rematrícula por campanha no portal

| Campo | Valor |
|---|---|
| Status | Aceito (aprovado em 2026-12-24) |
| Data | 2026-12-24 |
| Decisores | Arquitetura, Product Owner, Secretaria, Encarregado (DPO) |
| Requisitos relacionados | RF-MAT-004, RF-MAT-007, RN-MAT-003, RN-MAT-004, HU-MAT-001, HU-MAT-004, ADR-0019, ADR-0032, ADR-0033 |

## Contexto

A família de um candidato ainda não tem usuário no ALVORVIA, mas precisa enviar dados e documentos e acompanhar a análise. A família de um aluno atual já tem acesso ao portal e deve renovar a matrícula sem ir à Secretaria. O formulário público recebe dados pessoais de crianças e fica exposto a abuso.

## Decisão

1. **Pré-matrícula sem login**, em `/pre-matricula`, só nas unidades com o parâmetro `enrollment.online_pre_enrollment` ligado (desligado por padrão).
2. **Protocolo e código de acesso** identificam o pedido. Só o SHA-256 do código é guardado. Os dois vão sempre no corpo da requisição, nunca na URL. Código errado e protocolo inexistente dão a mesma resposta (404).
3. **A resposta pública não revela** se a pessoa já existe no cadastro nem quantas vagas restam. Há limite de 30 requisições por minuto por IP.
4. **O pedido fica em tabela própria** (`PreEnrollment`), fora do cadastro de pessoas, e **não reserva vaga**. O cadastro só muda na conversão, feita pela Secretaria em uma única transação. Registro existente é reaproveitado com confirmação e nunca é alterado.
5. **Expurgo diário:** rascunhos após 7 dias; pedidos decididos após 90 dias.
6. **Rematrícula por campanha** (`ReEnrollmentCampaign`), por unidade, período de origem, período de destino e prazo. O pedido do responsável financeiro cria uma `Enrollment` pendente, com vaga reservada pela mesma regra da C4.1. Não há tabela paralela de pedidos.
7. **Série proposta = mesma sequência + 1 no mesmo curso.** É uma proposta: o resultado final do aluno só existe a partir do C5, e a escola confere antes de efetivar.
8. **Bloqueio por débito por uma porta** (`FinancialStandingPort`, em `core`). Enquanto não houver módulo financeiro (C6), a porta não tem adaptador e o bloqueio não produz efeito.

```mermaid
flowchart LR
    subgraph Candidato
        F[Página pública] --> PE[PreEnrollment]
    end
    PE -->|Secretaria converte| M[Enrollment pendente]
    subgraph Aluno atual
        P[Portal] --> C{Campanha aberta?}
    end
    C -->|sim, sem bloqueio| M
    FP[(FinancialStandingPort<br/>C6)] -.-> C
    M --> E[Documentos + contrato] --> A[Efetivação manual]
```

## Alternativas consideradas

| Alternativa | Prós | Contras |
|---|---|---|
| **Página pública com protocolo e código (escolhida)** | Sem criar conta; baixo atrito; nada entra no cadastro antes da análise | A família precisa guardar o código; quem o perde refaz o pedido |
| Exigir conta com e-mail confirmado | Recuperação do acesso; identidade mais forte | Contas de quem nunca se matricula; mais dados pessoais guardados |
| Gravar direto em `people` como candidato | Sem etapa de conversão | Dados não conferidos e duplicados no cadastro único |
| Rematrícula automática para todos | Menos trabalho | Reserva vaga e gera contrato sem manifestação da família |

## Consequências

- A Secretaria vê os pedidos no painel de início e na fila; **nenhum e-mail é enviado**.
- O link com protocolo não é compartilhável por URL; é o preço de manter o código fora de logs e do histórico.
- O expurgo apaga os dados do pedido; a exclusão do arquivo é lógica, como na política atual de documentos.
- Só menores de idade entram pela página pública. Adultos procuram a Secretaria.
- **A VALIDAR:** prazos de expurgo (AV-09); texto de ciência do formulário e base legal (DPO); escolha da turma pela família (UX-Q02); efetivação manual (UX-Q01); limites legais do bloqueio por débito (AV-08).
