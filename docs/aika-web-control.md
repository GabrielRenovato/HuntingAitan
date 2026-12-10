# Controle web do Aika Online

## Chamada das operações da Mina — 08/12/2026

O Domination chegou à entrada da Mina às 22:59:22 (`run_20261208_225747.jsonl`) e o ciclo encerrou com `name 'operacoes_mina' is not defined`, antes do clique de entrada. A importação sob demanda foi corrigida para ligar diretamente `sair_grupo`/`entrar_elite`, seguindo a montagem do ciclo do Jardim. Um teste novo do `main` real reproduziu a falha antes da correção e passou depois, incluindo entrada e saída sem foco no mesmo cliente. Passaram 106 testes direcionados. O backend atualizado carrega no próximo Começar no painel existente; não foi solicitado novo UAC nem iniciado o jogo/motor automaticamente.

## Renovação da Liola herdada ao selecionar Mina — 08/12/2026

O aviso “Renovacao Giovanni exige Penza, Verit, Croshu, Buto ou Jardim e segundo plano” podia impedir o início da Mina após trocar de um circuito com a opção marcada. O backend normaliza `renew_giovanni` para false somente na Mina; a interface nova desabilita a opção e esclarece que a cidade/Liola ainda não integra esse modo. A normalização é aplicada após validar o tipo e mantém buffs/skills/poções e a identidade selecionada. Jardim e circuitos existentes continuam renovando. Os 73 testes direcionados passaram; o perfil atual do Domination foi validado sem iniciar o motor. Começar no painel existente usa o backend atualizado, mesmo antes de recarregar a interface.

## Mina em segundo plano no Hunting do PC — 08/12/2026

O motor-fonte passou a aceitar a Mina em segundo plano, sem o veto anterior da validação. Entrada/saída recebem a opção do perfil, usam captura isolada e comandos no HWND validado; o ciclo não ativa a janela nesse modo. Combate seleciona por ID e compartilha as exclusões de colisão/alternativa imediata do Jardim. Bloqueio persistente pede saída/reentrada no ciclo de repetição, sem contar Malik ou DG concluída indevidamente. Parar/F12 continuam tendo prioridade. Foram aprovados 238 testes, incluindo seis cenários da Mina ao fundo sem cursor/foco global. Não foi executada Mina real nesta alteração.

No Bot remoto, selecionar **Mina L’Enfer → Malik**, manter o envio em segundo plano e marcar repetição Elite se desejar o ciclo. Começar no painel real carrega o motor atualizado sem reabrir o Remote. O perfil real do Domination permaneceu em Jardim e não foi regravado, nem foram iniciados motores ou reiniciados jogos automaticamente.

## Domination preso em colisão dentro do Elite — 08/12/2026

Na sessão `run_20261208_220717.jsonl`, o Domination entrou no Elite, fez 27 abates e, antes de Parar às 22:12:20, ficou sem avançar em torno de 3482,3293/3491,3291. A recuperação global não recebia colisões das aproximações dos mobs; as exclusões locais expiravam em 20 segundos, e a troca de alvo podia repetir o obstáculo. O motor agora conserva as arestas que falharam durante aquela instância, aplica-as também à seleção por passagem e tenta alternativa imediata. Falhas persistentes na mesma vizinhança, sem abate, liberam a saída/reentrada existente mesmo com alvo selecionado. Não conta trecho nem abate falso.

154 testes distintos passaram, incluindo teste do motor com alvo vivo/selecionado e bloqueio persistente, arestas preservadas após troca de alvo/cache e ciclo de reentrada. A reprodução dos eventos do log detecta o bloqueio às 22:11:33; não é prova de recuperação real no jogo. Nenhuma skill/perfil foi alterado e o motor já estava parado. Começar no painel existente carrega a correção; não exige reiniciar Remote, Electron ou pedir administrador.

## Erro do Jardim no Luis Mandez — 08/12/2026

O último ciclo do Domination (`run_20261208_211753.jsonl`) chegou ao Luis e encerrou às 21:18:02, antes da DG, quando tentou reconhecer a loja com None: `'NoneType' object has no attribute 'ndim'`. O modo atual estava em Jardim Elite, trecho antes dos Shiraz, com repetição. A sondagem nativa da guarda de menu havia dispensado uma imagem; o reconhecimento da loja ainda precisava dela. O chamador no motor-fonte agora solicita esse quadro sob demanda, mantendo a cadência de avisos e sem reutilizar captura anterior a transações. A falha foi reproduzida no teste e a correção passou em 104 testes de NPC/Jardim/captura/CPU. O novo processo carregará ao clicar em Começar no painel existente, sem novo UAC. Nenhuma caça ou venda real foi iniciada nesta análise.

## Lista de farm renderizada no próprio Hunting — 08/12/2026

A alternativa de mostrar o Desktop não resolveu a invisibilidade relatada. A interface do PC agora carrega `aika_hunt_app/seletores.js` e `seletores.css`: listas simples de `<select>` abrem um `<dialog>` HTML dentro do próprio renderer, com busca, rolagem, opção atual destacada e Cancelar. Assim as opções fazem parte da imagem do HWND principal capturado pelo Remote. Vale também para selects criados dinamicamente; listas desabilitadas ou de múltipla seleção mantêm seu comportamento original.

O select original continua sendo a fonte dos valores: confirmar uma opção muda seu valor e dispara `input`/`change` uma vez; cancelar não muda o farm. Setas movem o foco pela lista sem confirmar, Enter escolhe e Esc cancela. Não existe uma segunda configuração web ou alteração no motor de caça. A interface do Hunting precisa ser carregada novamente para usar o script novo; atualizar apenas a página do celular não muda um renderer antigo do Electron.

`tools/testar_seletores.cjs` executa oito cenários numa janela Electron oculta e isolada, sem perfis/IPC/motores reais. Confere as 16 opções, abertura por eventos de mouse do renderer sem selecionar acidentalmente, confirmação e eventos únicos, Cancelar, busca por Penza, select desabilitado, select dinâmico/teclado e Esc. A imagem `HuntingAitan/build/teste-seletores/lista-farms.png` mostra o dialog dentro da própria captura da página.

Para o Domination, o usuário confirmou preservar **3 Butos** da tela, em vez de voltar ao Verit misto salvo. O perfil recebeu `buto_trio`, centro 2711,1292 e raio 30; skills, itens e poções foram conferidos por igualdade com o perfil anterior. `renew_giovanni` foi desativado porque a validação atual não aceita renovação nesse modo específico. Backup: `%APPDATA%/HuntingAitan-Domination/profile.antes_lista_interna_1796774104112011700.json`. A reabertura foi solicitada com `open_domination.ps1`, sem Resume, e depende da confirmação UAC. Não fecha o Aika nem inicia a caça automaticamente.

## Listas nativas do Bot e seleção de farm — alternativa pelo Desktop

O seletor HTML nativo do Electron abre o menu de opções em outra superfície do Windows. A captura WGC do HWND principal do Hunting não garante a inclusão desse popup. O visualizador agora oferece **Ver listas/menus**: toque primeiro no seletor do painel, e esse botão abre o Desktop, cujo vídeo mostra também os menus. O controle continua sendo o touchpad do Desktop: arrastar move a seta, e toque ou **Clique esquerdo** escolhe a opção. **Voltar ao Bot · personagem** retorna ao mesmo painel real, sem iniciar, parar, salvar ou criar outra sessão. O botão de retorno só aparece nesse contexto.

O rodapé do visualizador também oferece **Opção ↑**, **Opção ↓** e **Enter** para o seletor focado. Mensagens entre iframe e página principal são aceitas somente da mesma origem e do iframe atual. A navegação direta em `/hunt/<personagem>` tem o caminho `/?desktopMenus=<personagem>` para abrir o Desktop com o retorno nominal. Não troca opções do perfil automaticamente e não substitui a interface do PC por uma configuração web independente.

