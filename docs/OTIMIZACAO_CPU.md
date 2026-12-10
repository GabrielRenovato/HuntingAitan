# CPU dos motores — 06/12/2026

## Padrão de otimização a preservar

Referência conferida em 07/12/2026, a pedido do usuário para seguir a otimização feita pelo Claude no dia anterior. As alterações seguintes devem reutilizar os componentes compartilhados abaixo, inclusive ao adicionar circuitos ou etapas de recuperação.

- **Captura sob demanda:** `CapturaJanela.quadro_chegou` copia somente quando há pedido, no primeiro quadro ou para renovar a reserva a cada 1,5 s. `quadro_recente` aguarda até 0,5 s por um quadro posterior ao pedido e rejeita reserva com mais de 3 s. Não reinstalar cópia de imagem em toda chegada nem reutilizar indefinidamente um quadro antigo.
- **Buffers:** copiar somente a área cliente que será entregue; `desvio` usa `cv2.meanStdDev`, preservando o resultado do desvio padrão sem converter toda a imagem para float64.
- **Cadência adaptativa:** `ObservadorAvisos.intervalo` usa 1 s depois de duas leituras limpas e 0,2 s enquanto há aviso, falha ou fechamento ainda não confirmado. Esses intervalos pertencem ao monitor visual; não são esperas de combate, cura ou movimento.
- **Busca visual reduzida:** `DetectorConversa` procura candidatos em meia resolução e confirma os picos na resolução original. Mantém busca completa na primeira chamada, enquanto a janela foi detectada e a cada 15 s. Preservar as confirmações e a alternativa completa.
- **Isolamento e encerramento:** o monitor e o ciclo de renovação usam `CapturaIsolada`. `CapturaJanela` marca fechamento, executa `stop` e aguarda `wait`; o motor aguarda o monitor terminar antes da transição e recusa sobreposição se ele continuar vivo. Nenhuma rota deve criar seu próprio monitor concorrente.
- **Dados estáticos e estado vivo:** planos/segmentos de circuitos podem ser reutilizados; vida, posição, alvo, recarga e efeitos precisam de leituras recentes. Manter a prova nativa de ausência de passe/CTE descrita abaixo, com alternativa visual quando ela não for conclusiva.

A revisão do circuito `termes_penza_leste` e da recuperação após morte confirmou que reutilizam esse caminho compartilhado. O plano e os segmentos do circuito são carregados com cache; a retomada consulta a bênção por dados internos e chama o ciclo existente. Não foi necessário substituir a implementação de captura nem adicionar outra thread observadora.

Regressões principais do padrão:

```powershell
.\.venv\Scripts\python.exe -m unittest tests.test_captura_sob_demanda tests.test_captura_encerramento tests.test_cadencia_avisos tests.test_captura_isolada tests.test_otimizacao_cpu -q
```

## Separação entre validar avisos e reconhecer loja — 08/12/2026

A validação nativa do menu pode retornar None sem capturar, quando `visual=False` e nenhum aviso interrompeu o NPC. `operacoes_npc.tela` agora pede uma imagem nova somente quando precisa devolvê-la para reconhecer menu, loja ou pergunta e a guarda não produziu imagem. Isso corrige o None em `InterfaceMina.achar` do Domination, sem transformar toda sondagem nativa em OCR visual. A cadência de avisos permanece a mesma; quadros anteriores a cliques não servem como alternativa. Não foi medida variação de CPU total nesta alteração. Os 104 testes direcionados de NPC, Jardim e captura/otimização passaram.

## Memória de colisão do Jardim — 08/12/2026

Arestas de movimento que falharam durante a DG passam a ser guardadas na instância de recuperação, além do cache local de 20 segundos. A gravação ocorre somente quando o navegador reporta `passagem_bloqueada`; reaplica as exclusões nas grades existentes, sem nova consulta ao jogo ou imagem. Uma colisão gera no máximo a tentativa imediata adicional já disponível no navegador compartilhado. Somente o critério de falhas repetidas controla a recuperação de saída/reentrada; vida, posição e alvo continuam sendo lidos pelo fluxo atual. Não adiciona thread, polling nem OCR. Foram aprovados 154 testes distintos nas suítes direcionadas; CPU total e recuperação física ainda não medidos no jogo.

## Mina em segundo plano — 08/12/2026

