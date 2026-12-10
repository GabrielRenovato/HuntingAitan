# Jardim Aéreo de Mirza · Difícil

O objetivo padrão agora é **Seridunn**, com combate restrito ao necessário.
A opção **Trecho curto · sair antes dos Shiraz** preserva o comportamento anterior.
O modo mantém o transporte em segundo plano já validado para saída e reentrada.
F12 e Parar continuam interrompendo a execução.

## Colisões durante aproximação de mobs — 08/12/2026

O Domination entrou no Jardim Elite às 22:07:27 na sessão `run_20261208_220717.jsonl`, registrou 27 abates e terminou por Parar às 22:12:20, vivo. A parte final contém 20 exclusões temporárias de passagens e tentativas repetidas de atacar/selecionar perto de 3491,3291 e 3482,3293, sem novos abates. Foram 235 recusas do cliente na sessão; os logs não provam que todas tenham a mesma causa. O usuário confirmou que o personagem ficou preso/andando em círculos.

A recuperação do percurso deliberadamente não recalcula a rota global quando a chave é aproximação de mob. Porém, as colisões dessas aproximações só ficavam no cache local de 20 segundos. Trocar de alvo reiniciava a medição local e podia repetir a passagem. Agora `RecuperacaoJardim.registrar_passagem` conserva as arestas realmente recusadas nos dois sentidos, em coordenadas de mundo, somente na instância atual da DG. Aplica as mesmas exclusões na grade local e na grade usada para filtrar candidatos, sem bloquear as células inteiras nem retirar paredes/alturas/custos existentes. O cache de candidatos é invalidado. A navegação tenta a alternativa no mesmo ciclo usando o planejador compartilhado; não recalcula todo o objetivo global durante combate.

Quatro passagens novas falhando em até 45 segundos, por pelo menos 15 segundos na mesma vizinhança de 12 metros, sem abate confirmado, acionam a recuperação já existente de sair/reentrar. Um abate ou avanço para fora da vizinhança reinicia essa contagem; trocar alvo não. O teste de reinício agora ocorre também com alvo selecionado ou defesa ativa, antes de decidir continuar a luta. Esse evento não registra abates nem conta a DG como concluída e mantém Parar/F12. Uma nova instância não herda as colisões transitórias anteriores.

Validação: 154 testes distintos passaram, incluindo recuperação, navegação, Jardim curto/Seridunn, ciclo/repetição, NPC, captura/CPU, retorno sem combate e limpeza de campo. Um teste do motor mantém o chefe vivo e selecionado e comprova que o evento `jardim_reset` ocorre sem falso abate nem encerrar o ciclo. Outros verificam mudança da janela da grade, preservação além dos 20 segundos e troca de alvo. O teste antigo da quina foi alinhado ao limiar de 1,5 segundo que já existia no código de trabalho, sem alterar esse limiar.

A reprodução temporal dos eventos de colisão/abates do log aciona o novo critério às 22:11:33, com quatro falhas na região. Resultado em `app_sessions/validacao_colisao_jardim_20261208.json`; essa reprodução não simula o servidor do jogo nem comprova a saída física da colisão. Não foram enviados movimentos/ataques reais, modificadas skills ou iniciado o motor nesta revisão. O último motor já estava parado; Começar no painel atual carrega a alteração sem reabrir Electron/UAC.

## Caminho até a área final

`tools/mapear_rota_seridunn.py` deriva a rota de `Env/z011312.att/.hgt/.dat` e
`Env/z011412.att/.hgt/.dat`, combinados numa grade de 512 × 256. As flags e
alturas impedem atravessar paredes, abismos ou desníveis não permitidos. A
geometria de objetos acrescenta custo para evitar passagens apertadas; colisões
observadas no jogo são excluídas pelo replanejamento existente.

O cadastro `UI/Dun.bin`, registros 20–23, confirma a entrada (3351,3295).
O objeto 3721 do segundo bloco, correspondente ao altar da área final, fornece
a referência (3633,5;3212,5). O traçado termina numa célula alcançável a até oito
unidades dessa referência: (3640,5;3209,5). Contém 2.452 células adjacentes e
2.701,18 unidades de percurso no terreno. O algoritmo minimiza distância e
penalidades de paredes/geometria; não há garantia de ser a rota com menos mobs.