Os dois HTML são lidos a cada requisição e entregues sem cache, portanto fechar/reabrir o Bot ou atualizar a página carrega o recurso sem reiniciar Remote ou Huntings. `node aika_web_control/tests/test_hunting_menus.js` confere origem/iframe, ida ao Desktop e volta à mesma conta sem comandos ao motor. `test_touchpad.js` mantém os nove cenários de mouse. Os 116 testes Python passaram, incluindo setas/Enter/Esc no painel confirmado. A seleção física de uma opção de farm não foi executada nesta alteração, para preservar o circuito escolhido pelo usuário.

## Clique esquerdo no Desktop — 08/12/2026

Corrigido o intervalo morto de 450–499 ms entre o reconhecimento de toque e o início de arrastar. Um toque sem movimento nem arrastar agora é aceito até a classificação efetiva do gesto, sem esse segundo prazo contraditório. No Desktop, o clique esquerdo usa `mouse_hold` para pressionar e solta após 80 ms, em vez de emitir down/up instantâneos; reutiliza a sessão e o watchdog já existentes. Cliques sucessivos soltam o pulso anterior antes do próximo, e mudança de página, blur, cancelamento ou perda de captura liberam o botão. Dois dedos continuam sendo clique direito e segurar por 500 ms continua sendo arrastar.

A barra do Desktop ganhou **Clique esquerdo** e **Clique direito**, ambos no cursor atual. Não move o cursor para a posição do botão na tela do celular. A página é servida com `Cache-Control: no-store`: atualizar/reabrir a página carrega a correção sem reiniciar o servidor elevado, jogos ou Huntings.

Validação sem enviar cliques ao Windows: `node aika_web_control/tests/test_touchpad.js` verifica nove cenários, incluindo toque de 475/499 ms, dois dedos, movimento sem clique, arrastar, perda de captura e pulsos repetidos/cancelados. Os 115 testes Python cobrem também repetição de `mouse_hold`, liberação da sessão e watchdog. O clique no telefone físico ainda precisa ser conferido pelo usuário.

## Atualização automática das janelas e Desktop — 08/12/2026

Em Config, **Atualizar janelas automaticamente** vem ativado. Uma tarefa independente verifica as janelas a cada três segundos; a leitura dos nomes nativos é refeita quando o conjunto HWND/PID muda ou após quinze segundos. A identificação usa o modo somente leitura `hunt_bridge.py clients`, sem foco, imagens, atalhos ou escrita no jogo. Só associa um nome a uma janela quando existe exatamente um cliente válido. Sem acesso à leitura nativa, usa os perfis de cada personagem, exigindo que HWND/PID continuem válidos. Um nome duplicado não autoriza escolher a primeira janela encontrada. A tarefa não troca o vínculo de um Hunting iniciado pelo próprio Remote enquanto ele estiver rodando.

**Atualizar agora** força uma nova identificação. Para uma escolha manual, desative a opção automática e atribua o HWND em Config. A opção e os vínculos manuais são salvos em `aika_web_control/hunt_data/remote_windows.json`; janelas fechadas ou com PID diferente não são reutilizadas. A interface consulta o estado periodicamente e reconecta o vídeo quando o vínculo muda. A captura voltou a responder nas quatro contas após substituir os HWNDs antigos da configuração inicial.

O botão **Desktop · Controlar o PC** abre vídeo contínuo do monitor principal, incluindo as outras aplicações. Arrastar na área livre move o cursor; toque simples clica com o botão esquerdo, dois dedos com o direito, e segurar por meio segundo permite arrastar com o botão esquerdo pressionado. A barra inferior oferece rolagem, Iniciar, trocar janela, Esc, Enter, Tab, apagar, copiar/colar e envio de texto Unicode. Os controles de combate e Hunting ficam ocultos nesse modo. O vídeo do Desktop usa mss e simplejpeg em executor separado; os comandos usam SendInput, enquanto os comandos dos personagens mantêm o caminho existente. Não captura nem controla a tela segura do Windows/UAC.

Trocar modo/personagem envia `release_inputs`, soltando as teclas e o arrastar da conexão anterior. O watchdog e a desconexão também soltam o botão do Desktop. Entradas são executadas em threads; assistir ao vídeo não envia cliques ou teclas. As novas ações são `set_auto_windows` (`enabled` booleano), `refresh_windows`, `release_inputs`, `desktop_text` (`text`, até 2000 caracteres) e `desktop_scroll` (`delta`, entre -1200 e 1200). O modo Desktop usa `personagem: "desktop"` para `key`, `mouse_move`, `click_cursor`, `mouse_hold`, `screenshot` e `/stream/desktop`. Atalhos de teclado aceitam no máximo três teclas, com modificadores Ctrl/Alt/Shift/Win.

Os testes de `aika_web_control/tests/test_remote_control.py` simulam toda entrada: reconexão por nome, nomes duplicados, PID reciclado, modo manual persistido, alternativas por perfil, proteção de Hunting ativo, liberação de botões/modificadores, Unicode e isolamento entre Desktop e jogo. A validação de captura real lê apenas os JPEGs e não envia comandos ao Windows.

Validação desta atualização: 96 testes passaram na suíte Python do app. O servidor foi reiniciado como administrador e identificou as quatro contas pelo nome. Foram lidos e decodificados dois quadros JPEG consecutivos de cada stream (quatro personagens e Desktop), todos com HTTP 200; a página também respondeu pelo IP do Tailscale. No navegador, foram conferidos o checkbox ativo, o vídeo do Desktop em 1280×720 e a volta aos controles do personagem com vídeo em 1280×960. Não foram enviados cliques/teclas ao sistema para testar os controles; as entradas e a soltura foram verificadas com simulações. O indicador de vídeo também consulta as dimensões recebidas, pois navegadores podem entregar quadros MJPEG sem disparar `load` até encerrar a conexão.

## Captura atual (Windows Graphics Capture)

O servidor usa `window_capture.py` e a biblioteca `windows-capture>=2.0.1`, com alvo explícito `window_hwnd`. O stream e as capturas avulsas não dependem mais de mss, PrintWindow, DirectX Desktop Duplication ou da janela ativa. Essas implementações antigas permanecem somente como utilitários em `win32_input.py`; as descrições históricas abaixo sobre elas não se aplicam ao vídeo atual.

A captura foi validada nos três HWNDs do Aika com outro programa em primeiro plano, preservando o foco. O quadro WGC inclui moldura e título: o servidor recorta a área cliente usando os limites DWM e `ClientToScreen`, mantendo a escala dos cliques. O cursor é capturado pelo WGC no próprio quadro. Selecionar personagem inicia o vídeo sem solicitar foco; Trazer janela permanece uma ação explícita. O controle do cursor físico continua exigindo que o jogo seja a janela ativa.

Cada HWND possui sessão independente com último quadro disponível, eventos e cópia da memória emprestada no callback. A codificação usa simplejpeg; o stream compartilha quadros recentes entre clientes do mesmo perfil. Sessões ociosas são encerradas após aproximadamente 30 segundos e todas são finalizadas ao desligar o servidor. Quadros idênticos podem ser reutilizados quando o Windows não anuncia alterações. Minimizar pode pausar a renderização no próprio jogo: não é garantida imagem atualizada enquanto minimizado. Uma sessão sem primeiro quadro retorna erro específico, sem exigir janela descoberta e sem mostrar outro programa.

Instalação atual: `python -m pip install -r requirements.txt` na pasta `aika_web_control`. Reinicie com `start_admin.bat` para manter o nível de privilégio dos clientes Aika. O Windows pode exibir o indicador/borda padrão de captura.


Aplicativo independente em `aika_web_control/`, para Windows e Python 3.10 ou superior. Não altera o jogo Folclore BR.

## Executar

