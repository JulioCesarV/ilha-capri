# Interface mais fácil de usar + pendências pequenas

**Data:** 04/12/2026 · **Tamanho:** mudança pequena/média, só código (sem alterar o banco)

## Por quê

Moradores mais idosos dizem que o sistema é "difícil de mexer". Não se sabe
exatamente onde travam, então atacamos as barreiras mais prováveis, que
também ajudam todos os outros moradores: texto pequeno e claro demais,
ícones sem texto, digitação de horário, datas sem dia da semana, mensagens
que não diferenciam sucesso de erro. Junto, fechamos as pendências
pequenas que sobraram da rodada anterior.

## Objetivos

1. **Legibilidade**: rótulos e textos com no mínimo 14px (rótulos de campo
   16px), cor escura (`slate-600` ou mais escura), sem `text-[9px]`/`[10px]`/`[11px]`.
   Campos e botões com no mínimo 48px de altura e fonte de 16px (evita o
   zoom automático do iPhone ao tocar no campo).
2. **Botões com texto** na lista de reservas: "Editar" e "Cancelar" (no
   lugar dos ícones de lápis e lixeira). Confirmação diz qual reserva:
   "Cancelar a reserva de Sábado, 13/12?".
3. **Datas com dia da semana**: "Sábado, 13/12" na lista e no painel do admin
   (nomes em português fixos no código; não depende de locale do servidor).
4. **Mensagens coloridas**: verde para sucesso (as que começam com ✅),
   vermelho/âmbar para erro e aviso.
5. **Calendário**: não permite datas passadas (`min` = hoje em Brasília);
   ao escolher um domingo, aviso imediato abaixo do campo e o campo é limpo.
6. **Horário por lista (opção B, escolhida pelo Julio)**: dois `<select>`
   de meia em meia hora — Início 08:00–21:30, Fim 08:30–22:00, com a
   primeira opção "Hora" (obriga escolha consciente; "Escolha" cortava
   em celulares de 320px). Na edição, a
   reserva atual vem selecionada; se o horário dela não estiver na grade
   (ex.: 18:15, reserva antiga), ele aparece como opção extra.
   **Requisito do Julio: o layout não pode quebrar no celular.**
7. **Cadastro**: aviso imediato se as senhas não coincidem; em caso de erro,
   o formulário volta preenchido (menos as senhas).
8. **Pendências**:
   - "Total de usos" e "Último uso" no painel admin contam só datas
     anteriores a hoje;
   - excluir reserva não dá erro 500 se o banco falhar;
   - morador com cadastro sem unidade recebe "Seu cadastro está sem
     unidade. Fale com o síndico." (em vez de "Selecione uma unidade válida");
   - admin sem unidade no cadastro vê "Escolha a unidade" na nova reserva
     (em vez de "101" pré-selecionado).
9. **Documentação**: README e CONTEXTO.md atualizados no final, incluindo
   remover a recomendação de gunicorn (não se aplica à Vercel) e
   reclassificar o risco de CSRF (mitigado por `SameSite=Lax`).

## Não objetivos

- Funcionalidades novas ("Minhas reservas", aviso no WhatsApp, resumo do
  mês) — conversa seguinte.
- Mudar identidade visual (continua azul e branco, Tailwind via CDN).
- Simplificar o fluxo de cadastro/login além do item 7.

## Anti-objetivos

- Layout quebrado no celular (campo vazando da tela, selects desalinhados,
  zoom automático ao tocar).
- Perder ou alterar qualquer reserva/cadastro existente; reservas antigas
  com horário fora da grade continuam editáveis sem mudar o horário.
- Mexer no banco ou ir para produção sem o preview e o merge do Julio.

## Abordagens consideradas

| Ponto | Escolhida | Alternativa descartada |
|---|---|---|
| Informar horário | **B: lista de meia em meia hora** (Julio) | A: digitar (exige teclado e saber o formato) |
| Cor das mensagens | Derivada do texto (✅ = sucesso) no template | Categorias no `flash()` em todas as ~25 chamadas (mais mudança, mesmo resultado) |

## Decisões do builder (podem ser revistas)

- **Por que o select costuma quebrar no celular e como evitar**: o iPhone
  aplica estilo próprio e dá zoom em campos com fonte < 16px; em grade de
  duas colunas, o campo pode vazar se não tiver `min-width: 0`. Os selects
  terão `appearance-none`, `w-full min-w-0`, fonte 16px, altura fixa e
  seta desenhada por nós. Nada de `type="time"`.
- O servidor continua aceitando qualquer horário válido (não só a grade),
  para não quebrar reservas antigas; a grade é só do formulário.
- O JS de digitação de hora (`formatTime`/`validateTime`/`normalizarHora`)
  sai do `base.html`, porque não há mais campo digitado.
- "Cancelar" (e não "Excluir") é o texto do botão, por ser a palavra que o
  morador usa para uma reserva.

## Verificação

- Testes automáticos (pytest, sem banco) para: formatação "Sábado, 13/12",
  grade de horários, opção extra na edição, contagem de usos, mensagens de
  unidade ausente, exclusão sem 500, renderização dos templates.
- **Layout**: capturas das telas renderizadas no Firefox em larguras de
  celular (360px e 414px) antes do envio; depois, o Julio confere no
  próprio celular pelo link de teste da Vercel.

## Entrega

Branch `feat/interface-legibilidade` → push só com autorização → preview
da Vercel no celular do Julio → PR → merge pelo Julio.
