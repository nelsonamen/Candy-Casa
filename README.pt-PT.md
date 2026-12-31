<img alt="" src="custom_components/candy_casa/brand/icon.png" width="72" align="right">

# Candy Casa

[English](README.md) · **Português (Portugal)** · [Alterações](CHANGELOG.md)

[![Abrir Candy Casa no HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=nelsonamen&repository=Candy-Casa&category=integration) [![Adicionar Candy Casa ao Home Assistant](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=candy_casa)

Instala o Candy Casa pelo HACS, reinicia o Home Assistant e usa o segundo botão para adicionar a integração.

Integração independente para acompanhar ciclos no Home Assistant. Cada máquina tem **Estado** e **Progresso**. As leituras vêm das próprias máquinas ou da conta hOn. A integração não usa medidores de consumo, não controla os aparelhos e não expõe o programa.

**0.1.5 · Versão de teste** para Home Assistant 2026.12 ou posterior. Testada com o Core 2026.12.4 em ambiente isolado e respostas simuladas. Falta confirmar a compatibilidade num ciclo real de cada modelo.

| Máquina | Ligação | Consultas em funcionamento normal |
| --- | --- | --- |
| Lavar roupa Simply-Fi | Rede local, IPv4 e chave de emparelhamento | 10 s pronta, 15 s desligada ou a trabalhar, 30 s em pausa, 60 s nos restantes estados |
| Secar roupa, tipo TD | Conta hOn pela Internet | 60 s |
| Lavar loiça, tipo DW | A mesma conta hOn pela Internet | 60 s |

Podes configurar só a máquina da roupa. Depois de instalada a integração e as suas dependências, esta ligação funciona sem a conta hOn. A falha de uma máquina não impede a consulta das outras. Uma falha do serviço hOn pode afetar as duas máquinas da conta.

## Começar

1. Extrai o projeto. Para uma instalação manual, copia apenas a pasta `custom_components/candy_casa` para `/config/custom_components/candy_casa` no Home Assistant. Confirma que o ficheiro `manifest.json` fica diretamente nessa pasta.
2. Reinicia o Home Assistant. Abre **Definições → Dispositivos e serviços → Adicionar integração → Candy Casa**.
3. Escolhe **Máquina de lavar roupa · Simply-Fi local** com a máquina ligada e acessível pela rede de casa. Introduz o IP privado e a chave local de 16 caracteres. Se já tiveres uma entrada Candy Simply-Fi compatível, podes deixar a chave em branco e assinalar a opção de reutilizar. A cópia só é feita com essa autorização e uma única entrada compatível com o mesmo IP.
4. Adiciona **Candy Casa** outra vez e seleciona **Secadora e máquina da loiça · Conta hOn**. Introduz as credenciais diretamente no Home Assistant. A integração descobre as máquinas TD e DW dessa conta. Uma máquina de cada tipo, mais a máquina local, dão **três dispositivos e seis sensores**.

Para mudar o IP ou voltar a procurar aparelhos na conta, usa **Reconfigurar** na ligação correspondente. Os dados de acesso ficam nas entradas de configuração do Home Assistant. Mantém as cópias de segurança privadas e guarda as credenciais fora do projeto.

### Instalação por repositório personalizado

Usa `https://github.com/nelsonamen/Candy-Casa` no Marketplace ou no HACS, na categoria **Integração**. Instala a Candy Casa pelo gestor, reinicia e segue os passos a partir do ponto 2. Escolhe um único método de instalação. [Estrutura do repositório](https://contributors.home-assistant.io/marketplace/reference/repository-structure/).

## Ler os sensores

| Estado apresentado | Valor para automações | Progresso |
| --- | --- | --- |
| Desligada | `off` | 0% |
| Pronta | `ready` | 0%, mesmo com duração selecionada |
| A trabalhar | `running` | Estimativa até 99% quando há tempo útil |
| Em pausa | `paused` | Última estimativa disponível |
| Terminada | `finished` | 100% após confirmação de fim de um ciclo observado |
| Erro | `error` | Desconhecido |

O cálculo usa o tempo de funcionamento observado a dividir pela soma desse tempo com o tempo restante. Exclui as pausas detetadas. Se o ciclo for ajustado, a percentagem não recua. Quando a primeira observação acontece a meio, o início é aproximado. Se faltar uma duração válida, a integração conserva a última percentagem conhecida ou mostra um valor desconhecido.

O sensor Progresso inclui os atributos `remaining_minutes` e `estimated_end` (data e hora em UTC). O fim previsto só é calculado com a máquina a trabalhar e uma leitura recente. Por exemplo, uma secadora pronta com 150 minutos selecionados fica a 0% e sem hora de conclusão.

Um reinício breve pode recuperar um ciclo ativo guardado há menos de dez minutos. A integração guarda o ciclo nas mudanças de atividade e a cada cinco minutos de funcionamento. Um estado de fim antigo ao arrancar não desencadeia uma nova conclusão.

## Falhas e avisos

- Durante uma falha breve, os dois sensores conservam a última leitura disponível com `stale` a verdadeiro. A hora de conclusão fica em branco.
- Ao arrancar sem um ciclo guardado, se a Simply-Fi não responder, o Candy Casa indica Desligada e 0% com `estimated: true` no estado e `stale: true` nos dois sensores. Uma falha de rede também pode originar esta estimativa.
- Após 60 segundos sem resposta desde a primeira falha em `ready`, a Simply-Fi apresenta `off` com `estimated: true` e `stale: true`. Uma falha de Wi-Fi também pode causar esta indicação.
- Depois de uma lavagem confirmada como terminada, a Simply-Fi mantém 100% durante 60 segundos a partir da primeira falha de comunicação. Depois indica Desligada (estimativa) e 0%. Se a máquina voltar a comunicar o mesmo fim de ciclo, o aviso não se repete.
- Sem resposta em repouso com indicação de máquina desligada, o intervalo entre tentativas passa de 15 para 30 segundos após três minutos e para 60 segundos após dez minutos. A primeira resposta válida repõe o intervalo normal.
- Nos restantes casos, se a falha durar três minutos, os sensores ficam indisponíveis na próxima tentativa falhada. O intervalo entre tentativas aumenta até cinco minutos. Quando uma máquina local inativa deixa de responder, o componente aguarda sem emitir avisos. Durante um ciclo, regista um único aviso próprio por interrupção prolongada.
- A recuperação da comunicação é automática. A ausência de resposta nunca confirma o fim de um ciclo.
- A Candy Casa não altera as automações atuais. As integrações antigas continuam a fazer as suas consultas e podem gerar os seus próprios avisos enquanto estiverem ativas.
## Diagnósticos

No menu da entrada Candy Casa, escolhe **Descarregar diagnósticos**. O relatório mostra a última leitura válida desde o arranque da entrada (UTC), falhas consecutivas, estado, indicadores de estimativa e desatualização, intervalo e tempo estimado até à próxima consulta. Não inclui credenciais nem endereços IP. Não cria sensores nem contacta as máquinas.

## Confirmar antes de substituir sensores

1. Mantém os avisos atuais durante o teste. Compara o estado com o painel de cada máquina antes de começar e durante um ciclo completo.
2. Confirma que a duração selecionada não inicia a contagem, que uma pausa mantém a percentagem e que o fim dá `finished` e 100%. Alguns aparelhos podem desligar-se antes de comunicarem o fim. Nesse caso, não há confirmação.
3. Para um aviso de conclusão, usa a mudança de `running` ou `paused` para `finished`. Ignora leituras com `stale` a verdadeiro. Os nomes das entidades dependem do idioma e dos nomes dos dispositivos.
4. Revê os painéis, modelos e avisos que ainda usam as entidades anteriores antes de desativar qualquer integração. Para voltar atrás durante o teste, desativa apenas as entradas da Candy Casa.

## Desenvolver

Abre a pasta que contém `hacs.json` no VS Code. O [guia de desenvolvimento](DEVELOPMENT.md) inclui o ambiente de testes e os passos de uma futura publicação. A ligação hOn usa [pyhon-revived](https://github.com/mmalolepszy/pyhon-revived). Este projeto é independente da Candy e da Haier.
