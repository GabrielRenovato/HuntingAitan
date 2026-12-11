# Mina L’Enfer → Malik

O modo calcula o caminho da posição atual até a referência da sala final da primeira área. O objetivo é Malik. Combate hostis no trajeto e prioriza Malik quando reconhecido, preservando uma luta já iniciada até o abate.

## Segundo plano e colisões compartilhadas — 08/12/2026

O perfil da Mina agora aceita **Enviar comandos em segundo plano**, com PID/HWND selecionados e teclas simples, usando `EntradaMotor`/`EntradaJanela`. O bloqueio antigo na validação foi removido após os testes simulados de entrada, saída e combate. A seleção regional passa a usar o mesmo envio por ID disponível no Jardim, sem TAB global ou giro da janela ativa. As validações de cliente, recargas, vida, Parar/F12 e confirmação de Malik continuam obrigatórias.

`CicloMina.main` transmite a opção de segundo plano às operações e não traz o jogo à frente nesse modo, mesmo com minimizar ao começar configurado. Antes de instalar o motor ou acessar a interface após uma carga, reaproveita a conferência de thread responsiva por WM_NULL e mapa estável, com o nome/erro próprios da Mina. Entrada e saída usam captura isolada da janela selecionada. Cliques simples e a abertura do menu de grupo usam `clique_sincrono` na thread da janela; o duplo clique do portal mantém suas mensagens down/double/up no HWND validado. Foco e cursor globais não são usados no fluxo de segundo plano. O portal da Mina ainda depende do reconhecimento visual de controles conhecidos e da confirmação de Elite, sem inventar uma abertura binária ainda não validada para esse portal.

A Mina e o Jardim compartilham a recuperação de colisões na classe base `MinaLenfer`; `RecuperacaoJardim` conserva seu nome histórico, mas guarda agora as arestas para ambas as DGs. Exclusões persistem durante a instância e entram na grade local e no filtro de candidatos. Recuo segue o ponto seguro anterior antes de retomar a rota. Uma colisão gera uma tentativa de alternativa imediata; quatro passagens novas falhando em 15–45 segundos na mesma vizinhança de 12 metros, sem abate, pedem `mina_reset`, inclusive durante combate. No modo repetir, o ciclo sai/refaz a entrada sem contar conclusão. Parar tem prioridade, e nova entrada não herda os bloqueios da instância anterior. Malik vivo nunca gera `dungeon_complete`; uma execução sem repetir não inicia outro ciclo automaticamente.

Validação offline: **238 testes passaram** em Mina/Jardim, navegação, recuperação, seleção, entrada/saída, perfil, captura/CPU, NPC e circuitos de campo relacionados. `tests/test_mina_segundo_plano.py` simula o Windows sem foco: exige captura isolada, rejeita uso de mouse/cursor global, confere as duas leituras de Elite, o abate confirmado de Malik e a recuperação com chefe vivo. Não houve teste de combate no jogo. Os mocks antigos de navegação foram adaptados ao leitor compartilhado e à thread simulada encerrada, preservando a proteção real contra captura concorrente.

Para usar no painel existente: selecionar **Mina L’Enfer → Malik**, manter **Enviar comandos em segundo plano** e, para repetição, marcar **Repetir a Mina no Elite**. Começar cria o motor atualizado. Não foram regravados perfis reais, alteradas skills, reiniciados jogos ou iniciado um ciclo nesta alteração; o Domination estava com Jardim selecionado e essa escolha foi preservada.

### Renovação herdada ao trocar para Mina

A seleção de Mina podia herdar `renew_giovanni=true` do circuito anterior e impedir o início com o aviso genérico de circuitos suportados. A validação agora normaliza esse booleano para false somente na Mina, depois de validar seu tipo. O renderer também coleta false, desabilita a opção nesse modo e explica que o fluxo da Liola ainda não está disponível. Buffs por tempo, cura, poções, skills, pergaminhos e identidade do cliente permanecem configurados; isso não implementa renovação na cidade para a Mina. Jardim e os circuitos de renovação existentes conservam a opção. O texto antigo que mandava usar modo normal na Mina foi substituído pela indicação atual de segundo plano.

