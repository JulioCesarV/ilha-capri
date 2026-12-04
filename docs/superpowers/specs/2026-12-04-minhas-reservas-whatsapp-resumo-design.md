# "Minhas reservas", aviso no WhatsApp e resumo do mês

**Data:** 04/12/2026 · **Tamanho:** mudança pequena/média, só código (sem alterar o banco)

## Por quê

Completa a rodada de facilidade de uso: o morador encontra a própria reserva
de cara, consegue avisar o síndico ou o grupo sem digitar nada, e o síndico
tem um resumo do mês para acompanhar e prestar contas. Não há urgência
(pedido por curiosidade); valem as convenções de legibilidade do PR #8.

## Objetivos

1. **"Minhas reservas"** (só logado), no topo da página inicial, abaixo do
   botão "+ Nova Reserva":
   - reservas futuras **da unidade** do usuário (inclui as que o admin fez
     para ela), com "Editar"/"Cancelar" quando ele tem permissão;
   - reserva feita pelo síndico para a unidade aparece **sem** os botões e
     com a nota "Feita pelo síndico. Para mudar, fale com ele.";
   - sem reservas: "Você não tem reservas marcadas.";
   - abaixo, "Outros dias reservados" lista só as **demais** unidades (sem
     repetir as da seção de cima). Sem login, a lista geral continua
     completa com o título atual "Dias já reservados".
2. **"Avisar no WhatsApp"** (opção A, escolhida pelo Julio): logo após uma
   reserva criada com sucesso, a página inicial mostra, junto da mensagem
   verde, um botão verde "Avisar no WhatsApp" que abre
   `https://wa.me/?text=<mensagem>` — a pessoa escolhe o contato ou grupo.
   Texto: `Reservei a Área Gourmet: Sábado, 19/12, das 18:00 às 22:00 — Unidade 101.`
   O botão aparece uma única vez (depois de recarregar, some). Vale também
   para a reserva feita pelo admin (com a unidade escolhida).
3. **"Resumo do mês"** (só admin), em `/admin/resumo?mes=AAAA-MM`, com
   botão de acesso na página inicial do admin ao lado de "Gerenciar Moradores":
   - mês atual (Brasília) por padrão; navegação "← mês anterior" e
     "próximo mês →" (links, sem seletor de data);
   - total de reservas do mês;
   - reservas por unidade, da que mais usou para a que menos usou
     (unidades sem reserva no mês não aparecem);
   - lista das reservas do mês em ordem de data e horário
     ("Sábado, 19/12 · 18:00 às 22:00 · Unidade 101").

## Não objetivos

- Integração paga/oficial com WhatsApp; aviso automático sem toque do usuário.
- Exportar planilha/PDF do resumo.
- Mudar permissões: editar/cancelar continua só para quem criou ou admin.

## Anti-objetivos

- Layout quebrado no celular (conferir 320px), texto < 14px ou campo < 16px.
- Mostrar a reserva da própria unidade duas vezes na página inicial.
- Mexer no banco; ir para produção sem preview e merge do Julio.

## Abordagens consideradas

| Ponto | Escolhida | Alternativa descartada |
|---|---|---|
| Destino do aviso | **A: a pessoa escolhe o contato** (Julio) | B: direto para o número do síndico (só serve para ele; qual número se houver 2 admins) |
| Mês do resumo | Links anterior/próximo | Seletor `type="month"` (aparência irregular nos celulares) |

## Decisões do builder (podem ser revistas)

- "Minhas reservas" é por **unidade** (consistente com a regra dos 15 dias e
  com "Usos da unidade"); os botões seguem a permissão atual (`user_id` ou admin).
- Para o admin, "Minhas reservas" mostra as da unidade dele; ele continua
  vendo "Editar/Cancelar" em todas as reservas da lista geral.
- O texto do aviso fica guardado na sessão só entre a reserva e a próxima
  página (como as mensagens verdes), e é montado no servidor.
- Funções puras testáveis: separar reservas (minhas/outras), montar texto e
  link do WhatsApp, montar o resumo do mês, mês anterior/próximo.

## Verificação

pytest sem banco (funções puras + renderização + rotas com banco falso);
capturas no Firefox em 320px das telas novas; teste final no celular do
Julio pelo preview.
