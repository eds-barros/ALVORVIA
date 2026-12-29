# Manual do Administrador

Preparar a escola no sistema e cuidar dos acessos.

## Preparar a escola

Siga esta ordem. Cada passo depende do anterior.

1. **Escola > Unidades:** cadastre as unidades e os níveis de ensino.
2. **Escola > Períodos letivos:** crie o ano letivo, os dias da semana letivos e as etapas, com o prazo de lançamento.
3. **Pedagógico > Calendário:** cadastre feriados, recessos e eventos.
4. **Escola > Parâmetros:** confira as regras do regimento.
5. **Pedagógico > Disciplinas** e **Cursos e matrizes:** monte as matrizes curriculares.
6. **Pedagógico > Turmas:** crie as turmas, com vagas, e aloque os professores. Depois, monte o quadro em **Pedagógico > Horários**.
7. **Diários > Sistemas de avaliação:** defina como cada série é avaliada.
8. **Financeiro > Planos de pagamento:** crie um plano para cada série.
9. **Matrículas > Exigências e contrato:** defina documentos e contrato.
10. **Escola > Importação:** traga os alunos e responsáveis do sistema anterior. Depois, em **Importar matrículas**, coloque-os nas turmas.
11. **Acesso e segurança > Usuários:** convide a equipe.

Se a escola contratou o Almoxarifado, a Secretaria cadastra os locais e os itens em **Almoxarifado > Estoque**.

O detalhe do período mostra os dias letivos previstos e avisa se estiverem abaixo do mínimo configurado.

![Períodos letivos](imagens/periodos.jpg)

## Importar as matrículas do ano em curso

Use uma vez, na mudança de sistema. Os alunos e as turmas já precisam estar no ALVORVIA.

1. Abra **Escola > Importar matrículas** e baixe o **Modelo XLSX**.
2. Preencha uma linha por aluno, com o identificador dele no sistema anterior, o período e a turma.
3. Informe o mesmo **Sistema de origem** da importação de alunos e toque em **Enviar e validar**.
4. Confira as linhas rejeitadas, corrija e reenvie se preciso.
5. Toque em **Importar**. Os alunos ficam ativos nas turmas.

Essas matrículas não têm contrato nem parcelas no ALVORVIA. O que falta pagar entra por **Financeiro > Importar saldos**. Para matricular um aluno novo, use **Matrículas**, com documentos e contrato.

## Convidar um usuário

1. Abra **Acesso e segurança > Usuários** e toque em **Convidar usuário**.
2. Informe **Nome**, **E-mail** e **Perfil**.
3. Toque em **Enviar convite**. A pessoa cria a própria senha.

Um usuário pode ter mais de um perfil. O perfil pode valer para todas as unidades ou só para uma. Quando alguém sair da escola, suspenda ou revogue o acesso no mesmo dia.

![Usuários da instituição](imagens/usuarios.jpg)

## Entender os perfis

| Perfil | Para quem | Duas etapas |
|---|---|---|
| Administrador | Gestão da instituição, usuários e perfis | Obrigatória |
| Direção/Coordenação | Gestão pedagógica e aprovação de exceções | Opcional |
| Supervisão escolar | Provas, diários e calendário | Opcional |
| Secretaria | Cadastro, matrícula e documentos | Obrigatória |
| Financeiro | Planos, cobrança, baixas e inadimplência | Obrigatória |
| Professor | Diário das próprias turmas | Opcional |
| Orientação/Psicopedagogia | Saúde e adaptações | Obrigatória |
| Encarregado de dados | Pedidos de titulares e termos | Obrigatória |
| Aluno e Responsável | Portal | Opcional |

Os perfis padrão não podem ser editados. Para mudar permissões, crie um perfil em **Perfis > Novo perfil**.

![Perfis de acesso](imagens/perfis.jpg)

## Ajustar as regras da escola

Em **Escola > Parâmetros**, cada regra mostra o valor em uso e a origem. O valor da unidade vale mais que o da instituição, que vale mais que o padrão. Exemplos: frequência mínima, alertas de faltas, limite de desconto, horário de contato e página de pré-matrícula.

![Parâmetros da instituição](imagens/parametros.jpg)

> Confira os valores com o regimento da escola e com a legislação da sua rede antes de usar.

## Escolher a cor e o logotipo da escola

Toque no ícone de paleta, no alto da tela. Escolha uma das cores prontas ou qualquer outra cor. Ela vale para o cabeçalho, o menu e os botões de todos os usuários.

No mesmo menu, em **Logotipo**, toque em **Escolher arquivo** e envie uma imagem PNG, JPEG ou WEBP de até 1 MB. Ela é salva na hora e aparece na tela de entrada e no cabeçalho. Prefira uma imagem com fundo branco ou transparente e sem margens largas. Para tirar, use **Remover**.

## Consultar a auditoria

Em **Acesso e segurança > Auditoria**, veja quem fez o quê e quando. Filtre por data, ação e resultado. Os registros não podem ser alterados. **Exportar CSV** gera um arquivo e também fica registrado.

![Trilha de auditoria](imagens/auditoria.jpg)

## Autorizar o suporte

A equipe do ALVORVIA só consulta os dados da escola com a sua autorização.

1. Abra **Acesso e segurança > Acesso do suporte**.
2. Informe o e-mail do atendente, o número do chamado e o horário final. O máximo é de 72 horas.
3. Toque em **Autorizar acesso**.

O acesso é somente leitura, não permite exportar e fica registrado na auditoria.