Os 73 testes direcionados passaram. `test_troca_mina_renovacao` cobre o checkbox herdado, preservação do perfil de origem/combate, renovação ativa nos modos suportados e rejeição de tipo inválido/cliente ausente. O backend novo resolve o aviso mesmo quando o renderer aberto é anterior à alteração; Começar no painel existente revalida o perfil sem precisar reabrir com UAC. Nenhuma caça foi iniciada automaticamente para aplicar essa normalização.

### Ligação real do ciclo às operações de entrada e saída

Na sessão do Domination `run_20261208_225747.jsonl`, às 22:59:22, a caminhada chegou à entrada e o ciclo falhou antes de abrir o portal: `NameError: name 'operacoes_mina' is not defined`. `ciclo_mina.main.operacao` importava o módulo pelo nome completo, mas usava um nome curto inexistente em `getattr`. A ligação agora importa explicitamente `sair_grupo` e `entrar_elite`, como o ciclo do Jardim faz com suas operações. Mantém importação sob demanda, conferência de thread/mapa, captura isolada e envio para o cliente selecionado.

`tests/test_ciclo_mina_integracao.py` executa o `main` real, além dos testes existentes de máquina de estados/transporte. O cenário de entrada reproduziu o NameError antes da correção. Depois, entrada e saída chegaram às funções esperadas com a mesma identidade do cliente, sem ativar a janela nem usar o cursor global. Os 106 testes direcionados de Mina/Jardim, recuperação, perfil e captura/CPU passaram. Não foram enviados comandos reais ao portal, reiniciado painel nem iniciado motor nesta revisão. Começar no painel atual carrega a correção.

### Portal aguardando reconhecimento — 08/12/2026

Na sessão `run_20261208_230219.jsonl`, a Mina ficou em `aguardar_portal` durante duas tentativas, sem registrar clique. A operação usava somente modelos antigos em português. A sessão seguinte confirmou uma entrada Elite às 23:06:33, mas também sem evento de clique enviado; esse registro não comprova abertura automática. O retorno ao exterior logo depois não teve causa determinada nesta revisão.

`InterfaceMina.entrada_rapida` mantém os modelos rápidos e aciona `ReconhecimentoMina` quando eles não encontram controle. Uma única thread de OCR, com intervalo mínimo de um segundo entre inícios, reconhece legenda da primeira área e menus em português, espanhol ou inglês. Portal exige nome da Mina L’Enfer e texto verde fora do chat/HUD; menu exige também Fechar/Cerrar/Close próximo; painel/grupo exige título e botão. Resultado antigo nunca é usado diretamente: os recortes de todas as evidências, dimensão da imagem e estado de seleção são reconferidos no quadro atual antes do clique. Não há captura adicional nem monitor concorrente de combate.

O duplo clique da Mina agora também passa por `clique_sincrono(duplo=True)`, despachando move/down/up/double/up por `SendMessageTimeoutW` para a thread do HWND selecionado. A identidade PID/HWND é reconferida entre cliques. O caminho do Jardim que exige confirmação de hover a cada down conserva sua guarda existente.

Validação: **92 testes passaram** de entrada Mina/Jardim, montagem do ciclo, transporte, transferência de entrada e captura/CPU. Incluem OCR real sobre a legenda original do jogo nas escalas 0,65 e 1,28: os modelos antigos retornaram `aguardar_portal`, enquanto a alternativa reconheceu `abrir_portal`. Isso valida a regressão de escala, não a entrada completa ao vivo. O clique remoto em Começar não alterou o painel elevado e nenhum motor novo foi iniciado; clicar Começar localmente carrega o código atualizado sem reabrir o painel.

### Reconhecimento correto sem abertura do diálogo — 08/12/2026

A sessão `run_20261208_231621.jsonl` reproduziu `aguardar_portal`; às 23:19 houve também `abrir_portal` e `clique_enviado` sem abertura do diálogo. A captura isolada do cliente atual, salva em `build/mina_portal_atual.png/json`, comprovou que o OCR reconhecia a legenda e reconfirmava o ponto em dois quadros. O portal foi selecionado e houve deslocamento, mas o clique no rótulo não comprovou interação. A causa restante não era captura vazia.