O mapa gerado fica em `build/rota_seridunn.png`. Ele mostra o terreno, a entrada,
o traçado e o altar. Não representa spawns do servidor.

## Seridunn e combate

O catálogo `UI/MN.bin` identifica Seridunn, mas seus registros em `UI/MobPos.bin`
estão vazios. A posição do altar não é tratada como spawn confirmado do chefe.
Ao chegar à área final, o motor aguarda Seridunn reconhecido ao vivo; não sai da
DG nem registra conclusão apenas por chegar à coordenada.

- Hostis comuns a mais de 3,5 unidades, ou fora do trecho imediato do corredor,
  não interrompem a marcha normal.
- Mobs muito próximos que bloqueiam o próximo segmento podem ser enfrentados.
  Um bloqueio físico observado também libera a avaliação de hostis próximos.
- Sob dano, vida baixa ou controle de grupo, a defesa continua ativa e considera
  apenas hostis alcançáveis a até oito unidades. Cura e buffs permanecem no motor.
- Seridunn tem prioridade quando reconhecido e alcançável. A seleção atual também
  passa pelo filtro da rota; um alvo lateral previamente selecionado não autoriza
  perseguir outros grupos.
- Um hostil comum que sai da passagem não é perseguido. Seridunn mantém a luta.
- O abate é registrado após leituras confirmadas de vida zero. Só esse registro
  libera conclusão, saída, serviço no NPC se configurado e nova entrada.

Esse modo não garante passagem sem combates. A instalação local não contém uma
lista completa validada de gatilhos do servidor, portões ou requisitos para
habilitar Seridunn; o cliente não permite concluir que todas as lutas são opcionais.

## Validação

O caminho completo foi reconferido na grade e nos objetos locais. Testes cobrem
preservação do trecho curto, passagem adjacente, hostis laterais, defesa próxima,
chefe atrás de parede, prioridade de Seridunn e ausência de conclusão sem abate.
Um teste do motor simula a seleção, ataque e confirmação de vida zero do chefe
antes de emitir a conclusão. O seletor de objetivo foi salvo e recarregado pela
interface Electron real em perfil de teste separado.

A suíte geral passou com 707 testes Python e verificações Node. Compilação local:
`build/jardim-seridunn-local/win-unpacked`. Alterações incluídas na beta.37.

O primeiro teste real desta alteração não enviou comandos: o cliente selecionado
estava na tela de login. A travessia até Seridunn e os requisitos do servidor
continuam pendentes de validação no jogo. A saída/reentrada ao fundo validada
anteriormente não demonstra o percurso inteiro nem o abate do chefe.

## Regeneração

```powershell
python tools/mapear_rota_seridunn.py --game-dir "C:\GoLevel\AikaOnline" --out huntingaitan/dados/jardim_seridunn_rota.json --imagem build/rota_seridunn.png
```

O script antigo `tools/validar_jardim_aereo.py` continua regenerando somente
`jardim_aereo_rota.json`, usado pela opção de trecho curto.

## Dificuldade selecionável (2026-12-02)
Em Comportamento > Percurso, selecione Dificuldade do Jardim: Difícil ou Elite. jardim_difficulty usa dificil por padrão para compatibilidade. Elite reaproveita o terreno e o percurso do Difícil, com ambos os objetivos disponíveis; muda a escolha no portal e o indicador esperado. Repetições preservam a dificuldade selecionada. 59 testes aprovados, incluindo persistência/validação do perfil, seleção Elite sem selecionar Difícil e repasse na reentrada. A passagem real e o combate em Elite ainda precisam de validação no jogo.

## Reparo do SweThc — registro vestido (2026-12-02)
Diagnóstico elevado somente leitura confirmou divergência exclusiva em equipamento vestido slot4: ID6678, segundo campo18550, serial1612299050. Todos os registros das bolsas passaram na comparação. Reparar Todo do cliente multi (0x54aa58 -> 0x418a30) usa o primeiro word como ID e não exige igualdade com o segundo. registro(...,equipado=True) agora segue essa identificação, preserva durabilidade/refino/serial e rejeita IDs fora da tabela. As bolsas mantêm conferência dos dois campos. Serviço do Luis Mandez não foi desativado. 86 testes de inventário, reparo/venda, Jardim Elite, repetição e renovação passaram. Não foi executada venda ou compra real como teste. Diagnóstico: build/diagnostico_inventario_swethc.json; ferramenta tools/diagnosticar_inventario_swethc.py.