A Mina reutiliza a mesma recuperação de arestas do Jardim, o seletor regional por ID e o leitor local de grade. As exclusões de colisão são armazenadas na instância, com invalidação dos custos de candidatos quando necessário. Entrada/saída passam pela captura isolada já existente; o ciclo consulta responsividade da thread e estabilidade do mapa apenas nas transições. Nenhum monitor visual concorrente nem sondagem de imagem extra foi acrescentado ao combate. O modo não exige foco nem move o cursor global, mas reconhecimento do portal/indicador permanece sob demanda. Foram aprovados 238 testes direcionados; CPU total e funcionamento ao vivo na Mina ainda não medidos.

### Alternativa de reconhecimento da Mina — 08/12/2026

A alternativa visual da entrada roda somente quando os modelos não encontram controle, com no máximo uma thread de OCR, um resultado pendente e intervalo mínimo de um segundo entre inícios. O OCR usa uma thread de execução interna e reutiliza a instância durante a operação. A captura continua sendo a já solicitada pelo controlador de interface; a caça não ganha outro monitor ou captura concorrente. Os 92 testes direcionados passaram; consumo real de CPU e entrada automática ao vivo ainda não foram medidos nesta revisão.

### Prioridade de menus na Mina — 08/12/2026

Durante a interface da Mina, um modelo de portal não impede mais que a alternativa assíncrona procure o menu seguinte. Um resultado anterior válido também não congela a atualização. O limite continua sendo uma thread de OCR por interface, fila unitária e intervalo mínimo de um segundo entre inícios, sem captura extra e sem monitor visual novo no combate. A trava de progressão usa somente estado em memória ligado a PID/HWND. 113 testes direcionados passaram; não houve nova medição do consumo de CPU do PC.

### Confirmação nativa dos painéis da Mina

Seleção de Elite, Entrar e confirmação do grupo consultam os contratos existentes dos painéis, com índice próprio 4 e operação 16 na thread do jogo. Duas leituras estáveis e um envio por painel/fase evitam buscas de imagem e repetições desnecessárias. A captura fica adiada, como no Jardim, e só é iniciada se a operação realmente precisar de imagem. A confirmação final pode usar seleção/mapa/spawn ou conservar o indicador visual quando a troca de mapa não for comprovada. 119 testes passaram; a prova real levou 32,69 segundos e ainda utilizou o indicador visual na confirmação final. Não foi feita nova medição de CPU.

## Medição inicial

### Alternância de caminhos — 08/12/2026

A alternância de trajetos reutiliza a grade e o cache do `NavegadorLocal`, sem novos quadros, monitores ou leituras de terreno a cada callback. A escolha fica fixa por trecho/volta; as buscas adicionais só acontecem quando há planejamento, com teto de 1200 nós por busca e retorno ao caminho normal se a alternativa não for confirmada. A caminhada continua enquanto um destino idêntico estiver ativo, em vez de reenviar a mesma chamada nativa. A validação inclui ausência de releitura de grade na passagem pelo waypoint intermediário. Não foi medida redução de CPU total no PC nesta alteração.

### Conferência da compra e do retorno — 07/12/2026

Os logs `run_20261207_073719.jsonl` e `run_20261207_073839.jsonl` registram bênção paga confirmada por débito/efeito e retorno concluído, respectivamente às 07:38:26 e 07:39:55 (America/Sao_Paulo), depois da alteração de captura sob demanda. Isso comprova funcionamento nessas sessões, sem garantir todas as situações.

Na sessão `run_20261207_075519.jsonl`, do Domination, a compra foi confirmada às 07:55:35 com efeito 4960 e saldo 6.028.915; às 07:55:38 ocorreu `Setor de retomada não corresponde ao circuito selecionado; caça permanece parada.` O perfil atual seleciona `termes_verit_leste`, mas sua base é 679,2677, do circuito de Leopold, e não existe contexto de renovação para o PID atual 22116. A Erza, PID 12708, também seleciona Verit leste com base de outro circuito, 2882,1154, sem contexto para esse PID. A chamada offline de `origem_retomada` com esses perfis reproduziu o mesmo erro em ambos. SweThc e alfeim tiveram destinos válidos nessa conferência. Não se reaproveitou contexto de outro PID/HWND nem se alterou o ponto salvo do jogo.

As falhas das 07:45–07:47 registram janela minimizada. A sessão da Erza às 07:49:49 registrou interação enviada à Liola sem confirmação visual do menu; os textos do diagnóstico não contêm a opção paga. Esses registros não provam regressão causada pela otimização. A condição de janela minimizada já era rejeitada antes da mudança de cópias.