`interacao_portal_mina.py` localiza a entidade única da primeira área na lista do cliente: nome exato normalizado, posição a até quatro unidades da entrada cadastrada, ID ativo, jogador vivo/próximo e reconfirmação da cena/identidade. A nova operação 15 de `PonteCamera.interagir_portal_mina` reutiliza a rotina de ação da cena já usada para Liola/Luis/altar, com assinatura conferida, mantendo a guarda específica da Mina também em `pedir`. O callback executa seleção e interação na thread da janela; não depende do cursor sobre o cenário. O controlador tenta essa abertura com intervalo de seis segundos e alternativa visual em caso de indisponibilidade. Depois de reconhecer qualquer etapa do menu da Mina, bloqueia novas aberturas do portal durante essa tentativa, inclusive quando o OCR oscila na transição. Os contratos próprios das operações anteriores foram preservados.

**108 testes passaram**, incluindo identificação positiva/negativa, entidade ambígua/inativa, jogador distante/morto, montagem do callback, despacho específico, texto real `Entrar Mina 1` acompanhado de `Cerrar`, ausência de reabertura durante a transição e confirmação do spawn. A ferramenta `tools/provar_portal_mina.py --entrar` fica limitada ao Domination com Mina selecionada, exige motor anterior parado, registra diagnóstico em `build/prova_portal_mina.json` e tenta confirmar a entrada Elite por até 90 segundos, sem iniciar combate. A opção diagnóstica `--fechar-dialogo` envia um único ESC ao HWND validado antes da prova; não foi adicionada ao ciclo normal.

Prova real concluída às **23:36:47 de 08/12/2026**: portal identificado com ID 2197; abertura pela entidade, escolha Entrar Mina 1, seleção Elite, confirmação do calabouço e confirmação do grupo, seguidas de duas leituras válidas dentro da Mina em **2850,3999 / 3344,3999**. `entrada_confirmada=true` no diagnóstico. A execução ficou em segundo plano e levou **78,9 segundos**; não é uma entrada rápida e ainda depende do reconhecimento visual dos controles após o portal. A tentativa de generalizar os controles nativos do Jardim para a Mina não foi aplicada: a operação 13 e suas guardas continuam exclusivas do Jardim. O teste não iniciou combate, não regravou skills/perfil e deixou o Domination dentro da DG.

### Regressão de cliques visuais no portal — 08/12/2026

A sessão `run_20261208_235101.jsonl` alternou `entrar_mina_1` e `abrir_portal`, com vários `clique_enviado` após o menu ter sido reconhecido. A trava anterior impedia somente nova interação nativa; o caminho visual continuava enviando duplo clique e podia reabrir o diálogo. O teste novo reproduziu exatamente essa sequência e falhou com dois cliques extras no portal antes da correção.

O controlador agora impede a ação regressiva tanto no reconhecimento inicial quanto na reconfirmação anterior ao clique. A fase progride de menu para Elite, confirmar e grupo, sem voltar a uma etapa anterior por oscilação visual. O estado fica ligado ao PID/HWND no controle do ciclo, sobrevive à repetição da mesma operação após espera e é limpo na entrada confirmada ou quando o jogador se afasta mais de 12 unidades para uma nova aproximação. Não se reaproveita estado de outro cliente.

O detector desabilita também o modelo do portal após reconhecer menu. A alternativa assíncrona confere o bloqueio para resultados em cache e novas leituras, prioriza um menu reconfirmado sobre um modelo do portal e continua atualizando o OCR mesmo quando um controle anterior ainda coincide. Isso evita tanto clicar no portal quanto ficar preso num resultado antigo. Há somente uma thread de OCR por interface e a captura existente continua sendo reutilizada.

**113 testes passaram**, incluindo a sequência menu→portal→portal→Elite→menu antigo→confirmar→grupo, persistência da trava na nova tentativa do mesmo cliente, separação entre contas, prioridade do menu, bloqueio do template/cache/OCR, fluxo do Jardim e captura/CPU. A primeira prova de uma entrada isolada, descrita acima, não cobria essa repetição; a nova prova real está registrada separadamente no diagnóstico atual.

### Confirmação de Elite e grupo pela thread do cliente

A prova com a trava visual eliminou os cliques regressivos, mas terminou em 90,7 segundos com o painel de grupo aberto e sem enviar a confirmação final. `build/prova_portal_mina_sem_confirmacao.json` registra a primeira Mina (`dg=4`), Elite (`dificuldade=2`), recurso do grupo `0x45a1` visível e posição ainda externa. Isso motivou um caminho próprio para os controles da Mina, em vez de apenas aumentar a espera de OCR.