### Interação com Luis Mandez em segundo plano
A abertura usa a identidade binária do Luis e a mesma rotina de interação nativa usada na Liola, executada na thread da janela (operação 11). Os cliques de serviço usam SendMessageTimeout com confirmação de pressionar e soltar; o guardião do CTE roda antes da leitura dos menus. A identificação das opções e custos continua visual. Validação: 59 testes passaram; probe confirmou execução na thread 12708 do SweThc, com menu já aberto, sem reparar ou vender. A abertura a partir de menu fechado e o ciclo completo ainda precisam de confirmação em jogo.


### Confirmação do reparo e da venda (2026-12-02)
O clique síncrono em Reparar Todo foi confirmado no SweThc: abriu a pergunta de reparo, sem confirmar gasto. O detector não reconhecia a pergunta apesar de estar aberta. A leitura agora aceita Confirmar por OCR quando o modelo do botão falha; o reparo tem alternativa com título exato, custo numérico em recorte dedicado e ambos os botões. Sem custo, não confirma. Uma pergunta de reparo anterior é cancelada ao retomar antes de reler equipamentos e preço. O Enter da venda em segundo plano também usa entrega síncrona, mantendo a verificação de identidade do item, remoção e saldo. O fluxo completo de venda ainda não foi executado neste diagnóstico.


A checagem inicial de menu do Luis agora inclui OCR antes de reenviar interação: o realce altera o fundo do template, e reenviar interação com menu aberto pode fechá-lo. A resposta da ponte é registrada no log. Regressão específica cobre menu reconhecido somente por texto, sem nova interação.


### Latência do serviço NPC
Leitura rápida do menu com dois textos brancos associados (Tienda e Reparar Todo), isolados do fundo e do realce. Capturas reais com/sem realce foram reconhecidas sem OCR; medição local ~60 ms para leitura incluindo carregamento PNG. Novo modelo do botão Confirmar do cliente atual; OCR de reparo somente quando o título está presente. Isso não equivale ao tempo total de reparo/venda. 39 testes passaram.


Prova real sem transação: serviço reconheceu menu aberto, entregou clique Reparar Todo e chegou à confirmação em (1287,364) de tela. A ferramenta bloqueou intencionalmente esse clique; nenhum gasto ou venda. O retorno falso e erro de entrega no JSON da prova representam esse bloqueio do teste, não falha de entrega observada do jogo.


### Captura alinhada à Liola
O serviço do Luis em segundo plano passa a usar CapturaIsolada, como CicloGiovanni, em vez de callbacks WGC no próprio processo de interação. Prova sem transação executou o serviço real até a confirmação, bloqueada intencionalmente pela ferramenta. 37 testes passaram, incluindo escolha da captura isolada e encerramento após exceção. A conclusão do serviço completo é registrada separadamente.


### Venda restrita a equipamentos
A lista de slots vem do inventário binário e de equipamento_candidato (tipo/subtipo de equipamento, durabilidade e ausência de refino). Outros drops não recebem hover, descrição ou clique de venda. Bolsas sem equipamentos candidatos são ignoradas, reduzindo etapas. A confirmação de nome, descrição, remoção e saldo é preservada. Abertura do NPC tem até três tentativas com releitura entre elas; apenas a abertura é repetida, não a transação. Modelos atuais de Comercio/Inventario calibrados para os mesmos offsets relativos dos slots.


Validação real em SweThc: serviço terminou ok=true após reparo de custo zero e abertura da loja. Não havia equipamento elegível; vendidos=0, portanto transação real de venda continua sem validação nesta sessão. Teste de drops comuns confirma ausência de leitura de descrição, clique direito e seleção de bolsa sem equipamento. 33 testes da rodada principal passaram, mais a regressão específica de drops.


