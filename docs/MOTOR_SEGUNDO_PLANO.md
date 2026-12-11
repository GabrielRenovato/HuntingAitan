# Motor de caça em segundo plano

## Skill de alvo em movimento — todos os mutantes (2026-12-05)

`moving_target_key` deixa de depender de `NormalTemplaria.permitir`, que exige alvo parado. A regra `AlvoMovel` acumula deslocamentos de 0,12 unidade entre leituras, em vez de exigir 0,35 em um único quadro. A detecção não depende da espécie e não transfere movimento de um ID para outro. Usa a tecla salva no perfil; campo vazio continua desativado.

O envio ocorre durante o combate, antes da reaproximação, somente com alvo vivo selecionado a até 2,4 unidades, sem conjuração/stun e com agenda ofensiva livre. A recarga nativa continua sendo conferida pelo motor; a guarda também recusa recarga conhecida indisponível. Tentativas recusadas aguardam pelo menos 0,8 segundo. Um envio aceito ocupa a agenda e encerra a ação do quadro, evitando autoataque imediato por cima da skill; registra `action.kind=alvo_movel`. Cura, buffs e fechamento de modais mantêm suas prioridades. Não altera nem pressupõe cancelamento de animação.

86 testes direcionados passaram, incluindo Verit e Croshu continuamente móveis no motor simulado, pequenos deslocamentos para seis famílias de mutantes, recarga, troca de ID, controles, cura prioritária e os circuitos. Os perfis salvos não tiveram skills/teclas substituídas. O comportamento ainda precisa de confirmação ao vivo após reiniciar o motor.

O modo `background_keys` vincula leitura e comandos ao mesmo PID e HWND. A ponte temporária executa câmera, seleção, habilidade e movimento na thread da janela do cliente com hash validado. Itens e cliques ainda usam mensagens da janela. O executável do jogo em disco não é modificado.

## Regras de execução

- A recuperação de alvo usa a referência e o ID do hostil vivo anterior. Não percorre outros alvos com TAB durante essa recuperação.
- A ausência do painel não confirma morte. São necessárias leituras de vida zero; regeneração não é contabilizada como dano.
- O navegador usa a grade carregada e bloqueia temporariamente a passagem que não produziu avanço, para procurar outro caminho. Destinos próximos não reiniciam continuamente um movimento em andamento.
- Parada e janelas modais bloqueiam novos comandos. A confirmação de uma conjuração impede ataques e deslocamento concorrentes; consumíveis de emergência configurados podem ter prioridade.
- A agenda confirma buffs pelo ID do efeito ativo. Sem confirmação, adia aquela tecla e libera as demais. Stun e cura urgente interrompem a espera sem contabilizar sucesso.
- Regras de habilidades são comparadas com a barra do personagem. Níveis da mesma habilidade são atualizados apenas na sessão; outra habilidade gera erro. Slots vazios da agenda são ignorados com aviso.
- `session_summary` registra abates, recuperações, buffs confirmados, recusas e desvios. Uma chamada aceita não prova dano; os eventos mantêm essa distinção.

## Limites

Manter o cliente aberto, sem minimizar. A Mina ainda não permite o modo em segundo plano. O Jardim tem suporte experimental na compilação local descrita abaixo. O cancelamento de animações por teclas fica desativado nesse modo. O prazo dos buffs continua configurado pelo perfil: ler o ID ativo não fornece a duração restante. Consumíveis enviados por mensagens ainda não têm a mesma confirmação de aplicação das habilidades.

## Jardim experimental — 25/11/2026

O ciclo transmite a opção de segundo plano às operações de entrada, saída de
grupo e serviço no NPC. Percurso, seleção e habilidades usam a ponte interna;
as etapas de interface usam Windows Graphics Capture e mensagens destinadas ao
HWND selecionado. A leitura inicial de Difícil também usa a captura dessa janela,
sem depender da imagem do desktop. O modo normal conserva a implementação anterior.

Validação automatizada: 696 testes Python, verificações Node e smoke do motor
empacotado aprovados. Os testes cobrem entrada no Difícil, saída, reparo/venda
pela janela, espera pelo carregamento, barra de grupo e quina do retorno.

No primeiro teste real de 120 segundos, a templária confirmou 25 abates, HP
mínimo de 99,90% e 136 de 239 amostras sem foco. A interação 3D do altar falhou
nas tentativas iniciais. A investigação dos binários e a comparação manual
mostraram que o ponto sobre o nome não identificava o altar sob o cursor,
embora o cursor interno e o raio de seleção atualizassem ao fundo.

A correção movimenta apenas o cursor virtual da janela e confere nome, posição
cadastrada e duas leituras da mesma entidade antes do duplo clique. A identidade
é reconfirmada antes de cada mouseDown. Nenhum candidato da busca é clicado
sem essa confirmação; não foram adicionadas chamadas nativas novas à ponte.

Em `build/jardim_interface_fundo_20261125_144846`, o teste confirmou saída do grupo,
retorno ao altar e reentrada automática no Difícil por posição e indicador.
Foram 280 amostras sem foco no Aika, com HP mínimo 100%, sem clique manual nessa
rodada. A thread respondeu após o carregamento e o motor reconectou; o teste
curto seguinte terminou normalmente em nove segundos, durante o ciclo de buffs,
sem abates. Isso não valida uma DG inteira nem estabilidade por várias repetições.
Serviço no NPC ao fundo continua validado somente por simulação.

Detalhes e evidências em `docs/INTERACAO_JARDIM.md`. Compilação local:
`build/jardim-segundo-plano-corrigido/win-unpacked`. Alterações incluídas na beta.37. A beta.36 mantém a restrição anterior.

## Validação local de 23/11/2026

Suíte geral: 587 testes Python e verificações Node aprovados; cinco casos adicionais de validação da barra e efeitos ativos passaram depois, no conjunto direcionado de 21 testes. O emulador x86 verifica preservação de estado, encaminhamento de mensagens e restauração do procedimento original.

Em `build/validacao_estavel_20261123_175654`, a templária confirmou 17 abates em 120 segundos, HP mínimo de 80,7%, um buff pelo efeito ativo e parada normal. Houve 108 chamadas recusadas pelo cliente, registradas como recusas, sem contar como execução. O foco esteve fora da janela da templária na maior parte das amostras. A seleção exata do alvo 6760 foi confirmada e a ponte de teste removida.