`estado_mina` reaproveita os contratos dos painéis, exigindo explicitamente índice 4; `estado_jardim` e o parâmetro padrão de `controle_visivel` continuam exigindo índice 5. A operação **16** da ponte aceita somente `0x3c19` (Elite), `0x3c04` (Entrar) e `0x45a9` (grupo), com dificuldade 2. Confere hash, assinaturas, dono/ID/visibilidade do painel e botão, índice da DG e identidade da cena; o callback reconfere o índice 4 dentro da thread do jogo. A operação 13 mantém as guardas do Jardim. Não habilita outro modo de dificuldade nem controles de outros painéis.

`EntradaMinaNativa` observa duas leituras estáveis da seleção Elite antes de confirmar e envia uma única ação por painel/fase, fechando passe/CTE pelos métodos existentes antes de acionar o controle. O controlador marca o menu como visto também quando o painel é detectado em memória. Se houver seleção nativa confirmada, troca para o mapa validado 30005 e duas posições no spawn, a entrada pode ser concluída sem OCR; caso contrário, conserva a confirmação por indicador e posição. A captura é adiada e não inicia quando o caminho inteiro é confirmado pelos dados internos. Parar/F12 e vida permanecem verificados.

**119 testes passaram** de regressão da abertura, sequência nativa, isolamento Mina/Jardim, dificuldade errada, painel invisível/ID alterado, assinatura/montagem da ponte, envio único por fase, ciclo, NPCs e captura/CPU. O cenário simulado confirma a entrada sem OCR, clique visual nem inicialização do capturador.

**Prova real atual:** `build/prova_portal_mina.json` contém `entrada_confirmada=true` e posição **2850,3999 / 3344,3999**. Após o clique em Entrar Mina 1 aos 15,84 segundos, as chamadas nativas selecionaram Elite aos 16,05, confirmaram o calabouço aos 16,25 e o grupo aos 16,52. Não houve nova abertura do portal após o menu ser reconhecido. A confirmação final usou o indicador visual Elite e duas posições dentro da DG, aos 32,58 segundos; a prova completa levou **32,69 segundos**. O caminho sem OCR na confirmação final não foi o utilizado nessa prova. O teste não iniciou combate e não prova um ciclo completo de Malik/saída/reentrada.

## Arquivos e validação

- `UI/Dun.bin`, registros 16–19: origem 2816,3328 e entrada 2850,3344.
- `Env/z011113.dat`: objetos posicionados no tile 11,13.
- `Env/z011113.att`: atributos de colisão.
- `Env/z011113.hgt`: alturas.
- `Env/MMZ011113.jit`: minimapa original JT31/DXT1.
- `Objects/ilenfF*.MS3`: partes do interior, incluindo a referência da sala final.
- `UI/Dungeon.bin`: a descrição da primeira área identifica Malik.

Na conferência ao vivo de 19/11/2026, a posição de entrada foi 2850,3999 / 3344,3999, com altura 21,0773. A cena reportou 30005. Nas 2.009 células comparáveis, os bits de colisão coincidiram integralmente com os arquivos, e a diferença de alturas foi zero.

O caminho estático desde a entrada tem 534 células e aproximadamente 560,75 unidades na grade. O arquivo `huntingaitan/dados/mina_lenfer_rota.json` contém a referência e os SHA-256 necessários. Ao iniciar em outro ponto da mesma área, o caminho é recalculado. A execução também reconfirma a grade carregada, inclusive diante de objetos ou bloqueios dinâmicos.

Monstros fora da faixa do trajeto são desconsiderados. A busca dos mobs comuns fica limitada a 12 unidades caminháveis, para seguir o caminho sem interromper a marcha para perseguir alvos a 20–50 unidades. Malik conserva o alcance configurado. A distância caminhável na grade filtra alvos separados por paredes. Ao reconhecer Malik, a busca prioriza esse alvo. A lista é atualizada a cada 200 ms fora de combate. Ao chegar ao alcance, abre a luta com ataque normal e depois libera as habilidades, respeitando recargas, execução e intervalos. Atordoamento, cura, buffs exclusivos e fechamento de avisos mantêm prioridade.

O início do ciclo não carrega mais o reconhecimento visual do portal antes da navegação. Esse carregamento antecipado atrasava a inicialização no executável instalado. O painel informa a conferência de posição antes da primeira etapa.