Na pasta `aika_web_control`, execute `python -m pip install -r requirements.txt` e abra `start.bat` (ou execute `python server.py`). O terminal imprime o endereço `http://IP-DO-PC:7890`. Acesse esse endereço no celular conectado à mesma rede. Se necessário, permita Python na rede privada no Firewall do Windows. Não publique a porta na internet: o aplicativo não exige autenticação.

Em Config, mantenha a identificação automática ou desative-a para detectar os títulos contendo `AikaClient` e atribuir uma janela manualmente. Os valores de HWND mudam quando as janelas são reabertas; vínculos são conferidos junto com o PID. A opção automática e as atribuições manuais são salvas no PC. O offset varia de 5% a 45% (inicial: 25%).

## Funcionamento

### HUD mobile e vídeo ao vivo

Selecionar um personagem abre o HUD de jogo: analógico virtual à esquerda, ataque e quatro habilidades à direita, dois atalhos e menu Ajustes. Arrastar o analógico mantém W/A/S/D pressionadas por mensagens Win32; diagonais combinam duas teclas. O cliente renova o estado a cada 160 ms e envia a soltura ao tirar o dedo, trocar personagem, sair, perder foco ou ocultar a página. O servidor solta as teclas ao desconectar ou após 800 ms sem renovação. O estado é separado por conexão; evite controlar o mesmo personagem simultaneamente por vários celulares. Multitoque permite acionar habilidades com o outro dedo. O HUD funciona em retrato, mas prioriza paisagem; Tela cheia depende do suporte do navegador.

Em Ajustes, associe os botões às teclas reais do Aika. Padrões: ataque `SPACE`, habilidades `F1`–`F4` e atalhos `Q`/`E`; também há `F5`–`F12`. As associações são salvas por personagem no navegador. Não há leitura de cooldown, mana ou habilidades do cliente.

O fundo usa `/stream/{personagem}`, fluxo contínuo MJPEG em resolução nativa até 1920 pixels de largura, JPEG 92 sem subamostragem de cor, com intervalo mínimo de 100 ms entre capturas, sem cliques em Capturar. A imagem é esticada para preencher toda a área do HUD (pode alterar a proporção). O stream em alta qualidade consome mais rede que as capturas de 480 pixels. A taxa real depende do custo da captura e da rede, não é uma garantia de 10 FPS. O vídeo usa conexão HTTP separada do WebSocket de comandos; filas de captura e entrada são independentes por personagem. Ao selecionar uma janela, o HUD solicita trazê-la à frente para a captura visível do `mss`. Isso não oferece captura de janelas ocultas. Sair ou colocar o navegador em segundo plano interrompe o fluxo no celular.

Se os clientes Aika estiverem elevados, inicie o servidor com `start_admin.bat` e confirme o aviso de administrador. Encerre a instância anterior antes para liberar a porta 7890. Isso iguala os privilégios; não garante que o cliente processe as mensagens de entrada.

`win32_input.py` usa `ctypes.windll.user32` com tipos Win32 explícitos para handles em Python 64 bits. Teclas usam scan code de `MapVirtualKeyW`; cliques usam coordenadas da área cliente. `server.py` serve a interface inline e o WebSocket `/ws` na porta 7890, com operações nativas em `asyncio.to_thread` e execução serializada. A interface reconecta automaticamente.

Mensagens JSON: `{action, personagem, ...params, id?}`. Respostas: `{ok, action, personagem?, id, ...resultado}` ou `{ok:false, error, ...}`.

- `key`: `key`, como `F1`, `I`, `ESC`, `ENTER`, `SPACE`.
- `move_keys`: `keys`, lista de zero a duas teclas WASD não opostas; estado mantido por conexão com soltura automática.
- `click_rel`: `x` e `y` entre 0 e 1; `button`: `left` ou `right`.
- `click_cursor`: `button`; converte a posição atual do cursor do PC para a área cliente e recusa posições externas.
- `move_dir`: `direction`: `n/ne/e/se/s/sw/w/nw/center`; `offset`: fração entre 0.05 e 0.45.
- `front`: restaura e solicita foco para a janela.
- `screenshot`: retorna `image`, JPEG base64 com largura de 480 pixels.
- `detect_windows`: retorna `windows`, lista de `{hwnd,title}`.
- `assign_window`: `hwnd` inteiro válido para o `personagem`.
- `get_status`: retorna `personagens`, com nome, HWND e validade de cada janela.

PostMessage não exige foco, mas o cliente do jogo precisa aceitar essas mensagens. Aplicativos que consultam DirectInput/Raw Input podem ignorá-las. O programa não contorna essa limitação. O Windows pode bloquear mensagens entre processos com níveis de privilégio diferentes.

A captura usa `mss` e Pillow, com erros tratados: fotografa a região visível da área cliente no monitor, incluindo qualquer janela sobreposta. Ao capturar uma janela minimizada, restaura e solicita foco, aguardando a área cliente ficar disponível. Não captura conteúdo oculto. Na aba Tela, toque envia clique esquerdo; pressionar por pelo menos 550 ms e soltar envia clique direito. O modo automático captura a cada dois segundos somente enquanto a aba Tela está visível.

## Verificação

Compile os módulos com `python -m py_compile win32_input.py server.py`. Testes de protocolo podem substituir `win32_input` por um módulo simulado para não enviar comandos às janelas reais. A confirmação de resposta a mensagens depende de teste manual com um cliente Aika aberto.

## Captura da janela correta

A captura tenta primeiro `PrintWindow` na área cliente do HWND selecionado, com recursos GDI liberados após cada quadro. Se o jogo recusar ou retornar uma imagem preta, o fallback `mss` só é permitido enquanto esse HWND for a janela ativa, conferido antes e depois da captura. Quando outra aplicação está ativa, o stream retorna erro em vez de transmitir sua região como se fosse o jogo. `bring_to_front` verifica o HWND ativo e conecta temporariamente a fila de entrada do processo à janela ativa para solicitar a ativação, desconectando em seguida. A captura de jogos DirectX em segundo plano ainda depende do suporte do cliente.

## Touchpad e otimização de vídeo

Na área livre do HUD, arrastar um dedo envia deltas relativos via `mouse_move` (`dx`, `dy`, entre -1 e 1). O PC move o cursor real dentro da área cliente e envia WM_MOUSEMOVE; exige que o personagem seja a janela ativa. Um toque curto sem arraste envia clique esquerdo na posição atual; um toque simultâneo com dois dedos envia clique direito. Botões, analógico e ajustes não participam desse gesto. Movimentos são agregados a cada 33 ms, com uma requisição de cursor pendente por vez. Cancelar, ocultar a página, sair ou trocar personagem limpa o gesto.

O HUD exibe um marcador na posição confirmada pelo servidor. O stream transmite JPEG binário diretamente (sem ida e volta em base64); a captura da janela ativa usa contexto mss persistente por thread. PrintWindow fica reservado à janela em segundo plano. O intervalo do produtor mira até 30 FPS, sujeito ao custo da captura, codificação, envio e rede. Ajustes oferece Equilibrado (1280/85, padrão), Mais fluido (960/78) e Mais nítido (1920/92). Esses perfis substituem o padrão anterior fixo em 1920/92; capturas avulsas continuam em 480 pixels.

## Cursor sincronizado e alvo de 60 FPS

O marcador separado no HTML foi removido. O capturador desenha a seta no próprio quadro usando GetCursorPos + ScreenToClient, antes do redimensionamento, com hotspot no vértice (0,0). A imagem esticada aplica a mesma transformação ao jogo e ao cursor. `mouse_move` relê a posição após mover, pois o jogo pode confinar ou recentralizar o mouse. O envio de deltas é agregado a cada 16 ms.

