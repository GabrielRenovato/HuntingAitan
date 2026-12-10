# Painel de itens recebidos no farm

O serviço `aika_web_control/drops_server.py` roda na porta 7891, separado do controle remoto de vídeo da porta 7890 e dos quatro motores de caça. `start_drops.bat` ou `start_drops.ps1` inicia o servidor como administrador, confere a elevação do processo Python real e cria uma regra de entrada TCP restrita à rede local e ao Tailscale (100.64.0.0/10). O Python do ambiente virtual é um redirecionador no Windows; o PID e o executável efetivos vêm de `/api/health`, não do processo lançador.

A versão 2 também oferece APK nativo Android, configuração local `/mobile` e integração opcional Firebase para painel online e push de raros. Instalação, limites e pareamento: [aika-drops-android.md](aika-drops-android.md). Sem Firebase configurado, o monitor web e o modo local do APK continuam funcionando. `start_drops.ps1 -Restart` atualiza somente este serviço; não reinicia os jogos nem os motores de caça.

URLs da máquina na implantação inicial: `http://100.82.233.47:7891` pelo Tailscale e `http://192.168.15.9:7891` na rede local. O celular precisa estar conectado à mesma rede ou ao Tailscale. O recibo `aika_web_control/hunt_data/drops_started.json` registra os endereços atuais.

No próprio PC, usar `http://127.0.0.1:7891/`. Abrir `static/drops.html` por `file:///` não conecta a página à API; o HTML agora redireciona esse caso para o servidor local, antes de iniciar WebSocket ou requisições. O servidor precisa estar iniciado por `start_drops.bat`. O aviso de conexão da página não indica, por si só, falta de administrador ou falha do Tailscale.

## Leitura e contagem

`drop_monitor.py` mantém uma thread de leitura por conta: Domination, SweThc, ErzaSama e alfeim. Desde o coletor 5, identifica o cliente pelo nome do personagem em uma cena de jogo validada, sem depender de PID/HWND antigo no perfil do Hunting. Quando a leitura perde o cliente, procura novamente a cada dois segundos. Só aceita um candidato único com o hash multi conhecido e o nome exato; fecha leitores descartados. Login, carregamento, nomes diferentes, duplicidade e versões desconhecidas não são aceitos. Não altera perfis nem seleções dos Huntings. O coletor só lê memória; não instala ponte, envia comandos, captura imagens nem interfere no ciclo de caça. Confere as bolsas ativas, o contexto e duas leituras idênticas antes de aceitar uma amostra.

O formato de quantidade foi conferido estaticamente no cliente multi SHA e286c435100b7e03ec326fba6ae4ec94ea4f9ed17c3e473a2c37a2f3651834b3: VA 0x429f94 usa o int16 em registro de item +0x10 e VA 0x429f9b consulta a capacidade de pilha em ItemList +0x142. Tipo 0 usa a mesma região como união de equipamento/refino; esses registros contam como uma unidade. Isso é específico desse contrato, não uma suposição aplicada a outros clientes.

A primeira leitura estabelece a referência de notificações sem anunciar itens preexistentes, mas já mostra todos os itens atuais da mochila. A contagem agrega quantidades por ID, evitando registrar a reorganização de bolsas e a divisão de pilhas como novos itens. Reduções por venda/consumo atualizam os totais atuais e não apagam o histórico. Trocar PID/HWND/contexto estabelece nova referência. Leituras inválidas não atualizam o banco. O histórico e as bases ficam no SQLite `hunt_data/drops/drops.sqlite3`, com WAL, transações serializadas e conexões independentes por thread. Reiniciar o servidor não duplica o inventário já conhecido.

Desde a versão 3 do coletor, `items` e `totals` representam somente as mochilas atuais, armazenadas atomicamente em `inventory_snapshots`. Mochila vazia é uma amostra válida e zera seu total. O histórico permanece em `recent`, `received_totals` e no CSV, sem participar dos totais atuais. A migração não usa eventos antigos para inventar uma mochila: aguarda a primeira leitura estável. Sem leitura do cliente, conserva a última mochila conhecida e sinaliza a conta como offline.

## Equipados e notificações

O coletor soma bolsa e equipamentos vestidos somente para identificar aumentos reais de posse. Desequipar/reequipar não gera evento nem push. Outro exemplar do mesmo item aumenta a posse total e continua notificável. Os equipamentos vestidos ficam fora da lista/valor das mochilas; aparecem nela ao serem desequipados. A referência combinada persiste em `ownership_baselines`; na primeira migração estabelece uma base sem notificações retroativas.

