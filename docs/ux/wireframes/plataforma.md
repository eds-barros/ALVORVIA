# Wireframes — Console da Plataforma

## T-050 Tenants

```text
┌ ALVORVIA Console ─────────────────────────────────────────────── [Ana ▾] ┐
│ ▸ Tenants      │ Tenants                           [[ + Provisionar ]]   │
│ ▸ Planos       │ [Buscar nome ou CNPJ____]  [Situação ▾] [Plano ▾]       │
│ ▸ Faturas      │ ┌──────────────────┬────────┬───────┬────────┬────────┐ │
│ ▸ Suporte      │ │ Mantenedora      │ Plano  │Alunos ⓵│Situação│ Desde │ │
│ ▸ Saúde ⓶      │ ├──────────────────┼────────┼───────┼────────┼────────┤ │
│                │ │ Colégio Exemplo  │ Faixa 2│ 812/1000│● Ativo │ 03/27 │ │
│                │ │ Escola Modelo    │ Faixa 1│ 120/300 │◐ Implant.│ 09/27│ │
│                │ └──────────────────┴────────┴───────┴────────┴────────┘ │
└──────────────────────────────────────────────────────────────────────────┘
```

1. ⓵ Mostra apenas contagens, nunca dados pessoais dos tenants (perfil Superadministrador).
2. ⓶ Saúde: filas, eventos `failed` do outbox por tenant e tempo de migração.

## T-051 Provisionar instituição

```text
┌ Provisionar instituição ─────────────────────────── Etapa 2 de 4 ┐
│ ⓵ Mantenedora  ⓶ Plano e módulos  ⓷ Administrador  ⓸ Revisão   │
│                                                                  │
│ Plano          [Faixa 2 — até 1.000 alunos ativos ▾]            │
│ Módulos        [x] Núcleo e Cadastros (incluído)                 │
│                [x] Matrícula     [x] Acadêmico   [x] Financeiro  │
│                [x] Portal        [ ] Secretaria/GED (R2)         │
│ Tipo de ensino [x] Educação básica  [ ] Superior                 │
│ Subdomínio     [colegioexemplo].alvorvia.com.br  ✓ disponível    │
│                                                                  │
│ [ Voltar ]                                     [[ Continuar ]]   │
└──────────────────────────────────────────────────────────────────┘
```

Na revisão, o botão "Criar" dispara a criação assíncrona do schema. A tela mostra o progresso e, ao final, envia o convite ao administrador da instituição (HU-PLT-001).
