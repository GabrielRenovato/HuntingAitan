# Aika Multiview no Windows

Visualizador local das quatro contas, em mosaico 2×2, criado em 09/12/2026. Não redimensiona, move ou altera a resolução das janelas do jogo. As prévias exibem a área cliente inteira. O padrão Preencher estica a imagem até as bordas do quadro; desmarcar Preencher conserva a proporção original com as faixas necessárias.

## Abrir e usar

- Atalho na área de trabalho: **Aika - 4 contas**. Usa o Python já instalado no projeto, sem console e sem instalar outro runtime.
- Alternativa: `aika_web_control/abrir_multiview.bat`.
- **Ampliar** mostra somente a conta escolhida; **Mosaico** restaura as quatro.
- **F11** alterna tela cheia; **Esc** sai dela e volta ao mosaico.
- **Sempre visível** mantém o visualizador sobre outras janelas.
- **Abrir jogo** ou duplo clique na prévia traz a janela original à frente. O painel não encaminha cliques de combate para as prévias.
- **Atualizar janelas** refaz os vínculos. A lista em cada conta permite escolher uma janela manualmente, sem vincular a mesma janela em duas contas.

Janelas cobertas por outras janelas foram exibidas ao vivo na validação. Uma janela minimizada pode parar de produzir quadros; o aplicativo não altera esse comportamento do jogo. O FPS acompanha o que o cliente e o compositor produzirem, sem promessa de 60 FPS. A resolução foi preservada, mas cada prévia fica menor para permitir as quatro simultaneamente.

## Implementação

`aika_multiview.py` usa Tkinter para a interface e `dwm_preview.py` usa `ctypes` com `DwmRegisterThumbnail`, `DwmUpdateThumbnailProperties` e `DwmUnregisterThumbnail`. Os destinos pertencem à janela superior do aplicativo; a origem é somente a área cliente do jogo. Os retângulos são convertidos para coordenadas físicas da janela, com preenchimento total ou encaixe proporcional conforme o controle Preencher.

Os quadros vêm do compositor do Windows. Não cria quatro streams HTTP/JPEG, não inicia capturas WGC por conta, não envia comandos ao jogo durante a visualização e não cria outro observador para os Huntings. O registro das prévias é liberado ao fechar ou trocar de janela. A geometria só é enviada ao compositor quando muda.

Uma thread separada identifica mudanças na lista de janelas. Reutiliza `WindowRegistry`: tenta identificar os personagens pelo Hunting e conserva a alternativa pelos vínculos válidos dos perfis quando a leitura elevada não estiver disponível. Só repete a identificação quando muda o conjunto de janelas ou o usuário pede atualização; não inicia subprocessos repetidamente enquanto as mesmas janelas permanecem abertas. Os perfis do Hunting não são escritos.

Vínculos e diagnóstico ficam em `%LOCALAPPDATA%/AikaMultiview/`, separados da configuração do Remote. `status.json` informa PID, HWND, identificadores das prévias e tamanho original de cada fonte. O aplicativo depende do Python/Tkinter disponível no PC e dos arquivos do projeto; não é um executável portátil independente.

## Validação

Três testes passaram em `tests/test_dwm_preview.py`: encaixe proporcional, dimensões inválidas e atualização/liberação dos recursos. O tamanho da estrutura nativa foi conferido: 48 bytes no Windows desta máquina.

No aplicativo real foram confirmadas as quatro contas, atualização dos cenários ao vivo, ampliação do Domination, retorno ao mosaico, maximização e contraste dos seletores. Não foram enviados comandos de combate. Todas as quatro áreas cliente continuaram em **1280×960**, iguais à leitura anterior; prova em `%LOCALAPPDATA%/AikaMultiview/validacao_resolucao.json`.

Uma amostra curta de três segundos do primeiro processo gráfico registrou aproximadamente 2,72% da CPU total do PC e 36,9 MB de memória. A amostra não inclui jogos, compositor/GPU ou subprocesso de identificação e não representa uma garantia de consumo contínuo.

```powershell
$env:PYTHONPATH = (Join-Path (Get-Location) 'aika_web_control')
.\aika_web_control\.venv\Scripts\python.exe -m unittest discover -s aika_web_control/tests -p test_dwm_preview.py -q
```

