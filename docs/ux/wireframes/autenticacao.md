# Wireframes — Autenticação

## T-001 Login

```text
┌──────────────────────────────────┐
│            [logo da escola] ⓵     │
│                                  │
│  Entrar                          │
│                                  │
│  E-mail                          │
│  [____________________________]  │
│  Senha                           │
│  [________________________] 👁   │
│                                  │
│  [[        Entrar        ]]      │
│                                  │
│  Esqueci minha senha             │
│                                  │
│  ──────────────────────────────  │
│  Privacidade · Ajuda      ⓶      │
└──────────────────────────────────┘
```

**Aparência (2026-12-27):** a tela se divide em duas. De um lado, o nome da escola sobre um amanhecer em arcos, na cor dela; do outro, só o formulário. No celular, o amanhecer vira uma faixa no topo. Vale também para recuperar senha, criar senha e aceitar convite, nos temas claro e escuro. O logo da escola ainda não é enviado ao sistema; por isso aparece o nome.

1. ⓵ No domínio do tenant, mostra o logo e a cor da instituição. No domínio genérico, mostra a marca ALVORVIA.
2. ⓶ O link de privacidade aponta para o aviso de privacidade **da instituição** (controladora, AV-01).
3. Em caso de erro, a mensagem é sempre "E-mail ou senha incorretos". Após o bloqueio, aparece "Acesso bloqueado temporariamente. Tente novamente em 15 minutos ou redefina sua senha" (RN-IAM-002).

## T-002 Código MFA

```text
┌──────────────────────────────────┐
│  Verificação em duas etapas      │
│                                  │
│  Digite o código de 6 dígitos    │
│  do seu aplicativo autenticador. │
│                                  │
│   [_] [_] [_]  [_] [_] [_]  ⓵    │
│                                  │
│  [[       Verificar      ]]      │
│                                  │
│  Usar um código de recuperação   │
└──────────────────────────────────┘
```

1. ⓵ Os campos aceitam colar o código inteiro, avançam sozinhos e têm `autocomplete="one-time-code"`.

## T-003 Escolher instituição

```text
┌──────────────────────────────────┐
│  Olá, Maria. Onde você quer      │
│  entrar?                         │
│                                  │
│  ┌────────────────────────────┐  │
│  │ [logo] Colégio Exemplo     │  │
│  │        Responsável · 2 alunos ▸│
│  └────────────────────────────┘  │
│  ┌────────────────────────────┐  │
│  │ [logo] Escola Modelo       │  │
│  │        Professora        ▸ │  │
│  └────────────────────────────┘  │
│                                  │
│  [ ] Lembrar minha escolha       │
└──────────────────────────────────┘
```

## T-005 Configurar MFA

```text
┌──────────────────────────────────────────────┐
│  Proteja sua conta                 Etapa 1/2 │
│                                              │
│  Seu perfil exige verificação em duas        │
│  etapas. ⓵                                   │
│                                              │
│  1. Instale um app autenticador              │
│  2. Leia o QR Code:     ┌────────┐           │
│                         │ QR     │           │
│                         └────────┘           │
│     Não consegue ler? Mostrar chave          │
│  3. Digite o código gerado: [______]         │
│                                              │
│  [[ Continuar ]]                             │
├──────────────────────────────────────────────┤
│  Códigos de recuperação            Etapa 2/2 │
│  Guarde em local seguro. Eles não serão      │
│  mostrados novamente.                        │
│   ABCD-1234  EFGH-5678  ... (10 códigos)     │
│  [ Baixar .txt ]  [ Copiar ]                 │
│  [x] Guardei meus códigos                    │
│  [[ Concluir ]]                              │
└──────────────────────────────────────────────┘
```

1. ⓵ O texto muda quando o MFA é opcional ("Recomendado").
