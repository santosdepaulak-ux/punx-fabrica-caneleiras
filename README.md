# Fábrica de caneleiras

Painel local para uma fábrica pequena de caneleiras acolchoadas. Cada caneleira, neste aplicativo, é uma perna de 50 cm × 45 cm (0,225 m²). Ele guarda o estoque, os custos fixos, o custo de produção e o preço sugerido para Mercado Livre, Shopee e venda direta.

Os lançamentos ficam no navegador deste aparelho. Outro celular ou outro computador começa com a lista em branco. Use **Baixar cópia** para guardar um arquivo e **Restaurar cópia** para trazê-lo de volta. Não há cadastro nem internet obrigatória para os cálculos.

## Como abrir no Windows

1. Instale o Python 3 a partir de [python.org](https://www.python.org/downloads/windows/). Na instalação, marque **Add python.exe to PATH**.
2. Abra o Prompt de Comando na pasta deste projeto. No Explorador de Arquivos, clique na barra de endereço, digite `cmd` e pressione Enter.
3. Instale os pacotes, uma vez:

```bat
pip install -r requirements.txt
```

4. Abra o painel:

```bat
python -m uvicorn app:app --host 127.0.0.1 --port 8501
```

5. O navegador abre em [http://127.0.0.1:8501](http://127.0.0.1:8501). Se não abrir, copie esse endereço e cole no Chrome ou no Edge.

Para fechar, volte ao Prompt de Comando e pressione `Ctrl+C`.

## As cinco telas

**Custos fixos.** Lance aluguel, salários, energia e os outros gastos do mês. O total e o valor por dia são calculados. A coluna Participação mostra quanto cada item pesa no mês. O número de dias (padrão 30) é o mesmo usado no Painel.

**Mercado Livre.** Informe a comissão (padrão 10,50%). Na faixa de R$ 150 a R$ 700 a tarifa Clássica pode cair para 9,50%: nesse caso, troque o percentual. A tabela calcula faturamento, comissão e o líquido depois da comissão. Esse percentual também entra no preço sugerido do Painel.

**Shopee.** Escolha a faixa de preço. A comissão e a taxa fixa são preenchidas sozinhas e continuam editáveis. Até R$ 79,99: 20% + R$ 4,50. De R$ 80,00 a R$ 99,99: 14% + R$ 16,00. De R$ 100,00 a R$ 199,99: 14% + R$ 20,00. Acima de R$ 200,00: 14% + R$ 26,00. Se o preço de uma linha cair em outra faixa, a tela avisa. O cálculo usa os números dos campos.

**Painel.** Informe quantas caneleiras saem por dia e o custo dos materiais usados no dia. O botão **Calcular consumo do dia pela referência de uma perna** multiplica o consumo de referência pela produção. Ele não mexe no estoque nem no preço do material. Os cards mostram o custo por peça. Os três preços já reservam a margem (padrão 30%) e a comissão do canal. A tabela de previsão mostra o mês inteiro se você produzir nesse ritmo e vender tudo.

**Estoque.** Tecidos entram em metros quadrados. A área por peça é largura × comprimento. Se o rolo está em metro linear, use o conversor no fim da tela: metros lineares × largura do rolo. Os outros materiais usam a mesma unidade no consumo e no estoque. As caneleiras possíveis são um número inteiro, porque peça incompleta não conta. O gargalo é o material que permite menos peças; a linha fica em cinza. **Descontar esta produção do estoque** baixa o saldo uma vez. Se errar, corrija o número na tabela.

Referência por perna, já sugerida e editável: courvin 0,189 m; espuma D33 (20 mm) 0,132 m; EVA 5 mm 0,183 m; tecido acoplado 0,189 m; viés 2,052 m; velcro macho 0,36 m; velcro fêmea 0,36 m; cola de contato 112,5 g.

## Como guardar uma cópia

No menu, **Baixar cópia** salva um arquivo `caneleiras.json` na pasta de Downloads. **Restaurar cópia** lê esse arquivo de volta neste navegador.

## Números

Nos campos de digitação, use ponto para o decimal: `1500.50` aparece nos resultados como R$ 1.500,50. Percentuais ficam entre 0% e 100%. Número negativo é recusado, com um aviso em português. Campo em branco vira — e entra como zero nas somas, sem quebrar a tela.

## Onde os dados ficam

Os números ficam no navegador, neste aparelho. Baixe a cópia em JSON para ter uma reserva. Se limpar os dados do navegador, as listas sugeridas (aluguel, courvin, viés e as outras) voltam vazias de valor, prontas para preencher de novo.