O contrato foi conferido no cliente multi SHA e286c435100b7e03ec326fba6ae4ec94ea4f9ed17c3e473a2c37a2f3651834b3: `0x4e1683..0x4e16bf` percorre 14 registros de 20 bytes desde contexto + `0x80014` (índices 2 até 15). Isso cobre acessórios, ao contrário dos seis slots de Reparar Todo. IDs e pilhas são validados; o segundo word do registro vestido pode diferir do ID, como já constatado no Hunting. Os 14 registros e as bolsas precisam permanecer iguais nas releituras, incluindo o tempo de consultar nomes. Outro SHA ou amostra mudando não é aceito. Essa correção não captura tela nem envia comandos ao jogo.

## Cotações informadas

`aika_web_control/item_prices.json` contém preços unitários em gold, informados pelo usuário em 06, 07 e 09/12/2026. Pontos são separadores de milhar. `Silueta-T3 x2` é o nome do item e vale **75.924 por unidade**, confirmado pelo usuário; o sufixo não dobra a quantidade. Nomes são comparados integralmente, sem acentos/caixa/pontuação, com aliases explícitos para os ranks B e C do cliente. Hira/Kaiji de outros ranks e itens com nomes parcialmente parecidos não recebem a cotação por engano.

| Item | Gold por unidade |
| --- | ---: |
| Hira C | 30.875 |
| Kaiji C | 7.724 |
| Tela Timo | 619 |
| Polvo de Gemas | 3.663 |
| Cuero de escamas endurecido | 1.703 |
| Alto Baiján | 2.974 |
| Cerimita | 821 |
| Fibra de furanos | 458 |
| Cuero de hoja | 529 |
| Pasión | 171 |
| Zapatos Tijie | 14.649 |
| Zapatos Nebula | 15.606 |
| Silueta-T3 x2 | 75.924 |
| Armadura de Marktoon | 47.073 |
| Escudo Bellator | 15.147 |
| Globo de nebulosa | 15.606 |
| Botas Biorencia | 14.688 |
| Guanteletes Floga | 16.830 |
| La esencia del agua | 34 |
| Ethlon | 3.400 |
| Mithril | 230 |
| Cuero grueso y escamoso | 708 |
| Cuero de escamas | 164 |
| Fibra de timo | 142 |
| Cerimite Reforzado | 2.374 |
| Hoja de Cuero Grueso | 2.027 |
| Hira B | 46.750 |
| Kaiji B | 11.668 |
| Globo Bobiano Superior | 24.735 |
| Guantes Leila superiores | 39.678 |
| Globo Superior de Medellín | 45.543 |
| Globo Superior Civilis | 27.795 |
| Guanteletes de Estea Superior | 47.481 |
| Sombrero Lubra Luna | 11.594 |
| Portiagigas x2 | 42.755 |
| Tapa de zafiro superior | 14.068 |
| F-Logia | 43.792 |
| Vestido de Eirene | 24.004 |
| Varita Allencure | 39.219 |
| Espada del Tirpitz | 50.456 |
| Agiotita | 757 |
| Calabaza | 544 |
| Botas Lubra Luna | 8.721 |
| Personal de Eonia | 44.659 |
| Zapatos Balone | 9.316 |
| Hoja española | 45.220 |
| Guante Lubra Luna | 8.721 |
| Casco Arger Sturm | 13.464 |

Cerimite Reforzado e Hoja de Cuero Grueso foram informados em 07/12/2026 e carregados no coletor após recarregar o serviço. Permanecem valores por unidade, com correspondência do nome completo; Cerimita (821) e Cuero de hoja (529) continuam sendo cotações distintas. Na mesma data foram incluídos Hira B, Kaiji B e Globo Bobiano Superior pelo texto do usuário, e os outros quatro equipamentos pelos nomes e preços das imagens de venda fornecidas.

