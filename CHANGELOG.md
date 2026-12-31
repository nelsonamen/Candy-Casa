# Candy Casa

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