Na versão diagnosticada, `GuardaMenuNPC.conferir(visual=False)` ainda pedia uma captura mesmo sem detector visual nem interrupção nativa. Uma captura indisponível podia interromper essa conferência, e a espera por quadro novo acrescentava atraso às verificações frequentes. Esse trecho é anterior à otimização de 06/12. O prazo `_convite_em` também era adiado nas chamadas somente nativas. Não há evidência suficiente para atribuir a falha específica de abertura da Liola a esses dois pontos.

82 testes de compra, retorno, menus interrompidos, captura sob demanda e isolamento passaram. A análise usou arquivos e testes offline: não enviou comandos, não gastou ouro, não reiniciou Huntings nem alterou perfis. O defeito de destino incompatível é independente das cópias de imagem; os testes anteriores da otimização não cobriam os perfis reais com bases de outros circuitos.

### Correção após o diagnóstico

O destino agora é resolvido antes de abrir a captura ou comprar e fica fixado durante o ciclo. Contexto válido do mesmo PID/HWND e modo continua tendo prioridade. Sem contexto, se a base veio de outro circuito, `base_retomada` escolhe entre os pontos cadastrados e válidos do modo atual o mais próximo da sua base segura. Não tenta recuperar a posição de outro personagem. Um contexto existente inválido continua bloqueante antes de gastar ouro; não é substituído silenciosamente. A validação do perfil também normaliza bases incompatíveis, preservando bases válidas, skills e poções.

Na conferência offline dos perfis reais, Domination e Erza passaram a resolver 2864,821 no Verit leste; SweThc manteve 2723,723 e alfeim manteve 2882,1154. Esse ponto de entrada substitui somente a base incompatível na ausência de contexto; não recupera um setor antigo perdido e não muda o save do pergaminho dentro do jogo. Os arquivos dos perfis não foram regravados pela conferência.

`GuardaMenuNPC` dispensa o pedido de imagem quando `visual=False` e não houve interrupção nativa. Interrupção detectada mantém captura, limpeza e invalidação completa do menu, e menu já invalidado continua bloqueante. O prazo visual só é atualizado nas conferências visuais, mantendo a verificação periódica mesmo com chamadas nativas frequentes. Captura sob demanda e encerramento do monitor permanecem no padrão anterior.

Os novos casos estão em `tests.test_regressao_renovacao`: bases reais incompatíveis, prioridade do contexto salvo, oito circuitos com entrada válida, recusa antes da compra, preservação das skills, indisponibilidade de imagem na sondagem nativa e prazo visual sem adiamento infinito. Motores já iniciados carregam a correção em Parar → Começar. Nenhum foi reiniciado automaticamente nesta revisão.

Validação final: 175 testes passaram, abrangendo essas regressões, compra/retorno, menus interrompidos, recuperação após morte, circuitos, perfis, reações e otimização de captura. É validação offline; o fluxo completo não foi executado novamente no jogo nesta revisão.

Amostra de oito segundos, normalizada pelos 12 processadores lógicos do Ryzen 5 5600X:

| Processo | Personagem | CPU total do PC |
| --- | --- | --- |
| Motor Python 21896 | Domination | 8,34% |
| Motor Python 19868 | SweThc | 7,70% |
| Motor Python 7764 | alfeim | 7,44% |
| Captura Python 13632 | Domination | 1,68% |
| Captura Python 1680 | SweThc | 1,65% |
| Captura Python 22820 | alfeim | 1,56% |

Os três motores e capturas somaram cerca de 28,37% na amostra; os painéis Electron ficaram abaixo de 1% no total. Os clientes do Aika somaram outros 36,64%, e o serviço de sincronização do OneDrive apareceu com 8,61%. Nada foi encerrado nem teve afinidade/prioridade alterada. Uma amostra posterior incluiu um quarto motor da Erza, portanto não serve para comparar o total com a primeira.

## Gasto visual

Uma imagem já gravada de 1280×960, `build/entrada_domination.png`, foi usada sem capturar/controlar o jogo. A medição por detector encontrou cerca de 719 ms de CPU para passe, 1062 ms para CTE, 141 ms para eventos e 484 ms para conversa, sem avisos na imagem. Esse custo explica a disputa por aproximadamente um núcleo nos motores, embora a origem de cada thread em execução não tenha sido amostrada por profiler.

