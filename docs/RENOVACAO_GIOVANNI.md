# Investigacao do fluxo de renovacao

Estado atual: renovação integrada a Penza e Verit, com testes parciais reais. Localização/interação com Liola é binária na thread do cliente; menu de compra e inventário ainda dependem de reconhecimento visual. As seções datadas abaixo registram investigação e alterações anteriores, não necessariamente o comportamento atual.

## Evidencia estatica

Executavel `C:\GoLevel\AikaOnline\AIKACL.exe`, SHA-256
`a378297211a51bd0032975b2263c78b962a3a734caf5705a80319d129d246a3b`.
Enderecos sao VAs na base preferencial 0x400000, nao enderecos portaveis.

- O chamador nativo em 0x47D335 consulta 0x47C3B0, rejeita resultado <= -1 e,
  em 0x47D35B, passa esse resultado para 0x4E1F50. Evidencia extraida novamente
  do executavel em `build/analise_renovacao_giovanni/chamador_item.txt`.
- Em 0x4E1F8B, a candidata 0x4E1F50 recebe o primeiro argumento; em 0x4E1FBF
  multiplica por 20 e em 0x4E1FD7 consulta contexto+0x80130, consistente com
  os registros do inventario ja lidos pelo projeto. Tem dois argumentos (ret 8).
  O significado completo do segundo argumento e os ramos especificos de
  pergaminhos nao estao validados. O retorno nao prova chegada ao destino.
- A ponte atual nao expoe essa operacao. Nao executar essa candidata como se
  fosse um contrato confirmado. O fluxo da interface do NPC tambem nao foi
  mapeado/validado nesta investigacao.

## Aplicacao ao projeto

O melhor candidato a investigar e uso pelo slot conferido por ID/nome, seguido
de confirmacao de consumo e mudanca de mapa/posicao. Para chegar ao NPC e voltar
ao farm, aproveitar navegacao pela grade ja existente, validando os trajetos
nesses mapas antes de habilitar. Movimento interno nao prova passagens livres.

A retirada antes de usar o pergaminho da cidade e obrigatoria, com leitura
atual dos mobs e controle do personagem; nunca tratar leitura indisponivel como
area vazia. A selecao de um ponto seguro ainda precisa ser implementada.

As skills 8500, 8501 e 9607 sao candidatas distintas encontradas na exportacao
local. Nao associar automaticamente a opcao `Favor de Giovanni [50000 Oro]`
a uma delas. Comparar os efeitos antes/depois da compra e conferir o saldo,
sem usar um temporizador fixo como prova de que a bencao acabou.

O cadastro `renovacao_giovanni.json` preserva as coordenadas e os dois slots
informados pelo usuario; ele nao ativa o fluxo no motor.

## Teste local em 24/11/2026

`tools/testar_ciclo_giovanni.py` executa uma tentativa separada da caca, somente
na templaria Domination. F12 ou o arquivo `PARAR` na pasta do teste encerram.
O teste atual foi alterado a pedido do usuario para a opcao normal gratuita
`Bendicion de Giovanni`; o Favor de 50000 nao pode ser selecionado por ele.
A confirmacao exige efeito novo reconhecido e saldo preservado.

A leitura confirmou que os pergaminhos estao na segunda bolsa: slot interno
20, ID 4521, retorno ao ponto salvo; slot 21, ID 15521, retorno a cidade.
O usuario vinculou o segundo a F5. A antiga regra Immortal Faith em F5 foi
desativada no perfil da templaria, com copia de seguranca.

O teste enviou F5 em area livre de mobs e confirmou a chegada observada a
Regenshein. A primeira transicao revelou uma corrida entre posicao atualizada
e grade antiga. O teste agora exige dois segundos de leituras com grade
correspondente antes de navegar. A ponte tambem permite probe/remocao sem
acessar cena ou camera, pois elas podem estar ausentes no carregamento.
Duas pontes pendentes foram identificadas pela montagem completa identica e
removidas em ordem, com confirmacao da thread do cliente.

Um percurso de Regenshein ao NPC terminou em aproximadamente 20 segundos e
abriu o menu correto. Ainda nao ha confirmacao de bencao nem de retorno ao
ponto salvo. Esse resultado parcial nao valida o ciclo nem segundo plano.
O teste continua exigindo foco durante operacoes visuais. A rotina interna
candidata de uso de item nao foi adicionada a ponte nem executada.

## Pesquisa de alternativa sem viagem

O catalogo atual foi decifrado novamente com `tools/analisar_gold_npc.py`,
validando o carregador e os nomes. Dos 31000 registros, 23977 tem nome. Nao
foi encontrado item cujo nome corresponda a Favor/Bendicion de Giovanni.
Isso nao exclui itens com outro nome nem funcionalidades do servidor.

Existe o item 5710, `Orden: Bendecir` / `Scroll : Bless`, cuja descricao cita
Shaian, aprendiz da Torre de Giovanni. E apenas candidato a buff portatil:
nao foi confirmado que aplique o mesmo efeito do NPC nem que esteja disponivel
para obter neste servidor. O preco-base do catalogo nao comprova venda.
Coincidencias numericas de 8500/8501/9607 em campos do catalogo nao sao
referencias de skill demonstradas.

Nao foi demonstrada uma chamada de NPC aceita a distancia. A investigacao
foi somente leitura e nao aplicou efeitos nem enviou solicitacoes remotas.
Resumo em `build/analise_renovacao_giovanni/alternativa_sem_viagem.json`.