As extensões de imagem do monitor são preparadas na thread principal antes dos controles de teclado e das threads de leitura. Na investigação do executável instalado, a transição para entrada ficou bloqueada no carregamento nativo do NumPy, e a interface aguardou o carregador do OpenCV. A verificação do motor empacotado inclui agora monitor e interface em processo novo, além do teste da ordem de inicialização da ponte.

O botão Entrar do grupo é comparado pela faixa do texto, dentro da janela de mazmorra reconhecida. A borda e o fundo variam com o realce; o recorte anterior rejeitava um estado real do botão. O teste de regressão usa somente esse botão recortado, sem nomes ou dados do jogador.

## Conclusão

A chegada à sala não conclui a execução. É necessário reconhecer Malik, confirmar o abate por duas leituras de vida zero e verificar a área final por quinze segundos sem hostis selecionáveis. Uma nova fase ou luta reinicia a verificação. Ulman e Guarda-Costas do Malik não contam como Malik.

A conclusão corresponde a essas condições locais. Não representa leitura da recompensa ou da flag de missão do servidor. F12 interrompe e libera as teclas.

## Repetição no Elite

No painel, selecione **Mina L’Enfer → Malik** e marque **Repetir a Mina no Elite**. O limite de DGs aceita zero para repetir sem limite, respeitando o tempo total da sessão. Sem essa opção, começa dentro da primeira área e encerra ao concluir a DG.

Após confirmar Malik e a área final, abre o menu com o botão direito no quadro do grupo, seleciona **Sair do Grupo** e confirma **Sair do grupo?**. A navegação começa na posição real de chegada ao save. Os arquivos `Env/AttributeS01.dat` e `Env/z01.hgt` fornecem a colisão e altura do caminho até o portal da primeira área, em 2716,1611. O retorno não depende da rota gravada antiga.

No trajeto externo, ignora os mobs, inclusive alvos já selecionados. Junto ao portal, confere os hostis vivos a cada 400 ms. Se houver um mob a até três unidades do personagem e seis do portal, libera esse bloqueador antes de tentar a entrada, sem depender de receber dano. Também pode liberar a entrada após bloqueio físico confirmado ou se a interação ficar cinco segundos sem avançar com dano recente. Restringe o combate aos IDs identificados como bloqueadores. Se deixarem a região da entrada, retoma o portal sem persegui-los.

A entrada reconhece o nome do portal, a opção da primeira área, Elite e os botões das duas janelas seguintes. Exige a posição de entrada e o indicador **Elite** no minimapa antes de liberar outra DG. Se essa confirmação falhar, sai e tenta novamente sem contar conclusão. Uma falha de saída mantém a etapa; não repete a DG já concluída. Janelas desconhecidas não autorizam cliques. Os vencimentos dos cinco buffs são preservados entre etapas, e não reiniciados em cada transição.

O retorno está limitado à região do save validada junto à entrada. Saves de outros mapas, cliente alterado ou ausência de passagem produzem erro explícito, sem navegação às cegas. Morte e parada manual encerram o ciclo.

### Objetos e estrada externa

A grade do chão não contém toda a ocupação das pedras, caixas e construções. O planejamento externo cruza os objetos posicionados nos arquivos DAT dos tiles próximos com as malhas MS3, aplicando posição, escala e rotação. O leitor suporta os modelos com e sem lightmap, verifica o tamanho dos blocos e os índices dos triângulos. O inventário registra 379 instâncias que acrescentam ocupação e nenhum modelo com formato não lido nessa região.

Os triângulos inclinados ou verticais são recortados à faixa entre 0,35 e 1,8 acima do terreno, com margem horizontal de 0,6. Pisos e rampas são excluídos desse bloqueio. Essa é uma aproximação conservadora para navegação baseada na geometria visível, não a reprodução exata da colisão interna do servidor. Instâncias animadas ficam fora da máscara. O arquivo `huntingaitan/dados/entrada_mina_geometria.json` contém máscara, inventário e hashes SHA-256 dos arquivos usados; a execução reconfirma essas fontes.