O guerreiro não iniciou o farm desse teste: estava fora do circuito de Penzas selecionado. Sua barra foi lida e corresponde às regras atuais. O perfil foi posteriormente trocado, a pedido do usuário, para o circuito dos três Croshu das Cinzas; ele requer início perto de 2882, 1154. Esse circuito não foi validado ao vivo com este novo motor.

O backend empacotado passou em `tools/smoke_backend.py`. Build local: `build/motor-interno-estavel-local/win-unpacked`. Não houve publicação de release. Esses testes curtos não comprovam estabilidade de farm prolongado.

## Proteção contra falhas — 04/12/2026
No motor binário em segundo plano, falha de captura sem modal identificado não bloqueia comandos de sobrevivência e combate: o observador reconecta a captura em paralelo. Um modal reconhecido permanece bloqueante inclusive se a captura falhar entre os dois frames necessários para confirmar fechamento. O modo visual continua pausando sem imagem. CTE mantém a verificação nativa antes de comandos. Rejeição do callback só é tipificada como OperacaoPonteRecusada quando sequência, conclusão e opcode coincidem e status=0xFFFFFFFF. Recuperação de alvo trata essa rejeição como False e preserva o motor; timeout/estado incerto continuam erros e não são mascarados. 58 testes passaram, incluindo vinte falhas de captura consecutivas com F4 permitido e rejeição de alvo sem impedir cura. Nenhum teste prova ausência de futuras mortes; validação contínua em jogo permanece necessária.


## Barra do Domination — 04/12/2026
Perfil sincronizado com leitura binária: ataque 1; Cruz del Juicio 2 nível 2 (1442, 20s); Sangre Sagrada 3 (1146, 120s, HP <=80% em combate); Emisión Divina 4 (1259, 12s, alcance4); Thymos 5 nível9 (1321,180s); Santuario6 (1396,120s); El Aegis7 (1337,180s); Hoja de Promesa8 (1381,180s); escudo no apóstrofo (1057,12s); El AesterF4 (1306,120s), sem tratá-lo como cura. GuardianF3 e ProtecciónF2 na agenda longa. Poção HP identificada binariamente: F7, item4380 Aegis Health Potion [Event]. IDs, mana e intervalos das regras conferidos com a barra; backup integral do perfil antes da escrita. Perfis de outros personagens não alterados.


Alfeim: renovação usa inventário e não exige atalho de cidade se return_key estiver vazio. Item15521 da mochila2slot1 continua obrigatório e validado por ID/serial; retorno4521 na mochila2slot2 permanece conferido. Quando existe tecla configurada, a correspondência dessa tecla continua validada. O perfil Alfeim foi conferido no cliente correto e ativado com os dois pergaminhos presentes. 54 testes passaram.


## Buff indisponível e continuidade no Jardim — 05/12/2026

Em run_20261205_003505.jsonl, o abate foi confirmado às 00:35:41.153 e outro alvo apareceu às 00:35:41.242 (cerca de 89ms). O ciclo exclusivo de buffs começou em seguida: F3 foi confirmado às 00:35:44; F2 permaneceu em recarga, sem envio, enquanto o estado rebufar persistiu por mais de 80s. A falha estava na retenção da agenda, não na identificação binária da morte.

AgendaBuffs.proximo recebe as recargas reais e retira slots indisponíveis da sequência exclusiva. Buff adiado não pode ser agrupado antecipadamente antes do seu novo vencimento. Recusa de envio também adia o atalho e registra o motivo, liberando os demais slots e, ao final deles, ataque/movimento. Confirmação de efeito e espera por conjuração efetiva permanecem. Intervalos e recargas reais das habilidades são preservados.

Jardim em segundo plano usa a lista já filtrada pelo circuito para selecionar por ID os candidatos vivos/hostis mais próximos, no máximo duas tentativas por rodada. A ponte reconfirma a identidade e somente seu aceite permite iniciar o progresso do novo alvo. Timeout não é transformado em sucesso. Após o abate, retorna diretamente à seleção com atualização da lista, sem etapa extra de TAB/giro de câmera. Sem inimigo elegível, o percurso normal continua; filtros de salas, terreno e limite dos Shiraz permanecem aplicados antes da escolha.

O log anterior apresentou mediana de 1,685s e máximo de 16,668s entre 72 abates e a ação seguinte; parte dos intervalos continha deslocamento pelo percurso, portanto não equivale a tempo parado. 83 testes direcionados passaram, incluindo F3 seguido de F2 em recarga por 83s sem exclusividade, rejeição de buff com conclusão de abate pelo motor, persistência/entrada do Jardim e seleção binária sem alvos mortos ou não hostis. Domination reaberto na fonte atual. Continuidade ao vivo após a última alteração ainda precisa ser observada.

## Continuidade nos circuitos e perfis — 05/12/2026

A correção de AgendaBuffs (recarga/recusa adiada sem manter exclusividade) é compartilhada por todos os perfis. A troca direta também cobre termes_verit, termes_verit_leste, termes_penza, ungor_croshu, cinzenta_croshu_trio e cinzenta_croshu_sul. Variantes com EscolhaPorCaminho ou CacaTemplaria preservam a ordenação por passagem e as regras de limpeza; as demais usam seleção direta por ID sobre os candidatos já filtrados pelo circuito. Depois de confirmar abate, a etapa passa diretamente a selecionar e atualiza a lista. Modo visual e percursos de retorno a NPC/portal mantêm o fluxo anterior.

111 testes direcionados passaram: agenda/recarga, recusa de buffs com continuação do motor, seleção direta, identidade e hostilidade, Verits sem atacar Tet, Croshus incluindo candidato fora da base, contratos de circuitos e retirada segura. Dois testes antigos precisaram declarar a thread simulada como encerrada, conforme o contrato atual do monitor. Perfis lidos e validados: alfeim em termes_penza; SweThc e ErzaSama em termes_verit_leste, todos em segundo plano. Nenhuma tecla, skill, ponto de base ou configuração de renovação foi reescrita. As mudanças de motor valem também para Domination quando ele selecionar esses circuitos. Validação prolongada em jogo segue pendente.

## Limpeza dos hostis junto ao mutante — 08/12/2026