A captura do monitor primário usa DXcam Desktop Duplication em BGRA e simplejpeg/libjpeg-turbo sem converter o quadro inteiro para Pillow em resolução nativa. Resize usa caminho RGB quando necessário. Um executor exclusivo mantém a câmera no mesmo thread; abas simultâneas com o mesmo perfil reutilizam capturas em andamento ou muito recentes. O produtor mira 60 FPS, contando captura e envio no intervalo. Se DirectX falhar ou a janela estiver em outro monitor, permanece o fallback seguro. `dxcam` e `simplejpeg` foram adicionados às dependências.

Benchmark local nesta máquina: aproximadamente 81 ms/quadro no caminho anterior e 14 ms/quadro no novo caminho nativo 1280/85, sem transporte de rede. Isso mede capacidade de captura/codificação, não FPS recebido pelo celular. A banda necessária para MJPEG em alta qualidade ainda pode impedir 60 FPS, especialmente em conexão móvel.

## Ativação ao usar o touchpad

A visualização WGC continua sem exigir foco. Ao iniciar um gesto de mouse ou clicar com o cursor, o servidor ativa automaticamente o HWND selecionado, caso necessário, antes de operar o cursor físico. Isso substitui a exigência de ativação manual e corrige a regressão após remover a ativação da seleção de personagens. A captura não força foco a cada quadro.

## HuntingAitan vinculado diretamente ao painel do PC — 08/12/2026

O botão **Bot** agora abre vídeo e controle do painel real do HuntingAitan já aberto no PC. A interface anterior criava processos, eventos e cópias de perfil separados em `hunt_data/<personagem>`; ela foi substituída. Abrir o Bot não inicia outra caça, não importa padrões nem copia configurações. Começar, Pausar, Parar e Salvar são os próprios botões do aplicativo desktop, portanto o celular acompanha o mesmo estado, perfil, circuito e motor.

`desktop_hunting.py` encontra exatamente uma janela com o nome do personagem e confere o executável do Hunting instalado, o HWND e o PID. Janelas homônimas de outros programas, painéis duplicados, outra conta e HWND/PID substituídos são recusados. A fonte local continua em `C:/Users/ofici/Downloads/uopilot_241_b004/HuntingAitan`, configurável por `HUNTING_AITAN_ROOT`. São aceitos o Electron desse projeto e o executável `dist/win-unpacked/HuntingAitan.exe` da mesma fonte. Um painel ausente gera orientação para abri-lo no PC; não cria uma sessão substituta.

`/hunt/{personagem}` serve o visualizador `static/hunt-desktop.html`; `/api/hunt/{personagem}/desktop` identifica o painel e `/hunt-stream/{personagem}` transmite sua área cliente por WGC. O stream é reconectado se o painel for reaberto. Toques são convertidos levando em conta o espaço vazio ao redor da imagem; tocar nas margens não clica no PC. Segurar e arrastar permite sliders e outros controles; há rolagem, clique direito na última posição apontada, Enter/Tab/Esc/apagar, selecionar tudo e envio de texto Unicode ao campo selecionado. Ao tocar, o painel é ativado no PC. O texto e as teclas continuam limitados ao painel confirmado. Diálogos nativos separados, como seletores de arquivo, podem ser acessados pelo modo Desktop do Remote.

As ações `hunt_pointer` (down/move/up/keep), `hunt_key`, `hunt_text`, `hunt_scroll` e `hunt_right_click` usam a conexão WebSocket existente, com HWND/PID esperados do painel. Captura e entrada continuam em threads distintas. O mouse é solto quando há perda de foco, cancelamento, desconexão ou ausência de heartbeat por 800ms. Soltar funciona mesmo se a janela antiga já fechou. O vínculo do controle ao Aika (jogo) não é substituído pelo HWND do Hunting. A exclusão da ponte e o comportamento dos motores originais permanecem no aplicativo desktop.

A antiga rota POST `/api/hunt/{personagem}/{method}` retorna 409 com orientação para recarregar a página. Assim, uma aba antiga não consegue iniciar uma segunda caça, salvar outro perfil ou controlar uma sessão web divergente. Os arquivos web anteriores são preservados, mas não são usados pelo novo visualizador. Fechar o Bot ou reiniciar somente o servidor Remote não para os motores do Hunting desktop. Não é necessário reabrir os Huntings para carregar esta integração.

Verificação: `aika_web_control/.venv/Scripts/python.exe -m unittest discover -s aika_web_control/tests -p 'test_*.py' -q`. 110 testes passaram, incluindo 14 casos do vínculo direto: painel correto/duplicado/ausente, PID reciclado, troca de personagem, foco perdido durante arrastar, liberação após fechar, bloqueio da API antiga e abertura sem iniciar subprocesso ou gravar perfil. As entradas são simuladas nos testes para não iniciar/parar as caças reais.

Após carregar somente o servidor Remote como administrador, os quatro painéis existentes foram identificados e seus streams retornaram JPEGs de 390×600: ErzaSama/PID2900, SweThc/PID12364, Domination/PID27368 e alfeim/PID27692. A chamada antiga de iniciar caça retornou 409, sem criar motor. No navegador foram conferidos o painel direto do SweThc, o vídeo do painel da Erza dentro do iframe aberto pelo botão principal e o retorno à página do Remote. Os Huntings do PC não foram reabertos ou iniciados/parados para essa validação.

## Inventário e arrastar itens

O HUD possui botão Inventário · I. Na área livre, segurar um dedo por 500 ms sem mover envia `mouse_hold` com `pressed:true` na posição atual do cursor. Arrastar passa a mover com MK_LBUTTON; soltar libera WM_LBUTTONUP. Posicione o cursor sobre o item antes de segurar. Movimento antes do prazo continua apenas movendo o cursor. Dois dedos antes do prazo preservam clique direito; durante arraste, o segundo dedo cancela a pressão.

O cliente renova o botão a cada 200 ms, sem duplicar pressionamentos. Perder foco, ocultar página, abrir ajustes/Bot ou trocar personagem cancela. O servidor solta ao desconectar (antes dos awaits de limpeza) ou após 800 ms sem renovação. O último deslocamento é enviado antes da soltura.

## Restauração dos perfis específicos das templárias

A importação inicial agora prioriza `%APPDATA%/HuntingAitan-<nome do personagem>/profile.json`, antes do perfil genérico. O HWND/PID são renovados depois de identificar o perfil pelo nome; reiniciar o jogo não faz descartar a configuração nominal. Arquivo nominal inválido gera erro, sem trocar silenciosamente pelos padrões.

Foram restaurados os perfis web ErzaSama e SweThc a partir das respectivas pastas nominais, validados pela ponte original. Os perfis anteriores foram preservados como `profile.before-restore-<data_hora>.json` na pasta de cada personagem. Arquivos desktop não foram alterados. A Erza voltou inclusive à rota Penza do perfil original; SweThc manteve a rota Verit leste e recuperou a reação Remediar em F4 a 60% de HP. Configurações antigas foram restauradas, sem modificar o motor de combate e sem iniciar sessões.

## Domination e Alfeim

Domination mantém o identificador legado `terceira`, agora com o nome correto no seletor e importação nominal de `HuntingAitan-Domination`. Seu perfil web foi restaurado desse arquivo original, com backup do anterior. Alfeim possui identificador próprio `alfeim`, perfil restaurado de `HuntingAitan-alfeim` e pasta de dados independente. Como seu cliente estava fechado na restauração, o cadastro inicial usa HWND 0: abra o Aika e atribua sua janela em Config antes de iniciar. Os dados antigos de configuração são preservados e HWND/PID são atualizados ao vincular. Nenhuma caça foi iniciada na restauração.

## Retirada por bênção não identificada

O detector Penza do motor-fonte foi corrigido para não classificar como expirada uma bênção que nunca foi identificada. Exige presença anterior e três ausências consecutivas; leitura indisponível reinicia a confirmação. Os IDs ativos observados na sessão da Erza não incluíam os três esperados pelo detector, portanto o mapeamento do buff visível ainda precisa ser validado. A proteção de expiração só é armada depois do reconhecimento. Os 11 testes direcionados de retirada/renovação passaram. A próxima sessão usa o código atualizado, sem precisar reiniciar o servidor web.