## Abertura do diálogo por HWND
O ciclo pago confirma nome e posição da Liola na entidade sob o cursor virtual antes de clicar uma vez no corpo. Aguarda até 12 leituras do menu, espaçadas em 250 ms, sem reenviar cliques. Se falhar, salva liola_dialogo_<pid>.png e .json em app_sessions e interrompe sem comprar. A correção tem testes de resposta atrasada e recusa de outra entidade; a abertura real ainda precisa ser validada na SweThc.

Quando o nome da Liola não aparece, o ciclo aguarda até oito novas leituras de captura antes de desistir. Falhas tanto de nome quanto de diálogo salvam PNG e JSON com PID, HWND, posição e textos em app_sessions. A localização vista depois de uma falha não comprova onde o personagem estava no instante do erro; a causa ao vivo permanece pendente até obter esse diagnóstico.

A captura real liola_dialogo_31100 mostrou o nome na barra de alvo (630,25) e no mundo (597,350). A busca agora exclui HUD superior, rodapé e minimapa e confirma o hover antes da interação. A segunda pressão do duplo clique envia WM_LBUTTONDBLCLK pelo adaptador HWND. Testes cobrem rótulos duplicados e sequência down/up/duplo/up; compra continua condicionada à opção exata e ao débito/efeito.

Uma compra sem confirmação agora registra também o último saldo e IDs de efeitos no diário pendente e no evento giovanni_compra_pendente. O diário não é apagado automaticamente. A falha ocorre antes da abertura do inventário; não se deve repetir a compra para testar essa etapa.

## Confirmação da compra real na SweThc (01/12/2026)
O diagnóstico somente leitura confirmou saldo de 1.926.728 para 1.876.728 e novos efeitos 207, 269, 346, 1457, 4960, 5007, 5161 e 5191. Esta Lilola entrega pacote de buffs com Mass Bless (4960), sem os IDs 8500/8501/9607. A confirmação aceita a família Mass Bless 4945..4960 além das variantes anteriores, sempre junto do desconto exato e efeito novo. Na retomada, o diário pending deve ser reconciliado pela mesma janela, saldo e efeitos antes de qualquer ação. Sem confirmação, mantém a interrupção; nunca apaga pending para comprar novamente. 35 testes relacionados aprovados. A abertura do inventário e retorno ainda dependem da validação real.

## Tooltip de retorno
O recorte enviado pelo usuário foi reconhecido por InterfaceNPC.ler como Pergamino de retorno e Return Scroll, ambos nomes já aceitos. A etapa deixou de depender de uma leitura única da tela completa: agora faz até seis leituras do recorte local (máximo 540x360) ao redor do cursor, com intervalos de 300 ms, permitindo ampliação 2x no OCR. Mantém ID 4521, slot 21 e serial antes do uso; Return Scroll : town não autoriza retorno. Falhas salvam retorno_tooltip_<pid>.png/.json. 24 testes do ciclo e transação aprovados, incluindo tooltip atrasado e recusa do item cidade. Uso real do pergaminho ainda não confirmado.

## Renovação integrada em Termes (Penza e Verit)
Escopo confirmado pelo usuário: somente Penza, Verit e Verit leste, todos com a mesma base segura de Termes (2682,676). Verit usa navegação pela grade local até essa base; Penza conserva seus corredores de retirada. Ao detectar ausência/expiração, salva circuito, posição de saída, base e HWND em renovacao_contexto_<pid>.json. Depois da compra e pergaminho, confirma chegada em Termes, valida o setor salvo contra a região do circuito selecionado e retorna por colisão; hunt_bridge reinicia o mesmo motor/perfil, sem forçar Penza. Um contexto de outro cliente ou outro circuito não é aplicado. Não foram habilitadas renovações em outros perfis nem modificadas suas teclas. Inventário já aberto dispensa Esc; diálogo reconhecido é fechado somente quando necessário. 53 testes relacionados aprovados; deslocamento real de Verit e ciclo completo ainda pendentes de validação no jogo.

## Inventário da Erza
A falha Registro de inventario inconsistente ocorreu na decodificação de equipamentos vestidos, durante conferir_retorno, e não no registro do slot 21. ler_inventario agora aceita incluir_equipados=False; a renovação usa essa leitura de bolsas/saldo. Reparo e venda conservam a leitura completa por padrão, incluindo todas as validações. A validação de registros de itens nas mochilas e correspondência de bolsas segue obrigatória. 35 testes relacionados aprovados, incluindo equipamento vestido divergente que não impede leitura de bolsas e item de mochila divergente que continua bloqueando. Não foi removida a validação de ID/serial/tooltip do pergaminho.

## Chegada aproximada ao setor
A retomada de Penza/Verit aceita distância até 8 unidades do setor salvo, desde que a posição atual pertença à região do circuito selecionado. Não altera o alcance da interação com a Liola, o ponto seguro ou a confirmação do teleporte. Fora da região, a navegação continua com alcance menor para não parar na borda antes da reentrada. Testes cobrem chegada a 7 unidades sem insistir no ponto e proximidade fora do circuito que ainda exige navegação; 30 testes relacionados aprovados.

## Espera na base segura
O Domination chegou com cerca de 99% de HP, mas o ciclo encerrava na primeira amostra que falhava pode_usar_cidade, sem registrar o motivo. Agora aguarda até 30 segundos e exige três amostras seguidas liberadas; quando bloqueado, registra contagem de hostis próximos, HP e controles/conjuração. Se necessário ajusta uma vez até o centro da mesma base com tolerância de 3 unidades. Mantém as exigências existentes: HP >=80%, nenhum hostil vivo a menos de 35 e sem controles/conjuração. Um bloqueio persistente informa o motivo e não usa pergaminho. 32 testes relacionados aprovados, incluindo conjuração transitória e hostil persistente.