O eixo da estrada passa por 2696,5 / 1715,5 e 2699,5 / 1675,5 antes de subir até o portal. As guias restringem o caminho ao centro da estrada, sem cortar o pátio da caixa-d'água em 2713,1682. A célula observada da colisão nas pedras em 2683,1714 passa a ser bloqueada. A máscara de objetos vale tanto para o caminho estático quanto para a condução com a grade carregada.

Na validação dessa condução em 19/11/2026, o retorno completo de 2627,4 / 1792,4 até 2715,8 / 1614,8 levou 28 segundos, com HP cheio e sem eventos de bloqueio. Também foi confirmada uma passagem iniciada mais à frente no caminho. Isso valida o trecho observado; outros objetos dinâmicos continuam sujeitos à reconfirmação durante a execução.

Em outros bloqueios físicos do retorno, a falta de deslocamento com avanço enviado informa o ponto tentado. O controlador volta a uma passagem já percorrida, exclui temporariamente uma pequena área à frente e calcula outro caminho. A revisão muda a referência de navegação, evitando repetir indefinidamente a mesma rota. Essa recuperação é restrita ao retorno externo; a navegação da DG e do circuito de Termes mantém o comportamento anterior.

Para regenerar o inventário após revalidar uma alteração no cliente:

```powershell
python tools/validar_entrada_mina.py --game-dir "C:\GoLevel\AikaOnline" --out huntingaitan/dados/entrada_mina_geometria.json
```

## Verificação ao vivo de 19/11/2026

O motor chegou ao final e confirmou Malik (59.480 HP máximos) por vida zero, seguido da verificação da área. Em testes sequenciais das transições, saiu pelo menu do grupo, confirmou a chegada ao save em 2628,4 / 1792,4, caminhou aproximadamente 227,3 unidades até o portal e entrou novamente na primeira área.

Após corrigir o carregamento nativo e o reconhecimento do botão, o ciclo completo também foi executado no motor empacotado: save → portal → Elite → Malik confirmado → saída do grupo → save → portal → nova entrada Elite. A nova posição 2850,4 / 3344,4 e o indicador Elite foram confirmados nas duas entradas. Nenhum ataque ou TAB foi enviado nos trajetos externos dessa execução. O teste encerrou na entrada da próxima DG, com uma conclusão contabilizada. A validação cobre uma DG e a entrada da próxima.

## Regeneração

```powershell
python tools/validar_mina_lenfer.py --game-dir "C:\GoLevel\AikaOnline" --out huntingaitan/dados/mina_lenfer_rota.json
```


## Reparo e venda na saída — 09/12/2026

`mina_servico_npc` (padrão verdadeiro) intercala, após Malik e a saída confirmada, o reparo no **Danill Salenko** (cadastro 862, 2630/1797) e a venda na **Annalynne Klein** (863, 2625/1794). As grafias e as posições 2630,4/1797,4 e 2625,4/1794,4 foram conferidas na memória do Domination. A chegada aceita aproximação de cinco unidades e usa a grade/colisões da entrada, com destino próprio. Só depois dos serviços retorna ao portal. A última DG também atende os NPCs antes de encerrar; saídas de recuperação não inventam uma conclusão nem disparam venda.

A instrução final do usuário é **vender somente armas e equipamentos**: a Mina reutiliza a classificação de equipamento reparável, classe/durabilidade, exclusão de refino e conferência de nome do serviço existente. Preserva acessórios, materiais, itens de uso da barra, poções, pergaminhos e mochilas. A solicitação anterior de vender todos os drops foi substituída. Cada venda exige o mesmo slot/serial, a confirmação da pergunta e alteração exata de saldo e remoção do item. Preços positivos de perguntas com nome conferido são registrados no log para cadastrar cotações ausentes; não autorizam venda de outra categoria.

As identidades são únicas e reconferidas antes da operação 17 na thread do jogo, reaproveitando a ação de entidade da Liola. A captura dos controles é isolada e sob demanda. Passe/CTE invalidam o menu; reabre sem reutilizar uma confirmação de venda. Nenhum monitor visual novo é mantido durante combate.

