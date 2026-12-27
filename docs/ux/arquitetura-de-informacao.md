# Arquitetura de informação

## 1. Áreas da aplicação

Uma única aplicação Next.js (ADR-0011) com quatro áreas. O perfil ativo decide qual área é a página inicial.

| Área | Rota base | Perfis | Dispositivo principal | Navegação |
|---|---|---|---|---|
| **Console da Plataforma** | `console.alvorvia.com.br` | Superadministrador, Suporte e Financeiro da plataforma | Desktop | Barra lateral |
| **Backoffice da instituição** | `<tenant>.alvorvia.com.br/app` | Administrador, Direção/Coordenação, Secretaria, Financeiro, Orientação, Funcionário | Desktop | Barra lateral recolhível |
| **Área do Professor** | `<tenant>.alvorvia.com.br/app/professor` | Professor (e Coordenação em modo consulta) | Celular e desktop | Barra inferior no celular; barra lateral no desktop |
| **Portal** | `<tenant>.alvorvia.com.br/portal` | Aluno e Responsável | Celular (PWA instalável) | Barra inferior |

Quem tem mais de um perfil (ex.: professor que também é responsável) alterna pelo menu do usuário ("Entrar como Responsável"). Isso evita misturar a navegação de quem trabalha com a de quem consulta.

## 2. Mapa de navegação

### 2.1 Backoffice

```mermaid
flowchart TB
    H[Início<br/>painel do perfil] --- PES[Pessoas]
    H --- MAT[Matrículas]
    H --- ACA[Acadêmico]
    H --- FIN[Financeiro]
    H --- COM[Comunicação]
    H --- CFG[Configurações]

    PES --> PES1[Alunos] & PES2[Responsáveis] & PES3[Professores] & PES4[Funcionários]
    PES1 --> FICHA[Ficha do aluno<br/>abas: Dados · Família · Saúde · Documentos · Matrículas · Financeiro · Histórico · Auditoria]

    MAT --> MAT1[Pré-matrículas] & MAT2[Matrículas] & MAT3[Rematrícula<br/>campanha e acompanhamento] & MAT4[Contratos] & MAT5[Movimentações]

    ACA --> ACA1[Turmas] & ACA2[Diários] & ACA3[Fechamento de etapa] & ACA4[Conselho de classe] & ACA5[Boletins e históricos]

    FIN --> FIN1[Parcelas] & FIN2[Cobranças] & FIN3[Baixas] & FIN4[Inadimplência] & FIN5[Planos de pagamento] & FIN6[Descontos e bolsas]

    COM --> COM1[Comunicados] & COM2[Modelos]

    CFG --> CFG1[Instituição e unidades] & CFG2[Períodos e calendário] & CFG3[Estrutura curricular] & CFG4[Sistema de avaliação] & CFG5[Usuários e perfis] & CFG6[Integrações] & CFG7[Importação] & CFG8[Privacidade LGPD] & CFG9[Auditoria] & CFG10[Marca]
```

Os itens aparecem conforme as permissões do perfil e os módulos contratados (HU-PLT-002). Por exemplo, a Secretaria não vê "Financeiro > Baixas", e o Financeiro não vê a aba "Saúde".

**Categorias do menu lateral.** O mapa acima mostra o conteúdo; o menu agrupa os itens assim:

| Categoria | Itens |
|---|---|
| (sem título) | Início |
| Secretaria | Pessoas, Matrículas |
| Pedagógico | Diários, Minhas aulas, Calendário, Turmas, Ofertas, Disciplinas, Cursos e matrizes |
| Financeiro | Parcelas e cobranças, Aprovar descontos, Inadimplência, Régua de cobrança, Importar saldos |
| Comunicação | Comunicados, Meus comunicados |
| Escola | Unidades, Salas, Períodos letivos, Parâmetros, Importação |
| Acesso e segurança | Usuários, Perfis, Acesso do suporte, Auditoria, Privacidade |

Categoria sem item visível para o perfil não aparece. Todas começam abertas e podem ser fechadas; ao recarregar a página, voltam abertas. A categoria fechada que contém a página atual fica em negrito.

### 2.2 Área do Professor

```mermaid
flowchart LR
    HOJE[Hoje<br/>aulas do dia] --> AULA[Aula<br/>conteúdo + chamada]
    TUR[Minhas turmas] --> SEC[Turma-disciplina] --> DIA[Diário] & NOT[Notas] & ALU[Alunos<br/>adaptações pedagógicas]
    NOT --> FECH[Fechar etapa]
    AVI[Avisos]
```

### 2.3 Portal

```mermaid
flowchart LR
    SEL[Seletor de aluno<br/>quando há mais de um] --> INI[Início<br/>resumo e pendências]
    INI --> ACAD[Acadêmico<br/>notas · frequência · boletim · calendário]
    INI --> FINP[Financeiro<br/>parcelas · 2ª via · PIX · histórico]
    INI --> AVS[Avisos]
    INI --> MAIS[Mais<br/>rematrícula · contrato · meus dados · privacidade · notificações]
```

## 3. Contexto global

| Seletor | Onde | Regra |
|---|---|---|
| Instituição (tenant) | Após o login, se houver mais de um vínculo (HU-IAM-004); depois, no menu do usuário | A troca recarrega a aplicação no domínio do tenant |
| Unidade | Cabeçalho do backoffice | Mostra somente as unidades do escopo do perfil (RoleAssignment). A opção "Todas" existe apenas para quem tem escopo na mantenedora |
| Período letivo | Cabeçalho do backoffice e da área do professor | O padrão é o período `in_progress`. Na rematrícula, o seletor mostra o período seguinte destacado |
| Aluno (dependente) | Topo do portal | Lembra o último aluno selecionado. Os avisos mostram de qual aluno são |

O contexto fica na URL (`?unidade=` e `?periodo=`), de modo que links compartilhados abrem a mesma visão e o botão voltar funciona.

## 4. Padrão de URLs

| Padrão | Exemplo |
|---|---|
| Lista | `/app/pessoas/alunos?unidade=centro&periodo=2028` |
| Detalhe | `/app/pessoas/alunos/{id}` (UUID; nunca CPF nem matrícula na URL) |
| Aba de detalhe | `/app/pessoas/alunos/{id}/financeiro` |
| Assistente | `/app/matriculas/nova?etapa=2` |
| Portal | `/portal/{aluno_id}/financeiro` |

**Regra:** a URL nunca contém dado pessoal (CPF, nome, e-mail). Ela pode ir parar em logs, histórico do navegador ou ser compartilhada.

## 5. Busca global

- O atalho `Ctrl+K` / `⌘K` no backoffice busca alunos, responsáveis e turmas por nome, número de matrícula ou CPF completo.
- A busca por CPF exige o número completo, para impedir enumeração por prefixo.
- A busca respeita o escopo de unidade do perfil e registra a consulta em auditoria quando usa CPF.
- Os resultados vêm em grupos: alunos, responsáveis e equipe, turmas e páginas do sistema, com até seis itens por grupo. As páginas são as do menu do próprio usuário, e a grafia sem acento também encontra.
- O resultado não mostra CPF nem telefone. Quem precisa deles abre o cadastro.
- O termo vai no corpo da requisição (`POST`), nunca na URL.