`avisos_ausentes` consulta somente os contratos de memória já validados no SHA multi. Só permite dispensar a busca visual específica de passe ou CTE quando o painel está ausente/oculto e a cena permanece a mesma. Painel presente continua sendo reconhecido; versão desconhecida, erro de leitura ou troca de cena preservam toda a busca visual. Arena, convites genéricos e conversa mantêm seus detectores. A ausência é consultada em cada quadro, não conservada em cache. Os fechamentos nativos e as barreiras antes dos comandos continuam ativos.

O detector Elter passa a converter a imagem para cinza uma única vez por quadro, mantendo as mesmas escalas/limiares. Matrizes de correlação temporárias passam por `nan_to_num(copy=False)`, sem duplicar grandes buffers. A tabela de tradução dos atalhos é reutilizada somente enquanto gestor, conteúdo da tabela de 468 bytes e layout do teclado forem idênticos. Slots, IDs de skills e recargas continuam sendo lidos a cada chamada, sem usar disponibilidade antiga.

Benchmark comparando o detector completo com a ausência nativa simulada, três repetições, mediana de tempo de CPU: 2093,75 ms → 593,75 ms, redução de 71,6% na etapa visual para essa imagem. Essa porcentagem não é redução medida da CPU total do PC, nem garantia de ganho em todas as cenas. Presença de modais ou falha da prova binária exige o trabalho completo.

```powershell
.\.venv\Scripts\python.exe tools/medir_custo_avisos.py --imagem build/entrada_domination.png --repeticoes 3
.\.venv\Scripts\python.exe -m unittest tests.test_otimizacao_cpu tests.test_protecao_falhas tests.test_dialogos_evento tests.test_aviso_elter tests.test_season_pass tests.test_modal_cte tests.test_paineis_nativos tests.test_recargas_barra tests.test_layout_teclado -v
```

71 testes passaram: incluem painel que reaparece entre quadros, perda de prova de ausência, outras versões, troca de cena, Arena/Social preservados, identificação visual em várias escalas e alterações imediatas de slot/recarga/atalho/layout. Nenhum intervalo de combate, cura ou leitura de recarga foi aumentado. A alteração carrega em um novo motor via Parar → Começar, sem precisar elevar outro processo.

A primeira tentativa de medir após a confirmação do usuário ainda encontrou o PID 21896, iniciado às 20:48, anterior aos arquivos alterados às 21:23. Logo, essa amostra não comprova o ganho ao vivo. O início da nova sessão registra “Otimização de CPU: ausência binária de passe/CTE…” para distinguir o código carregado. A comparação real ainda precisa de uma sessão iniciada após a alteração.

## Limpeza local compartilhada — 08/12/2026

A defesa do grupo junto ao mutante usa o pool nativo de entidades a cada 400 ms também durante combate de campo. Em classes sem o tratamento especial da templária, esse pool durante combate cobre somente 5 metros ou o raio maior exigido pelas reações configuradas. A contagem para área reaproveita a lista se ela tiver menos de 150 ms e cobrir a área consultada. Seleção fora de combate mantém o alcance da caça. Não foram adicionados threads, capturas de tela ou detectores visuais. Não há medição de CPU total para esta mudança.

## Conferência após carregar os quatro motores

As sessões das 21:42 e 21:44 registraram a otimização e telemetria de combate. A amostra seguinte, de 12 segundos, incluiu motor e captura por personagem: Domination 7,27%, ErzaSama 7,19%, SweThc 6,87% e alfeim 7,37%, total 28,70%. Os valores estão em `app_sessions/cpu_quatro_atualizados_20261206.json`. No Domination, 5,45% eram do motor e 1,82% da captura. A amostra inicial dele somava 10,02%; cenas, alvos e fases diferentes impedem tratar essa diferença como um ganho constante. A primeira amostra total tinha três motores, portanto não deve ser comparada diretamente com o total de quatro.

Durante a conferência, o retorno após ressuscitar revelou uma falha já registrada antes da otimização: `RotaRetomada` não possuía `observar_navegacao`. A classe base agora oferece uma implementação neutra, preservando os observadores específicos. Os 37 testes de recuperação, contrato das rotas, fluidez e otimização passaram. A retomada explícita de um personagem já vivo exige contexto salvo com o mesmo PID, HWND e circuito, não envia nova ressurreição e conserva Parar/F12. O lançador pode solicitá-la com `-Resume -RetomarRota`; a variável `AIKA_RESUME_REVIVE` é consumida no primeiro motor, sem rearmar nos próximos cliques em Começar. Não foi necessário reiniciar novamente as sessões que já estavam em combate.