## Desvio direito e envio do F5 no Domination
O usuário confirmou que (2821,854) é a passagem pela direita para evitar a montanha. As retiradas Verit/Verit leste passam obrigatoriamente por esse ponto, com tolerância de 8 unidades, antes da base segura. O limite da navegação acompanha o destino da etapa para permitir o desvio; Penza conserva sua rota. O atalho de cidade, antes enviado com PostMessage, agora usa tecla_sincrona com SendMessageTimeoutW para down/up na mesma janela e espera de 300 ms; não usa teclado global nem muda foco. Confirmação de despacho não prova uso do item: o ciclo ainda aguarda teleporte e não repete o pergaminho em caso incerto. 56 testes relacionados aprovados, incluindo desvio obrigatório, envio F5 ao HWND, liberação em interrupção e bloqueio por modificador. Uso real no Domination pendente de validação.

O painel agora nomeia giovanni_aguardar_seguro como Aguardando área segura, além das etapas de teleporte, compra pendente e diagnóstico. O fallback só usa Ciclo da Mina no modo mina_lenfer; eventos desconhecidos de renovação e de Penza/Verit recebem rótulos próprios. Correção apenas visual, com node --check aprovado; painéis abertos carregam o ajuste ao reabrir, sem interromper uma caça ativa por causa do texto.

## Defesa da base antes do pergaminho
Quando há hostis a menos de 35 unidades, a renovação executa defender_base na mesma thread/ponte do cliente. Seleciona uma identidade hostil, confirma o alvo atual antes de atacar, aproxima pela grade com limite de 42 unidades da base e restringe os alvos ao raio de 40. Usa skills habilitadas e ataque normal do perfil pela leitura de recarga do motor, excluindo o atalho do pergaminho. Cura habilitada fica disponível abaixo de 80%; o limite de vida mínimo já existente permanece. Espera três leituras sem inimigos e então refaz a checagem completa de segurança antes do atalho. Não ignora inimigos novos. Interrompe sem usar pergaminho se houver alvo fora do limite, falta de progresso de dano por 20 s, defesa acima de 120 s, parada/pausa ou prazo global. Os limites exigem validação ao vivo; 60 testes relacionados aprovados, incluindo identidade errada que não recebe ataque e saída estável após limpeza.

## Uniformização do envio da cidade
Por solicitação explícita, o ciclo voltou ao mesmo caminho motor.keyDown/keyUp (self.tecla) usado nas renovações anteriores de Erza/SweThc. A tentativa de usar tecla_sincrona no pergaminho foi retirada do fluxo; a função fica disponível ao adaptador, mas não é usada na renovação. usar_pergaminho_cidade centraliza conferência do item, parada de movimento, tecla e confirmação real do destino. 49 testes relacionados aprovados, incluindo rejeição da tecla que não inicia espera de teleporte. Não há comprovação ainda de que isso resolve a diferença do Domination.

## Retorno após defesa local
A ausência de candidatos dentro da defesa não é mais erro terminal: o motor interrompe a perseguição, retorna ao ponto seguro e consulta inimigos novamente. Também volta à base depois de eliminar/afastar inimigos quando o personagem ficou fora dela; só aceita três leituras limpas após essa volta. O limite de perseguição e a conferência de segurança do pergaminho permanecem. 33 testes aprovados incluindo alvo fora do limite que gera retorno sem ataque, e área limpa fora da base que exige voltar antes de liberar a etapa.

## Defesa somente de inimigos muito próximos
O usuário esclareceu que não quer selecionar mobs distantes. Na base (tolerância de 8 unidades), somente hostis vivos a até 10 unidades do personagem entram tanto na seleção de defesa quanto no bloqueio por proximidade do pergaminho. Fora da base, o defensor primeiro recua sem selecionar/atacar; ao chegar lê novamente os alvos. A seleção usa recuperar_alvo/focar na identidade conferida, sem TAB. Aproximação ofensiva fica limitada a 12 unidades do centro da base. Mobs além dos 10 não provocam perseguição nem bloqueio por mera proximidade quando já na base; HP, controles, leitura válida e estabilidade continuam conferidos. Isso substitui os limites amplos anteriores da defesa da base, sem alterar a seleção da caça normal. 44 testes relacionados aprovados, incluindo alvo distante que não recebe seleção/ataque e não impede a checagem da cidade.

## Aproximação e abertura da Liola
A navegação até a NPC passa a aceitar alcance de 5 unidades (antes 3), evitando insistência no ponto central quando já ao lado dela. O novo evento giovanni_abrir_dialogo distingue chegada/navegação da abertura real e registra a posição. Na abertura, a espera inicial caiu de 400 para 200 ms, as novas tentativas de localizar nome de oito para três e as leituras após clique de doze para quatro. Mantém a identificação da entidade e a confirmação da opção exata antes da compra. Isso limita repetições, mas não garante tempo fixo de OCR nem comprova que o clique abrirá o diálogo no jogo. 38 testes relacionados aprovados.

## Convite Elter durante a renovação
A renovação verifica o convite da escola Elter a cada 500 ms durante suas verificações, quando a captura por HWND está disponível. Confirma título e Cancelar em duas capturas, cancela na thread da janela via clique_sincrono e confirma desaparecimento antes de continuar. O monitor não entra no meio de um down/up de mouse/tecla e usa proteção contra recursão. Após três tentativas sem fechar, suspende as ações da compra. Novos templates derivados da imagem fornecida reconhecem Cancelar em (256,266); não clicam Confirmar. O código atende todos os clientes após reabrir seus painéis.