## Abrir painéis desktop atualizados

`aika_web_control/open_hunting_clients.ps1` solicita elevação e abre duas instâncias visíveis do Electron sobre o código-fonte atual do HuntingAitan, com os perfis nominais SweThc e Domination. Define AIKA_PYTHON para o ambiente virtual do motor e registra os PIDs em hunt_data/opened_desktop.json. Não inicia a caça. A confirmação UAC é manual. O Remote atual acompanha diretamente esse mesmo painel desktop, sem iniciar outro motor.

## Correção final da bênção Penza

O motor agora monitora Bless/Mass Bless (4945–4960), confirmado pela tabela lida do cliente, e não Giovanni (8500/8501/9607). Confirma ausência inicial após tolerância de cinco segundos e bloqueia buffs/combate até classificar a presença. Perda posterior exige ausência contínua. Replay real: Erza buffada não retorna; SweThc sem efeito retorna após 5,25 s. Foram aprovados 32 testes direcionados; três erros de mocks do Jardim permanecem fora deste escopo. Somente o painel SweThc foi reiniciado, PID registrado em hunt_data/restarted_swethc.json. O perfil desktop da SweThc está sem return_key, então o comportamento atual termina na base segura e não inclui automaticamente a cidade.

### Tecla do pergaminho da cidade
No HuntingAitan atualizado, abra Comportamento > Retorno e renovação na Liola > Tecla do pergaminho para a cidade. O campo salva return_key. Em 01/12/2026, foi definido F5 somente no perfil desktop SweThc, com backup; isso não inicia a caça nem habilita sozinho a renovação. Painéis já abertos precisam ser reabertos para carregar a interface atualizada.

### Retomada após renovar bênção em Termes
A renovação integra Penza, Verit e Verit leste, conforme escopo pedido. Usa o mesmo ponto seguro e mantém o circuito selecionado. O motor grava o setor de saída por PID/HWND para recuperar após reabrir o painel; valida o setor com a região correspondente antes de usar o pergaminho e retomar. Outras caças permanecem fora desta etapa. Perfil e cliente continuam separados. Testes cobrem os três modos, isolamento do contexto e inventário aberto sem Esc; percurso real de Verit ainda precisa ser validado.

### Renovação dos Croshus da Floresta Cinzenta
Os circuitos dos cinco e dos seis Croshus permitem renovar bênção na Liola e retomar o setor anterior. Em Comportamento, defina Base segura dos Croshus X/Y para o circuito selecionado e ative a renovação. Cada perfil/circuito guarda seu próprio ponto. Sem coordenada a configuração não ativa a rotina. O pergaminho de retorno deve levar ao circuito ou à base configurada; não se presume o destino de Termes. Código validado por 61 testes; ainda falta cadastrar/validar a base real indicada pelo usuário.

Base informada para ambos os circuitos dos Croshus: Mirza (3004,1154). Configuração salva com backup nos três perfis; renovação habilitada no Domination, já selecionado em cinzenta_croshu_trio. Erza/SweThc continuam em Penza. 58 testes relacionados aprovados; caminho real até Mirza e viagem completa ainda não validados.

Base atual por circuito: cinco Croshus roxos = (2641,1394); seis Croshus roxos do sul = Mirza (3004,1154). Alteração indicada pelo usuário e salva com backup nos perfis, mantendo as bases independentes.

Inventário na renovação (2026-12-01): espera até 3 segundos após uma única tecla de abertura; seleciona a bolsa 2 explicitamente antes dos pergaminhos. 35 testes de ciclo aprovados. A captura atual reconheceu o título; não foi comprovado que a bolsa 1 causou a falha anterior.

Retirada Croshus (2026-12-01): percurso completo pelo terreno estático até a base configurada, pontos intermediários com curvas preservadas e confirmação local antes do movimento por HWND. Corrige dependência de aproximação local que repetiu sem_caminho na montanha. 50 testes e seis origens offline aprovados; falta confirmação física no jogo.

2026-12-02: corrigido loop de cura recusada no Hunting. Recusa de F4 não pula mais ataque/movimento indefinidamente; nova tentativa após 0,75 s e evento heal_rejected, com recuperação após falhas consecutivas. 72 testes passaram; não foi iniciada caça para validar no jogo.

2026-12-02: convite Elter monitorado também durante navegação da renovação, com duas capturas para confirmar fechamento. Na caça, Cancelar entregue com SendMessageTimeout à thread da janela. 74 testes passaram. Pedido de identificação binária em investigação: recursos e referências estáticas salvos no Hunting, aguardando comparação do estado do convite aberto/fechado; ainda não foi substituído o detector visual.

2026-12-02: renovação recupera HP pela cura configurada antes de continuar (meta 80%, prazo 30s). Respeita controles, interrupções e confirmação real do HP; falha mantém compra/pergaminho bloqueados. 65 testes aprovados, sem validação em caça real.

2026-12-02: por solicitação do usuário, na base segura (raio 8) o ciclo dispensa cura/80% HP, mata o mob próximo e reconfirma área livre para ir à cidade. Fora da base conserva recuperação. 62 testes aprovados; carregar no próximo início do motor.

2026-12-02: comparação de tooltip da cidade aceita retorno à cidade e retorno a la ciudad; falhas salvam captura e textos para diagnóstico. Mantidas validações de ID/serial. 43 testes do ciclo aprovados; causa da tentativa anterior não comprovada sem captura.

2026-12-02: pergaminhos da renovação usam slots fixos da bolsa 2, sem hover/OCR/validação de tooltip: cidade slot 1, retorno slot 2. 46 testes aprovados. Atualização carrega no próximo início do motor.

2026-12-02: CTE ganha identificação binária por tipo interno 0x6171 e cancelamento pela rotina nativa na thread do HWND (opcode10). Guardas antes de comandos evitam enviar itens ao campo do convite; confirmou-se em testes que outros modais não são cancelados. 89 testes aprovados. Validação real pendente: UAC cancelado e leitura negada sem administrador; Huntings em execução não reiniciados.

2026-12-02: reconhecimento do inventário na renovação substituído por leitura nativa de ID/visibilidade/geometria do painel integrado. Sem template de título; atalho confirmado na thread e slots fixos da bolsa 2. 75 testes aprovados. Ainda pendente validação em cliente real; carregar no próximo início do motor.

2026-12-02: Hunting permite Jardim Difícil ou Elite em Comportamento > Percurso > Dificuldade do Jardim. Mesmo percurso e objetivos; seleção e confirmação da dificuldade aplicadas à entrada e a todas as repetições. Padrão Difícil preservado nos perfis antigos. 59 testes do Jardim aprovados; execução Elite real pendente.

2026-12-02: corrigido RVA de Cancelar CTE para cliente multi e286c435: 0x1b09a0. Endereço vinculado ao hash e assinatura ampliada para incluir três IDs Cancelar. 68 testes e conferência no PE multi passaram; validação de fechamento real pendente.

2026-12-02: corrigido inventário usado no serviço NPC do Jardim para equipamento vestido com segundo campo diferente do ID. Confirmado ao vivo no SweThc slot4 (6678/18550). Parser de equipados segue o ID lido pelo reparo nativo; preserva atributos e validação de faixa. Bolsas/venda mantêm verificação estrita. 86 testes passaram. Serviço NPC continua habilitado.

Luis Mandez: serviço em segundo plano passa a usar interação por identidade binária na thread da janela, como Liola, e cliques síncronos confirmados. Menus/custos ainda são visuais. 59 testes passaram; ciclo completo de reparo/venda não validado nesta alteração.


