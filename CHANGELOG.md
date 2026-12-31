# Candy Casa

## 0.1.5

Depois de uma lavagem confirmada como terminada, a Simply-Fi mantém 100% durante 60 segundos a partir da primeira falha de comunicação. Depois indica Desligada (estimativa) e 0%. Se a máquina voltar a comunicar o mesmo fim de ciclo, o aviso não se repete. As consultas em repouso passam gradualmente para um minuto quando não há resposta. A configuração explica como fornecer a chave local. Os diagnósticos não criam entidades. Mantêm-se os intervalos da hOn e a proteção de três minutos em lavagem ou pausa.

After confirmed completion, Simply-Fi keeps 100% for 60 seconds from the first missed reply, then shows Off (estimated) and 0%. A retained completion code on reconnection does not repeat the notification. Offline standby polling gradually slows to once per minute. Setup clarifies how to supply the local key. Diagnostics add no entities. hOn intervals and the three-minute grace period during running or paused cycles are unchanged.

## 0.1.4

Simply-Fi consulta a máquina a cada 10 segundos quando está pronta e a cada 15 segundos quando está desligada. Após 60 segundos sem resposta em repouso, estima que está desligada. A proteção de três minutos mantém-se durante a lavagem e a pausa.

Simply-Fi polls every 10 seconds when ready and every 15 seconds when off. After 60 seconds without a response while ready, it estimates the washer is off. Running and paused cycles retain the three-minute grace period.

## 0.1.3

Ao arrancar sem um ciclo guardado, se a Simply-Fi não responder, o Candy Casa indica Desligada e 0% com `estimated: true` no estado e `stale: true` nos dois sensores. Volta a consultar a máquina a cada minuto. Uma falha de rede também pode originar esta estimativa.

When starting without a saved cycle, an unreachable Simply-Fi washer shows Off and 0% with `estimated: true` on the state and `stale: true` on both sensors. The washer is polled every minute. A network outage can also cause this estimate.

## 0.1.2

Após três minutos sem resposta desde a primeira falha em `ready`, a Simply-Fi apresenta `off` com `estimated: true` e `stale: true`. Uma falha de Wi-Fi também pode causar esta indicação. A consulta repete-se a cada minuto até uma leitura válida.

After three minutes without a response from the first failed poll in `ready`, the Simply-Fi washer shows `off` with `estimated: true` and `stale: true`. A Wi-Fi outage can also cause this indication. Polling continues every minute until a valid reading arrives.

## 0.1.1

Se a Simply-Fi deixar de responder em repouso, conserva a última leitura (`off` ou `ready`) com `stale` a verdadeiro até voltar a responder. Tenta novamente a cada minuto.

If the idle Simply-Fi washer stops responding, its last reading (`off` or `ready`) remains visible with `stale` set to true until contact resumes. It retries every minute.

## 0.1.0 · Versão de teste / Test build

### Português (Portugal)

- Ligação local Simply-Fi para a máquina de lavar roupa e uma conta hOn partilhada pela secadora e pela máquina da loiça.
- Dois sensores por máquina, **Estado** e **Progresso**. A duração selecionada por si só não inicia a contagem.
- Recuperação do ciclo após um reinício breve. Uma falha de ligação nunca assinala o fim do ciclo.
- Configuração em português e inglês no Home Assistant, sem alterações às integrações ou aos avisos existentes.

### English

- Local Simply-Fi connection for the washer and one hOn account shared by the dryer and dishwasher.
- Two sensors per appliance, **State** and **Progress**. Selecting a duration alone does not start the countdown.
- Cycle recovery after a short restart. A lost connection never signals that a cycle is complete.
- Home Assistant setup in Portuguese and English. Existing integrations and notifications are left in place.