## Queda da Erza após retomada
O painel registrou compra confirmada, retorno e retomada do setor às 02:00:14 de 01/12/2026; o processo saiu às 02:00:21 com código 3221225477 (0xC0000005). Isso é queda nativa, não término normal. Foi encontrado evento Windows de falha em windows_capture.pyd no mesmo período, mas de outro PID; não comprova o módulo da queda específica da Erza. Correção preventiva: captura marca fechamento antes de liberar frames, executa stop e wait na thread nativa, e o motor aguarda até 10 s pelo monitor ao trocar de etapa, bloqueando transição se ele continuar vivo. 54 testes relacionados aprovados; queda ao vivo ainda precisa ser acompanhada.

## Nome parcialmente encoberto da Liola
A captura real de Domination em (3445.5,684.5) mostrou a NPC, mas o OCR leu Lilolei Haw. nome_liola_no_mundo aceita candidato iniciado por li e similaridade >=0.75 com lilolahawn, além dos nomes exatos. A exclusão do HUD continua; a aproximação textual não autoriza clique: liola_sob_cursor ainda exige nome exato e posição da entidade em duas leituras. 43 testes relacionados aprovados, incluindo o erro real de OCR e recusa do clique sem identidade de NPC.

## Ícone sobre o nome da Liola
A captura de Domination contém caixa OCR do nome com altura de 40 px (271..311), incluindo o emblema superior. O deslocamento anterior multiplicava essa altura e sondava abaixo do corpo. A altura de referência agora é limitada a 20 px e a busca inclui offsets de 1 a 5 alturas e cinco posições laterais, sem clicar antes de confirmar a identidade real. O diagnóstico registra probes/clicks e diferencia corpo_npc_nao_confirmado de dialogo_ausente. 44 testes aprovados, incluindo a caixa real de 40 px e corpo confirmado em (682,351). A causa anterior exata não é comprovada porque o diagnóstico antigo não registrava se houve clique.

## Captura isolada e deslocamento contínuo
Domination registrou chegada ao setor em (2939.5,821.5), retomada e saída com 0xC0000005 seis segundos depois. O Windows registrou windows_capture.pyd no mesmo instante, com PID nativo diferente do launcher registrado pelo painel; o vínculo exato entre esses PIDs não foi comprovado. A captura usada pela renovação e pelo monitor de avisos agora roda em CapturaIsolada: subprocesso dedicado exclusivamente a imagem, com Pipe, prazo de resposta, uma recuperação e encerramento limitado. Comandos de jogo continuam nas threads por HWND; o subprocesso nunca envia entradas. A biblioteca nativa sai do processo principal nessas duas etapas, contendo suas quedas. A prova somente leitura tools/provar_captura_isolada.py abriu/capturou/fechou três sessões reais no Domination (1280x960), mantendo o processo pai vivo. Testes cobrem worker morto e encerramento de worker preso. Durante caminhar, a renovação não executa o detector de convite a cada verificação; retoma essa detecção ao chegar. NavegadorLocal aceita avanco opcional e o retorno usa 10,5 unidades, preservando grade e limite de 11 do ponto intermediário. 59 testes relacionados aprovados; fluxo completo ao vivo ainda pendente.

## Monitor sem aviso identificado
No Domination, state=aviso com aviso_tipo=null era causado por repetidos timeouts de inicialização de CapturaIsolada, não por um popup detectado. O subprocesso de captura em fonte usa agora sys._base_executable para evitar a camada do launcher da venv; congelados mantêm seu executável e freeze_support. Timeout informa PID/exitcode. O modo somente leitura hunt_bridge.py selftest-capture-isolated testa captura em thread pela mesma entrada; retornou ok com 960x1280x3. O motivo exato dos timeouts anteriores ainda não foi comprovado. O painel diferencia aguardando_captura (Reconectando captura do jogo) de aviso real. 58 testes relacionados aprovados; inicialização sob o painel elevado ainda deve ser validada.

## Processo dedicado de captura
O worker criado por multiprocessing continuava vivo sem enviar ready no painel; a simples troca para Python base não resolveu. CapturaIsolada agora inicia um módulo dedicado via subprocess.Popen (janela oculta), sem reimportar hunt_bridge. Usa named pipe local AF_PIPE autenticado com chave efêmera, timeout e log capture_worker_<pid>.log; a comunicação e captura continuam isoladas do motor. O executável congelado tem entrada --capture-worker equivalente. Testes reais: três ciclos de captura em thread com keyboard carregado e uma chamada de hunt_bridge selftest-capture-isolated por stdin/stdout/stderr redirecionados, todos retornando 1280x960. 58 testes relacionados aprovados. Inicialização elevada real precisa ser conferida antes de declarar a falha resolvida.

## Acionamento visual do pergaminho da cidade
O Domination voltou a falhar na ida à cidade após F5, apesar de entrega da mensagem sem exceção. A rotina usa agora o próprio item por clique direito no inventário: ainda confere a associação da tecla configurada ao item 15521, exige esse ID na mochila 2 slot 1 (índice 20), reconhece inventário/mochila, confirma tooltip específico Return Scroll : town e revalida serial/ID antes de um único clique. Sem a localização esperada não tenta outro item. Não envia F5 e não faz tentativa alternativa depois do clique. O retorno ao ponto salvo continua usando slot 2/id4521. A captura isolada agora envolve também a ida à cidade e fecha apenas inventário reconhecido após o teleporte. Abertura de mochila foi extraída para uso compartilhado. 46 testes relacionados aprovados; ativação real do item da cidade no Domination ainda pendente de validação.