Referências: [prévias dinâmicas do DWM](https://learn.microsoft.com/en-us/windows/win32/dwm/thumbnail-ovw), [propriedades de origem e destino](https://learn.microsoft.com/en-us/windows/win32/api/dwmapi/ns-dwmapi-dwm_thumbnail_properties).


## Ativação e tela cheia — 09/12/2026

Abrir jogo e duplo clique usam `window_activation.activate_game` em uma thread do visualizador, sem bloquear o Tk. Confere PID/HWND antes de solicitar o foco e espera a confirmação do Windows por até 0,8 s; não junta filas de entrada nem envia teclas/cliques ao jogo. Se a origem mudou, pede nova detecção e informa o motivo. Sempre visível é desativado ao abrir uma conta para não cobrir o jogo. O atalho e abrir_multiview.bat chamam start_multiview.ps1 com administrador, como os jogos; a solicitação do Windows precisa ser aceita pelo usuário. O reinício desse lançador encerra somente processos identificados como o mosaico. events.jsonl registra resultado de ativação e erros de callbacks, e o lançador grava stdout/stderr e start_error.txt. O registro das 16:57 confirma ativações reais de Domination, alfeim e SweThc com ok=true.

O bug de tela cheia foi reproduzido por leitura dos identificadores nativos: status.json ainda apontava destino 44108158, já inválido, enquanto a janela atual era 23334098 e os quatro clientes continuavam abertos. O Tk recria seu wrapper ao alternar -fullscreen; os registros DWM permaneciam presos ao wrapper antigo.

O layout agora resolve o HWND superior atual a cada atualização de geometria. Quando muda, libera os registros antigos e cria novas prévias no destino correto. A troca de tela cheia também libera as prévias antes da mudança, espera o processamento ocioso do Tk e observa Map/Configure. Ao sair, recupera maximização ou geometria normal anterior; Esc também volta ao mosaico. O botão informa Sair tela cheia enquanto o modo está ativo. status.json inclui fullscreen e errors para distinguir origem desconectada de erro de composição.

Passaram 16 testes: sete de transição de janela/tela cheia, três de prévias e seis de ativação. Cobrem HWND recriado, destino ainda ausente, reutilização quando HWND não muda, restauração de maximização/geometria, saída por Esc e limpeza mesmo quando o DWM já descartou um registro. Os testes usam janelas simuladas e não comandam jogos. A versão nova foi carregada como administrador às 17:01:32. O log registrou três trocas sucessivas do HWND de destino; às 17:02 a leitura nativa confirmou destino válido, fullscreen=true, quatro prévias registradas e errors vazio. As quatro resoluções foram comparadas à amostra anterior e permaneceram iguais. Essa conferência foi por identificadores/diagnóstico, sem capturar a tela ou enviar comandos aos jogos.


## Espaço das prévias — 09/12/2026

O cabeçalho passa a ter uma única linha compacta. Os nomes das contas e Abrir jogo/Ampliar ficam em barras menores, com margens de um pixel entre quadros. Os seletores de PID/HWND ficam recolhidos e podem ser exibidos pelo botão Janelas; Atualizar permanece disponível sem expandi-los. O diagnóstico ocupa só uma linha no rodapé.

Preencher vem marcado e usa todo o retângulo de cada prévia, removendo as faixas laterais por estiramento da imagem completa. Não recorta HUD nem altera resolução/posição das janelas do jogo. Desmarcar retorna ao encaixe proporcional anterior. Ampliar e Mosaico preservam as margens compactas. O lançador mantém tela cheia quando a instância anterior estava nesse modo, reutilizando a correção de troca do wrapper Tk.

Validação de código: sete testes de tela cheia/layout e quatro testes de geometria DWM passaram, além da compilação Python. O caso de preenchimento inclui quadros largos/altos e continua rejeitando geometria inválida. Versão recarregada às 17:05:18 como administrador, preservando tela cheia. A inspeção visual confirmou cabeçalho de uma linha, seletores recolhidos e quatro imagens preenchendo os quadros até as bordas, com HUD inteiro. O diagnóstico confirmou quatro prévias e errors vazio; as quatro resoluções continuaram iguais à amostra anterior.