Diagnóstico Luis: clique real em Reparar Todo abriu a pergunta, mas o detector retornava ausente. Corrigidos reconhecimento do botão Confirmar, leitura focada do custo, cancelamento de reparo pendente ao retomar e Enter síncrono da venda. Nenhum gasto/venda executado pelo diagnóstico.


Luis: corrigida a checagem inicial que desativava OCR e podia reenviar interação ao menu já aberto. 36 testes passaram, incluindo menu reconhecido só por texto sem reinteração.


Desempenho Luis: menu atual reconhecido por dois rótulos binarizados, sem OCR (~60 ms em captura local). Removido OCR de confirmação quando o título não existe; modelo atual do botão Confirmar adicionado. 39 testes passaram; tempo do fluxo completo ainda não medido.


Luis alinhado à Liola: serviço usa CapturaIsolada no segundo plano. Prova real chegou à confirmação com transação bloqueada; 37 testes passaram. Fluxo completo em verificação.


Venda: somente slots classificados binariamente como equipamentos candidatos recebem análise visual; demais drops e bolsas sem candidatos são ignorados. Abertura do Luis reconsulta menu entre até três interações; cliques de transação não são repetidos por essa lógica.


Jardim: renovação opcional da bênção em thread após terminar o circuito e confirmar saída. Cidade → Liola 50.000 → retorno ao save da entrada do Jardim → serviço de equipamentos/reentrada. Não sai da DG por expiração no meio. Destino de retorno validado até 60 unidades de (1837,1092), fora da DG. 63 testes passaram; fluxo real completo de renovação ainda não validado.


Corrigido bloqueio do Domination antes do Jardim Elite: registro descartado do Luis (ID 0xFFFFFFFF) não conta como segundo NPC válido. 24 testes passaram.


Corrigida saída do SweThc após entrar no Jardim: timeout de confirmação visual com personagem já dentro não aciona mais sair_grupo; o motor revalida a dificuldade antes da caça. 23 testes passaram; processo ativo precisa reiniciar para carregar.


Reinício do SweThc solicita encerramento pelo painel (WM_CLOSE) quando há motor ativo e aguarda a saída do motor por até 12 segundos antes de reabrir. Isso permite executar a limpeza normal da ponte. Não inicia a caça automaticamente.


Corrigido loop do Jardim Difícil fora do alcance do altar: volta à aproximação quando necessário e tolera até 7 unidades para a interação. 24 testes passaram; entrada real após a correção ainda não validada.


04/12: corrigidas falhas associadas às mortes. Observador em modo binário não paralisa combate por falha de imagem sem aviso identificado; mantém bloqueio de modal real até duas capturas livres. Rejeição confirmada da recuperação de alvo retorna False sem encerrar motor; timeouts reais continuam propagados. 58 testes passaram. Perfis e regras de caça preservados.


04/12: fluxo do Jardim confirma seleção em duas capturas, aguarda carregamento antes da renovação e mantém equipamentos ilegíveis sem interromper o circuito quando Cancelar foi confirmado e item/saldo permanecem iguais. 97 testes passaram. Reabertura solicitada somente para Domination.


04/12: perfil Domination sincronizado com barra atual e validado por IDs. Poção HP corrigida 8→F7; F4 agora El Aester, cura direta desativada por ausência de Remediar na barra. Sangue Sagrado3 e Aegis7 em regras próprias; escudo no apóstrofo. Níveis/recargas/mana atualizados. Reabertura do Domination usa parada cooperativa do painel antes de fechar processo.


Abertura Alfeim: open_alfeim.ps1 usa o runtime atual e o perfil independente HuntingAitan-alfeim. Antes de abrir, vincular_alfeim.py confere o nome binário do personagem e atualiza apenas PID/HWND se houver correspondência única, com backup do perfil. A caça não inicia automaticamente.


Corrigido falso negativo de confirmação da aba Difícil no Domination: duas capturas positivas são aceitas mesmo quando a primeira chega após o prazo; ausência de realce continua bloqueando avanço. 23 testes passaram.


Alfeim: removida exigência redundante de atalho de cidade na renovação por inventário. Perfil validado, IDs15521/4521 nos slots esperados confirmados. Return_key vazio permitido; tecla explícita ainda precisa corresponder ao item. 54 testes passaram.


Domination/DG: corrigida recuperação global do percurso durante aproximação de mob e contador que zerava em leituras lentas. Aproximação sem avanço por8s busca outro alvo acessível, preservando ID/abate e colisões. 74 testes passaram. Reabertura apenas do Domination; skills e intervalos preservados.


Entrada do Jardim: modelos atuais eliminam OCR repetido na seleção e no Entrar; controles reconhecidos do grupo/menu são reaproveitados em memória com reconfirmação. Medição offline de duas ações ~0,175s, sem promessa sobre carregamento da DG. 32 testes passaram.

Entrada da Mina, 08/12/2026: o Domination permaneceu em `aguardar_portal` sem cliques nas tentativas da sessão `run_20261208_230219.jsonl`. Adicionada alternativa de idioma/escala em uma única thread de OCR sob demanda, com reconfirmação dos textos no quadro atual e sem captura concorrente no combate. O duplo clique da Mina agora é despachado por `SendMessageTimeoutW` para a thread da janela, com identidade PID/HWND conferida. 92 testes passaram, incluindo OCR real da legenda original nas escalas 0,65 e 1,28 que o detector antigo não reconhecia. Entrada completa ao vivo ainda não comprovada: o clique remoto em Começar não teve efeito no painel elevado; Começar no painel atual carrega a alteração sem reabertura ou nova UAC.

Reprodução seguinte da Mina: a captura real confirmou reconhecimento e reconfirmação da legenda, mas os cliques apenas selecionavam o portal, sem abrir diálogo. Adicionada operação específica de interação por entidade na thread do cliente, reutilizando a rotina de ação já existente, com conferência de nome/local/ID, cena, vida e proximidade. 106 testes passaram. A prova real, limitada à entrada do Domination e sem combate, foi preparada em `tools/provar_portal_mina.py --entrar`; necessita elevação porque a leitura do processo retornou acesso negado. Não foi considerada corrigida ao vivo apenas pelos testes simulados.

Prova da Mina concluída em 08/12/2026 às 23:36:47: o Domination entrou no Elite em segundo plano, com duas leituras no spawn 2850,3999 / 3344,3999 e `entrada_confirmada=true` em `HuntingAitan/build/prova_portal_mina.json`. Também foi necessário reconhecer o texto real `Entrar Mina 1` com `Cerrar` e bloquear reabertura do portal após o menu aparecer. 108 testes passaram. A entrada completa levou 78,9 segundos; os controles após o portal continuam usando reconhecimento visual e mensagens na thread da janela. A prova não iniciou combate nem alterou o perfil. Controles nativos do Jardim não foram generalizados para a Mina nesta revisão.

Regressão seguinte: a trava anterior impedia somente abertura nativa e deixava passar cliques visuais em `abrir_portal`. A sequência menu→portal foi reproduzida e corrigida com bloqueio no detector/cache/OCR e no controlador, sem regressão de etapas e com estado ligado a PID/HWND entre tentativas. A prova real parou depois no grupo, ainda sem confirmação final.

Confirmação atual da Mina: seleção de Elite, Entrar e grupo usam a operação própria 16, pela thread do jogo, com índice de DG 4, identidade/visibilidade dos painéis, assinatura e dificuldade conferidas. O Jardim conserva índice 5/operação 13. Envio único por fase e captura adiada preservam o padrão de CPU. **119 testes passaram**. O diagnóstico real atual registrou `entrada_confirmada=true`, posição 2850,3999 / 3344,3999 e duração de **32,69 segundos**, sem reabrir o portal após o menu; a confirmação final ainda usou indicador visual e posição. O teste não iniciou combate nem validou um ciclo completo de caça.