## Identificação e interação binária com Liola
A pedido do usuário, a procura do corpo/nome por OCR e hover foi removida da abertura. npc_liola.localizar_liola percorre o pool de entidades com limites de tamanho/stride, nome exato, posição, unicidade e segunda leitura de identidade. Teste somente leitura no Domination identificou Liola ID 2215, posição (3439.4,687.4), embora o nome estivesse encoberto. PonteCamera.interagir_liola usa a operação de interação já existente (8), com identidade revalidada e alcance <=7, na thread da janela; a abertura aproxima até 4,5 da posição REAL da NPC, não apenas da coordenada cadastrada. Teste pontual tools/provar_interacao_liola_binaria.py enviou a interação sem selecionar opção/comprar, confirmou despacho na thread 24488 e scene+0x90 apontando à mesma entidade. Isso prova seleção/despacho, não prova abertura do menu nem compra. O caminho visual legado para localizar NPC foi removido, com testes obsoletos substituídos pelos binários. 57 testes relacionados aprovados. Limitação explícita: leitura da opção Favor de 50000, reconhecimento do inventário e tooltips ainda são visuais; o fluxo NÃO é inteiramente binário e essas rotinas ainda precisam de contratos mapeados/validados antes de serem substituídas. Não executar a candidata de item 0x4E1F50 sem validar os argumentos.

## Espera antes da interação binária
Após giovanni_abrir_dialogo o Domination não emitia giovanni_interacao_binaria: o fluxo entrava numa segunda aproximação até 4,5 unidades da posição real da NPC. A posição observada já estava a cerca de 6,75, dentro do alcance <=7 validado pela ponte. Essa aproximação deixou de ocorrer dentro de 7 unidades; se estiver mais distante, ajusta até 6,5 com limite de 12 s. Caminhar aceita timeout opcional (padrão 130 preservado). Eventos próprios distinguem ajuste de alcance do envio à thread. 42 testes relacionados aprovados, incluindo a posição real que não provoca aproximação extra. Abertura/compra completa ainda não comprovada por esse ajuste.

## Abertura nativa da cena validada
A operação 8 pelo tratamento de mouse selecionava a NPC sem comprovar abertura. A nova operação 9 segue a sequência identificada no executável: seleciona a identidade por 0x507270 e chama a ação da cena em 0x50F720 com argumento 1 na thread validada. Mantém hash permitido, assinatura 558bec83ec28833d da rotina, identidade/posição/alcance da Liola e as próprias verificações internas do cliente. Não aciona opção de compra nessa operação. Fecha convite Elter reconhecido antes do envio. O teste tools/provar_interacao_liola_binaria.py confirmou no Domination: despacho thread 24488, resultado 1 e menu_oferta_50000=true, com textos Bendicion de Giovanni e Favor de Giovanni [50oo0 Oro]. O reconhecimento visual dessa prova apenas verificou o menu e não realizou compra. A identificação/abertura da NPC não usa imagem. Retorno da função sozinho continua insuficiente para confirmar o menu. 61 testes relacionados aprovados. Isso não torna seleção da oferta e uso de inventário inteiramente binários.

## Auditoria SweThc e Domination em 01/12/2026
SweThc: run_20261201_090423.jsonl terminou às 09:50:34 por Movimento interno limitado a trechos de 12 unidades, com HP 75,27%, bênção 4960 ativa e sem morte registrada. O encerramento deixou o motor indisponível; os logs não provam o instante/causa exclusiva da morte posterior. PonteCamera mantém limite de 12 e agora lança MovimentoDesatualizado específico. EntradaMotor revalida distância com margem de 11,5, distingue plano obsoleto de outras falhas, solicita recálculo e não mascara erros da ponte. O motor principal invalida rota/grade e para o movimento anterior ao receber esse sinal, sem finalizar a caça. A navegação da renovação também replaneja. Domination: run_20261201_090024.jsonl mostrou posição quase fixa (2875.5,870.5) de 10:09:39 a 10:57:22, alternando Banzul Dentes Flamejantes e Demônio Esqueleto Vermelho, fora do alvo Verit; vários HPs não mudaram por milhares de leituras. A limpeza curta não tinha prazo global. Agora expira após 30 segundos e impede nova limpeza por 60 segundos, permitindo retomar o filtro/circuito normal. Cura e perfis não foram alterados. 88 testes relacionados aprovados, incluindo corrida de posição, ausência de envio longo e limpeza que não reinicia imediatamente.

## Morte do Domination confirmada nos logs
O reinício das duas contas terminou (Domination painel 9472, motor 28560). run_20261201_110811.jsonl registrou queda de HP de ~95% a 0,27% nos últimos 90 s, quase fixo em (2914.72,897.98), retirada para (2821,854) com repetidos sem_caminho. Terminou às 11:16:11 com personagem_sem_vida, sem queda do processo. Configuração: heal_enabled=true, heal_key=f4, hp_percent=40; regra cura Sangre Sagrada na tecla 3, intervalo 120 s. O código desligava toda cura prioritária quando havia QUALQUER reação de cura. Nos eventos finais a regra 3 estava aguardando recarga/intervalo e não há envio de F4. Corrigido: Reacoes.tem_cura aceita filtro por tecla; apenas reação de cura na MESMA tecla assume a cura prioritária, preservando thresholds personalizados. Outra cura não desativa F4, inclusive durante retirada. Perfis/intervalos não foram regravados. 77 testes relacionados aprovados, incluindo motor real simulado com cura lenta em outra tecla e cura prioritária sem alvo. O log não identifica os autores de cada dano. A falha de cura contribuiu claramente, mas a colisão da retirada permanece sem validação real de correção.