A limpeza curta, antes ligada à templária nos Verits, agora pertence ao componente `combate/limpeza_local.py` e ao motor compartilhado. Em todos os circuitos de campo e perfis, um alvo da espécie da caça junto de outros hostis a até 5 metros inicia a limpeza do grupo. Dois vizinhos mais o mutante são eliminados antes de continuar a patrulha; a morte do mutante não abandona os vizinhos restantes. NPCs, mortos e entidades com diferença de altura acima de 3 metros não entram. Não é preciso alterar skills ou poções.

O grupo fica ancorado no ponto onde foi detectado, sem encadear perseguição além de 5 metros. Paredes e alturas reais continuam validadas. Máscaras artificiais de afastamento de espécies secundárias são dispensadas somente durante essa defesa local, e a navegação fica limitada ao grupo. Sem passagem por dois segundos ou sem conclusão em 30 segundos, o motor libera a rota com uma espera antes de iniciar outra limpeza. Abates auxiliares não são registrados como pontos de respawn da espécie principal.

A regra não interrompe retirada para renovar bênção, chegada ou retorno após reviver. Jardim e Mina conservam seus filtros próprios de grupos, etapas e chefes. A consulta nativa regional passa a detectar o grupo também durante combate de campo, a cada 400 ms, e é reaproveitada pelas reações de área quando cobre o raio necessário; não há captura adicional.

Validação offline: 351 testes de combate, limpeza, circuitos, navegação, recuperação, retirada, renovação e CPU. Os cenários incluem templária e guerreiro nos Verits, Croshu com dois vizinhos de outra espécie e a regra de identidade dos 12 circuitos de campo mais o grupo de Butos. Não foram enviados ataques reais nem reiniciados os Huntings nesta alteração. Para carregar em motores abertos, use **Parar → Começar**.

## Seletores visíveis na captura remota — 08/12/2026

`aika_hunt_app/seletores.js` substitui a apresentação dos selects simples por um dialog HTML na própria página. O popup nativo do Chromium pode ficar fora da captura WGC do HWND principal; o dialog permanece no renderer capturado. Os selects originais continuam alimentando `collect()` e os mesmos handlers de mudança: confirmar uma opção dispara input/change uma vez, cancelar não altera o valor. Há busca, rolagem, foco por setas, Enter/Esc e suporte a selects dinâmicos. Não altera combate, threads ou a frequência de captura. Os arquivos de JS/CSS estão incluídos no empacotamento Electron.

`tools/testar_seletores.cjs` verifica oito cenários em uma janela oculta isolada, sem perfis nem motores reais, incluindo a lista completa de 16 farms. A captura da própria página está em `build/teste-seletores/lista-farms.png`. Recarregar somente o navegador do celular não substitui o renderer já aberto do aplicativo; os painéis existentes precisam carregar a interface atualizada. A primeira aplicação foi preparada para o Domination parado, preservando skills e poções e a seleção 3 Butos confirmada pelo usuário; esse modo foi validado com renovação automática desligada por não constar entre os circuitos de renovação suportados. O jogo não é fechado e o motor não é iniciado automaticamente.

## Caminhos alternados e caminhada contínua — 08/12/2026

A opção `alternate_paths`, padrão `true`, aparece em **Comportamento → Percurso → Alternar caminhos entre os pontos**. Vale nos circuitos de campo em segundo plano: Verits, Penzas, Croshus, Plantas, Butos e Leopold. Mantém os mesmos pontos e a ordem do circuito. A primeira volta usa o caminho normal; revisitas ímpares tentam um desvio curto, alternando o lado nas visitas seguintes. Não adiciona esperas aleatórias. A opção só é aplicada à chave de navegação `circuito`, estando dentro da região: combate, busca/aproximação de alvo, reentrada, retirada, cidade/Liola, retorno do save, pós-morte, Mina e Jardim mantêm seus trajetos anteriores.

`caminhos_alternados.py` planeja na grade já lida pelo `NavegadorLocal`. O destino é o fim do trecho atual, para manter a escolha estável em vez de trocar o desvio a cada waypoint de lookahead. A alternativa passa por uma célula cerca de 3,5 unidades ao lado do meio do caminho. Os dois lados do percurso são conferidos pela mesma grade, limites de área, alturas, exclusões de mobs e arestas bloqueadas. Aceita somente caminhos sem sobreposição de ida/volta e até 25% + 2 unidades mais longos que o normal. Cada busca adicional fica limitada a 1200 nós; sem alternativa, usa a rota normal. Grades parciais não tentam criar desvio além da região carregada.

A passagem escolhida fica fixa até ser alcançada ou ultrapassada; uma luta não obriga voltar para tocar a coordenada. Novos bloqueios fazem abandonar o desvio. Ao atingir sua vizinhança, o navegador emenda a continuação no mesmo planejamento, sem emitir chegada ao destino final nem parar o motor. A escolha é por circuito, trecho, volta e mapa, sem alterar os arquivos JSON compartilhados das rotas.

Para reduzir interrupções na caminhada, um destino nativo idêntico ao ativo não é reenviado repetidamente. Parar e a substituição forçada após colisão continuam funcionando. Duas leituras recentes de área vazia agora podem permanecer válidas durante deslocamento de até 4 unidades entre amostras; o circuito avança até 3,5 unidades antes do ponto vazio, emendando o próximo trecho. Mob presente, amostra antiga, salto de posição ou falta de duas observações preservam a conferência. Conjuração, cura, recarga, stun, modal e parada manual não foram acelerados/removidos.

O cache de grade/rota e a captura sob demanda seguem o padrão em `OTIMIZACAO_CPU.md`. Não há novo capturador, monitor visual, thread de combate ou polling adicional. 287 testes únicos passaram, cobrindo os circuitos, colisões, retomada pós-morte, compra/retorno, Jardim, proteção do motor e cadência. Foram conferidos offline os terrenos dos Verits leste/mistos e Penzas; o relatório fica em `app_sessions/validacao_caminhos_alternados_20261208.json`. Isso valida os arquivos estáticos, sem afirmar que o novo comportamento já foi observado no jogo.