## Serviço externo da Mina — 09/12/2026

Reparo e venda compartilham `operacoes_npc`, captura isolada sob demanda e a thread de entrada já existente. A busca dos dois NPCs ocorre só nessa etapa. Os planos até Danill/Annalynne usam a geometria local da entrada; não adicionam polling ou OCR ao combate. A classificação de venda da Mina preserva a proteção da barra e vende somente equipamentos comuns. Não foi medida mudança de CPU total nessa integração.


## Latência dos menus e da DG — 09/12/2026

As provas de venda anteriores registraram 7–27 s por equipamento. No serviço, a guarda ainda executava os detectores visuais de passe/CTE mesmo quando o cliente já comprovava sua ausência. Agora `GuardaMenuNPC` e entrada/saída da DG consultam `avisos_ausentes` em cada quadro: somente esses dois detectores podem ser dispensados, nunca Arena ou conversa. Falha de leitura mantém a busca completa. Captura isolada, frequência de atualização e proteção das transações permanecem.

`InterfaceMina` reutiliza apenas modelos redimensionados e tenta primeiro a escala já reconhecida; uma troca do modelo invalida o cache e todas as escalas continuam disponíveis. O serviço evita OCR da paisagem na primeira conferência de menu da Mina. Após a interação, preserva a busca completa como alternativa; Cerrar permite reduzir o recorte. Texto do menu só é reaproveitado quando opção e Fechar continuam idênticos na imagem nova. A segunda leitura ampliada de um tooltip reutiliza somente os recortes já lidos da mesma imagem, sem reaproveitar texto de outro frame ou dispensar classe, durabilidade e identidade do equipamento.

A entrada da Mina também pode ser confirmada sem OCR pelo envio nativo do grupo com Elite conferido, início fora da DG e duas leituras dentro do spawn. Só selecionar Elite, sem confirmar o grupo, não basta. O reconhecimento alternativo aceita o par Entrar Mina 1/Cerrar na faixa inferior até 94% da altura, mantendo o limite antigo para nomes de portal/chat; após interação nativa procura primeiro o menu inferior e conserva a busca completa. O ciclo avança etapas confirmadas após 20 ms; sem progresso conserva a espera de 500 ms.

Skill recusada cede a agenda após 120 ms, sem fingir execução nem iniciar recarga, preservando contenção da mesma tecla por pelo menos um segundo. Recusa do ataque normal mantém 300/600 ms; casts, recargas reais e intervalo configurado entre skills executadas não mudaram. Na navegação nativa das DGs, ausência de avanço por 1,2 s inicia a recuperação compartilhada em vez de esperar 2 s; não altera a grade ou permite atravessar obstáculos, e pausas/casts continuam suspendendo a medição.

Medições: no quadro salvo de 1280×960, mediana de três execuções da verificação de avisos: 703,12 → 93,75 ms de CPU (86,7% nessa etapa, com ausência nativa simulada). Não representa redução de CPU total ou da venda inteira. Em `run_20261209_011421.jsonl`, a tentativa após limpar o mob na porta confirmou Elite por memória em 8,797 s, contra 32,69 s na prova anterior. A limpeza da porta é separada e não foi omitida do fluxo. Na amostra parcial houve 19 abates e HP acima de 99%; a primeira ação após entrada levou 29,09 s, incluindo buffs, caminhada e desvios, portanto não se promete início instantâneo de combate. Os logs não autorizam chamar toda ausência de comando de ociosidade: o cliente também mantém autoataques.

As 232 regressões passaram; depois das alterações finais, passaram os testes direcionados de menus, ciclo, navegação, combate e reconhecimento, inclusive mapa compartilhado, menu inferior, nova imagem, troca de modelo e falha da prova binária. Arquivos de medição em `build/latencia_npc_20261209.json`, `build/latencia_servico_mina.prof` e `build/latencia_dg_20261209.json`. A prova posterior com mochila sem equipamentos confirmou abertura/fechamento e saldo estável, mas não mede a nova velocidade por item ou reparo pago. A pilha Aika Dallant aumentou automaticamente em uma unidade: não houve venda nem perda de consumível nessa prova.


## Saída da DG — 09/12/2026