## Bloqueio de cura depois de habilitar F4
Na tentativa run_20261201_112411, o motor registrou cura=f4 ativa; iniciou sem bênção com ~44% HP, enviou cura 3 a ~36,7%, falhou a confirmação e ficou percorrer sem enviar F4 até parada manual, ~35,7%. A trava ConfirmacaoReacao.proteger por falha da regra 3 executava continue antes do bloco CuraPrioritaria. Corrigido: observação/envio da cura prioritária ocorre antes da seleção de reações (mas depois dos bloqueios reais de cast/stun e confirmação de execução já pendente). A trava de falha de reação não bloqueia a rotina quando há cura prioritária independente habilitada. Cura prioritária confirmada reinicia o diagnóstico antigo de reação. Testes de reprodução simulada cobrem falha de cura lenta com fallback e prioridade de cura sobre ataque; o teste legado que exigia desligar cura diferente foi substituído pela nova regra e um teste de mesma tecla. 79 testes relacionados aprovados. Isso não valida uma rota alternativa para a colisão da retirada.

## Croshus roxos da Floresta Cinzenta
Renovação suporta cinzenta_croshu_trio (cinco pontos) e cinzenta_croshu_sul (seis pontos). giovanni_safe_points armazena base X/Y por circuito e por perfil; a interface Comportamento mostra os campos quando um desses circuitos está selecionado. Não há valor real padrão: a renovação exige coordenadas explícitas, finitas e válidas; nenhum ponto de teste foi aplicado a contas. Retirada, defesa local e preflight usam a base correspondente, sem copiar a base Termes. Salva contexto antes da retirada e restaura a região/setor do circuito correto após renovar. O retorno do pergaminho é confirmado em área pertencente ao circuito selecionado OU a até 8 da base cadastrada, com estabilidade e grade válida; a antiga chegada obrigatória em TERMES não vale para Croshus. O pergaminho precisa estar vinculado a uma dessas áreas, caso contrário o ciclo para sem repetir. Penza/Verit preservam comportamento anterior. 61 testes relacionados aprovados (incluindo ambos circuitos, ponto ausente/inválido, isolamento do contexto e rejeição do retorno em Termes). Coordenada real da base foi solicitada ao usuário e continua pendente; nenhum perfil foi habilitado nem houve deslocamento/compra real nesta etapa.

## Base de Mirza indicada pelo usuário
O usuário forneceu coordenada (3004,1154), dentro de Mirza, como base segura dos Croshus. Esse ponto passa a ser padrão em ambos circuitos e foi salvo em giovanni_safe_points nos perfis ErzaSama, SweThc e Domination, com backups profile.before-mirza-<data>.json e validação anterior à gravação. Somente Domination estava em cinzenta_croshu_trio e teve renovação habilitada; Erza/SweThc mantiveram circuitos e flags existentes. 58 testes relacionados aprovados, incluindo padrão real de Mirza nos dois circuitos. O trajeto físico até Mirza e o ciclo completo a partir dessa base ainda precisam de validação no jogo.

Base do circuito dos cinco Croshus (cinzenta_croshu_trio) alterada pelo usuário para (2641,1394), conforme minimapa enviado. O circuito dos seis (cinzenta_croshu_sul) mantém Mirza (3004,1154). Padrões e pontos dos três perfis atualizados, com backup e validação; nenhum outro circuito/atalho/flag foi modificado. 6 testes de renovação das Cinzas aprovados. O trajeto físico para o novo ponto continua pendente de validação no jogo.

### Espera de abertura do inventário (2026-12-01)
A renovação aguarda até 3 segundos pelo título após uma única tecla de inventário, evitando falha por frames atrasados. Reconhecido o inventário, seleciona explicitamente a bolsa 2 antes de verificar o item. Bolsa 1 aberta não altera os slots esperados. Validação: 35 testes de ciclo, incluindo abertura atrasada e inventário já aberto; fluxo real ainda depende de teste no cliente.

### Retirada completa dos Croshus (2026-12-01)
O log run_20261201_173752 registrou 273 ocorrências de sem_caminho para 2641,1394 após iniciar retirada em 2903,1144; última posição 2857,1206. A retirada agora planeja o caminho completo usando AttributeS01.dat e z01.hgt, em vez de depender de aproximação parcial em uma janela local. Pontos intermediários preservam curvas com linha livre e são alcançados com tolerância 3. Cada comando continua reconfirmado pela grade do cliente e enviado pela thread do HWND. Sem caminho completo não inicia retirada direta. 50 testes aprovados; seis origens reais validadas offline. Passagem física no jogo ainda não validada.

### Recusa de cura sem bloquear o motor (2026-12-02)
A morte de ErzaSama às 00:26:03 no run_20261201_232843 mostra HP caindo por cerca de 35 segundos, cura pronta e ausência de novas ações. O ramo de cura fazia continue mesmo quando pulso retornava False: repetia a tentativa silenciosamente e impedia a recuperação de combate. Agora uma recusa agenda nova tentativa em 0,75 s, registra heal_rejected com motivo e HP, não marca conjuração e deixa o restante do motor avançar; duas falhas solicitam recuperação de combate. Stun, casting e indisponibilidade continuam bloqueando entradas. 72 testes aprovados, incluindo motor com cura sempre recusada que mantém busca e tentativas espaçadas. Não prova que toda cura passará a ser aceita pelo cliente.