O catálogo tem 48 itens. Em 09/12/2026 foram cadastrados nove itens das imagens de venda e Tela Timo passou de 692 para 619; Cuero grueso y escamoso permaneceu em 708. Depois foram acrescentadas seis cotações ausentes, conferidas individualmente nas perguntas de venda da Annalynne Klein no Domination, com quantidade unitária e nome interno: Botas Lubra Luna, Personal de Eonia, Zapatos Balone, Hoja española, Guante Lubra Luna e Casco Arger Sturm. A evidência fica em `aika_web_control/hunt_data/cotacoes_mina_20261209.json`. As cotações existentes não foram substituídas por essa conferência. Portiagigas x2 vale 42.755 por unidade: x2 faz parte do nome. A segunda lista anterior substituiu a cotação de Zapatos Nebula (17.442) por 15.606; não há duas cotações para o mesmo item. Os preços são enviados pelo coletor, portanto a atualização da tabela não exige um APK novo.

Cada item cotado recebe `unit_gold` e `estimated_gold` (quantidade atual × preço). Desconhecidos recebem `null`, aparecem como **Sem cotação** e são contados separadamente. `valuation` e os totais por conta somam somente valores conhecidos. Esse é o valor estimado da mochila atual, incluindo itens preexistentes, não receita, lucro líquido nem saldo de gold; não soma a leitura binária do saldo. Alterar o catálogo requer reiniciar só o coletor.

## Saldo de gold separado — coletor 4

`wallet.gold` soma uma única vez o saldo confirmado das contas online entre Domination, SweThc, ErzaSama e alfeim. Fica separado de `valuation.estimated_gold`, que continua estimando somente os itens. O painel mostra **Gold nas contas** e **Valor estimado dos itens**; os cartões individuais também distinguem saldo e itens. A seleção das quatro contas independe dos filtros de item/personagem; se alguma estiver sem leitura, a soma é parcial. É saldo disponível nos personagens, sem incluir banco/armazém nem calcular rendimento ou lucro desde o início do farm.

O campo do cliente multi validado é uint64 em contexto + `0x80cb0`/`0x80cb4`; o código usa ambos os dwords, inclusive na exibição do inventário em `0x4df942..0x4df948`. A leitura permanece somente por memória nas threads de cada conta. Elas não são simultâneas: cada saldo é da última amostra aceita daquele personagem. O coletor não soma o saldo várias vezes por bolsa e não o adiciona à cotação dos itens.

`known_accounts`/`total_accounts`, `missing_accounts` e `stale_accounts` acompanham o total. `known_accounts` conta somente saldos online válidos. Sem nenhuma conta confirmada, o saldo é `null` e aparece como travessão; zero confirmado continua zero. Com conta sem leitura, o total é parcial. A correção do coletor 5 exclui saldos offline da soma, mesmo que houvesse leitura anterior: o valor antigo aparece somente em `accounts.last_known_gold`, enquanto `accounts.gold` fica ausente. Reconectar substitui o saldo anterior pelo novo e nunca soma ambos. Saldo inválido também não entra na soma. A API e o Firebase transportam esses campos para o APK 1.5 existente, sem nova instalação.

## Loot por hora — coletor 7, janela móvel de dez minutos

Por escolha do usuário em 07/12/2026, a taxa mostra o ritmo dos **últimos 600 segundos**, em vez de dividir tudo pelo tempo de execução do coletor. Cada personagem tem sua primeira observação e janela próprias. Depois do primeiro minuto válido, a fórmula de cada conta é `Σ(quantidade nova na janela × preço unitário) × 3600 / duração observada`, limitada a 600 segundos. Depois de dez minutos, equivale a multiplicar o loot cotado desse período por seis. O total das quatro contas soma as taxas individuais, sem somar o tempo de contas paralelas. Uma conta que acabou de entrar aparece medindo por um minuto e não reduz a taxa das demais.

Exemplo: 100 Hiras C recebidas em dez minutos, a 30.875 cada, correspondem a 600 unidades/h e **18.525.000 gold/h**. Estoque antigo não participa. Vender ou consumir esses drops não apaga o loot recebido, mas cada entrada sai da taxa ao completar 600 segundos. Sem novos drops, a taxa diminui e chega a zero depois da janela. Desequipar, equipar e reorganizar pilhas mantêm a proteção pelo total de posse; não geram loot novo. Itens sem cotação têm quantidade/h, mas valor e contribuição em gold permanecem ausentes.

`farm_rate` mantém `gold_per_hour`, `estimated_gold` e `unpriced_quantity`, agora relativos à janela. Também informa `scope=rolling_window`, `window_seconds=600`, duração efetiva, quantidade total, contas medindo, `per_account` e `items`. Cada item inclui quantidade recebida na janela, `quantity_per_hour`, preço unitário e contribuição em `gold_per_hour`. O total pode ser parcial enquanto uma conta não completa um minuto. O saldo de gold e o valor dos itens atuais da mochila continuam separados.

