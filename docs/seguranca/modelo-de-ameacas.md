# Modelo de ameaças

Quem poderia atacar o ALVORVIA, por onde, e o que impede. Usa o STRIDE como roteiro. Revisar quando entrar uma integração, um perfil ou uma superfície nova.

## O que proteger

1. Dados de crianças e adolescentes, sobretudo saúde, adaptações e disputas de guarda.
2. Notas, frequência e documentos escolares: a integridade importa tanto quanto o sigilo.
3. Cobranças e a conta que recebe os pagamentos.
4. Contas de usuários e as chaves de criptografia.
5. A separação entre escolas.

## Superfícies e fronteiras

```mermaid
flowchart LR
    U[Navegador] -->|HTTPS, cookie| W[Web e BFF]
    P[Provedores] -->|webhook assinado| L[ALB e WAF]
    L --> A[API]
    W -->|rede interna, JWT| A
    A --> D[(PostgreSQL<br/>schema por escola)]
    A --> R[(Redis)]
    A --> S[(S3 privado)]
    A -->|HTTPS| P
```

Cada seta cruza uma fronteira de confiança: quem recebe confere de novo. O navegador nunca fala direto com a API nem recebe o token.

## Ameaças

| Quem e como | Tipo | O que impede | O que resta |
|---|---|---|---|
| Alguém testa senhas de responsáveis | Falsificação | Bloqueio após 5 falhas, limite por IP, resposta igual para conta inexistente | Senha já vazada em outro site (DT-17) |
| Alguém usa um computador da escola que ficou aberto | Falsificação | Sessão acaba após 12 h sem uso; "Sair" vale na hora | Sem teto de duração (A VALIDAR) |
| Responsável troca o identificador para ver outro aluno | Vazamento | Escopo por vínculo familiar; 404 fora dele | — |
| Responsável com restrição judicial tenta ver o aluno | Vazamento | Vínculo com restrição sai do escopo | Depende de a Secretaria registrar a restrição |
| Professor consulta alunos de outras turmas | Vazamento | Escopo por alocação vigente | — |
| Funcionário altera nota ou baixa e nega | Repúdio | Auditoria que não aceita alteração, com autor e motivo | O dono do banco ainda pode truncar a tabela (DT-02) |
| Usuário de uma escola tenta outra | Elevação | Escola no token conferida com o endereço; schema separado; cookie preso ao endereço | — |
| Administrador cria perfil com poder que não tem | Elevação | Só delega o que possui, com exceções nomeadas | — |
| Aviso de pagamento falso | Falsificação | Segredo no endereço e assinatura; valor diferente vai para conferência humana | Homologar com o provedor real |
| Troca da conta que recebe | Adulteração | Só o Administrador, com MFA e auditoria | Conta do Administrador comprometida |
| Arquivo malicioso enviado pela família | Adulteração | Tipo pelo conteúdo, antimalware antes do download | Varredura real só na AWS |
| Texto com script em nome ou comunicado | Adulteração | React escapa; CSP com nonce | — |
| Dependência comprometida | Adulteração | Versões travadas, auditoria semanal no CI | Falha ainda não divulgada |
| Excesso de acessos na rematrícula | Indisponibilidade | WAF, limite por IP, escala automática | Carga simultânea não medida (RNF-DES-02) |
| Equipe da plataforma acessa uma escola | Vazamento | Autorização temporária da escola, somente leitura, MFA, auditoria | Quem tem acesso à conta AWS |
| Conta AWS invadida | Todos | Cópia em cofre com trava, em outra conta (ADR-0048) | Conta secundária ainda não criada |
