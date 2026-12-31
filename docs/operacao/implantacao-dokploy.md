# Publicação no Dokploy

| Campo | Valor |
|---|---|
| Para quê | Homologação e demonstração, **somente com dados fictícios** |
| Decisão | [ADR-0058](../adr/0058-homologacao-em-um-servidor-com-docker-compose.md) |
| Código | `infra/dokploy/` |
| Exemplo | `alvorvia.exemplo.com.br`: troque pelo domínio real em todos os passos |
| Situação | Pilha testada no CI. **Ainda não publicada no servidor** |

## 1. Antes de começar

- **Memória:** o sistema usa cerca de 1 GB parado, e a construção precisa de mais. Confira no painel se há pelo menos 4 GB livres. O servidor é dividido com outros sistemas: uma construção sem memória pode derrubá-los.
- **Disco:** pelo menos 15 GB livres.
- **DNS:** `console.`, `demo.` e `emails.` do domínio escolhido precisam apontar para o servidor. Confira com `nslookup`.

## 2. Gerar as chaves

No PowerShell, na pasta do projeto:

```powershell
& "C:\Program Files\Git\bin\bash.exe" infra/dokploy/gerar-variaveis.sh alvorvia.exemplo.com.br
notepad infra\dokploy\.env
```

**Guarde uma cópia desse conteúdo em um cofre de senhas.** Sem essas chaves, os dados cifrados de uma cópia não abrem mais. Não troque nenhuma depois da primeira publicação.

## 3. Criar o serviço no painel

1. **Create Project**, com o nome `ALVORVIA`.
2. **Create Service › Compose**, do tipo **Docker Compose** (não use Stack).
3. Em **Provider**, escolha **GitHub** (ou **Git**, com o endereço do repositório) e preencha:

    | Campo | Valor |
    |---|---|
    | Repositório | `eds-barros/ALVORVIA` |
    | Branch | `main` |
    | Compose Path | `./infra/dokploy/docker-compose.yml` |

4. Desligue o **Autodeploy**: a publicação tira o sistema do ar por alguns instantes e deve ter hora escolhida.
5. Em **Environment**, cole o conteúdo do `.env` e salve.
6. Deixe **Isolated Deployment** e **Randomize** desligados.

## 4. Cadastrar os endereços

Na aba **Domains**, crie um domínio por linha, todos com **HTTPS** ligado e certificado **Let's Encrypt**:

| Endereço | Serviço | Porta |
|---|---|---|
| `console.alvorvia.exemplo.com.br` | `alvorvia-entrada` | 8080 |
| `demo.alvorvia.exemplo.com.br` | `alvorvia-entrada` | 8080 |
| `emails.alvorvia.exemplo.com.br` | `alvorvia-emails` | 8025 |

Cada escola nova precisa de uma linha igual à de `demo` e de uma nova publicação.

## 5. Publicar

Clique em **Deploy**. A primeira vez demora mais, porque constrói tudo. A ordem é: construir, copiar o banco, migrar e trocar os contêineres. Se a migração falhar, a versão nova não sobe.

`alvorvia-migrar` e `alvorvia-copia-previa` aparecem como **encerrados** depois da publicação. É o esperado.

## 6. Primeiro acesso

No painel, abra o terminal do contêiner `alvorvia-api` e entre na pasta do sistema com `cd /app` (o terminal do Dokploy abre em `/`):

1. Crie a sua conta da plataforma. O comando pede e-mail e senha:

    ```bash
    python manage.py createsuperuser
    ```

2. Crie a escola de demonstração:

    ```bash
    python manage.py create_demo_tenant demo "Escola Demonstração" direcao@exemplo.com.br "Nome da Direção"
    ```

3. Preencha a escola com dados fictícios: 60 alunos em 5 turmas, notas, chamada, mensalidades, contas a pagar, estoque e uma matrícula pronta para assinar. O e-mail deve ser **seu**: é ele que recebe o contrato de teste da ZapSign.

    ```bash
    python manage.py fill_demo_tenant demo voce@exemplo.com.br
    ```

    O comando só aceita escola sem unidades cadastradas e não mistura dados. Ele também convida uma professora e uma responsável, sem criar senha.

4. Abra `https://emails.alvorvia.exemplo.com.br` com o usuário e a senha de `EMAILS_ACESSO` e siga o convite. O administrador configura a segunda etapa de login com um aplicativo autenticador.

Nenhum e-mail do ALVORVIA sai do servidor. Os da ZapSign e do Asaas são enviados por eles e chegam de verdade: use só endereços seus.

## 7. Dia a dia

| Tarefa | Como |
|---|---|
| Publicar a última versão | **Deploy** |
| Voltar a uma versão (o banco não volta) | Reverta o commit no GitHub e publique |
| Ler os registros | Aba **Logs** |

No terminal do contêiner `alvorvia-copias`:

| Tarefa | Comando |
|---|---|
| Ver as cópias | `copias listar` |
| Copiar agora | `copias agora` |
| Testar uma cópia | `copias conferir <nome>` |
| Voltar os dados a uma cópia | `copias substituir-dados-atuais <nome>` |

A cópia roda todo dia às 3h15 (Brasília) e antes de cada migração. Ficam as 7 mais novas de cada tipo, **no próprio servidor**: se a máquina se perder, elas se perdem junto. Ao apagar o serviço no painel, **não marque a opção de apagar os volumes**.

## 8. Receber os avisos dos provedores

Com o endereço no ar, siga a página da [ZapSign](../arquitetura/integracoes/zapsign.md). No terminal de `alvorvia-api`, a chave é lida sem aparecer na tela:

```bash
bash -c 'cd /app && read -rs ZAPSIGN_SANDBOX_TOKEN && export ZAPSIGN_SANDBOX_TOKEN && python manage.py configure_signature --schema t_demo --provider zapsign --token-env ZAPSIGN_SANDBOX_TOKEN'
```

O comando também cadastra o aviso na conta da ZapSign. Para testar: **Matrículas › Aurora Exemplo da Assinatura › Enviar para assinatura eletrônica**, assine pelo e-mail recebido e confira a situação na mesma tela.

O [Asaas](../arquitetura/integracoes/asaas.md) é configurado na tela Financeiro › Gateway.

## 9. Quando algo falha

| Sintoma | Causa provável | O que fazer |
|---|---|---|
| "cole as variáveis na aba Environment" | Falta uma variável | Seção 2, e salve antes de publicar |
| `alvorvia-migrar` com erro | A migração falhou | Leia o registro dele. Não apague nada |
| Página 404 do Traefik | Domínio não cadastrado, ou cadastrado depois da última publicação | Seção 4, e publique de novo |
| Aviso de certificado | Let's Encrypt ainda não emitiu | Aguarde alguns minutos; depois, veja o registro do Traefik |
| Construção interrompida com "Killed" | Faltou memória | Seção 1 |

## 10. O que este ambiente não prova

Teste de carga, RPO e RTO, pentest e disponibilidade de 99,9% continuam dependendo da AWS ([produção](implantacao-em-producao.md)). **Não cadastre dados reais de alunos, responsáveis ou funcionários aqui.**