`farm_rate.py` guarda somente os deltas da janela em filas por conta, protegidas por lock e usando relógio monotônico. `farm_observation_starts` persiste a primeira observação, e os eventos já aceitos do SQLite recompõem a janela ao reiniciar o coletor. A migração conserva a primeira entrada histórica conhecida das contas antigas. Os eventos têm índice por data; consulta histórica ocorre na inicialização, sem reler o banco inteiro a cada atualização. O reinício não transforma a mochila em loot nem exige aquecer novamente uma janela já observada. Compras, trocas e recebimentos ainda podem aparecer como entradas: essa leitura de inventário não confirma a origem no loot do servidor e não representa lucro líquido após poções ou bênção.

Na web, selecionar uma conta também filtra sua taxa. **Ver itens da média** mostra as quantidades e contribuições. O APK 1.7.0 mostra o cartão **Loot/h · últimos 10 minutos**, composição detalhada e a taxa por personagem nos cartões. O cálculo novo chega também aos APKs anteriores pelo campo existente, mas a identificação da janela e os detalhes novos exigem atualizar o APK.

Validação: testes com relógio controlado cobrem saída exata em 600 segundos, itens antigos, aquecimento, conta entrando depois, valores por item, vendas, movimentação de equipamento, desconhecidos, restauração após reinício e soma independente das contas. A coleta continua nas threads existentes; não cria nova captura nem envia comandos aos jogos.

Em 07/12/2026, 79 testes Python e 15 Android passaram; lint, compilação do APK 1.7.0 e artefato de teste também passaram. Foi feito SQLite backup antes de carregar a migração. O coletor 7 confirmou `rolling_window`, 600 segundos nas quatro contas e sincronização Firebase sem erro. Às 17:43:32, 799.926 gold em itens cotados na janela resultaram em 4.799.556 gold/h; cada conta conferiu por soma independente de quantidade × preço × seis. O APK respondeu HTTP 200 em `/app.apk`. A prévia Android foi renderizada offline, sem observar a tela do usuário. Nenhum jogo ou Hunting foi reiniciado para aplicar a mudança.

## Histórico para cotação em reais — coletor 8

`FarmHistory` agrega as entradas já aceitas em `events`, usando quantidade × preço do catálogo atual. Uma consulta indexada limitada ao dia recente alimenta dois conjuntos de barras: 12 intervalos de dez minutos e 24 intervalos de uma hora, alinhados ao relógio, incluindo o intervalo atual parcial. O campo `farm_history` contém `basis=observed_inventory_entries`, horário de geração, pontos, valor estimado, quantidade e unidades sem preço. Sem eventos o intervalo fica sem entradas registradas, o que também pode indicar tempo offline. Estoque inicial e vendas não são novas entradas; desequipar mantém a proteção de posse existente. O saldo de gold não entra nessa produção histórica.

O resultado tem cache de 30 segundos protegido por lock. Não aumenta a leitura do jogo e segue no mesmo snapshot sincronizado pelo Firebase a cada até quinze segundos. Não há nova tabela, credencial, regra de nuvem ou permissão Android. O APK 1.8.0 faz a conversão em reais pela faixa fixa fornecida pelo usuário, sem consultar preço externo.

Validação: 114 testes Python passaram, incluindo soma por intervalo, exclusão de estoque inicial, preservação após venda, conta adicional, eventos fora da janela/futuros, ausência de preço, cache e publicação isolada. Foi criado backup SQLite em `aika_web_control/hunt_data/drops/backups/drops_antes_cotacao_brl_20261208_162001.sqlite3`. A tentativa inicial de reiniciar somente o coletor retornou cancelamento da solicitação UAC: o coletor 7 permaneceu ativo e sincronizando, sem encerrar jogos ou Huntings.

Alternativa sem elevação: `farm_history_sync.py` consulta `drops.sqlite3` e o cadastro de celulares no modo SQLite `mode=ro`, e publica somente os agregados em `drop_devices/<uid>/state/farm_history` a cada 30 segundos. A chave existente permanece na pasta privada, fora do APK e do OneDrive. Um mutex local impede instâncias simultâneas. O helper não altera detecção, cursores, alertas ou chats; o documento atual continua sendo publicado pelo coletor principal. O APK compara a data da fonte auxiliar com a fonte integrada para não usar um gráfico mais antigo depois da atualização do coletor. A alternativa dura enquanto esse processo estiver em execução; depois de reiniciar o PC, iniciar o coletor atualizado torna o helper desnecessário.