### Renovação de bênção após a DG
A opção renew_giovanni agora aceita Jardim Difícil/Elite. A ausência da bênção é lida dos efeitos ativos do cliente. Dentro da DG, não provoca retirada: o objetivo/circuito termina normalmente e a saída é confirmada. Fora da DG, antes da próxima entrada ou serviço, a etapa jardim_renovar_bencao executa CicloGiovanni em thread por cliente. A rotina usa o pergaminho da cidade da bolsa 2 slot 1, compra única de 50.000 confirmada por débito/efeito na Liola e retorno da bolsa 2 slot 2. O save deve estar na entrada do Jardim: confirmação aceita até 60 unidades do Altar (1837,1092), fora da DG, sem exigir Termes. Depois retoma serviço de equipamentos e reentrada na dificuldade configurada. Falha de compra/retorno impede reentrada; F12/pausa continuam compartilhados. Limite final de repetições mantém encerramento, sem renovação extra. A renovação inicial genérica do bridge é pulada para Jardim, deixando o ciclo decidir somente fora da DG. 63 testes passaram; compra/teleportes completos deste fluxo ainda não foram executados em jogo.


Domination: pool mantinha cópia descartada de Luis Mandez com mesmo nome/posição e ID 0xFFFFFFFF, causando falsa ambiguidade e bloqueio antes da entrada Elite. conferir_luis ignora IDs sentinela 0 e 0xFFFFFFFF, preservando a exigência de unicidade entre NPCs válidos e releitura de identidade. 24 testes passaram, incluindo regressão do registro descartado.


### Entrada confirmada por posição sem expulsão automática
SweThc entrou na DG, mas a confirmação de entrada expirou e CicloJardim enviou sair_grupo pela etapa jardim_corrigir_entrada. Corrigido: se entrar_jardim retorna falso e a posição já está dentro, segue para jardim_percurso; o motor continua exigindo duas leituras da dificuldade antes de combater. Não sai apenas por timeout da interface. A confirmação visual da dificuldade dentro do Jardim também deixa de exigir raio de 15 do spawn; a alternativa por troca do mapa mantém esse raio. Reset real de navegação continua separado. 23 testes passaram. Instância já em execução requer reinício para carregar esta mudança.


SweThc / Difícil: tentativa de 19:29 ficou em loop fora do alcance do altar, antes da seleção de dificuldade. Falha de entrada com posição afastada agora volta a jardim_retornar, em vez de repetir a interface sem caminhar. A operação de entrada aceita até 7 unidades no Jardim, alinhada à margem validada da ponte; chegada inicial do percurso continua em 5,5. Regressão comprova que a aproximação volta a ser chamada sem sair do grupo. 24 testes passaram.


## Transições recuperáveis — 04/12/2026
Seleção de dificuldade deixa de avançar apenas por envio do clique: exige borda selecionada da aba desejada em duas capturas; sem confirmação, repete somente a seleção. Entrada do Jardim usa captura isolada e cliques simples síncronos em segundo plano. A renovação aguarda mapa estável e thread da janela responderem antes de instalar a ponte. Venda ilegível pode ser cancelada somente com a pergunta conhecida e Cancelar identificado; item e saldo são conferidos antes/depois, sem Enter nem repetição de venda. Itens sem descrição/preço confirmado são mantidos e não interrompem o circuito quando o cancelamento foi confirmado. Sem cancelamento ou com saldo/item alterados, mantém bloqueio. 97 testes passaram; circuito completo real ainda não executado após estas mudanças.


Domination, 20:38: captura real confirmou a aba Difícil selecionada. A confirmação falhava porque o detector consumia mais que o prazo de 1,5s; a primeira leitura positiva era descartada. Prazo ajustado para 4s e primeira leitura positiva tardia ganha a segunda captura, sem avançar com uma única leitura. Ausência de realce ainda expira e repete seleção. 23 testes passaram. Captura diagnóstica feita sem clicar.