### Convite Elter durante trajeto (2026-12-02)
A imagem do convite sobre fogo é reconhecida pelo detector existente, centro de Cancelar 266,254. Verificação agora também ocorre durante a navegação, no máximo uma vez por segundo, sem parar movimento quando não há convite. Renovação exige duas capturas sem aviso após Cancelar. Na caça, fechamento em segundo plano usa clique_sincrono na thread do HWND e para movimento enquanto o modal estiver confirmado. 74 testes aprovados, incluindo captura real, máscara de Cancelar, convite durante navegação e falso desaparecimento em um quadro. Identificação ainda visual. Análise estática tools/analisar_convite_elter.py registra 58 recursos e 61 referências em build/analise_elter/analise_estatica.json. Rotina interna exclusiva de Cancelar Elter ainda não validada; nenhuma chamada candidata foi executada.

### Recuperação de HP na renovação (2026-12-02)
HP abaixo de 60% passa a iniciar recuperação pela tecla heal_key habilitada, usando a ponte existente por HWND. Aguarda HP real >=80%, respeita stun/casting, parada, pausa e prazo global; recusa agenda nova tentativa em 0,75s. Prazo local 30s: falha não libera compra ou pergaminho. Na conferência de área segura, HP entre 60 e 80% também solicita recuperação e depois reconfirma inimigos/controles. Guarda de reentrância evita cura dentro de down/up de mouse/teclado. Erros de sobrevivência usam VidaRenovacaoError para não serem ocultados pela espera do teleporte. Validação: 65 testes de ciclo, cura e renovação; sem executar compra ou caça real.

### Dispensa de cura na base (2026-12-02, preferência do usuário)
Dentro de 8 unidades da base configurada, renovação não exige cura nem HP >=80%. Defesa usa ataques para eliminar o mob próximo, exclui a tecla de cura da fila ofensiva e reconfirma área livre antes do pergaminho. Vida zero e controles/conjuração continuam bloqueando uso. Fora da base permanece recuperação de HP. pode_usar_cidade preserva mínimo padrão de 80%; somente o chamador com posição dentro da base passa mínimo zero. 62 testes aprovados, incluindo base com 15% HP, mob próximo sem cura e recuperação fora da base.

2026-12-02: tooltip da cidade passa a aceitar preposições preservadas pela normalização (retorno à cidade / retorno a la ciudad), sem aceitar o pergaminho de retorno comum. A falha agora salva cidade_tooltip_PID.png e .json com ROI/textos. Log 082915 não continha diagnóstico visual para confirmar a causa daquela tentativa. 43 testes do ciclo aprovados. IDs/serial e item 15521 continuam obrigatórios.

### Slots fixos sem tooltip (2026-12-02)
Por solicitação do usuário, removida a leitura/validação de tooltip nos dois pergaminhos. Abre inventário, seleciona bolsa 2 e usa offsets fixos: slot 1 (-114,+72) para cidade, slot 2 (-67,+72) para retorno, relativos à posição/escala do inventário. Não espera hover nem OCR do nome. Conferência binária de item/serial e chegada permanecem. Removidos leitores de tooltip e testes obsoletos. 46 testes aprovados, verificando clique nos slots sem chamar OCR/tooltip. Carregar no próximo início do motor.

### CTE nativo por thread (2026-12-02)
Engenharia reversa: strdef12.bin índice 1973 (título CTE), carregada em VA 0x763780; criação 0x5ae420 usa título 0x7a1200 no ramo tipo 0x6171. Cena+0xe84c4 aponta controlador, +4 é cena proprietária; três painéis em +8+4*i, tipos +0xa4+4*i, visibilidade painel+0x29. Rotina Cancelar 0x5b0bb0 recebe botão e índice, limpa tipo e fecha painel/foco; Confirmar é rotina distinta 0x5aefe0. Opcode 10 da ponte revalida cena/controlador/tipo/painel/visibilidade na thread do HWND e chama somente Cancelar com IDs 0x467a/0x47aa/0x48f6. Leitor modal_cte não usa OCR. EntradaMotor confere antes de tecla, skill, seleção e movimento; motor e renovação também conferem regularmente. Confirma desaparecimento em memória antes de retomar. 89 testes aprovados, inclusive assembly compilado, outros modais preservados e recusa de comando enquanto cancela. Estado real NÃO validado: UAC cancelado pelo usuário; leitura sem elevação retorna acesso negado nos três clientes. Sem reinício automático nesta tarefa. Fontes de engenharia reversa em tools/analisar_convite_elter.py e build/analise_elter/analise_estatica.json.

### Inventário por estado nativo (2026-12-02)
Falha Domination run_20261202_085843 às 09:58:03 ocorreu após defesa. abrir_mochila_dois não procura mais título nem template. Estado inventário: cena+0x3a18 aponta painel integrado 0x7391 (inicialização 0x484cca); ID no painel+0x34, visibilidade +0x29. Geometria renderizada SPanel +0x5c/+0x60/+0x64/+0x68; setter de posição 0x649cb0 e layout FieldSceneB12 recurso0x7391 de 310x274. Usado para calcular origem dos mesmos offsets fixos de bolsa/slots. Se fechado, atalho síncrono uma vez e espera por estado aberto. Fechamento após teleporte também consulta memória. 75 testes aprovados; não executado em cliente real nesta etapa. Requer próxima inicialização do motor para carregar.