As saídas das sessões run_20261209_001504 e run_20261208_233901 levaram 6,76–7,04 s entre a etapa sair e save_confirmado. A rotina reconhecia grupo, opção e pergunta duas vezes e esperava 700 ms inclusive quando o controle seguinte já aparecia. Na confirmação final, a segunda captura reconfirma os recortes exatos do botão e do título da pergunta, sem OCR duplicado. Cabeçalho e opção de menu continuam sendo reconhecidos de novo para não esconder uma etapa seguinte surgida entre quadros. Mudança de pixels, posição/resolução ou recorte vazio força novamente o reconhecimento completo. Essa reserva serve somente à reconfirmação antes do clique; o próximo laço continua descobrindo a nova etapa, sem deixar o cabeçalho antigo esconder o menu seguinte.

OCR alternativo tenta o recorte esquerdo após abrir o menu de grupo e o recorte central após escolher Sair, transformando as coordenadas para a janela original; preserva a leitura completa quando a região não for conclusiva. A contenção de 700 ms permanece para repetir a mesma ação, mas não bloqueia uma etapa seguinte já identificada. Após confirmar saída, não retorna às etapas anteriores enquanto espera o teleporte. Avisos reconhecidos limpam esse progresso para permitir reabrir o menu depois do fechamento. Continuam obrigatórias três posições fora da DG, vida válida, identidade da janela e cliques pela thread. Eventos clique_enviado e save_confirmado informam segundos desde o início da saída.

Passaram 64 testes direcionados de saída em idiomas diferentes, reconfirmação sem OCR, título que mudou, recortes vazios, coordenadas de ROI, sequência pronta, bloqueio de regressão, Mina/Jardim e ciclo. A duração nova ainda precisa da próxima saída real; os tempos do teste simulado não são apresentados como velocidade do jogo. O Hunting da ErzaSama foi aberto com o código novo e sem início automático. Motores já em execução carregam a alteração no próximo Começar.


## Reparo e venda: leitura direta de linhas — 09/12/2026

Os logs após a identificação nativa ainda mostravam vendas de 3–6 segundos, com 0–16 ms na identificação do equipamento. O atraso restante era principalmente a detecção OCR da pergunta e as verificações visuais duplicadas. `texto_npc_rapido` segmenta as linhas do painel já localizado, lê nome/preço/custo e Confirmar/Cancelar pelo reconhecedor de linha, sem detector de texto da paisagem. Exige score mínimo 0,93, rótulos coerentes e título/modelo de painel atual; leitura incompleta conserva a alternativa de OCR anterior. O preço é lido de novo em cada pergunta e nunca vem do catálogo antigo.

O motor OCR é reutilizado por processo e protegido por lock, com uma thread interna. Não acrescenta captura/monitor em combate. Os modelos das opções atuais Compra de Artículos e Reparar Todo só autorizam o ponto quando Cerrar também está presente abaixo e alinhado. Sem o par, permanece a alternativa anterior. Modelos e texto continuam sendo conferidos na imagem atual.

A confirmação de venda concentra verificação de avisos, imagem da pergunta, item/serial, saldo e proteção no quadro imediatamente anterior ao clique na thread do cliente. Elimina duas capturas redundantes; não elimina a leitura pós-transação de saldo exato e remoção. O reparo deixa de aguardar 300 ms fixos antes de procurar a resposta: a confirmação continua exigindo custo/saldo, desaparecimento da pergunta e durabilidade. Não altera habilidades, itens elegíveis ou NPCs.

Benchmark offline `tools/medir_reconhecimento_npc.py`, com as mesmas capturas em quadro 1920×1080 e OCR inicializado: pergunta de venda 4,7210 → 0,3079 s; pergunta de reparo 4,6982 → 0,3008 s; menu de venda 4,7820 → 0,0516 s; menu de reparo 3,3743 → 0,0543 s. Nomes e valores reconhecidos conferiram. É uma amostra de reconhecimento em capturas gravadas, sem tempo de rede/transação, e não prova esse tempo total no jogo. Relatório em `build/latencia_npc_linhas.json`.

90 testes direcionados passaram: preço/custo reais sem detector OCR, campo coberto, botão/score inválido, menus atuais sem OCR e opção isolada recusada, transação alterada, cancelamento, recuperação de loja, saldo/remoção e modais interrompendo o NPC. Motores já iniciados carregam esta revisão no próximo Parar → Começar; nenhum reinício automático foi inserido no serviço.