`tools/provar_servico_mina.py --executar` exige Domination vivo, perto dos dois NPCs e com o último motor encerrado. Faz apenas reparo/venda, sem navegação ou nova DG, e grava saldo, eventos e itens preservados em `build/prova_servico_mina.json`. Sem `--executar`, é somente leitura. A conferência inicial ao vivo encontrou todos os equipamentos já reparados; portanto ainda não prova um reparo pago. A prova final confirmou oito vendas com botão Confirmar na thread da janela, aumento de 226.185 gold (19.312.210 → 19.538.395), nenhum equipamento elegível restante e preservação de todos os demais itens. Antes da troca de Enter para Confirmar, dez outras vendas tinham sido confirmadas, mas uma pergunta ficou aberta sem alterar saldo/item; essa transação foi cancelada e refeita pela prova final. O teste não percorreu outra DG nem comprovou reparo pago ou o encadeamento completo ao vivo. As 183 regressões anteriores passaram; após o ajuste final, os 40 testes de serviço passaram, incluindo confirmação por clique e exclusão de materiais.

Antes da restrição final para equipamentos, a prova anterior ainda sob a instrução de todos os drops vendeu Seras superiores[3] por 61.200 e Alto Baiján[5] por 13.305. Essa tentativa foi interrompida por F12; a regra final foi revalidada com todos os materiais restantes preservados. Registros anteriores foram mantidos em build/prova_servico_mina_tentativa2.json e tentativa3.json.


### Resposta mais rápida — 09/12/2026

Menus usam os modelos preparados e a ausência binária de modais da otimização compartilhada. A confirmação nativa do grupo e duas posições no spawn dispensam OCR mesmo se o exterior compartilhar o mapa. Foi comprovada entrada em 8,797 s na tentativa após limpar o bloqueador na porta. O reconhecimento alternativo do menu inferior também foi ampliado e recortado sem deixar de exigir o par Entrar Mina 1/Cerrar. A pausa entre etapas que progrediram caiu de 500 para 20 ms; os prazos reais de interface, recargas e confirmações continuam ativos. Ver limites e medições em OTIMIZACAO_CPU.md.

Saída otimizada em 09/12/2026: reconfirma botão e título da pergunta final na imagem seguinte sem OCR redundante, mantendo reconhecimento das etapas anteriores, tenta recortes de grupo/pergunta antes da tela inteira e avança menus prontos sem espera fixa entre ações diferentes. Mantém contenção de clique repetido, fechamento de avisos e três posições fora da DG. A confirmação enviada não autoriza reabrir o grupo enquanto aguarda teleporte. 64 testes passaram; a duração após a mudança ainda não foi medida em saída real.


### Recuperação de venda e equipamentos da mochila — 09/12/2026

O Domination parou às 01:41:10 após cinco vendas, quando o clique no Guanteletes superiores de Aergar Sturm não abriu pergunta de venda nem Cancelar reconhecível. A captura de diagnóstico contém apenas a loja e o tooltip. A abertura agora pode ser repetida uma vez com item/serial/saldo estáveis, sem confirmar nada. Se continuar ilegível, o fluxo cancela pela thread, exige fechar e reabrir a loja e relê as coordenadas; conserva o item e segue os demais. Uma mudança ambígua de item/saldo ou loja que não fecha continua impedindo confirmação/repetição insegura.

A ErzaSama parou às 01:40:34 antes de vender: quatro peças temporárias de obsidiana têm durabilidade 0/0 e eram tratadas como ainda quebradas. A leitura atual confirmou arma 137/137 e escudo 102/102. `precisa_reparar` agora exige atual menor que máxima; 0/0 não solicita reparos infinitos. Equipamento quebrado com máxima positiva continua incluído.

O usuário depois autorizou todos os equipamentos da mochila, inclusive refinados. A Mina lê o tipo/subtipo e o ID diretamente do cliente validado e dispensa OCR do tooltip; somente armas/armaduras dos 140 slots da mochila entram na venda. Os itens vestidos não são percorridos, e acessórios/materiais/itens da barra permanecem protegidos. Nome e preço da pergunta, item/serial/saldo antes e saldo/remoção depois continuam obrigatórios. O histórico SQLite em `%APPDATA%/aika-caca-automatica/catalogo_vendas.sqlite3` guarda versão do cliente, ID, nome, último preço e número de vendas somente depois de confirmar cada transação. Preço antigo não autoriza a confirmação atual. As contas compartilham o histórico com transações SQLite; falha do histórico não paralisa a identificação nativa.