## Fluidez da aproximação — 04/12/2026
Log do Domination registrou alvos a 11,25m por até ~7min sem dano e 1150 replanejamentos do percurso. Aproximações ('mob', 'busca', 'recuperar_ataque') deixam de chamar recuperação do circuito completo; continuam usando o navegador local e a colisão. No Jardim, aproximação sem reduzir distância em 0,75m nem causar dano recente por8s põe o ID em espera por15s e busca outro alvo, sem registrar abate. Pausas explícitas/stun/conjuração preservam o prazo. O contador da recuperação de percurso soma intervalos de observação até3s, em vez de zerar em leituras espaçadas por1,5s; deslocamento real ainda zera estagnação. Não ignora colisão nem altera skills/recargas. 74 testes passaram em duas rodadas (52+22), com cenários do alvo distante e observação lenta. Validação de fluidez no jogo após reinício ainda pendente.


## Reconhecimento rápido da entrada — 04/12/2026
Modelos do painel atual (título, Difícil, Elite e Entrar) são tentados antes dos antigos/OCR. Controle da escolha do grupo e opção Entrar no Jardim aprendidos após reconhecimento por texto são reaproveitados em memória, com título contextual do grupo e reconfirmação do controle em nova captura. A confirmação da aba escolhida em duas capturas permanece obrigatória. Medição offline na captura real: seleção Difícil e botão Entrar reconhecidos sem OCR em ~0,175s no total; não é tempo total de entrada ou carregamento. 32 testes passaram, incluindo os painéis antigo/atual e ausência de OCR no painel atual.

## Abertura do vendedor — 05/12/2026

O menu usa primeiro os modelos dos rótulos. Sem rótulo conhecido nem moldura da conversa, retorna ausência sem inicializar OCR sobre o cenário. A alternativa por texto lê somente os 40% inferiores, entre 15% e 85% da largura; modelos antigos continuam buscando na tela toda. A moldura atual foi extraída da captura local `build/luis_swethc.png`.

Durante os 2,5s de espera passiva após cada interação nativa, a varredura visual de avisos deixa de consumir o prazo. Vida, posição, pausa, parada e cancelamento nativo CTE continuam conferidos; antes de clicar no menu há nova captura com varredura visual forçada e reconfirmação da opção. Até cinco tentativas preservadas. Um frame adicional antes de repetir evita fechar um menu que apareceu no limite do prazo. Pendências de venda/reparo compartilham a captura inicial; após cancelamento há nova captura. Logs registram tempos de reconhecimento e resposta por tentativa. Regras de venda, reparo e confirmação de saldo preservadas.

Medição offline na mesma captura sem menu: caminho anterior com OCR integral 22,929s; atual sem OCR 0,140s. Menu atual aberto reconhecido em 0,015s sem OCR. São tempos de reconhecimento, sujeitos à carga do computador, não latência total do serviço em jogo. Testes direcionados cobrem OCR condicionado à moldura, modelos atuais/antigos, varredura lenta, menu tardio, reparo, venda e inventário. Serviço completo real após esta alteração ainda não validado.

## Entrada sem OCR bloqueante — 05/12/2026

O último log do Domination (run_20261205_002011.jsonl) levou de 00:20:12 até 00:22:58 para enviar o clique final: cerca de 2min46s. Houve aproximadamente 30s antes do primeiro reconhecimento e outros 32s para reconhecer o grupo na nova tentativa. A confirmação de entrada também consultava uma captura antiga durante a troca de mapa.

InterfaceJardim.entrada_rapida usa modelos na thread de controle; OCR alternativo roda em uma thread daemon e apenas aprende modelos. Um resultado de OCR antigo nunca autoriza clique: os modelos precisam reconhecer novamente a captura atual e o controle é reconfirmado antes do envio. Modelos do grupo, botão Entrar e opção do NPC são persistidos em AIKA_DATA_DIR/app_sessions/jardim_modelos para reaproveitamento após reiniciar. Erros do OCR alternativo são registrados. Marcador do altar é tentado antes do texto e a interação binária existente continua validando a entidade. A varredura de avisos no Jardim ocorre a cada 2s após a conclusão anterior; a Mina mantém a política existente. Intervalo após interação nativa do altar reduzido de 1s para 0,2s.

Após a dificuldade ser confirmada em duas capturas, troca de mapa acompanhada de duas posições no spawn confirma a transição sem pedir outro OCR nem consultar o WGC anterior ao carregamento. Início já dentro da DG ou sem essa prova preserva a confirmação visual. Pausa, parada, HP e bloqueadores da porta continuam conferidos.

