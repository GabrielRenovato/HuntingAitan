# Reabertura e diagnóstico do Hunting do Domination

## Padrão do motor

Por solicitação do usuário em 07/12/2026, alterações no Hunting devem preservar a otimização do Claude de 06/12: captura sob demanda, buffers sem cópias redundantes, cadência adaptativa dos avisos, busca visual reduzida com confirmação completa e encerramento do monitor antes de trocar de etapa. A referência detalhada e os testes ficam em [OTIMIZACAO_CPU.md](<C:/Users/ofici/Downloads/uopilot_241_b004/HuntingAitan/docs/OTIMIZACAO_CPU.md>). Os intervalos do monitor não devem virar pausas de combate ou navegação. A conferência do circuito Penza leste e da recuperação após morte aprovou 141 testes; foi uma validação offline, sem observar a tela nem reiniciar os Huntings.

## SweThc no circuito novo de Penzas

`restart_hunting_swethc.ps1 -PenzaLeste` encerra cooperativamente só o Hunting do SweThc, aguarda o motor e reabre o painel atualizado como administrador, conferindo o token de elevação. Após fechar o motor antigo, `tools/configurar_penza_leste_swethc.py` faz backup e seleciona `termes_penza_leste` em torno de 2723,723, segundo plano e renovação. Preserva todos os outros campos, incluindo skills, cura, poções, regras e vínculo do cliente. O painel fica pronto sem iniciar comandos de caça. `-Butos` continua disponível; não pode ser combinado com `-PenzaLeste`. O recibo registra elevação e horário da nova abertura. Não fecha o jogo nem os outros Huntings.

`aika_web_control/open_domination.ps1` reabre somente o perfil nominal do Domination. O lançamento do Electron usa `RunAs` explícito e confere `TokenElevation` do processo criado. O recibo `hunt_data/opened_domination.json` só confirma a elevação após essa consulta. Reabrir o painel não inicia a caça.

Com `-VeritMisto`, depois de encerrar o painel/motor anterior, chama `tools/configurar_verit_misto_domination.py` para selecionar `termes_verit_misto` em 2900,727, segundo plano e renovação. O helper cria backup e preserva skills, poções e vínculo do cliente. Não combinar com `-Leopold`. A parada cooperativa aguarda até 30 segundos, incluindo o encerramento do monitor de captura. Em 07/12/2026 foi confirmado novo painel elevado, somente `patrol_mode` e `base` diferentes do backup, outros três painéis mantidos e caça não iniciada automaticamente.

`process_elevation.ps1` centraliza essa consulta. `restart_all_hunting.ps1` também usa `RunAs` explícito e registra `elevated` para cada um dos quatro painéis. Primeiro solicita o encerramento cooperativo de todos, aguarda o fim dos painéis e motores e só então reabre os mesmos perfis. Não inicia caça automaticamente.

Em 05/12/2026, painel PID 27876 e diagnóstico Python foram confirmados como elevados, mas `CreateRemoteThread` falhou com Windows 8 (recursos de memória insuficientes). O cliente do Domination PID 29272 ocupava aproximadamente 4053 MB de espaço virtual; os demais clientes estavam abaixo disso. A mensagem anterior da ponte ocultava o código do Windows e não comprovava falta de administrador.

O helper `aika_web_control/diagnosticar_ponte_domination.ps1` executa, elevado, `tools/diagnosticar_ponte_domination.py` no HuntingAitan. Seleciona o PID/HWND pelo perfil, tenta instalar/remover somente a ponte e grava o resultado em `hunt_data/diagnostico_ponte_domination.json`; não inicia combate, compra, navegação nem captura de tela.

Após reiniciar o jogo desse personagem, é necessário entrar novamente na conta e selecionar seu novo cliente no Hunting. Não fechar o cliente do jogo automaticamente sem combinar essa etapa com o usuário. Os perfis e as rotas permanecem em disco.
