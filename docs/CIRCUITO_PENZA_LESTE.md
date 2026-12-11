# Cinco Penzas Mutantes perto de 2723,723

No Hunting atualizado: **Comportamento → Modo de caça → 5 Penzas Mutantes · Termes leste · 2723, 723**. Reabrir o painel carrega a nova opção. O circuito anterior de Penza continua separado e não foi alterado. Nenhum personagem ou perfil é selecionado automaticamente pela criação deste modo.

O cadastro local `UI/MN.bin` identifica **Penza Poderosa Mutante** no registro 1377. `UI/MobPos.bin` contém cinco spawns desse registro a até 60 unidades da coordenada enviada pelo usuário:

| Ordem | Slot cadastrado | X | Y |
| --- | --- | --- | --- |
| 1 | 16 | 2704 | 725 |
| 2 | 11 | 2694 | 758 |
| 3 | 15 | 2748 | 743 |
| 4 | 14 | 2782 | 714 |
| 5 | 1 | 2736 | 699 |

A volta fecha de 1 para 16 e mede aproximadamente 238,34 unidades de caminhada estática. Slots 6,5,4,7,8,9 do corredor antigo não participam. Penzas comuns também têm spawns próximos, mas o filtro exige nome de mutante, template 1377, vida positiva, hostilidade, faixa de altura e posição no corredor da nova rota. Não amplia o filtro para todo mob da região.

`tools/validar_circuito_penza_leste.py` decodifica as tabelas, valida identidade/formato, seleciona os cinco pontos, ordena sem cruzamentos e calcula os cinco trechos fechados usando colisão/altura. Confere o encaixe dos tiles com a grade global. Também gera uma retirada completa de cada ponto à base segura de Termes **2682,676**. O JSON contém hashes dos arquivos de terreno, nomes e cadastro; alterações invalidam o circuito até nova validação.

O modo interno é `termes_penza_leste`. Usa o motor nativo com envio em segundo plano pela thread do cliente, seleção por caminho e troca direta após abate. O raio de seleção é 50 e o corredor tem faixa 20 em torno dos trechos calculados. Duas leituras recentes de área vazia permitem avançar sem espera fixa de cinco segundos; ausência de leitura fresca não equivale a ponto limpo. Não muda skills, cura ou poções do perfil.

Com **Renovar bênção** ativo, guarda o setor, planeja a retirada própria por colisão até a base segura, usa o ciclo existente de cidade/Liola e retorna ao setor do mesmo circuito. Esse modo não reutiliza a retirada pré-calculada dos seis Penzas antigos. A recuperação após morte reconhece o novo modo e usa a checagem de bênção antes da volta já compartilhada. Pergaminhos permanecem nas posições configuradas pelo ciclo; save do jogo não é alterado. Parar/F12 mantém o controle da sessão.

## Verificação

```powershell
.\.venv\Scripts\python.exe tools/validar_circuito_penza_leste.py --game-dir C:/GoLevel/AikaOnline --out huntingaitan/dados/circuito_termes_penza_leste.json
.\.venv\Scripts\python.exe -m unittest tests.test_circuito_penza_leste -q
node test_penza_leste.cjs
```

Os testes cobrem cinco spawns sem sobreposição com o circuito anterior, início perto da coordenada, duas voltas com continuação de pontos vazios, rejeição de Penzas comuns/outro template/mortos, preservação de skills, contexto de renovação/revivência e inicialização do motor com o PID/HWND do perfil. A verificação local confere todos os passos de colisão/altura e as saídas à base. A validação do terreno comprova caminhos estáticos; objetos dinâmicos e execução prolongada no jogo ainda precisam ser conferidos. Nenhuma captura de tela nem comando de jogo foi usado para gerar a rota.
