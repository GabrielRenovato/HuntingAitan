# Bênção monitorada na retirada Penza

A proteção monitora Bless/Mass Bless da clériga, IDs 4945 a 4960 (níveis 1 a 16). A leitura da tabela do cliente confirmou esses nomes; o diagnóstico somente leitura encontrou Mass Bless 4960 ativo na Erza e ausente na SweThc. As bênçãos de Giovanni 8500, 8501 e 9607 são outros efeitos e continuam separados na rotina de Giovanni.

A verificação inicial ocorre antes de buffs e combate. Presença libera a caça. Ausência desde o início exige cinco segundos de tolerância, três leituras e pelo menos um segundo de ausência contínua, depois inicia retirada. Perda posterior também exige três leituras e um segundo. Leitura indisponível reinicia a confirmação sem fingir presença ou expiração.

A retirada bloqueia buffs programados e reações ofensivas, preservando cura e os bloqueios reais de stun/conjuração. O motivo e IDs observados/esperados são registrados. Ao chegar à base, só envia pergaminho se return_key estiver configurado; caso contrário encerra ali, com mensagem explícita.

Replay dos registros reais: Erza com 4960 não retirou; SweThc sem bênção disparou em 5,25 segundos. Os 32 testes relacionados a estado, retirada, Giovanni e circuito passaram. A suíte geral de 737 casos expôs três erros em mocks de Jardim não relacionados à mudança; as duas falhas de circuito causadas pela ausência de efeito no mock foram corrigidas fornecendo Mass Bless explicitamente no cenário de caça normal. As alterações afetam novos processos de caça. Reiniciado somente o painel SweThc a pedido do usuário, sem tocar nos demais nem iniciar caça automaticamente.

Evidências locais (não versionadas): build/diagnostico_bencao_leitura/resultado.json e skills.bin. Não publicar a tabela de dados do jogo.