Motores que já estavam rodando precisam de **Parar → Começar** para carregar o código novo. O padrão ativado entra na validação do perfil nessa partida; não foram regravados perfis reais, alteradas skills ou reiniciadas caças nesta revisão. Para enxergar o checkbox novo, reabra o painel numa ocasião em que a caça já esteja parada; o Remote mostra o mesmo painel do PC. Dois testes antigos de Croshu/Plantas tiveram seus mocks de thread ajustados para informar `is_alive=False`: a thread simulada não foi iniciada, e a proteção real que aguarda o monitor encerrar foi preservada. A falha desses mocks também foi reproduzida com a alternância desligada.

## Diagnóstico de falha de alocação da ponte — 08/12/2026

O Alfeim registrou `Alocacao da ponte falhou` em `run_20261208_103418.jsonl`, antes de iniciar a caça. A implementação fazia duas chamadas VirtualAllocEx seguidas e só depois verificava os resultados, sem guardar o erro do Windows. Esse log antigo não permite determinar a causa da falha. Na conferência posterior, o PID 11452 configurado no perfil do Alfeim já não constava nos processos abertos; isso não prova que estivesse encerrado no instante da alocação. Não houve evento de falha Aika encontrado na consulta recente ao log Application.

Cada página agora é alocada e conferida separadamente. A falha guarda imediatamente GetLastError, informa etapa/PID/código do Windows e consulta se o processo encerrou. Distingue acesso negado, memória indisponível dentro do processo e limite de memória comprometida do sistema. Não instala nem repete a ponte após a falha; a limpeza existente libera as páginas já reservadas antes da instalação. Espaço virtual disponível no cliente de 32 bits não equivale a RAM física livre do PC. Nenhum cliente foi fechado, reiniciado ou substituído automaticamente nesta correção; é necessário abrir novamente o Alfeim e selecioná-lo no painel para uma nova tentativa real.

36 testes offline de alocação, ciclo da ponte e entrada passaram. Cobrem preservação do erro, cliente encerrado, acesso negado, limite de commit, falha de consulta e limpeza após alocação parcial. O diagnóstico atual é salvo em `app_sessions/diagnostico_alocacao_alfeim_20261208.json`. A causa Win32 da ocorrência antiga permanece indeterminada.

## Pausas de rota, caminhada à Liola e tentativa W + normal — 05/12/2026

Logs examinados: run_20261205_004051.jsonl registrou às 00:50:03 a espera programada de 5s por Penzas, liberada às 00:50:09. CircuitoTermes e subclasses agora permitem avançar do ponto quando o motor em segundo plano forneceu duas listas vazias consecutivas, com intervalo máximo de0,8s e posição deslocada no máximo2 unidades. Leitura antiga, mob presente ou chegada sem duas observações preserva a espera. O modo visual mantém a política anterior. O texto do painel para essa conferência deixa de anunciar uma espera fixa.

Na renovação, verificar() chamava o detector visual Elter periodicamente dentro da própria caminhada e de esperar(). Medição offline em build/entrada_domination.png sem modal: detector levou1,122s. Durante navegação com cancelar CTE nativo disponível, mantém verificação binária de CTE, parada, HP e controle; a captura visual fica para as etapas fora da navegação, inclusive antes do diálogo. Sem cancelamento nativo disponível preserva a alternativa visual. Depois de uma verificação visual, relê a posição do jogador. Caminhada limpa o destino no finally inclusive em erro e restaura o estado de navegação.

A opção cancel_normal estava gravada como True nos quatro perfis, mas o motor forçava False no modo de segundo plano. O cancelamento legado 1rr1ww continua separado. A primeira implementação de EntradaMotor.executar_w1 enviava W down/up ao HWND e o ataque pela ponte. Isso permitia que W caísse no chat; em 08/12/2026 esse trecho foi substituído por movimento nativo na thread, sem mensagem de teclado. Envia um destino de no máximo 0,35 unidade na direção do alvo, aguarda até 35ms pelo controle existente e para o movimento no finally, inclusive em interrupção ou erro. Reconfere ID, hostilidade, HP, alcance, skill no slot e recarga antes/depois do pulso. Só repete o deslocamento no mesmo ID após nova queda de HP; sem novo dano continua com o normal. Na borda de 2,2–2,4 unidades e com posições praticamente coincidentes usa normal sem deslocamento. Movimento desatualizado é recusado sem recorrer ao teclado. action.combo_w='w+1' permanece por compatibilidade e registra envio, não sucesso do cancelamento. O deslocamento direcionado ao alvo substitui o W textual; não comprova equivalência ao W manual nem redução de animação/recarga.

A correção passou em 65 testes offline de entrada, combo, cancelamento e combate das Templárias. Incluem ausência de mensagens de teclado, novo dano, troca de alvo/recarga durante o pulso, Parar, falha na espera, posição coincidente e movimento desatualizado. Não houve comandos enviados ao jogo nessa validação. Para carregar em motores já abertos, usar Parar → Começar; o novo log inicial informa “sem W textual”. Não adiciona captura ou monitor visual.

Pesquisa solicitada pelo usuário: descrição do vídeo de SharkeyGaming “How to Animation Cancel Your Skills, On every Class, No Macro!” (18/02/2026), https://www.youtube.com/watch?v=quj1jxg439E , orienta movimento W/S durante a animação após acionar a habilidade. Não foi possível assistir ao vídeo pela ferramenta; foi consultada a descrição indexada. Isso reforça que um pulso arbitrário antes do próximo ataque não comprova o bug de padrão. Referência histórica do publicador Aika2 (10/10/2012): https://gamenet.ru/games/aika/post/Rxa4/ distingue interrupção de animação de redução da recarga. Nenhuma das fontes valida os35ms nem a eficácia deste cliente/servidor. Validação real do cancelamento permanece pendente.

133 testes passaram para entrada, circuitos, sequência/calibração legada e integração da opção W+normal depois de dano. Após a alteração de navegação à Liola,126 testes direcionados passaram para renovação, compra, retorno, caminhada, sequência e circuitos. Incluem leitura antiga não liberando ponto, recarga/alvo trocados no meio da sequência, liberação de W em erro e fechamento nativo sem captura durante caminhada. Esses resultados não demonstram ganho de DPS nem ausência de pausas por conjuração/cura em jogo.


## Dez Butos Mutantes e renovação — 05/12/2026

