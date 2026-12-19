# Wireframes — Área do Professor

Celular primeiro (360 px). No desktop, as mesmas telas usam duas colunas.

## T-301 Hoje

```text
┌──────────────────────────────┐
│ Hoje · qui, 12/03     🔔  ☰ │
│ ⚠ Sem conexão. Suas aulas    │
│   de hoje estão disponíveis. │ ⓵
│                              │
│ 07:30  6º A · Matemática     │
│        ✓ Chamada feita    ▸  │
│ 08:20  6º B · Matemática     │
│        ⏳ Salvo no aparelho ▸ │ ⓶
│ 10:10  7º A · Matemática     │
│        ○ Pendente         ▸  │
│                              │
│ Pendências                   │
│ 2 aulas sem chamada (sem.)  ▸│
│ Fechamento 1º bim. em 8 dias▸│
├──────────────────────────────┤
│ ⌂ Hoje  📚 Turmas  🔔 Avisos │
└──────────────────────────────┘
```

1. ⓵ OfflineBanner (ADR-0019). As aulas do dia e as listas de alunos são pré-carregadas quando há conexão.
2. ⓶ Estado de sincronização por aula: ✓ salvo no servidor · ⏳ na fila do aparelho · ✕ rejeitado (com o motivo).

## T-302 Aula: chamada

```text
┌──────────────────────────────┐
│ ◀ 6º A · Matemática  07:30   │
│ Chamada │ Conteúdo           │
│──────────────────────────────│
│ 28 alunos · 26 P · 2 F       │
│ Toque para marcar falta ⓵    │
│ ┌──────────────────────────┐ │
│ │ Ana Beatriz Souza    [P] │ │
│ │ Bruno Lima           [F] │ │
│ │ Caio Reis  ♿ ⓶       [P] │ │
│ │ Davi Nunes           [FJ]│ │ ⓷
│ │ …                        │ │
│ └──────────────────────────┘ │
│ [[        Salvar         ]]  │
└──────────────────────────────┘
```

1. ⓵ Todos começam presentes (HU-ACA-001). Cada toque alterna P → F. Um toque longo abre "Falta justificada" (FJ), com o motivo.
2. ⓶ O ícone indica que o aluno tem adaptação pedagógica. Ao tocar, aparece só o texto da adaptação, sem diagnóstico.
3. ⓷ Leitores de tela anunciam "Davi Nunes, falta justificada, botão".

A aba **Conteúdo** tem um campo de texto, o botão "Copiar do plano de aula" e a carga horária (padrão: 1 aula).

## T-304 Grade de notas

No desktop:

```text
│ ◀ 6º A · Matemática · 1º bimestre                       Salvo automaticamente ✓          │
│ ┌──────────────────────┬────────┬────────┬────────┬───────┬───────┬──────────────────┐  │
│ │ Aluno                │ Prova 1│ Trab.  │ Prova 2│ Média │ Faltas│ Recuperação      │  │
│ │                      │ peso 4 │ peso 2 │ peso 4 │       │       │                  │  │
│ ├──────────────────────┼────────┼────────┼────────┼───────┼───────┼──────────────────┤  │
│ │ Ana Beatriz Souza    │ [8,5]  │ [9,0]  │ [7,0]  │ 8,0   │ 1     │ —                │  │
│ │ Bruno Lima           │ [4,0]  │ [6,0]  │ [5,0]  │ 4,8 ⚠ │ 6     │ [____]           │  │
│ └──────────────────────┴────────┴────────┴────────┴───────┴───────┴──────────────────┘  │
│ [ + Avaliação ]   Navegação: setas, Enter edita, Esc cancela ⓵       [ Fechar etapa ▸ ]  │
```

1. ⓵ Grade WAI-ARIA. Valores fora da escala são recusados no campo, com mensagem.

No celular, a grade vira uma lista por avaliação: o professor escolhe a avaliação e digita as notas em sequência, com teclado numérico.

## T-305 Fechar etapa

```text
┌──────────────────────────────┐
│ Fechar 1º bimestre · 6º A    │
│                              │
│ Verificação                  │
│ ✓ 40 de 40 aulas com chamada │
│ ✕ 3 notas vazias (Prova 2)  ▸│
│ ✓ Conteúdo registrado        │
│                              │
│ Resolva as pendências para   │
│ fechar.                      │
│                              │
│ Após o fechamento, alterações│
│ só com reabertura pela       │
│ coordenação.                 │
│ [[ Fechar etapa ]] (desab.)  │
└──────────────────────────────┘
```