52 testes direcionados passaram, incluindo OCR deliberadamente bloqueado sem bloquear o controle, descarte de coordenada antiga, persistência dos modelos, reconfirmação da dificuldade e fluxo completo simulado com varredura de avisos custando 2s. O teste de integração também proíbe consultar a captura antiga após a mudança de mapa. Isso não comprova entrada real em cinco segundos. Domination reaberto na fonte atual; cronometração real da próxima entrada continua pendente.

## Menu do Jardim já aberto bloqueado pelo reconhecimento do altar — 05/12/2026

Run_20261205_012256.jsonl repetiu altar_interagido_ponte entre01:29 e01:30 sem avançar. Captura atual confirmou o menu Entrar Jardim Aéreo/Cerrar já aberto. entrada_rapida só iniciava OCR quando a ação não tinha ponto; um falso positivo contínuo de abrir_portal impedia aprender o menu. Além disso, memorizar_controle aprendia qualquer candidato visual como nome do altar, perpetuando o reconhecimento incorreto.

Correção: a alternativa OCR pode trabalhar também quando a ação é abrir_portal. O menu atual é reconhecido por dois modelos de texto branco extraídos da captura real, exigindo alinhamento e distância vertical entre Entrar Jardim Aéreo e Cerrar. Essa ação tem prioridade sobre os marcadores. Candidatos genéricos deixam de ser memorizados como nome do altar; o antigo jardim_altar_nome_atual salvo em disco deixa de ser carregado. Não foi apagado cache do usuário. O aprendizado do nome requer reconhecimento por texto e usa outra chave.

44 testes passaram, incluindo menu real aberto com marcador falso disponível, reconfirmação do clique, ausência de Cerrar, OCR não bloqueado pelo marcador e rejeição do cache antigo como nome válido. Na captura real, entrada_rapida retornou entrar_jardim em0,794s sem OCR. Teste real isolado preparado em tools/provar_entrada_domination.py: para apenas o painel do Domination, tenta entrada por45s sem iniciar caça ou sair do grupo e reabre o painel da fonte atual. Resultado em build/prova_entrada_domination.json.


## Rastreio estático de menus no cliente multi — 05/12/2026

`tools/analisar_menus_nativos.py` analisa somente o PE multi de SHA-256 `e286c435100b7e03ec326fba6ae4ec94ea4f9ed17c3e473a2c37a2f3651834b3`, sem anexar ao processo nem executar funções. Produz `build/analise_menus_nativos/mapa.json` e desmontagens. Nesta execução encontrou 17 recursos de seleção de DG/reparo integrado e 23 referências a esses recursos.

A ponte de NPC seleciona a entidade (RVA 0x107270) e chama a ação geral (0x10f720). Esta rotina possui retornos antecipados por estado e painéis abertos; conclusão do callback não confirma diálogo aberto. O duplo clique original (0x10f640) também chama 0xf16f0 antes da ação geral. Isso é uma diferença de caminho comprovada estaticamente, não uma causa comprovada do último erro nem autorização para chamar essa rotina isoladamente.

Candidatos encontrados na inicialização: cena+0xe56cc aponta recurso 0x6501, cena+0xe56d0 aponta lista 0x6503; cena+0xe577c aponta recurso 0x73c0 e cena+0xe5780 aponta lista 0x73c2. Os handlers consultam índice selecionado em lista+0x1d8. O despacho do botão 0x6505 alcança 0xd51c0 e o de 0x73c4 alcança 0xd52a0. A primeira confirmação usa o índice e outros campos da cena para solicitar entrada ao servidor; não é suficiente exibir o painel localmente.

Ainda falta identificar esses painéis no processo durante a entrada real do Jardim e correlacionar seleção/grupo/dificuldade. O nome HELLMOD do recurso não comprova correspondência com Elite. Nenhum desses handlers candidatos foi ligado ao motor. Não houve medição de melhora de tempo nem teste real após esta análise. A confirmação visual existente permanece até haver contrato de leitura e ação validado.


## Controles reais do Jardim por memória e thread — 05/12/2026