Serviço externo da Mina, 09/12/2026: após Malik e a saída confirmada, o ciclo pode reparar no Danill Salenko e vender individualmente na Annalynne Klein antes de retornar ao portal, inclusive na última DG. `mina_servico_npc` aparece no painel como reparo e venda de armas/equipamentos. A instrução final preserva materiais e acessórios, além dos itens da barra, poções, pergaminhos e equipamentos refinados. Identidades e posições foram confirmadas na memória do Domination; operação 17 usa a thread do cliente e os controles usam captura isolada, sem novo monitor de combate. A prova real de serviço exige o Hunting parado e não inicia outra DG; detalhes em HuntingAitan/docs/MINA_LENFER.md. Os testes automatizados não substituem a conferência transacional no jogo.

Prova final do serviço: oito vendas confirmadas após trocar Enter pelo botão Confirmar na thread da janela, sem outra DG, nenhum equipamento elegível restante e todos os demais itens preservados; saldo 19.312.210 → 19.538.395. Os equipamentos já estavam reparados, portanto não foi comprovado reparo pago nessa prova. O Hunting permanece parado; o próximo Começar carrega o serviço atualizado por padrão. Os seis preços ainda ausentes foram cadastrados no catálogo do app (48 itens) e o coletor 8 reiniciou sozinho para carregá-los, com Firebase sincronizando sem erro.


Latência do Hunting, 09/12/2026: o serviço, entrada e saída compartilham a prova binária de ausência de passe/CTE, sem novo monitor de combate. Modelos de menu são preparados uma vez, texto é reconfirmado por pixels e tooltip não repete OCR dos mesmos recortes na mesma imagem. A agenda de skill recusada cede mais cedo, mantendo recarga real, e as transições concluídas da Mina não esperam 500 ms. O Domination confirmou Elite em 8,797 s na prova após limpar o hostil da porta (prova anterior: 32,69 s), por grupo nativo e duas posições no spawn, sem OCR final. Essa medida não inclui o combate do bloqueador, nem comprova um novo tempo de venda por item. Regressões e detalhes de CPU/limites estão em HuntingAitan/docs/OTIMIZACAO_CPU.md. Skills e poções do perfil não foram alteradas.


Saída da DG, 09/12/2026: nos logs anteriores demorava 6,76–7,04 s. A pergunta final passa a ser reconfirmada por botão e título na captura seguinte, sem repetir OCR; cabeçalho/menu ainda são reconhecidos novamente, evitando reutilizar etapa antiga. OCR procura primeiro o grupo à esquerda ou a pergunta central conforme o último clique realmente enviado, conservando a busca completa. A contenção de 700 ms aplica-se à mesma ação, sem atrasar a etapa seguinte já pronta. Após confirmar, aguarda três leituras fora da DG sem reabrir grupo; avisos reconhecidos permitem reiniciar o menu. 64 testes passaram; o novo tempo real ainda não foi medido. Motores em execução carregam a alteração no próximo Começar.

ErzaSama: painel atualizado aberto às 01:32 com perfil HuntingAitan-ErzaSama, processo 28128 e janela 8850214, nome exato confirmado pelo resolvedor do Remote. A caça não foi iniciada automaticamente. O lançamento usou o script existente restart_hunting_erza.ps1; skills, poções e circuito do perfil foram preservados.


SweThc, 09/12/2026: o lançador agora identifica o personagem atual pelo nome lido do cliente antes de abrir o painel. Atualiza somente PID/HWND, com backup, sem mudar circuito, skills ou poções; ausência ou ambiguidade mantém o perfil e impede vincular outra conta. O painel atualizado foi aberto como administrador e confirmado pelo resolvedor do Remote com título SweThc (PID 26112). A caça não foi iniciada automaticamente. A regressão da integração da bênção da Mina passou em 104 testes de Mina, Jardim e Giovanni; isso não comprova uma compra real da bênção.


Reparo/venda, 09/12/2026: removida a detecção OCR da paisagem nas perguntas reconhecidas; a leitura direta das linhas continua conferindo o nome e o preço atuais. Menus atuais de Compra de Artículos/Reparar Todo exigem o par opção + Cerrar na imagem nova. O modelo OCR é compartilhado por processo, com lock e uma thread interna, mantendo captura isolada/sob demanda. A confirmação final de venda reúne avisos, pergunta, item/serial e saldo na captura imediatamente anterior ao clique pela thread, sem duas capturas redundantes. Remove a espera fixa de 300 ms após reparar, conservando a confirmação transacional. 90 testes passaram. Benchmark offline nas mesmas imagens: venda 4,721 → 0,308 s; reparo 4,698 → 0,301 s; menus ~0,052–0,054 s. Não é tempo total de transação no jogo. Motores ativos precisam de Parar → Começar para carregar a revisão; o teste real separado do SweThc requer o Hunting dele parado e elevação Windows. Detalhes em HuntingAitan/docs/OTIMIZACAO_CPU.md.

Prova real no SweThc concluída com sucesso e consumíveis preservados, sem iniciar DG. A mochila já estava sem equipamentos para vender e o reparo estava completo, então não houve transação nova para medir. Corrigido ainda OCR da paisagem durante abertura e fechamento sem menu na Mina; a alternativa completa exige evidência do painel. A revisão final passou em 91 testes. Os três outros motores ativos conservam a versão carregada até Parar → Começar; o SweThc estava parado e seu próximo Começar carrega o serviço atualizado.

Correção da abertura da loja no SweThc, 09/12/2026: a conversa aparecia, mas ainda deslizava e a comparação contra a primeira posição interrompia com `Menu do NPC mudou antes do clique`. O serviço agora aguarda estabilidade limitada em quadros novos e reconfirma a opção na captura imediatamente anterior ao clique, reutilizando a verificação de avisos. Movimento no quadro final apenas adia o clique. Os 78 testes direcionados passaram, incluindo menu animado e menu que nunca estabiliza. A prova real após a correção acionou Compra de Artículos, abriu a loja e encontrou dois equipamentos para vender; resultado final registrado em HuntingAitan/build/prova_servico_mina_swethc_rapido.json.

Prova final do menu estável: SweThc abriu a loja e vendeu Zapatos Balone por 9.316 gold em 1,891 s e F-Logia por 43.792 em 1,078 s, com débito/crédito e remoção conferidos e itens protegidos preservados. Ganho de 53.108 gold; o reparo já estava completo nessa prova (a sessão anterior confirmou reparo pago de 5.394). Às 07:57 de 09/12/2026, os painéis atualizados de Domination, ErzaSama e alfeim foram abertos como administrador e seus títulos/clientes confirmados pelo resolvedor do Remote, preservando perfis. A caça não foi iniciada automaticamente. O lançador `open_hunting_outros_tres.ps1` reutiliza os três lançadores existentes e registra os PIDs/elevação em `hunt_data/opened_outros_tres.json`.


Visualizador Windows adicional: `aika_multiview.py`/`dwm_preview.py` mostram as quatro contas pelo compositor DWM, sem streams HTTP e sem mudar a resolução. Atalho Aika - 4 contas na área de trabalho e `abrir_multiview.bat`. Quatro prévias reais, ampliação/mosaico e preservação de 1280×960 foram conferidos. Três testes passaram. Implementação, uso e limites em [aika-multiview.md](aika-multiview.md).

DG vazia, 09/12/2026: recuperação compartilhada da Mina/Jardim sai após 30 segundos contínuos sem deslocamento e sem hostil vivo próximo. Usa apenas posições/alvos/listas nativas já lidas, sem novo monitor de captura. Não conta conclusão; saída/reentrada usam o controlador existente. Pausas, avisos, casts, buffs/reação pendentes e dados ausentes/antigos reiniciam o relógio. 68 testes passaram, incluindo o motor com jogo simulado. SweThc encerrava às 08:06/08:16 porque mina_repeat estava falso; às 08:24 houve botao_parar. Na recarga atual a repetição já estava verdadeira e foi preservada. Os quatro painéis foram reabertos com retomada às 08:35. Skills, itens, poções, reações e rota do SweThc foram comparados e preservados. O mosaico foi reaberto e trazido para a frente.

