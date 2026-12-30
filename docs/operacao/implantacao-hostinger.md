# Publicação na Hostinger

| Campo | Valor |
|---|---|
| Para quê | Homologação e demonstração, **somente com dados fictícios** |
| Decisão | [ADR-0058](../adr/0058-homologacao-em-um-servidor-com-docker-compose.md) |
| Código | `infra/hostinger/` |
| Situação | Pilha testada no CI. **Ainda não publicada em um servidor real** |

Os comandos usam `<IP>` para o endereço do servidor e `teste.alvorvia.com.br` como exemplo de domínio.

## 1. Contratar

1. VPS **KVM 2** (2 vCPU, 8 GB), com servidor no **Brasil** e sistema **Ubuntu 24.04 com Docker**.
2. No seu computador, abra o PowerShell e crie uma chave de acesso, se ainda não tiver:

    ```powershell
    ssh-keygen -t ed25519
    Get-Content $HOME\.ssh\id_ed25519.pub
    ```

3. Cadastre a linha exibida como **chave SSH** no painel da Hostinger. Ela é pública. O arquivo sem `.pub` é secreto e nunca sai do computador.

## 2. Apontar o domínio

No painel do DNS, crie dois registros do tipo **A** para o IP do servidor:

| Nome | Atende |
|---|---|
| `teste` | O domínio base |
| `*.teste` | O Console e todas as escolas |

Usar `teste.` deixa o endereço principal livre para a produção. Se houver registros **AAAA** para esses nomes, apague-os, a não ser que apontem para este servidor. Confira com `nslookup console.teste.alvorvia.com.br`: precisa mostrar o IP. Pode levar algumas horas.

## 3. Preparar o servidor (uma vez)

No PowerShell, na pasta do projeto:

```powershell
scp infra/hostinger/preparar-servidor.sh root@<IP>:
ssh root@<IP> bash preparar-servidor.sh
```

O script atualiza o sistema, liga o firewall, cria o usuário `alvorvia`, agenda a cópia diária e desliga a entrada por senha, se já houver chave cadastrada. **Antes de fechar a janela,** teste em outra: `ssh alvorvia@<IP>`.

No fim, ele mostra uma chave pública. Cadastre-a no GitHub, em **Settings › Deploy keys** do repositório, **sem** permissão de escrita.

Se o painel da Hostinger tiver firewall próprio ligado, libere nele as portas 22, 80 e 443.

## 4. Primeira publicação

```bash
ssh alvorvia@<IP>
git clone git@github.com:eds-barros/ALVORVIA.git /opt/alvorvia
cd /opt/alvorvia/infra/hostinger
./configurar.sh teste.alvorvia.com.br <seu e-mail>
./publicar.sh
```

O `configurar.sh` gera as chaves no arquivo `.env`. **Guarde uma cópia dele em um cofre de senhas:** sem essas chaves, os dados cifrados de uma cópia não abrem mais.

## 5. Primeiro acesso

1. Crie a sua conta da plataforma. O comando pede e-mail e senha:

    ```bash
    docker compose exec api python manage.py createsuperuser
    ```

2. Crie a escola de demonstração:

    ```bash
    ./criar-escola.sh demo "Escola Demonstração" direcao@exemplo.com.br "Nome da Direção"
    ```

3. Abra o convite no Mailpit (seção 6) e defina a senha. O administrador configura a segunda etapa de login com um aplicativo autenticador.
4. Endereços: `https://console.teste.alvorvia.com.br` e `https://demo.teste.alvorvia.com.br`. A primeira visita a cada um demora alguns segundos, enquanto o certificado é emitido.

## 6. Ver os e-mails do sistema

Nenhum e-mail do ALVORVIA sai do servidor. Para lê-los, abra um túnel e acesse `http://localhost:8025`:

```powershell
ssh -L 8025:127.0.0.1:8025 alvorvia@<IP>
```

Os e-mails da ZapSign e do Asaas são enviados por eles e chegam de verdade. Use só endereços seus.

## 7. Dia a dia

Na pasta `/opt/alvorvia/infra/hostinger`:

| Tarefa | Comando |
|---|---|
| Publicar a última versão | `./publicar.sh` |
| Voltar a uma versão (o banco não volta) | `./publicar.sh <commit> --sem-migrar` |
| Ver a situação | `docker compose ps` |
| Ler os registros | `docker compose logs --tail 100 api` |
| Copiar agora | `./copiar.sh` |
| Testar uma cópia | `./restaurar.sh --conferir copias/<data>` |
| Voltar os dados a uma cópia | `./restaurar.sh --substituir-dados-atuais copias/<data>` |

A cópia roda às 3h15 e guarda as 7 mais novas **no próprio servidor**. Se a máquina se perder, elas se perdem junto. Para guardar uma fora, no PowerShell: `scp -r alvorvia@<IP>:/opt/alvorvia/infra/hostinger/copias/<data> .`

Confira a cópia da noite com `journalctl -t alvorvia-copia`.

## 8. Receber os avisos dos provedores

Com o endereço no ar, configure a assinatura:

1. Acrescente a chave do ambiente de testes sem deixá-la no histórico. O comando espera a chave, que não aparece na tela:

    ```bash
    read -rs ZAPSIGN_SANDBOX_TOKEN && export ZAPSIGN_SANDBOX_TOKEN
    docker compose exec -e ZAPSIGN_SANDBOX_TOKEN api python manage.py configure_signature \
      --schema t_demo --provider zapsign --token-env ZAPSIGN_SANDBOX_TOKEN
    unset ZAPSIGN_SANDBOX_TOKEN
    ```

2. Siga a página da [ZapSign](../arquitetura/integracoes/zapsign.md) para cadastrar o endereço do aviso. O [Asaas](../arquitetura/integracoes/asaas.md) é configurado na tela Financeiro › Gateway.

## 9. Quando algo falha

| Sintoma | Causa provável | O que fazer |
|---|---|---|
| Erro de certificado no navegador | DNS ainda não aponta para o servidor, porta fechada ou escola não cadastrada | Confira o `nslookup`, o firewall e `docker compose logs caddy` |
| "A migração falhou" | A versão nova não subiu; a anterior continua no ar | Leia a mensagem acima do erro. Não apague nada |
| "Há arquivos alterados no servidor" | Alguém editou um arquivo na máquina | `git status` mostra qual. Leve a mudança ao repositório |
| Construção interrompida com "Killed" | Faltou memória | `free -h`: a reserva de 4 GB precisa aparecer |

## 10. O que este ambiente não prova

Teste de carga, RPO e RTO, pentest e disponibilidade de 99,9% continuam dependendo da AWS ([produção](implantacao-em-producao.md)). **Não cadastre dados reais de alunos, responsáveis ou funcionários aqui.**