Modo `cinzenta_buto_todos` separado do grupo antigo de três. `tools/validar_circuito_butos.py` lê todos os slots não vazios do registro 1375 (dez posições) e gera volta 1→7→6→2→5→4→3→8→10→9→1. Os dez trechos fechados foram validados nos arquivos de colisão e altura; também foram calculados caminhos completos de cada spawn à base 2641,1394 já usada na Floresta Cinzenta. Isso não comprova passagem real por objetos dinâmicos: o motor mantém reconfirmação pela grade do cliente e replanejamento.

O circuito filtra somente Buto Mutante e usa os mesmos mecanismos de seleção direta, visitas e retirada por falta da bênção. A renovação guarda o ponto e o cliente, recua à base configurável, usa cidade, renova na Liola e retorna ao mesmo circuito. O save do pergaminho precisa estar na rota ou a até oito unidades da base segura. Não é alterado o save do jogo.

A nova opção aparece no painel; selecioná-la habilita segundo plano e renovação, que podem ser ajustados antes de iniciar. Perfis antigos mantêm suas configurações; a base da nova rota é acrescentada sem substituir bases personalizadas. `tools/configurar_butos_swethc.py` grava cópia do perfil e altera somente seleção da rota/renovação, preservando skills, itens, poções e vínculo do cliente.

Validação: 37 testes de circuitos/renovação/retirada/seleção passaram e JavaScript do painel passou em `node --check`. Circuito e ida/compra/retorno completos ainda não foram executados no jogo com os Butos.


## Passe de batalha fechado por contrato nativo — 05/12/2026

No run_20261205_013543.jsonl, o passe foi identificado e houve três envios de fechamento em cerca de 1,4s. O log não registra qual condição impediu cada clique de fechar e não comprova falha do detector. O caminho visual calcula o X por deslocamento do título; a alternativa nova não usa esse cálculo.

PE multi validado: recurso 0x7579 em cena+0xedae0; botão Fechar 0x7578 é despachado para RVA0x14d4c0, que oculta o painel e zera cena+0xedde8. Opcode13 admite somente esse fechamento e os controles fixos do Jardim, valida assinatura/identidade/visibilidade e executa na thread da janela. Painel já fechado é recusado, sem alternar sua abertura. O host confirma ausência em memória antes de retomar.

EntradaMotor confere passe e CTE antes de tecla, skill, alvo, câmera e movimento. O loop de caça e a renovação também chamam essa barreira. O monitor pode descartar especificamente um passe antigo quando a ausência atual foi comprovada pela memória; outro tipo de modal permanece bloqueante. A detecção visual continua disponível para versões sem contrato nativo. O fechamento real de um passe aberto ainda precisa ser observado no cliente; o emulador e testes direcionados passaram.


## Morte da Erza durante recusa de comandos — 05/12/2026, 02:35

Run_20261205_022246.jsonl, cliente26744: morte02:35:51, posição2914.79,897.30. No último minuto houve57 heal_rejected do F4/1088; últimos30s sem action aceito. Bênção4960 continuava ativa, mana final100%, cura reportada pronta e nenhum modal visual registrado nesse minuto. Houve stun por parte de02:35:02..06, mas as recusas persistiram após seu término. O motor repetiu tentativas/reaproximação sem restabelecer ataque ou cura.

O processo consent.exe20004 da solicitação de leitura dos menus foi criado às02:35:05; início da sequência final de curas recusadas às02:35:08. Isso é correlação forte com a elevação do diagnóstico, não prova da condição interna que fez a função da skill retornar0. Havia avisos de captura congelada antes e durante a sequência. A análise não atribui a morte à falta de bênção nem ao passe. Evidência resumida em app_sessions/diagnostico_morte_erza_20261205_023551.json. Evitar novas solicitações de elevação enquanto outros personagens estiverem combatendo; iniciar a sessão elevada antes da caça. Não houve correção do motor de cura nesta etapa de diagnóstico.


## Reviver no local salvo e retomar o circuito — 05/12/2026

`auto_revive` é habilitado por padrão e aparece no painel em Percurso. Atua no motor nativo em segundo plano. `hunt_bridge` supervisiona mortes tanto no motor quanto nos ciclos: a emissão finished/personagem_sem_vida é substituída por etapa de recuperação; os recursos do motor anterior são encerrados antes de instalar a ponte de ressurreição. Parar do painel/fechamento do canal deixam user_stop_requested explícito e nunca são limpos pela recuperação; F12 continua interrompendo.

Contrato no PE multi SHA e286c435...: modal em cena+0x69c, visível em+0x29, tipo5 em+0x1c0. O despacho RVA0xe6190 identifica tipo5 e chama RVA0xe60d0. No modo normal (globais RVA0x2e267d4 e0x2e267c4 zeradas), essa rotina solicita retorno normal, sem parâmetro de item. Opcode14 revalida personagem HP0, modal/identidade/tipo/visibilidade e modos especiais na thread da janela. Assinatura validada antes do envio. Não usa o menu de ressurreição no próprio local nem seus itens. A análise estática é reproduzida por tools/analisar_menus_nativos.py.

`recuperacao_morte` guarda o ponto de retomada em control e app_sessions/retomada_morte_PID.json, validando PID, HWND e modo antes de reutilizar. Atualiza somente a região da caça; passagem por NPC/cidade/retirada não substitui o ponto. Circuitos usam o spawn mais próximo do trecho observado; base livre preserva o ponto/base configurado; DG retoma pelo portal externo do modo selecionado, sem contar a morte como conclusão.

Worker por cliente aguarda o modal, envia uma ressurreição normal e confirma três posições estáveis com HP positivo. Ausência de resposta expira em45s sem repetir um envio aceito. Após reviver, limpa a agenda de buffs e a prova de entrada anteriores à morte. RotaRetomada usa colisão/altura estáticas e o navegador local do motor para regressar ao ponto, combatendo apenas hostis colados a até3,5 unidades; chegada a até5,5 unidades permite retomar o circuito. Falha de caminho, nova morte no retorno, falta de modal ou de confirmação interrompe e informa o motivo, sem alegar recuperação concluída.

