# Volta de Leopold — Cidade dos Anciões

Circuito solicitado em 06/12/2026 em torno da coordenada 679, 2677. O modo `leopold_ancioes` é separado dos circuitos de Termes e usa oito pontos em uma volta fechada, com raio nominal de 32 unidades e limite de combate de 50 unidades ao redor do centro. A ordem mantém um giro completo ao redor do ponto, com desvios calculados na grade de colisão e altura.

Pontos: 1:711,2677 → 2:702,2699 → 3:679,2709 → 4:657,2700 → 5:647,2677 → 6:656,2654 → 7:679,2645 → 8:699,2652 → 1. Os oito caminhos somam 230,94 unidades. As paradas de cinco segundos por respawn não são usadas: sem mob segue a volta; ao combater mantém o alvo e retoma o trecho depois do abate. Seleção direta e escolha por caminho usam os mesmos mecanismos dos circuitos existentes.

O catálogo `UI/MN.bin` e as posições de `UI/MobPos.bin` identificaram Escravo Hueron (1390), Batedor Hueron (1391), Caçador Hueron (1392) e Guarda Hueron (1393) nessa região. O filtro exige identidade de uma dessas quatro espécies, hostilidade, HP positivo, altura compatível e posição dentro da região; outros mobs, NPCs, mortos e alvos distantes são recusados. O navegador continua reconfirmando cada movimento na grade atualmente carregada pelo cliente, com envio pela thread da janela em segundo plano.

Geração e validação offline, sem controlar o jogo:

```powershell
.\.venv\Scripts\python.exe tools/validar_circuito_leopold.py --game-dir C:/GoLevel/AikaOnline --out huntingaitan/dados/circuito_leopold_ancioes.json
.\.venv\Scripts\python.exe -m unittest tests.test_circuito_leopold tests.test_recuperacao_morte tests.test_selecao_regional tests.test_circuito_butos -v
node --check aika_hunt_app/renderer.js
node test_fluxo_modelo.cjs
node test_client_selector.cjs
```

O gerador procura células livres perto de cada setor circular, valida a orientação dos tiles `.att`/`.hgt`, confere todas as passagens e recusa desvios para fora de 50 unidades. O JSON conserva SHA-256 de `Env/AttributeS01.dat`, `Env/z01.hgt` e `UI/MN.bin`; arquivos alterados impedem o início até nova validação.

O painel apresenta “Leopold · Cidade dos Anciões · 679, 2677”. `tools/configurar_leopold_domination.py` cria backup do perfil antes de selecionar a rota, preservando vínculo do cliente, skills, itens, poções, cura, buffs e configurações adicionais. Muda apenas os campos da rota/controle e desliga a renovação Giovanni para este modo, pois não há retirada/base/save de Liola validado em Leopold. Não usa o save antigo de Termes. A recuperação após morte guarda o ponto mais próximo deste circuito e aplica a confirmação de prontidão da janela antes de retomar.

Validação: 38 testes Python e duas suítes JavaScript passaram; sintaxe do renderer e verificação de whitespace passaram. Os testes incluem fechamento, giro ao redor do centro, avanço sem espera, filtro de espécies/hostilidade/altura/alcance, backup e preservação do perfil. A rota completa ainda não foi percorrida no jogo; colisão estática não comprova passagem por objetos dinâmicos. O painel é aberto com a rota selecionada e a caça continua dependendo de Começar.
