# Fluxos de navegação (R1)

Cada fluxo indica as histórias de usuário (HU) que cobre. As telas citadas (T-xxx) estão no [inventário](inventario-de-telas.md).

## F-01 Login, MFA e seleção de instituição

HU-IAM-001, HU-IAM-002, HU-IAM-003, HU-IAM-004.

```mermaid
flowchart TD
    A[T-001 Login<br/>e-mail + senha] -->|credenciais inválidas| A1[Mensagem genérica<br/>sem revelar se o e-mail existe] --> A
    A -->|ok| B{MFA exigido<br/>pelo perfil ou ativado?}
    B -->|sim| C[T-002 Código TOTP<br/>ou código de recuperação]
    B -->|não| D
    C -->|ok| D{Mais de um<br/>vínculo ativo?}
    A -->|5 falhas em 15 min| L[Bloqueio temporário · RN-IAM-002<br/>e aviso ao titular]
    D -->|sim| E[T-003 Escolher instituição]
    D -->|não| F
    E --> F{Perfil principal}
    F -->|Professor| P[T-301 Hoje]
    F -->|Aluno/Responsável| R[T-401 Início do portal]
    F -->|demais| G[T-101 Início do backoffice]
    A -.->|Esqueci a senha| S[T-004 Recuperação<br/>link por e-mail com validade curta]
```

**Obrigatoriedade de MFA (RN-IAM-003):** o MFA é obrigatório para Administrador, Secretaria, Financeiro, Orientação e perfis da plataforma, e opcional para os demais. A configuração no primeiro acesso usa QR Code e 10 códigos de recuperação, mostrados uma única vez.

## F-02 Cadastro de aluno com responsável

HU-CAD-001, HU-CAD-002, HU-CAD-003, HU-CAD-004, HU-CAD-006.

```mermaid
flowchart TD
    A[T-110 Lista de alunos] --> B[Novo aluno]
    B --> C[T-111 Etapa 1 · Dados pessoais<br/>CPF verificado ao sair do campo]
    C -->|CPF já existe| C1[Oferece abrir o cadastro existente]
    C --> D{Menor de idade?}
    D -->|sim| E[Etapa 2 · Família<br/>pelo menos um responsável legal obrigatório<br/>buscar pessoa existente ou criar]
    D -->|não| F
    E --> F[Etapa 3 · Contatos e endereço<br/>CEP preenche o endereço]
    F --> G[Etapa 4 · Saúde e necessidades especiais<br/>opcional, aviso de dado sensível]
    G --> H[Etapa 5 · Documentos<br/>upload opcional]
    H --> I[Revisão] --> J[Salvar]
    J --> K[T-112 Ficha do aluno<br/>ação sugerida: Matricular]
```

O rascunho é salvo a cada etapa. Ao sair do assistente, ele fica em "Cadastros em andamento" na lista.

## F-03 Matrícula pela secretaria

HU-MAT-002, HU-MAT-003, HU-MAT-006 e o evento `EnrollmentConfirmed`.

```mermaid
flowchart TD
    A[T-112 Ficha do aluno ou T-120 Matrículas] --> B[T-121 Nova matrícula]
    B --> C[1 · Período, unidade, série e turma<br/>vagas mostradas por turma]
    C -->|turma lotada| C1[Bloqueio com sugestão de outras turmas<br/>RN-MAT-001]
    C --> D[2 · Responsável financeiro<br/>entre os vínculos do aluno]
    D --> E[3 · Plano de pagamento e descontos/bolsas<br/>desconto acima da alçada → pendente de aprovação]
    E --> F[4 · Documentos exigidos<br/>conferir ou dispensar com justificativa]
    F --> G[5 · Revisão<br/>prévia das parcelas e do contrato]
    G --> H[Confirmar matrícula]
    H --> I[Matrícula ativa<br/>evento EnrollmentConfirmed]
    I --> J[Parcelas geradas pelo Financeiro]
    I --> K[Contrato enviado para assinatura<br/>T-124 status do contrato]
    K -->|assinado| L[Contrato arquivado no S3]
    K -->|recusado ou expirado| M[Alerta na fila da secretaria<br/>reenviar ou registrar assinatura manual]
```

## F-04 Rematrícula online pelo portal

HU-MAT-004, HU-MAT-003, RF-POR-005 e RN-MAT-003. **É a jornada crítica da Onda 1.**

```mermaid
flowchart TD
    A[Push/e-mail: rematrícula aberta] --> B[T-401 Início do portal<br/>cartão Rematrícula 2028]
    B --> C[T-420 Rematrícula · verificação]
    C --> D{Pendências?}
    D -->|débito e bloqueio parametrizado| D1[Mostra parcelas em aberto<br/>pagar via PIX ou falar com a escola]
    D1 -->|pago e baixado| C
    D -->|documento pendente| D2[Enviar documento pelo portal]
    D2 --> C
    D -->|nenhuma| E[T-421 Confirmar dados<br/>aluno, responsáveis e endereço<br/>alterações críticas vão para aprovação]
    E --> F[T-422 Turma/turno de interesse e plano de pagamento]
    F --> G[T-423 Resumo<br/>valores, parcelas e contrato em PDF]
    G --> H[Aceitar e assinar]
    H --> I[Provedor de assinatura<br/>autenticação por SMS/WhatsApp]
    I -->|assinado| J[T-424 Concluído<br/>status: aguardando confirmação da escola<br/>ou confirmada automaticamente, se parametrizado]
    I -->|abandonou| K[Lembrete em 48 h pela régua]
```