A primeira prova ao vivo no SweThc concluiu reparo/venda, com itens protegidos preservados, porém já estava reparado e não havia equipamentos elegíveis: não houve reparo pago nem venda nova. Ela revelou OCR da paisagem durante a abertura e no fechamento sem menu. O reconhecimento completo agora exige evidência da moldura ou Cerrar, inclusive na Mina; pares conhecidos permitem fechar sem OCR. A espera continua consultando quadros novos e fechando avisos. A regressão adicional cobre a tela sem menu durante a abertura/fechamento.


## Menu da Mina em movimento — 09/12/2026

A sessão `run_20261209_075242.jsonl` do SweThc confirmou reparo pago de 5.394 gold e abriu a conversa da Annalynne, mas interrompeu a venda com `Menu do NPC mudou antes do clique`. A captura salva mostra Compra de Artículos/Cerrar visíveis; a opção ainda se deslocava na animação de abertura. A sessão 075224 teve o mesmo caso no reparador. A comparação rígida contra a primeira posição foi substituída por espera limitada de três segundos por posições estáveis em quadros novos (até três pixels), com reconfirmação da opção na captura final do clique. Movimento no último quadro cancela apenas essa tentativa e espera novamente; não reutiliza coordenada antiga nem envia a transação. Ausência de estabilidade continua sem clicar. Não muda detecção, venda elegível, valores, capture/cadência de combate ou envio pela thread.

Validação final do menu em movimento: 78 testes direcionados passaram. Na prova real do SweThc a opção estável foi acionada e a loja abriu. Zapatos Balone foi vendido por 9.316 gold em 1,891 s e F-Logia por 43.792 em 1,078 s, com saldo/remoção e preservação dos itens de uso confirmados. São duas vendas reais nessa amostra, sem garantia de tempo idêntico para todos os itens. A prova não iniciou outra DG. Domination, ErzaSama e alfeim foram reabertos com a versão nova às 07:57, sem início automático.


## Recuperação de DG vazia e parada do SweThc — 09/12/2026

O SweThc encerrou às 08:06:44 e 08:16:36 com `ciclos_concluidos`, depois de uma DG e do serviço externo. Seu perfil então tinha `mina_repeat=false`: era encerramento configurado, sem erro do processo. A tentativa das 08:24:11 registra `botao_parar`. Durante o ajuste, a repetição já constava habilitada no perfil atual e foi preservada.

`VigiaDGVazia` observa somente as posições, alvos e listas já lidos pelo motor. Depois de 30 segundos contínuos na DG sem deslocamento de 1,5 unidade e sem hostil vivo até 12 unidades, emite `mina_reset`/`jardim_reset` com `dg_vazia_sem_progresso`. O alvo vivo próximo também impede a recuperação. NPCs, cadáveres e mobs distantes não simulam inimigo próximo. Não roda em trajetos externos, lojas ou cidade.

Pausa do usuário, aviso bloqueante, cast, stun/paralisia/congelamento, confirmação de buff/reação e lista ausente/antiga suspendem o relógio. Lacunas de mais de 1,5 s também exigem nova sequência contínua de leituras. A lista é revalidada pela cadência existente quando o estado de combate perde o alvo vivo, com raio mínimo 14 nessa condição. Não há novo monitor de imagem, thread observadora nem leitura visual.

O motor solta as entradas e encerra normalmente a própria captura antes de o controlador usar o fluxo existente de saída/reentrada pela thread do cliente. A recuperação não conta Malik/Seridunn abatido nem incrementa ciclos concluídos. As falhas de saída continuam aguardando confirmação; não abre outra captura concorrente.

68 testes passaram, incluindo execução do motor real com dados simulados de uma DG vazia, caminhada gradual, jitter, alvo vivo, NPC/mob morto, pausas/lacunas e os dois controladores saindo sem contar conclusão. Um teste antigo de recuperação de alvo teve seu duplo de thread corrigido para declarar `is_alive=False`, conforme a simulação que não inicia thread; a proteção real de encerramento do monitor permaneceu intacta.

Os quatro Huntings foram reabertos com retomada às 08:35. O perfil do SweThc permaneceu com repetição ativa e skills/itens/reações/poções/rotas iguais aos valores lidos antes da reabertura. A saída por 30 s vazios foi validada por simulação; não se provocou travamento no jogo para demonstrá-la.


## SweThc: pergunta do reparo e disponibilidade transitória — 09/12/2026