Os recursos DUNGEONINIT descritos na análise anterior não são as abas do painel atual. O texto do layout FieldScene12.bin identifica Difícil como 0x3c18, Elite como 0x3c19 e o grupo como painel 0x45a1. A inicialização no PE multi associa painel 0x3c01 a cena+0xc9c1c, Entrar 0x3c04 a +0xc9c34, quatro abas a +0xd8a4c+4*i, grupo a +0xd8a70 e seu OK 0x45a9 a +0xd8a74. Cena+0xd8a44 identifica DG e +0xd8a48 guarda dificuldade. Jardim exige índice 5 (Dun.bin registros 20..23), com Difícil=1 e Elite=2.

`paineis_nativos` confere hash, identidade, visibilidade e referências da cena. Opcode 13 usa uma extensão fixa da ponte, sem aceitar endereço de função externo. Revalida os painéis na thread do HWND e chama as mesmas funções do despacho original: aba RVA0x132010, entrada RVA0x131e50 e grupo RVA0xd4c20. Entrada/grupo também exigem dificuldade esperada em memória. O host valida assinatura antes de cada chamada.

`EntradaJardimNativa` requer duas leituras concordantes da dificuldade, envia Entrar/OK uma vez por etapa e não confirma grupo em dificuldade diferente. `CapturaAdiada` evita iniciar WGC enquanto as etapas são resolvidas por memória. Mudança de mapa e duas posições no spawn continuam confirmando chegada. A abertura inicial do altar e opções de NPC ainda conservam alternativa visual; não afirmar fluxo inteiro sem imagem. Pausa, parada, vida e hostis junto à porta continuam conferidos.

110 testes direcionados passaram, com emulação x86 dos controles e preservação de registradores/pilha/SSE, rejeição de dificuldade errada, painel fechado e controle não permitido. Validação de entrada real iniciada após o usuário posicionar Domination no altar, aguardando resultado/elevação no momento deste registro.


## Início do combate sem repetir a conferência visual — 05/12/2026, 02:45

No painel, Domination confirmou entrada Difícil às02:45:04 e iniciou jardim_percurso às02:45:05. O diagnóstico jardim_dificuldade_20261205_024507_4116.json voltou a fazer duas leituras OCR e só foi concluído às02:45:38. Buffs foram enviados entre02:45:49 e02:46:03. Há portanto uma segunda validação visual bloqueante após a entrada já ter sido confirmada. Os eventos do painel não medem com precisão o primeiro frame do carregamento nem cada intervalo interno.

A confirmação da entrada agora gera uma prova transitória no mesmo control: PID, HWND, dificuldade, cena, mapa e instante. Ao iniciar o motor, duas leituras atuais precisam continuar dentro do Jardim, com vida e os mesmos identificadores. A prova é consumida uma única vez e expira em90s. Nessas condições não repete conferir_dificil/OCR. Início manual sem prova, outra dificuldade, outro cliente ou mudança de cena/mapa preserva a conferência inicial.

A transição nativa após escolher dificuldade e enviar entrada/grupo aceita duas posições no spawn sem exigir que o ID do mapa mude: a região exterior e a DG podem compartilhar esse identificador. A confirmação exige ter iniciado fora do Jardim e que o envio nativo tenha sido feito; posição isolada não autoriza. Contadores dessa confirmação são separados do caminho visual. A agenda de buffs compartilhada continua sendo preservada entre voltas; buffs vencidos ainda aguardam confirmação de aplicação.

72 testes direcionados passaram, incluindo prova consumida/expirada/incompatível, spawn sem troca do mapa, entrada em segundo plano, repetição, ciclos e agendas de buff. Melhora real após carregar a nova versão ainda precisa ser medida no jogo.

### Quadro ausente ao abrir a loja — 08/12/2026

O Domination encerrou `run_20261208_211753.jsonl` às 21:18:02 (America/Sao_Paulo), durante `jardim_npc_vender`, com `AttributeError: 'NoneType' object has no attribute 'ndim'`. A entrada do Luis havia sido alcançada, os equipamentos já estavam reparados e a falha ocorreu na primeira conferência da loja, antes de entrar na DG. A pilha foi `operacoes_npc.loja → InterfaceNPC.loja → InterfaceMina.achar`.