Validação:137 testes direcionados passaram, incluindo reviver uma vez, espera sem resposta, isolamento do contexto, exclusão da cidade, parada manual, continuação pelo supervisor e preservação de erros com personagem vivo. Emulação x86 valida HP positivo, tipo diferente, modo especial e modal já fechado como recusas. Nenhuma morte foi provocada para teste; recuperação completa real ainda não validada. O código só entra nas sessões após Parar/Começar no painel. O usuário pediu não observar a tela; esta implementação não fez capturas nem iniciou novas elevações.

## Cinco Penzas de Termes leste — 07/12/2026

Novo modo `termes_penza_leste`, separado do corredor antigo: [cinco Penzas perto de 2723,723](CIRCUITO_PENZA_LESTE.md). Volta fechada pelos slots 16,11,15,14,1, com seleção somente do mutante 1377, movimento pela thread do cliente, retirada própria até 2682,676, renovação na Liola e retomada após morte integradas. Habilitar a rota no painel não reescreve skills nem inicia outra conta.

Novo modo `termes_verit_misto`: [Verits normais e mutantes em torno de 2900,727](CIRCUITO_VERIT_MISTO.md). Percorre 23 cadastros normais e cinco mutantes em uma volta de 341,23 unidades, selecionando ambas as espécies por template, com retorno à base segura, renovação e recuperação após morte integrados. Mantém captura sob demanda e não altera os filtros dos circuitos anteriores.

## Bênção e acesso ao circuito após reviver — 07/12/2026

Diagnóstico pelo log da ErzaSama `run_20261206_235436.jsonl`: reviveu normalmente, confirmou posição `2681,683` e iniciou retorno ao destino salvo `2912,897`. As amostras de telemetria do retorno não continham Bless/Mass Bless (4945..4960). O supervisor antigo não consultava os efeitos antes da caminhada. Durante um `percurso` temporário, o motor usa modo base e não cria a retirada própria de Penza/Verit, portanto a checagem normal da caça não cobria essa etapa. Outro log do Domination terminou o retorno pelo limite de cinco minutos. Os logs demonstram falta de bênção no trecho da Erza; não provam que uma colisão específica causou a morte anterior.

A recuperação agora consulta os efeitos por memória antes de sair. Presença confirmada libera retorno sem compra. Ausência exige três leituras e pelo menos um segundo consecutivo; falha de leitura não é ausência, e a confirmação inconclusiva expira em dez segundos sem iniciar caminhada nem compra. Com renovação habilitada, registra o setor salvo no contexto nominal, usa o ciclo existente de cidade/Liola/compra/retorno e reconfirma vida/bênção antes de liberar a caça. Tudo continua dentro da thread de recuperação por cliente; o motor anterior já encerrou seus recursos. Parar/F12 não são apagados durante a compra ou a volta.

O ponto normal de renascimento em Termes (2681,683) fica a aproximadamente 7,5 unidades da base 2682,676. Ele pode ser usado como saída segura dentro do raio de oito já usado no ciclo; isso não substitui a base configurada da Floresta Cinzenta. `base_saida` é temporária, restrita à base Termes ou à base configurada e exige posição correspondente; após o pergaminho da cidade, a base original é restaurada. Posição fora dessas bases e da cidade não é presumida segura. Itens, débito, efeitos e destinos continuam sujeitos às validações existentes do ciclo.

O retorno de Verit vindo de fora do circuito passa por 2821,854, o acesso já configurado para a retirada. Esse ponto intermediário agora é usado tanto na retomada após morte com bênção quanto na volta da renovação. O último setor salvo, o modo e o vínculo PID/HWND permanecem isolados por cliente. A chegada à retomada aceita até oito unidades, sem exigir a coordenada exata. A rota temporária mantém chave estável dentro do trecho (antes mudava a cada célula, reiniciando o detector de estagnação do navegador); uma passagem rejeitada passa a ser excluída também do caminho global, que é recalculado sem pular o acesso. Os textos deixam de anunciar entrada de DG/portal no retorno de campo aberto.

Validação: 153 testes direcionados passaram (recuperação, bênção, renovação, retirada, parada, contratos e navegação). Um teste antigo de retorno precisou declarar a thread simulada encerrada, preservando a guarda real que impede capturas sobrepostas. Os sete destinos do circuito Verit leste foram calculados offline a partir do renascimento via 2821,854; todos tiveram caminho completo, colisão/altura estáticas válidas e término a até três unidades do destino. Evidência em `app_sessions/validacao_retomada_erza_20261207.json`. Isso não prova passagem por obstáculos dinâmicos ou o fluxo completo real; nenhuma morte foi provocada, nenhuma tela observada e nenhum personagem movido por esse teste. A alteração carrega no próximo Parar/Começar do motor; perfis e Huntings em execução não foram reiniciados nesta correção.

## Histórico da reconexão da ponte — 06/12/2026

Circuito adicional: [Leopold junto à Cidade dos Anciões, 679/2677](CIRCUITO_LEOPOLD.md), com oito pontos, Huerons próximos e retomada após morte no mesmo percurso.

SweThc, cliente 25860, `run_20261206_074204.jsonl`: ressurreição enviada às 07:47:17.909, vida/posição confirmadas às 07:47:18.361, início do retorno às 07:47:18.739 e timeout da ponte às 07:47:20.277 (BRT). O retorno não chegou a registrar a conexão inicial da ponte. O log comprova a falha ao reconectar, mas não registra a causa interna do atraso da thread. A rotina anterior considerava suficiente ler três posições com vida, separadas por 150 ms, sem verificar se a janela já processava mensagens após o renascimento.

`entrada/prontidao_janela.py` valida PID/HWND antes e depois de uma sonda `WM_NULL`, com prazo de 250 ms e flags `SMTO_BLOCK | SMTO_ABORTIFHUNG | SMTO_ERRORONEXIT`. A sonda não muda foco, não instala ponte nem envia tecla/clique/ação de jogo. O retorno da API indica resposta; o LRESULT zero de WM_NULL é válido. Uma janela encerrada ou pertencente a outro PID interrompe a recuperação.

O worker de recuperação exige pelo menos um segundo consecutivo de vida positiva, posição/identidade estáveis e respostas da janela antes de liberar a instalação da nova ponte. Relê vida/posição depois da sonda para não usar uma amostra anterior à espera. Timeout, pausa, mudança de posição/identidade, HP zero ou falha transitória de leitura reiniciam a confirmação. A espera permanece dentro do limite global de 45 segundos e respeita Parar/F12. A transição aparece como `reviver_carregando`. Ressurreição já aceita não é reenviada; o timeout real da ponte continua sendo erro, sem repetição de comandos incertos.