Às 08:55:10, em `run_20261209_083548.jsonl`, o serviço abriu Reparar Todo e encerrou com `Custo do reparo mudou antes da confirmacao`. Essa mensagem antiga também era emitida quando a segunda leitura retornava ausente, portanto não prova uma mudança real de preço. A captura `falha_npc_20261209_085509.png` mostra a pergunta de 11.689 ainda aguardando confirmação; três leituras offline atuais da mesma captura reconheceram 11.689. O log anterior não guardou os dois custos para decidir entre oscilação visual e custo atualizado.

Na tentativa das 09:05, `run_20261209_090506.jsonl` registrou equipamentos já reparados, loja aberta e seis candidatos à venda. Parou logo após selecionar a bolsa, sem outra exceção registrada. O caminho de clique em segundo plano retornava False ao perder disponibilidade entre a captura e o despacho, encerrando o serviço. O log não identifica se foi modificador, pausa/minimização ou outra condição de disponibilidade.

A pergunta do reparo agora espera até quatro segundos por duas leituras recentes de custo e posição coerentes. Reconfirma título/custo/botão e saldo no quadro final antes do único clique pela thread. Custo atualizado antes do envio precisa estabilizar novamente e passar na validação de saldo. Após o clique continuam obrigatórios débito exato, ausência da pergunta e durabilidade reparada. Falha após envio não repete cobrança.

O clique também repete a conferência em quadro novo quando a disponibilidade acaba entre leitura e despacho, antes de marcar a transação como enviada. Usa a pausa já existente do serviço e continua respeitando Parar/F12; não abandona silenciosamente a venda por uma indisponibilidade anterior ao envio.

81 testes direcionados passaram: 80 da suíte de NPCs e um caso adicional de custo novo estável. Cobrem desaparecimento de um quadro, custo atualizado antes do único pagamento, indisponibilidade no intervalo captura/clique, saldo/remoção, modais, menus móveis e proteção de itens. A prova real seguinte confirmou equipamentos já reparados e três vendas (54.723 gold), mas parou ao cancelar uma pergunta ilegível; não foi aprovação integral do serviço.


### Pergunta coberta por tooltip — 09/12/2026

A sessão `run_20261209_092008.jsonl` reproduziu a parada no cancelamento. A captura `falha_npc_20261209_092101.png` mostra o tooltip do Escudo superior de Bellator sobre preço e botões, inclusive a comparação do item equipado. A ausência de OCR nesse quadro é real oclusão pelo hover, não ausência da pergunta. O serviço agora afasta o cursor interno para o topo vazio do cliente após abrir a pergunta, inclusive na única repetição reversível e na limpeza inicial. Usa o movimento dirigido à janela em segundo plano; não toca no cursor global nessa modalidade. A espera adicional é de 40 ms, sem nova captura em combate.

A espera de leitura permite uma última imagem nova após um OCR lento esgotar o prazo; o Cancelar tem leitura de linha rápida, posição reconfirmada e exige desaparecimento do título da pergunta. Pergunta anterior é cancelada pelo mesmo caminho. Confirmação de venda continua dependendo de nome/preço/serial/saldo atuais e remoção/crédito após o único envio.

A suíte de NPCs passou em 82 testes antes do afastamento de tooltip; os 36 testes de operações passaram depois, incluindo movimento interno após abrir a pergunta e sem cursor global. SweThc reaberto como administrador às 09:22:35, com retomada solicitada e configurações preservadas. Prova real da recarga: `run_20261209_092239.jsonl` cancelou a pergunta anterior, confirmou equipamentos já reparados e vendeu os três candidatos restantes: Casco Arger Sturm 13.464 (1,313 s), Escudo superior de Bellator 18.934 (1,500 s) e Botas de zafiro superiores 10.732 (1,296 s). Total 43.130 gold, cada venda com crédito/remoção conferidos. Às 09:23:03 registrou mina_npc_concluido e iniciou retorno ao portal, sem travar na loja. Não houve novo reparo pago nessa recarga porque a durabilidade já estava completa. Skills, itens, reações, poções, tecla de retorno e circuito foram comparados ao backup e preservados; repetição permaneceu ativa.


Jardim, 09/12/2026: serviço do Luis passou a usar identificação nativa e histórico de equipamentos como a Mina, sem espera/captura do tooltip por item. Confirmação por botão na thread da janela e reconferência de proteção/durabilidade. Não adiciona monitor, captura ou leitura de terreno no combate. 122 testes passaram; Domination reaberto com Jardim Elite e serviço habilitado. Passagem real abriu a loja e continuou a rota, mas já estava reparado e sem equipamentos elegíveis; nenhum tempo novo por venda foi medido. Detalhes em JARDIM_AEREO.md.
