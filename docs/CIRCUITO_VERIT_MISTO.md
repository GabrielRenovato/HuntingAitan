# Verits normais e mutantes em torno de 2900,727

No painel atualizado: **Comportamento → Modo de caça → Verits normais + mutantes · 2900, 727**. O modo interno é `termes_verit_misto`, separado dos circuitos que caçam só mutantes. Comece na coordenada enviada ou em outro trecho desta volta. Adicionar o modo não seleciona nem reinicia personagens automaticamente; reabra o painel que for usar para carregar a opção nova.

O cadastro local `UI/MN.bin` identifica Verit normal como template **1251**, e Verit Mutante como **1378**. `UI/MobPos.bin` contém **23 pontos normais e 5 mutantes** a até 60 unidades da referência. Os cinco mutantes são os slots 8,9,10,12,13. Cada ponto usa ID único composto por template e slot, evitando misturar slots de duas espécies. São cadastros estáticos, não uma contagem de monstros vivos.

`tools/validar_circuito_verit_misto.py` ordena os pontos por vizinhança e melhora a volta com 2-opt. Usa o validador existente para colisão e altura de todos os 28 trechos, incluindo o fechamento. A distância total gerada é **341,23 unidades**. O plano `huntingaitan/dados/circuito_termes_verit_misto.json` mantém hashes das tabelas e do terreno. Também valida uma saída de cada ponto pelo acesso **2821,854** até a base segura de Termes **2682,676**.

O filtro aceita somente templates 1251 e 1378 vivos, hostis, no corredor de 20 unidades ao redor dos caminhos, com diferença de altura até 5 e distância local de até 50 do personagem. Outra espécie permanece recusada mesmo se o perfil tiver filtro “qualquer”. O modo não aplica as zonas de exclusão dos Verits normais usadas pelo circuito leste de sete mutantes. Esses circuitos anteriores conservam seus filtros.

Movimento, seleção e skills usam o motor nativo e a thread do cliente selecionado. A seleção é por caminho para os dois tipos, sem a preferência exclusiva por mutantes da templária no circuito de sete. Mantém skills, cura e poções do perfil. Plano e segmentos ficam em cache; não abre monitor de captura próprio e segue o padrão de [otimização](OTIMIZACAO_CPU.md).

Depois de abate confirmado retoma o percurso. Duas observações recentes de área vazia permitem continuar sem a espera fixa de cinco segundos. Spawns próximos podem ficar dentro do mesmo raio de chegada; nesses casos avança pelos pontos já comprovadamente limpos na mesma decisão, com limite de uma volta por chamada. Presença de mob ou observação antiga não libera esses pontos como vazios.

Selecionar o modo habilita segundo plano e a opção de renovação no painel. Se a renovação estiver ativa, reutiliza o ciclo compartilhado de retirada, defesa da base, pergaminho da cidade, Liola, compra de 50.000, retorno e caminhada ao setor salvo. A recuperação após morte reconhece este circuito. O destino é validado antes da compra, conforme a correção compartilhada de renovação. O save do pergaminho dentro do jogo precisa continuar em Termes; o circuito não altera esse save.

## Verificação

```powershell
.\.venv\Scripts\python.exe tools/validar_circuito_verit_misto.py --game-dir C:/GoLevel/AikaOnline --out huntingaitan/dados/circuito_termes_verit_misto.json
.\.venv\Scripts\python.exe -m unittest tests.test_circuito_verit_misto -q
node test_verit_misto.cjs
```

202 testes Python passaram: 177 para o novo modo e as integrações com circuitos, renovação, menus, recuperação e seleção; outros 25 para o padrão de otimização/captura. Três verificações JavaScript passaram, além da sintaxe do renderer. Os casos específicos incluem os dois templates, espécies recusadas, pontos densos, duas voltas vazias, contexto por cliente, seleção nativa do PID/HWND correto e todas as passagens/retiradas no terreno local. Isso é validação offline e de colisão estática: nenhuma volta real foi executada no jogo, nenhum perfil foi regravado e nenhum Hunting foi reiniciado para testar. Objetos dinâmicos e rendimento de farm continuam dependendo de validação em jogo.