Validação: 24 testes de recuperação, prontidão, ponte sem cena e proteção de falhas passaram. Cobrem vida/posição disponíveis antes da janela, perda de resposta durante a confirmação, cena temporariamente indisponível, timeout permanente, PID diferente e parada durante carregamento. A correção é compartilhada pelos perfis/circuitos e carrega no próximo Parar/Começar. Não foram alterados perfis, skills ou os processos em execução; a nova recuperação ainda precisa ser observada numa ocorrência real, sem provocar morte para testar.

## Sangue Sagrado como sustento das templárias — 07/12/2026

Para a regra de cura de Sangue Sagrado (ID 1146 conferido nos perfis), o motor prioriza sua ativação sobre Remediar e a cura direta separada. Mantém os atalhos, limites de HP, mana e intervalos configurados. Poções emergenciais e defesa preservam a prioridade. Efeito ativo impede repetir Sangue Sagrado. A ativação é confirmada pela execução/recarga ou pelo aparecimento de um efeito novo; não exige recuperar HP antes de voltar a atacar, pois o sustento depende do dano. Efeito antigo isolado não confirma novo envio e falha de ativação não acumula falhas de cura instantânea no guard de controle.

Com Sangue pronto ou ativo, um alvo hostil vivo a até 2,4 m e HP acima de 35%, Remediar fica como reserva. A confirmação considera o alvo próximo mesmo antes da transição para o estado de combate, sem liberar antecipadamente skills ofensivas. HP de até 35%, ausência de alvo próximo, falta de efeito com Sangue indisponível ou recusa do envio liberam a alternativa, respeitando os limites originais dela. Não há promessa de sustentação suficiente contra qualquer quantidade de dano.

A decisão reutiliza efeitos e recargas já lidos pelo motor e mantém o envio pela ponte/thread existente. Sem capturas adicionais, novos workers ou alteração dos perfis. Aplica-se a ErzaSama, SweThc e Domination que já têm essa regra; a cura de Alfeim permanece igual. Carrega ao iniciar um novo motor com Parar → Começar; processos em execução não foram reiniciados nesta alteração. Testes em `tests/test_sustento_templaria.py` cobrem prioridade, confirmação sem aumento de HP, retomada do ataque e alternativas de emergência.

## Chegada automática ao circuito de campo — 07/12/2026

O início do motor agora prepara uma chegada quando o jogador está no mapa cadastrado, mas fora da faixa do circuito. Usa a base configurada válida ou o primeiro ponto do plano, sem alterar o perfil. Suporta circuitos de Termes, Cinzas, Ungor e Leopold e o grupo legado dos três Butos. Quem já está na faixa continua de onde está, preservando a retomada após morte ou renovação. Os fluxos específicos de entrada de DG e o modo de base livre continuam próprios.

Para chegar, valida o cliente, a grade viva S01 e os setores de 512 unidades dos planos da mesma família. Essa conferência evita confundir cidade, outra região e instância de DG com coordenadas parecidas. Reconfere os hashes das fontes e calcula A* completo com colisão, altura e custo de afastamento das paredes. Reutiliza `RotaRetomada` e a navegação local para confirmar trechos curtos e excluir passagens que falham, com uma chave estável entre células. Sem caminho completo, não manda uma reta atravessando obstáculos. A identificação geográfica cobre os setores cadastrados, sem descobrir ou atravessar portais entre mapas.

A chegada roda no worker do Hunting pela ponte existente, com cura, defesa de hostis a até 3,5 m, Pausar/Parar/F12 e verificação periódica de cliente/cena. A captura do primeiro motor é encerrada antes de iniciar o motor do circuito; não há motores simultâneos. Chegar exige distância de até oito unidades e estar na faixa válida. O evento de fim da chegada não encerra o painel: a caça começa automaticamente. O planejamento global só ocorre na preparação ou em bloqueios reais, sem virar busca de tela no laço de combate.

Validação offline com os arquivos reais de `Env`: Verit leste de (2918,429; 836,107) para (2864; 821), 52 células em 0,235 s; seis Croshus de (2641; 1394) para (2955; 1311), 335 células em 1,031 s; Leopold de (624,5; 2641,5) para (679; 2677), 53 células. Todas as passagens e a chegada à faixa foram conferidas. Coordenadas de origem bloqueadas no terreno são recusadas, não tratadas como caminháveis. Tempos são do planejamento offline, não da caminhada real.

## Correção da identificação do mapa de chegada — 08/12/2026

A validação inicial da chegada comparava o identificador real da cena com `1`, que é somente o índice de `Env/z01.hgt` usado na grade estática. Isso recusava personagens que já estavam em Termes. A sonda passiva `tools/diagnosticar_chegada_mapa.py` confirmou `30005` nos clientes Domination, ErzaSama, SweThc e alfeim; resultado em `app_sessions/diagnostico_chegada_mapa_20261208.json`. A origem da grade também varia conforme o carregamento de setores e não é a identidade do mapa.

`MAPA_CAMPO=30005` agora identifica a cena na preparação e durante a caminhada. A conferência de setor, cliente, terreno e caminho continua ativa. Erros de região incluem circuito, posição e identificador lido para permitir diagnosticar recusas sem supor que o jogador mudou de mapa. Testes reproduzem as três posições reais de Termes com ID 30005, recusam o índice estático 1 e outro identificador de instância. A sonda só lê memória, sem ponte, captura, tecla ou clique.

Os quatro personagens passaram a ser aceitos nas posições lidas: Domination e alfeim já estavam nos circuitos; para ErzaSama foi calculado caminho livre de 181 células até (2864; 821) e para SweThc, 33 células até o mesmo início. Resultado em `app_sessions/validacao_chegada_mapa_20261208.json`. Esta conferência calculou os caminhos sem enviar movimento.

## Combate contra hostis móveis próximos — 07/12/2026

A templária deixava o primeiro ataque normal condicionado ao mob ficar parado e só liberava as skills em área depois de causar dano. As condições podiam se impedir mutuamente. Agora o movimento do alvo não rearma indefinidamente a espera do normal; conserva confirmação inicial, intervalo de repetição, recarga e execução atual. Skills ofensivas podem abrir a luta, respeitando a regra configurada de mana, quantidade de mobs, alcance, alvo vivo confirmado e agenda de ações.