**A VALIDAR com o piloto:** se a rematrícula online é confirmada automaticamente ou depende de aprovação da secretaria. A turma pode ser escolhida pelo responsável ou definida pela escola.

## F-05 Chamada e registro de aula (professor)

HU-ACA-001 e ADR-0019 (tolerância a falta de conexão).

```mermaid
flowchart TD
    A[T-301 Hoje<br/>aulas do dia, pré-carregadas] --> B[T-302 Aula<br/>todos presentes por padrão]
    B --> C[Tocar no aluno para marcar falta<br/>ou falta justificada]
    C --> D[Conteúdo da aula<br/>texto ou cópia do plano]
    D --> E[Salvar]
    E --> F{Online?}
    F -->|sim| G[Salvo ✓]
    F -->|não| H[Salvo no aparelho ⏳<br/>sincroniza ao reconectar]
    H --> I{Sincronizou?}
    I -->|ok| G
    I -->|etapa fechada no servidor| J[Aviso: pedir reabertura à coordenação]
```

## F-06 Notas e fechamento de etapa

HU-ACA-002, HU-ACA-003, HU-ACA-004 e RF-ACA-002.

```mermaid
flowchart TD
    A[T-303 Turma-disciplina] --> B[T-304 Grade de notas<br/>avaliações da etapa em colunas]
    B --> C[Digitar notas<br/>salvamento automático por célula]
    C --> D[Média calculada ao vivo<br/>alunos abaixo da média destacados]
    D --> E[T-305 Fechar etapa<br/>lista de pendências: aulas sem chamada, notas vazias]
    E -->|pendências| B
    E -->|ok| F[Etapa fechada · edição bloqueada]
    F --> G[Coordenação: T-140 acompanha o fechamento por turma]
    G -->|reabrir com justificativa| B
    F --> H[Boletins da etapa disponíveis no portal]
```

## F-07 Responsável: 2ª via e PIX

HU-POR-001, HU-POR-002 e HU-FIN-002.

```mermaid
flowchart LR
    A[T-401 Início<br/>cartão: próxima parcela] --> B[T-410 Financeiro]
    B --> C[T-411 Parcela]
    C --> D[Copiar PIX copia e cola<br/>ou ver QR Code]
    C --> E[Baixar boleto PDF]
    D --> F[Pagamento no banco] --> G[Webhook do gateway<br/>baixa automática]
    G --> H[Push: pagamento confirmado<br/>parcela marcada como Paga]
```

Para parcela vencida, a tela mostra o valor atualizado com encargos calculados na hora da consulta (não guardados de antemão) e emite uma nova cobrança.

## F-08 Comunicado segmentado

HU-COM-001.

```mermaid
flowchart LR
    A[T-160 Comunicados] --> B[Novo comunicado]
    B --> C[Público: unidade, série, turma ou perfil<br/>contagem de destinatários ao vivo]
    C --> D[Texto, anexos e exigência de ciência]
    D --> E[Pré-visualização portal/e-mail] --> F[Enviar agora ou agendar]
    F --> G[T-161 Acompanhamento<br/>entregues, lidos, ciência pendente]
```

## F-09 Importação de dados legados

HU-IMP-001.

```mermaid
flowchart TD
    A[T-180 Importação] --> B[Baixar modelo da planilha]
    B --> C[Enviar arquivo CSV/XLSX]
    C --> D[Validação em staging]
    D --> E[T-181 Relatório<br/>válidos · com aviso · rejeitados por linha]
    E -->|corrigir| C
    E --> F[Confirmar importação dos válidos]
    F --> G[Processamento assíncrono<br/>notificação ao concluir]
```

## F-10 Direitos do titular (LGPD)

HU-POR-004 e HU-CAD-008.

```mermaid
flowchart TD
    A[T-430 Portal · Privacidade] --> B{Pedido}
    B -->|Acesso/exportação| C[Solicitação registrada<br/>prazo exibido]
    B -->|Correção| D[Formulário de correção]
    B -->|Exclusão/anonimização| E[Aviso: dados com guarda obrigatória serão mantidos<br/>prazos A VALIDAR · AV-09]
    C & D & E --> F[T-190 Fila LGPD no backoffice<br/>Encarregado ou Administrador]
    F --> G[Atender: relatório, eliminação ou resposta] --> H[Titular notificado<br/>arquivo disponível por tempo limitado]
```

Pedidos recebidos no balcão, por telefone ou e-mail entram pela própria fila. Implementado no C7.1 ([privacidade.md](../modulos/privacidade.md)).
