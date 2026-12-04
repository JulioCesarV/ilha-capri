# Correção de bugs + reserva do admin para qualquer unidade

**Data:** 04/12/2026 · **Tamanho:** mudança pequena/média, só código (sem alterar o banco)

## Por quê

Moradores (especialmente os mais idosos) têm dificuldade de usar o sistema.
Antes de mexer na interface, corrigimos os defeitos que geram erro ou
confusão, e damos ao admin (síndico) um jeito de reservar **por** um morador
que não consegue usar o sistema sozinho.

## Objetivos

1. **Fuso horário**: todo "hoje"/"agora" passa a usar `America/Sao_Paulo`
   (a Vercel roda em UTC; das 21h à meia-noite o sistema achava que já era
   o dia seguinte).
2. **Hora digitada**: "18" → "18:00", "9" → "09:00", "930" → "09:30",
   "9:30" → "09:30". Normalização no navegador (ao sair do campo) **e** no
   servidor. Entrada inválida (hora ou data) gera mensagem amigável, nunca
   erro 500.
3. **Sessão**: guardar também o `refresh_token` e renovar o login
   automaticamente quando o token de acesso expirar. Se a renovação falhar,
   limpar a sessão, avisar "Sua sessão expirou. Entre novamente." e o botão
   "Sair" deixa de aparecer.
4. **Unidade por lista**: as 32 unidades (101–108, 201–208, 301–308,
   401–408) viram lista de escolha no cadastro e na edição de morador pelo
   admin. O servidor rejeita qualquer valor fora da lista.
5. **Admin reserva para qualquer unidade**: só o admin vê o campo
   "Unidade" na tela de nova reserva, já preenchido com a unidade dele.
   A reserva fica com `user_id` do admin e `unit_number` da unidade
   escolhida. Morador comum continua reservando só para a própria unidade
   (o servidor ignora qualquer unidade enviada por ele).
6. **Erros menores**: mensagem de erro do cadastro em português;
   `toggle_block` não quebra com id inválido; remover a rota
   `admin_delete_usuario` (já prevista no CONTEXTO.md).

## Não objetivos

- Mudanças de interface além do necessário para os itens acima (próxima conversa).
- Conflito de reservas simultâneas (exigiria constraint no banco; risco baixo com 32 unidades).
- Sincronizar e-mail entre `profiles` e `auth.users`.

## Anti-objetivos (seria falha mesmo "funcionando")

- Perder ou alterar qualquer reserva ou cadastro existente.
- Quebrar a produção: nada vai para `main` sem teste no preview e aprovação do Julio.
- Exigir alteração de schema/RLS no Supabase.

## Restrições

- Produção ativa, com reservas reais; push para `main` = deploy automático na Vercel.
- Sem acesso de teste ao banco: testes automatizados só de funções puras;
  testes de fluxo são manuais no preview da Vercel (que provavelmente usa o
  mesmo banco de produção, então criar reserva de teste e apagá-la em seguida).

## Abordagens consideradas (escolhidas por Julio)

| Ponto | Escolhida | Alternativa descartada |
|---|---|---|
| Sessão | Renovação automática + aviso se ainda assim expirar | Só avisar e pedir novo login |
| Unidade | Lista fixa das 32 unidades | Texto livre normalizado para dígitos (erra "101A") |
| Reserva do admin | Em nome do admin, com a unidade escolhida | Em nome de um morador da unidade (falha se a unidade não tem cadastro) |

## Decisões do builder (podem ser revistas)

- **Regra dos 15 dias (decidido por Julio)**: o admin fica isento ao
  reservar, mas a reserva que ele faz **conta para a unidade escolhida**.
  Se o admin reserva o sábado 06/12 para a 101, o morador da 101 não
  consegue reservar o sábado 13/12. Isso já sai naturalmente do código
  atual (a verificação busca reservas por `unit_number`, sem olhar quem
  criou), e precisa ser preservado e coberto por teste.
  Reserva **excluída** deixa de contar (a exclusão apaga a linha do banco),
  liberando a unidade para outro sábado. Comportamento atual, a manter.
- **Admin também pode trocar a unidade ao editar uma reserva** (para corrigir engano).
- **Cadastros antigos com unidade fora da lista**: na edição pelo admin, o
  valor atual aparece como opção extra "(fora da lista)" para que salvar
  outros campos não o altere sem querer; o servidor aceita o valor atual
  ou um valor da lista. Nada é migrado automaticamente.
- **Usuário logado calculado uma vez por request** (`before_request` + `g`),
  e o `base.html` decide mostrar "Sair" por ele, não pela mera presença do
  token na sessão.
- `tzdata` entra no `requirements.txt` (garante o fuso em qualquer ambiente).
- Testes com `pytest` em `requirements-dev.txt` (não vai para produção).
- README e CONTEXTO.md atualizados ao final.

## Ponto de atenção

As políticas RLS do Supabase não estão no repositório. Se alguma política
de `reservations` exigir `unit_number` igual ao do perfil, a reserva do
admin para outra unidade será recusada pelo banco. O código trata a falha
com mensagem amigável; o teste no preview confirma.

## Entrega

Branch `fix/bugs-e-reserva-admin` → push só com autorização → teste manual
no preview da Vercel → PR → merge feito pelo Julio.