Na verificação após a recarga, o Alfeim encerrou às 08:36:19 em servico_npc_nao_confirmado: opção loja não reconhecida. A captura salva mostra inventário à esquerda e parte do comércio cortada pela borda, sem o título que o reconhecedor exige. É uma falha separada do watchdog; nenhuma confirmação de venda foi dispensada para contorná-la. A hipótese de o corte ser a causa precisa de prova específica.

SweThc, 09/12/2026 09:23: corrigida leitura transitória da pergunta de reparo e retorno silencioso anterior ao clique quando a janela perdia disponibilidade. A falha posterior da venda foi reproduzida em captura: tooltip de item/comparação cobria preço e Cancelar. O serviço afasta o cursor interno do slot após abrir a pergunta, reconfirma Cancelar e permite uma imagem nova após OCR lento. Suite de NPCs: 82 testes; após afastar hover, 36 testes de operações passaram. Reaberto somente SweThc como administrador às 09:22:35, configurações comparadas ao backup e preservadas, repetição mantida. A sessão run_20261209_092239 confirmou durabilidade já reparada e vendeu três equipamentos restantes por 43.130 gold, em 1,296–1,500 s por venda, com saldo/remoção conferidos. Serviço terminou às 09:23:03 e seguiu ao portal; não houve novo reparo pago nessa recarga. Detalhes em HuntingAitan/docs/OTIMIZACAO_CPU.md.

Jardim, 09/12/2026: reparo/venda do Luis agora usa a identificação nativa e histórico compartilhados com a Mina, sem tooltip por equipamento e com confirmação por botão na thread, preservando proteção dos itens e saldo/remoção. 122 testes passaram. Lançador open_domination.ps1 aceita -ServicoJardim para habilitar somente jardim_servico_npc após parar o motor antigo, com backup e preservação das demais configurações; recusa alterar o perfil se o circuito não for jardim_aereo. Domination reaberto às 11:50:33 como administrador no Jardim Elite, somente esse campo alterado. Serviço abriu a loja, confirmou já reparado/zero equipamentos elegíveis e seguiu à entrada. Não houve venda ou reparo pago nessa validação. Detalhes em HuntingAitan/docs/JARDIM_AEREO.md.

Mosaico, 09/12/2026: ativação de jogos usa worker com confirmação limitada de foco, lança o visualizador elevado e registra eventos/erros. Ativações reais de Domination, SweThc e alfeim constam com ok=true. Tela cheia corrigida ao resolver o wrapper HWND atual do Tk e registrar novamente as prévias DWM quando ele muda; restaura geometria/maximização anterior ao sair. Versão recarregada às 17:01:32, três trocas de destino registradas e diagnóstico final com tela cheia, quatro prévias, HWND válido e nenhum erro. Resoluções dos jogos preservadas. Dezesseis testes direcionados passaram. Detalhes em aika-multiview.md.

Mosaico compacto (09/12/2026): cabeçalho de uma linha, margens reduzidas, seletores recolhidos no botão Janelas e Preencher marcado por padrão. Exibe a imagem inteira esticada no quadro; desmarcar volta à proporção original. Onze testes de geometria/layout passaram. Versão carregada e inspecionada em tela cheia com quatro imagens preenchidas, sem erros ou alteração das resoluções dos clientes. Detalhes em aika-multiview.md.

Abertura de personagem adicional, 09/12/2026: open_hunting_character.ps1 -Character camibernardes confirmou cliente por nome exato em leitura elevada e abriu o painel atualizado como administrador. Perfil independente HuntingAitan-camibernardes, cliente PID 10376/HWND 7406766 e painel PID 22740/título camibernardes, abertura às 22:26:59. O preparador tools/preparar_perfil_personagem.py preserva perfis existentes com backup e atualiza PID/HWND; para personagem novo usa base atual e segundo plano com habilidades/buffs/cura sem atalhos copiados de outra classe. Não inicia motor nem altera os outros personagens. Código compilado e título/perfil/elevação confirmados na execução real.


Configuração da camibernardes por barra atual — 09/12/2026: configure_cami.ps1 fecha só o painel da Cami cooperativamente; tools/configurar_cami_por_barra.py lê slots/atalhos e skills reais, grava relatório e aguarda proposta local por até dez minutos. Antes de aplicar, reconfirma cliente, hash, fingerprint de slots/teclas e SHA do perfil, valida regras e IDs contra a barra e impede alterações fora de skills/cura/buffs. Faz backup e reabre o painel elevado sem iniciar motor. A primeira leitura falhou ao passar a identificação resumida sem caminho a DadosInternos; o leitor foi corrigido para resolver a janela completa por PID/HWND antes de abrir o processo.

Barra confirmada da Cami: ataque 1/ID961; escudo 2/1057 (12 s, MP18); Sangue Sagrado 3/1146 (120 s, MP284); Emissão Divina 4/1253 (12 s, MP404); Thymos 5/1315 (180 s, MP710); Aegis 6/1331 (180 s, MP568); Guardião F3/1127 (10 min, MP239); Proteção F2/1238 (300 s de recarga, MP410); Remediar F4/1084 (2 s, MP898). Não havia itens/poções nos atalhos.

Perfil configurado: escudo 2 na rotação e no alvo móvel; Sangue em combate até 80% de HP e alvo até 2,4 m; Remediar até 40% com o sustento prioritário compartilhado; Emissão Divina só com pelo menos dois hostis até 4 m; Thymos/Aegis em combate com mana mínima preservando mais 898 pontos para uma cura; Guardião em regra de buff com intervalo de 540 s e Proteção em 300 s, sujeitos aos efeitos e recargas reais. Sem agenda de F3 como item, buffs Ctrl ou teclas de poção inventadas. Simulações confirmaram Sangue a 75%, Remediar a 25%, AoE bloqueada com um hostil, liberada com dois e bloqueada por MP insuficiente. Essas verificações não enviaram teclas nem executaram combate real.

Aplicado às 22:51:14, backup profile.antes_skills_20261209_225114.json, painel novo PID26308/título camibernardes/elevado. Circuito Mina, base, repetição, renovação e dificuldade anterior foram preservados por comparação. A caça ficou parada para o usuário iniciar.


Itens periódicos da Cami — 10/12/2026: leitura atual confirmou F7 como item 8683 (Evidencia de práctica en solitario 1-85Lv [30 días], Double informado pelo usuário) e F8 como item 5506 (Galletas con chispas de pasión, comida da Pran). Perfil recebeu periodic_item_key=f7/f3_enabled=true/f3_minutes=30, buffs_enabled=true e buff_keys=[f8,vazio,vazio,vazio,vazio]/buff_minutes=11, seguindo o intervalo de comida dos demais perfis. F3 permanece sendo Guardião na regra de skill; o item periódico usa F7 e não compartilha essa tecla. A agenda existente mantém vencimentos independentes por tecla e entre voltas da DG.

Simulação da AgendaBuffs confirmou primeira aplicação, comida vencendo após 660 s, Double após 1.800 s e renovação da comida sem mudar o prazo do Double. Skills, reações e circuito foram comparados à leitura anterior e preservados. Aplicação real validou novamente IDs e fingerprint da barra e fez backup profile.antes_skills_20261210_003747.json. Painel camibernardes reaberto às 00:37:47/PID18776; estava parado e permaneceu sem motor iniciado. Não foram consumidos itens nem esperado um intervalo de 30 minutos no jogo para esta validação.

O configurador da Cami passou a aceitar campos de agenda e validar que o item periódico e os itens adicionais ativos sejam itens reais da barra. O lançador conserva a intenção de execução: encaminha --resume-hunt apenas se havia motor ativo antes da parada cooperativa; nesta aplicação resume_requested=false.