A defesa local passa a iniciar com dois hostis, mantendo os limites de cinco unidades e altura compatível. Enquanto está ativa, não adota um alvo distante e interrompe uma perseguição distante para selecionar os próximos. Não abandona a confirmação de HP zero de um alvo morto ao fazer essa troca. A limpeza mantém os limites existentes de tempo e colisão, sem perseguir hostis para outro spot.

`tests/test_chegada_circuito.py`, `tests/test_normal_templaria.py`, `tests/test_limpeza_templaria.py` e `tests/test_motor_limpeza_templaria.py` cobrem mapa/cliente errado, parede sem caminho, desvio e replanejamento, proximidade válida, parada definitiva, entrega automática à caça, dois hostis, mob em movimento e skill em área antes do primeiro dano. Sem alterações de skills, atalhos ou processos dos perfis para aplicar essas decisões.

## Deslocamento sem combate pelo acesso da renovação — 08/12/2026

A pedido do usuário, a chegada inicial e a volta após reviver seguem até o spot sem selecionar, perseguir ou atacar hostis do trajeto. `RotaRetomada.sem_combate` é herdado por `RotaChegada`; ambos recusam alvos e entregam lista de mobs vazia ao motor. Durante essas etapas, o perfil temporário também retira skills ofensivas, buffs de combate e Sangue Sagrado, cujo sustento depende de atacar. Cura direta, poções, tratamento de avisos, colisão e Pausar/Parar/F12 permanecem ativos. O perfil salvo e a rotação normal de caça não são alterados; as ações de combate voltam ao iniciar o motor do circuito após a chegada.

A preparação de `RotaChegada` passa a chamar `renovacao_termes.acesso_retomada`, a mesma função usada em `CicloGiovanni.usar_retorno` e na recuperação após morte. Fora do circuito dos Verits, a passagem obrigatória é (2821; 854), antes do destino do spot. Os pontos obrigatórios são os mesmos nos três fluxos; a navegação ainda pode contornar colisões recentes entre eles, sem prometer a mesma sequência de células quando o terreno vivo muda. Circulação dentro da DG e sua liberação de bloqueadores conservam o comportamento próprio.

Validação: `tests/test_retorno_sem_combate.py` executa o motor com três hostis próximos seguindo o personagem até a chegada. Confere ausência de seleção/ataques, passagem pelo acesso da bênção, retomada ao alcançar o destino, cura direta com HP baixo, Parar definitivo e preservação do perfil original. Regressões de chegada, retorno, ressurreição e renovação são executadas junto desses cenários.

## Mesma rotina de caminhada da bênção — 08/12/2026

O usuário mostrou que copiar apenas a passagem (2821; 854) não reproduzia o caminho da volta da bênção: `RotaRetomada` ainda planejava A* global e enviava alvos intermediários diferentes dos usados por `CicloGiovanni.caminhar`. Essa alternativa global foi removida da chegada e do pós-revive. As classes agora guardam destino, passagens e validação do cliente/cena; não carregam uma grade global nem calculam outra trilha.

`CicloGiovanni.voltar_ao_setor` concentra a sequência de caminhada que já existia em `usar_retorno`. A renovação chama esse método após confirmar o pergaminho; chegada e pós-revive chamam o mesmo método pelo executor `retorno_caca`. Assim os três passam pela própria `CicloGiovanni.caminhar` e `_caminhar_continuo`, com o mesmo `NavegadorLocal`, chave de destino, alcance, avanço de 10,5, recálculo de passagem e espera de 80 ms. Não há monitor visual concorrente nessa caminhada; o tratamento de bloqueadores e vida é o mesmo do ciclo existente, sem comprar, teleportar ou executar caça durante o deslocamento.

Na chegada, circuitos de renovação usam `origem_retomada` com o PID, HWND e modo atuais para recuperar também o destino salvo da bênção. Sem contexto, permanece o destino inicial validado do perfil. O pós-revive conserva seu setor salvo. Mesma origem/destino e mesmas leituras do terreno produzem a mesma sequência; posições iniciais ou obstáculos diferentes ainda podem alterar os trechos necessários. Mudança de cliente/cena interrompe o executor e libera movimento/ponte.

`tests/test_caminhada_retorno_unificada.py` compara os destinos efetivamente enviados pelo fluxo da bênção, início e pós-revive num terreno com parede: as três listas são iguais. Também confirma que a chegada usa o destino salvo, sem transportar contexto de outro PID. Os testes de deslocamento mantêm a verificação de três hostis ignorados, cura e Parar. Esses cenários substituem os antigos testes do planejador global removido. A prova é simulada; não envia movimento aos jogos.

## Falha de cura não encerra retorno/renovação — 08/12/2026

O retorno compartilhado ainda encerrava o Hunting com `Vida baixa na renovação e cura automática desativada`, inclusive quando havia poção de HP na barra. `recuperar_vida` agora tenta a cura configurada por até quatro segundos e usa uma poção como alternativa. Sem cura configurada, tenta a poção diretamente, sem exigir ativar `heal_enabled`. Sem alternativa confirmada ou se o envio for recusado, devolve o personagem vivo ao fluxo e agenda nova conferência após três segundos; não levanta erro fatal por configuração de cura ausente ou por não alcançar 80% no prazo.

A poção precisa estar em um slot atual do tipo item, ter nome de poção de HP lido da tabela e continuar no mesmo slot após a identificação. Prefere os atalhos HP configurados, ignora o atalho reservado da cidade, teclas com modificadores e F12. Não usa pergaminho ou outro consumível por suposição. A consulta da alternativa é pontual e limitada pela agenda, sem novo monitor ou aumento do trabalho visual. Morte real segue para o supervisor de ressurreição, e Parar/F12 continuam definitivos.

`tests/test_fallback_vida_renovacao.py` reproduz cura desativada, poção confirmada, ausência/recusa de poção, barra mudando, repetição sem loop apertado e parada/morte. O teste de deslocamento também percorre até o spot com HP baixo e cura desativada, sem atacar os três hostis que seguem o personagem. A alteração não remove as validações de identidade do cliente nem a confirmação de compras e pergaminhos.