72 testes direcionados passaram após a identificação nativa, incluindo venda sem tooltip, preço divergente, contenção de retry, recuperação sem Confirmar, peças 0/0 e escrita concorrente. Domination e ErzaSama foram recarregados com retomada às 01:56; alfeim às 01:57. Esses horários correspondem à atualização de venda/reparo, anterior à integração adicional da bênção.

## Renovação da bênção no ciclo da Mina — 09/12/2026

Com **Renovar bênção de Giovanni** marcado e segundo plano ativo, o ciclo da Mina compra a bênção sozinho quando ela acaba:

- Dentro da DG nada muda: a bênção que expira no meio da luta não interrompe Malik. O motor da Mina não usa a retirada por bênção dos circuitos de campo.
- A conferência acontece só fora da DG, nas etapas `retornar`, `entrar`, `liberar_entrada` ou no início fora do save. Exige duas leituras seguidas sem o efeito (ou o personagem na cidade) para não reagir a uma ausência transitória.
- Ordem depois de Malik: sair do grupo → reparo no Danill → venda na Annalynne → **renovação** → volta ao portal. Com a bênção ainda ativa, não compra.
- A renovação (`mina_renovar_bencao`) reutiliza `executar_ciclo` do Giovanni: confere a área do save (`SAVE_MINA`, 2627/1792), usa o pergaminho da cidade da mochila 2, compra 50.000 na Liola e usa o pergaminho de retorno, que precisa cair no save externo da Mina (até 30 unidades, fora da DG). Se o personagem estiver longe do save e fora da cidade, anda primeiro até os NPCs ao lado do save.
- A última DG (sem repetir ou com o limite de ciclos atingido) encerra após o serviço sem renovar.
- Falha na compra ou no retorno para o ciclo com `mina_bencao_nao_confirmada`, sem entrar na DG sem bênção.

O painel mostra a etapa como "Renovando bênção após sair da Mina". Os perfis da Mina precisam ter os pergaminhos da cidade (slot 1) e de retorno (slot 2) na mochila 2, como nos demais circuitos com renovação.

Validação offline: `tests/test_bencao_mina.py` (expiração dentro da DG, ordem serviço→renovação, ausência transitória, última DG, falha de compra, base segura e retorno ao save) e os testes de Giovanni/bênção passaram. **Ainda não houve renovação real na Mina**; a primeira expiração ao vivo deve ser acompanhada.


Aceleração de 09/12/2026: o serviço usa leitura direta das linhas de nome/preço/custo da pergunta e modelos das opções atuais do vendedor/reparador, com alternativa completa quando a prova falha. A confirmação é feita no quadro final antes do clique e conserva saldo/remoção. Benchmarks e limites em `OTIMIZACAO_CPU.md`, seção Reparo e venda: leitura direta de linhas. A regra de vender apenas armas/equipamentos da mochila e preservar acessórios/materiais/itens do bot não mudou.

Correção de abertura de loja: menu da conversa pode deslizar alguns pixels após aparecer. O serviço aguarda estabilização e reconfirma a posição imediatamente antes de acionar Compra de Artículos/Reparar Todo; não para ao primeiro deslocamento da animação. Detalhes e reprodução nas sessões 075224/075242 em OTIMIZACAO_CPU.md.

Recuperação de DG vazia: 30 segundos sem deslocamento e sem hostil vivo próximo solicitam saída/reentrada pelo mesmo fluxo já usado em bloqueio persistente, sem contar conclusão. Pausas, casts/buffs, avisos e falta de dados válidos reiniciam a contagem. Detalhes em OTIMIZACAO_CPU.md. Repetir Mina precisa estar marcado para continuar após uma conclusão normal; desmarcado, o serviço de NPC termina com ciclos_concluidos.

O reparo espera a pergunta e o custo estabilizarem, reconfirmando no clique final, em vez de encerrar ao primeiro quadro ausente ou custo atualizado antes de qualquer envio. Indisponibilidade transitória antes de clicar aguarda e relê; pagamento já enviado nunca é repetido por essa recuperação. Casos do SweThc às 08:55/09:05 documentados em OTIMIZACAO_CPU.md.

Venda com tooltip: após abrir a pergunta, o cursor interno sai do slot para uma área vazia no topo do cliente antes da leitura. Impede que descrição/comparação de equipamento cubra preço e botões. O cancelamento é reconfirmado em quadros novos. Reprodução e limites em OTIMIZACAO_CPU.md, seção Pergunta coberta por tooltip.