A sondagem `GuardaMenuNPC.conferir(visual=False)` retorna None de propósito quando não há interrupção nativa; isso evita pedir imagem apenas para validar avisos. O chamador `operacoes_npc.tela` repassava esse None ao reconhecimento visual. Agora usa uma captura nova sob demanda nessa situação. Reutiliza a imagem da guarda quando ela existe, mantém os intervalos de busca de avisos e não reaproveita um quadro anterior ao clique/transação. Nenhum intervalo de combate ou monitor extra foi adicionado.

Os mocks de loja agora exigem imagem válida da fase atual, reproduzindo a falha original antes da correção. Os testes incluem equipamentos já reparados seguindo para venda e sondagem nativa sem imagem enquanto a loja recebe quadro novo. Passaram 104 testes de NPC, ciclo/repetição do Jardim, interrupções e captura/CPU. Não foram executadas vendas reais nem iniciada outra caça nesta revisão. Como o motor que falhou já encerrou, clicar em Começar no painel existente carrega a correção sem reabrir o painel ou pedir UAC.

### Avisos durante reparo e venda (2026-12-05)

O serviço do Luis Mandez usa a guarda compartilhada com a Liola. Arena, CTE e passe invalidam as opções, posições de bolsas/slots e perguntas lidas antes da interrupção. O aviso e o menu são fechados por controles conhecidos reconfirmados; o serviço reabre o NPC e relê a mochila. Reparos e vendas já confirmados são preservados na sessão, inclusive a contagem de itens vendidos. Uma interrupção após enviar uma confirmação permite somente conferir saldo e remoção do item; se a transação não puder ser confirmada, nenhuma repetição automática é enviada. Até quatro recuperações, mantendo o prazo total de 360 segundos. Testes simulam os três bloqueadores antes do reparo, durante a venda e depois do débito de reparo; não executados cliques reais nesta alteração.


### Reparo e venda nativos como na Mina — 09/12/2026

Jardim Difícil e Elite chamam `servico_npc.executar_servico`, que habilita `equipamentos_por_memoria=True` no serviço compartilhado. A posição e o NPC continuam sendo Luis Mandez (1892/1066), sem reutilizar os dois NPCs da Mina. A identificação de armas/armaduras da mochila passa pelo filtro nativo já usado na Mina, inclusive equipamentos refinados da mochila conforme a regra solicitada. Acessórios, materiais, pergaminhos, poções, equipados e itens protegidos pelos atalhos não entram na lista de venda.

Elimina a captura/espera do tooltip por equipamento. Reutiliza o catálogo SQLite por hash/ID somente após crédito e remoção confirmados; o histórico não autoriza preço antigo. Em segundo plano confirma com clique no botão recém-conferido pela thread da janela, sem Enter nem cursor global. Reconfere proteção, nome, preço, serial e saldo antes do envio. A pergunta do reparo usa a leitura rápida de custo e estabilidade já compartilhada, agora também exigindo durabilidade reparada antes da venda no modo nativo do Jardim. O afastamento do hover antes da leitura da confirmação e a recuperação de perguntas cobertas permanecem ativos.

Não cria captura ou monitor concorrente no combate. A guarda de Arena/CTE/passe e a proibição de repetir transação já enviada continuam no fluxo. 122 testes passaram: operações de NPC, serviço, texto rápido, interrupções, Mina, catálogo, ciclo/repetição do Jardim e inventário. Casos novos cobrem integração do Jardim no modo nativo, ausência de tooltip, confirmação por botão na thread, proteção alterada no quadro final, material ignorado, preço alterado e reparo sem débito.

O Domination foi reaberto como administrador às 11:50:33 (America/Sao_Paulo), preservando o Jardim Elite e alterando somente jardim_servico_npc de false para true, com backup. A sessão run_20261209_115038 abriu a loja no Luis, confirmou durabilidade já reparada, encontrou zero equipamentos elegíveis e concluiu o serviço às 11:51:03, seguindo para a entrada. Não houve novo pagamento de reparo nem venda para medir nessa passagem; os tempos reais por equipamento no Jardim ainda não foram medidos. Os demais perfis não foram alterados ou reiniciados.