## Limites da detecção

### Levantamento pontual incluindo acessórios equipados

`probe_accessories.ps1 -OutputPath <arquivo.json>` executa `probe_accessories.py` como administrador e faz uma leitura pontual das quatro contas em threads independentes usando `NativeInventory`. Confirma personagem, hash do cliente e estabilidade do inventário; não instala ponte, não envia comandos e não reinicia coletor/Huntings. O relatório local inclui bolsas e os 14 slots equipados, com nomes, quantidades e tipo/subtipo da tabela do cliente. A coleta é temporária e não muda contagens, cotações ou detecção de drops.

Na leitura de 07/12/2026 às 15:10, os acessórios encontrados nos slots consultados tinham tipo 0 e subtipos 11–14: 14 equipados e um na mochila, distribuídos nas quatro contas. O colar adicional do alfeim apareceu também na API de mochila. O relatório não comprova autorização de troca/venda, não inclui armazém e não atribui valor de mercado automaticamente. Os nomes dos conjuntos devem ser mantidos conforme o cliente ao apresentar a lista.

O painel apresenta a última mochila lida. O histórico e as notificações apresentam **entradas observadas no inventário**, não mensagens de loot confirmadas pelo servidor. Compras, trocas e recebimentos também podem aparecer. Itens ganhos e consumidos entre duas amostras podem se anular; não há promessa de capturar 100% dos drops. Não registra itens deixados no chão nem reconstrói o histórico anterior ao início do monitor. Início após troca de contexto pode perder entradas desse intervalo. O campo binário de saldo de gold não participa da cotação dos itens.

## Interface e verificação

### Conferência pontual da Pran — 08/12/2026

`aika_web_control/probe_accessories.py` também consulta a Pran sem enviar entrada ao jogo. No SHA multi já validado, o handler em 0x4b1ba9 copia 16 registros de 20 bytes para contexto+0x81950; 0x4b1ccf copia 0xd2 DWORDs, equivalentes a 42 registros, para contexto+0x81a90. Os limites de índice 15/41 do getter em 0x5b12cc/0x5b12e5 confirmam os tamanhos. A rotina identifica acessórios por tipo 0 e subtipos 11–14, conserva slot/serial e confere novamente contexto e ambos os blocos após ler os nomes. Equipamentos são unitários; a união de refino em +0x10 não vira quantidade. Registros inconsistentes interrompem a conta em vez de inventar estoque.

O relatório pontual acrescenta `pran_name`, `pran_equipped` e `pran_bags` a `bags` e `equipped`. Essa extensão não muda o coletor, a contagem do aplicativo, os alertas ou os Huntings. Serve à conferência atual de acessórios solicitada pelo usuário; não identifica estoque a partir do histórico antigo de drops.

`static/drops.html` contém todo o CSS e JavaScript, sem dependências externas. Tem quatro cartões, filtro por conta, busca de item, mochila atual, cotações, histórico e CSV de entradas. WebSocket envia atualizações a cada segundo; HTTP funciona como fallback e há reconexão automática. Horários da interface usam America/Sao_Paulo; CSV identifica horários UTC. Nenhum endpoint do painel de inventário permite alterar contagens ou controlar o jogo. O Firebase opcional sincroniza os dados com celulares pareados conforme a documentação Android.

Testes: `.\aika_web_control\.venv\Scripts\python.exe -m unittest discover -s aika_web_control/tests -p test_drop_monitor.py -q`. Cobrem base inicial, pilhas, venda/consumo, reconexão, persistência, concorrência das quatro contas e registros inválidos. A verificação de execução exige quatro contas online em `/api/drops`, HTML/CSV acessíveis e duas mensagens sucessivas em `/ws`.

Verificação em 06/12/2026: coletor versão 3 carregado como administrador, quatro contas online, `inventory_mode=current` e `drop_detection=bag_and_equipment`. A soma dos subtotais conhecidos conferiu com `valuation`; Firebase sincronizou sem erro e `/app.apk` respondeu 200. O banco foi copiado por SQLite backup antes da migração. Os testes incluem a fila Firebase: desequipar não chama envio, enquanto outro colar igual dispara um único envio. O desequipar real no telefone ainda depende do teste do usuário; nenhuma movimentação de equipamento foi enviada ao jogo para esta validação.