### Jardim Elite (2026-12-02)
Perfil ganha jardim_difficulty (dificil padrão, elite opcional). Interface Comportamento/Percurso exibe Dificuldade do Jardim; os dois modos usam o mesmo percurso e objetivos (Seridunn ou trecho curto). Entrada seleciona a dificuldade escolhida, confirmação inicial confere o indicador correspondente, e reentradas mantêm a preferência via control.jardim_difficulty. Não altera perfis antigos para Elite automaticamente. 59 testes do Jardim aprovados e renderer.js verificado pelo Node. Corrigidos mocks antigos dos testes: encerramento da thread do monitor e busca binária do altar. Percurso Elite reutiliza dados do Difícil conforme pedido; ainda não validado em execução real no Elite.

### Correção de versão do CTE (2026-12-02)
Erro real no Domination: validação usava endereço obtido de outro executável. Cliente multi de SHA e286c435... usa VA0x5b09a0 / RVA0x1b09a0; endereço0x5b0bb0 contém outra rotina. CTE_CANCELAR_RVAS agora associa endereço ao hash. Callback recebe o RVA da versão carregada. Assinatura runtime valida prólogo e três cmp Cancelar nos offsets 0x1f/0x26/0x2d, não apenas os seis primeiros bytes. Versões sem mapeamento não executam cancelamento. 68 testes aprovados e assinatura comprovada no PE multi real. Fechamento no processo ainda pendente de teste elevado. A análise anterior do executável original não é contrato do multi.

### Interrupção do menu por Arena, CTE e passe (2026-12-05)

`GuardaMenuNPC` descarta o menu da Liola quando um bloqueador é fechado. CTE e passe usam os fechamentos nativos existentes; Arena mantém reconhecimento visual e clique síncrono na thread do HWND. Após cancelar o aviso, fecha os painéis conhecidos do NPC por Cancelar/Fechar reconfirmados, exige duas leituras sem aviso/menu e reabre a Liola com opções novas, no máximo quatro tentativas e dentro do prazo global. Outro aviso durante a limpeza também é cancelado antes de qualquer clique no NPC. Não usa ESC nem Confirmar para fechar painéis.

A conferência obrigatória anterior ao clique ocorre antes de gravar a compra pendente. Depois do envio, interrupção não autoriza nova compra: a confirmação continua exigindo débito exato de 50.000 e efeito novo, com journal pendente preservado se houver dúvida. A geração de modais do motor também invalida leituras quando o bloqueador foi fechado entre duas consultas. A navegação até a Liola preserva o fluxo anterior; a guarda de menu só é instalada ao chegar ao NPC.

Validação automatizada inclui avisos antes/depois da compra e conferência de uma única cobrança. Sem execução real de compra nem reinício de motores nesta alteração; carregar em Parar/Começar.

### Save fora do corredor dos seis Croshus — 07/12/2026

O Alfeim, PID 11452/HWND 2297832, estava configurado corretamente para `cinzenta_croshu_sul`, base 2955,1311, base segura 3004,1154 e contexto próprio. Nos logs `run_20261207_165414.jsonl` e `run_20261207_172447.jsonl`, as compras foram confirmadas e os retornos enviados às 17:23:18 e 18:30:52; a espera terminou em erro de confirmação do destino às 17:24:00 e 18:31:33. Não chegou à etapa de caminhada nesses dois casos. A posição exata e o erro de grade da espera não eram registrados, portanto não há prova do ponto exato dessas duas chegadas. Na sessão `run_20261207_190158.jsonl`, a compra às 19:38:23 foi seguida de retorno, caminhada e chegada confirmada ao setor às 19:39:23; depois houve combate/abates. Isso confirma que a falha não ocorre em todas as renovações.

A regra anterior só aceitava chegada dentro da faixa da caça ou a até oito unidades da base segura. A regressão foi reproduzida offline no terreno do cliente: 3004,1144 fica a dez unidades da base e fora do circuito, mas tem caminho completo até o setor salvo 2879,1321. `ChegadaCinzas` agora aceita uma chegada alternativa dentro da região das Cinzas (2560 ≤ X < 3072; 1024 ≤ Y < 1536) somente se existe caminho completo de colisão/altura até o setor. Cidade, Termes, Leopold, posição inválida ou percurso incompleto continuam recusados. Os casos conhecidos da base/circuito mantêm a verificação rápida. A grade estática é carregada sob demanda e a prova do caminho é reutilizada por célula durante este ciclo.

Depois dessa confirmação, a caminhada continua usando a grade viva do cliente, encerrando somente a até oito unidades do setor e dentro do circuito escolhido. A confirmação do teleporte ainda exige grade nativa válida e dois segundos de estabilidade. Enquanto aguarda, usa a proteção nativa existente contra bloqueadores; a captura visual não bloqueia essa espera quando o cancelamento nativo está disponível. Sem esse suporte preserva a alternativa visual. O estado anterior é restaurado inclusive em erro ou Parar. Cura, vida, pausa, F12, débito/bênção e a proibição de repetir pergaminho incerto permanecem ativos.

Agora a espera registra posição e motivo a cada cinco segundos; o erro final inclui a última posição e falha de leitura. A chegada alternativa gera uma etapa explícita antes de seguir ao setor. 162 testes passaram, incluindo o terreno local, caminhos completos/incompletos, recusa de outros mapas, reaproveitamento da prova, ausência de captura na espera nativa, restauração do monitor e Parar. Não foi executado outro teleporte/compra real nem reiniciado o Hunting nesta revisão. Carregar a correção no próximo Parar → Começar do Alfeim.