### Preços carregados em 09/12/2026

O coletor elevado versão 8 foi iniciado às 00:20:23, com 42 cotações carregadas. A API confirmou Tela Timo em 619, Agiotita em 757 e os nove novos itens. O processo auxiliar `farm_history_sync.py`, usado provisoriamente com a versão 7, foi encerrado: a versão 8 publica o histórico no próprio snapshot com o catálogo atualizado. Não houve reinício dos jogos ou Huntings nem exigência de reinstalar o APK.

O segundo reinício de 09/12, às 00:56:29, carregou as seis cotações da Mina, totalizando 48. Health versão 8/PID 16192, um celular pareado e sincronização Firebase sem erro foram confirmados às 00:57:49. As perguntas de venda foram conferidas com uma unidade por equipamento; não se dividiu preço de pilha nem se alterou cotação anterior. Os testes de cotações passaram.


Cotação atual em 09/12/2026: o APK 1.9.0 inicia com R$ 2,50 por milhão e permite editar em Visão geral → Editar cotação, substituindo a faixa da versão 1.8.0. Saldo, valor dos itens, projeções e histórico usam a mesma referência, sem alterar os agregados em gold do coletor. Atualize o APK por cima do existente; depois, alterações de cotação são salvas no celular e dispensam novo APK.


### Preços automáticos das vendas de Jardim e Mina — 09/12/2026

`item_valuation.prices` combina a tabela manual com o catálogo local `%APPDATA%/aika-caca-automatica/catalogo_vendas.sqlite3`. O Hunting grava esse catálogo somente depois da venda ter crédito exato e remoção do item confirmados. Jardim e Mina já usam esse registro; abrir uma pergunta ou ler um preço sem concluir a venda não cadastra cotação.

A leitura do coletor é somente leitura e exige o mesmo SHA do cliente validado, ID válido, preço positivo e vendas>0. Atualiza o cache em até dois segundos, sem reiniciar o coletor a cada venda e sem polling adicional nos jogos. Preços manuais/aliases prevalecem; nomes iguais de IDs diferentes com preços divergentes não geram cotação automática por nome. Banco ausente, ocupado ou inválido preserva a tabela manual. O banco e a tabela manual não são reescritos pelo leitor.

As mesmas cotações alimentam estoque atual e média de farm dos últimos dez minutos; saldo de gold permanece separado. O snapshot/Firebase já existente leva os resultados ao APK, sem nova instalação, regra Firebase ou notificação de drop causada por mudança de preço. Health inclui price_source=manual_and_confirmed_npc_sales.

Validação: 43 testes passaram (8 de preços, 25 de coleta e 10 de média), cobrindo venda confirmada, hash divergente, pergunta sem venda, valores inválidos, cache renovado sem reinício, prioridade manual, ambiguidade, banco ausente/inválido e reflexo em mochila/média. Foram encontrados 70 nomes de vendas confirmadas que faltavam na tabela manual. O coletor elevado foi recarregado às 12:52:06, PID 13168; health confirmou a fonte nova e Firebase sincronizando sem erro, mantendo um celular pareado e chat das quatro contas. Jogos e Huntings não foram reiniciados.

Cotações unitárias adicionais em 09/12/2026: Lingote de Agiotita = 1.649 gold, informado pelo usuário; Timo Scroll = 1.347 gold, confirmado no print de venda. Agiotita simples permanece em 757 gold, também reconfirmado por print. São itens separados, sem aliases entre minério e lingote. Os oito testes de preços passaram e o coletor foi recarregado; não exige atualização do APK.

Preços por unidade conferidos em prints de venda em 09/12/2026: Baijan intermedio = 799 gold; Aquamarina = 272 gold. Ambos incluídos na tabela manual, mantendo os demais preços.

Ícones no APK 1.10.0: as listas de mochila e entradas mostram imagens originais incluídas no pacote, associadas pelo item_id existente. Não acrescenta imagens ao snapshot/Firebase nem exige atualização/reinício do coletor. 21.892 IDs mapeados; amostra atual com 155/155 registros cobertos. Detalhes e download em aika-drops-android.md.
